// Owner-side projection of the existing helper status. No requests, timers,
// activation inference, model selection or persistence live in this module.
const MAX_ACCOUNTS = 64, MAX_UNITS = 2048, MAX_REVISIONS = 64;
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const code = value => typeof value === 'string' && /^\d{3}-?\d{3}-?\d{3}$/.test(value) ? value.replaceAll('-', '') : null;
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_.:=+/\-]{1,240}$/.test(value);
const base = value => typeof value === 'string' && /^[A-Za-z0-9_]{1,200}$/.test(value);
const seconds = value => typeof value === 'number' && Number.isFinite(value) && value > 0 && value < 1e12;
const forbidden = ['rosterPartial', 'inspectionPartial', 'preview', 'isOpponent'];
const foreign = ['loaned', 'borrowed', 'preview', 'temporary', 'npc', 'isNpc'];
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;

// Only this known producer's UUID-epoch:counter revisions have an ordering.
// A new Session epoch is not numerically comparable with an old one.
function revisionOrder(a, b) {
  if (a === b) return 0;
  const pattern = /^([a-f0-9]{32}):([1-9]\d{0,15})$/i;
  const aa = pattern.exec(a), bb = pattern.exec(b);
  return aa && bb && aa[1] === bb[1] ? compare(BigInt(aa[2]), BigInt(bb[2])) : null;
}

function stamp(row) {
  const balance = identity(row.balanceRevision) && seconds(row.balanceSyncedAt)
    && (!seconds(row.syncedAt) || row.balanceSyncedAt >= row.syncedAt);
  return {revision: balance ? row.balanceRevision : row.snapshotRevision,
    at: balance ? row.balanceSyncedAt : row.syncedAt,
    revisionField: balance ? 'balanceRevision' : 'snapshotRevision'};
}

function candidate(row, catalogue) {
  const observation = stamp(row);
  const reject = reason => ({...observation, valid: false, reason});
  if (!identity(observation.revision) || !seconds(observation.at)) return reject('missing-source-revision-or-time');
  if (forbidden.some(key => row[key])) return reject('incomplete-or-foreign-roster');
  if (!Array.isArray(row.roster) || row.roster.length > MAX_UNITS || row.rosterCount !== row.roster.length
    || !row.roster.length && row.rosterComplete !== true) return reject('complete-owned-roster-required');
  const ids = new Set(), definitions = new Set(), units = [];
  for (const unit of row.roster) {
    if (!object(unit) || !identity(unit.instanceId) || !base(unit.definition)
      || unit.definitionId !== undefined && (!identity(unit.definitionId) || unit.definitionId.split(':')[0] !== unit.definition)
      || foreign.some(key => unit[key]) || unit.owned === false || unit.isOwned === false
      || ids.has(unit.instanceId) || definitions.has(unit.definition)) return reject('invalid-or-ambiguous-owned-identity');
    if (!Number.isInteger(unit.stars) || unit.stars < 1 || unit.stars > 7) return reject('verified-owned-rarity-required');
    const type = catalogue.units[unit.definition]?.type;
    if (![1, 2].includes(type) || unit.type !== undefined && unit.type !== type) return reject('unverified-native-unit-type');
    ids.add(unit.instanceId); definitions.add(unit.definition);
    const value = {instanceId: unit.instanceId, definition: unit.definition, type, stars: unit.stars};
    if (unit.definitionId !== undefined) value.definitionId = unit.definitionId;
    units.push(Object.freeze(value));
  }
  units.sort((a, b) => compare(a.instanceId, b.instanceId));
  Object.freeze(units);
  return {...observation, valid: true, units, signature: JSON.stringify(units)};
}

function scopeFor(detail) {
  const saved = detail?.status?.savedAccounts;
  if (!Array.isArray(saved) || saved.length > MAX_ACCOUNTS || saved.some(row => !code(row?.allyCode))) return null;
  const accounts = saved.map(row => code(row.allyCode));
  return new Set(accounts).size === accounts.length ? accounts : null;
}

function sourcesFor(detail) {
  const status = detail.status, rows = [];
  for (const value of [status.accountBalances?.accounts, status.multiRun?.accounts]) {
    if (value !== undefined && (!Array.isArray(value) || value.length > 128)) return null;
    if (value) rows.push(...value);
  }
  rows.push(status.profile, detail.selectedProfile);
  // Inspection copies are useful for viewing, but are not a new native read.
  // They must never establish a new absence/addition boundary for arrivals.
  return rows.filter(row => object(row) && !row.inspectionCached);
}

function newest(candidates) {
  const timed = candidates.filter(row => seconds(row.at));
  if (!timed.length) return {valid: false, reason: 'missing-confirmed-roster'};
  const at = Math.max(...timed.map(row => row.at)), sameTime = timed.filter(row => row.at === at);
  let latest = sameTime[0];
  for (const row of sameTime.slice(1)) {
    const order = revisionOrder(row.revision, latest.revision);
    if (order > 0) latest = row;
    else if (order === null && row.valid && latest.valid && row.signature !== latest.signature)
      return {valid: false, at, reason: 'ambiguous-same-time-observations'};
    else if (order === 0 && row.valid && latest.valid && row.signature !== latest.signature)
      return {valid: false, at, reason: 'source-revision-content-conflict'};
    else if (!row.valid && (order === null || order >= 0)) latest = row;
  }
  return latest;
}

/** Normalize all saved accounts, independent of the visible account selection.
 * The caller supplies the already-loaded, original native unit catalogue and
 * authenticated helper status. This is a producer trust boundary, not a way to
 * label arbitrary inventories authoritative. The consumer owns activation and
 * durable deduplication; baseline/gap metadata MUST be honored by that consumer.
 */
export function createCantinaOwnedSnapshotFeed({catalogue, eventTarget = globalThis.window, onFrame = () => {}, onGap = () => {}} = {}) {
  if (!object(catalogue?.units) || typeof onFrame !== 'function' || typeof onGap !== 'function')
    throw new TypeError('Native unit catalogue and synchronous feed callbacks required');
  if (eventTarget !== undefined && eventTarget !== null && (!eventTarget.addEventListener || !eventTarget.removeEventListener))
    throw new TypeError('Existing status event target required');
  const accounts = new Map(); let destroyed = false;

  function gap(account, reason, output) {
    const state = accounts.get(account);
    if (!state || state.gap === reason) return;
    if (!state.gap) state.generation++;
    state.gap = reason; state.latest = null;
    const value = Object.freeze({allyCode: account, reason, generation: state.generation, lastRevision: state.revision || null});
    output.gaps.push(value); onGap(value);
  }

  function update(detail) {
    const output = {frames: [], gaps: [], ignored: [], accounts: []};
    if (destroyed) return output;
    const requested = object(detail) ? scopeFor(detail) : null;
    const sources = requested ? sourcesFor(detail) : null;
    if (!requested || !sources) {
      for (const account of accounts.keys()) gap(account, 'account-status-unavailable', output);
      output.reason = 'invalid-confirmed-account-status'; return output;
    }
    output.accounts = requested;
    for (const account of accounts.keys()) if (!requested.includes(account)) {
      gap(account, 'account-no-longer-saved', output); accounts.delete(account);
    }
    for (const account of requested) {
      if (!accounts.has(account)) accounts.set(account, {generation: 0, gap: 'initial-baseline', revision: null, at: 0,
        signature: null, revisions: new Set(), identities: new Map(), latest: null, barrierAt: 0, barrierRevision: null});
      const state = accounts.get(account);
      const next = newest(sources.filter(row => code(row.allyCode) === account).map(row => candidate(row, catalogue)));
      const order = state.revision ? revisionOrder(next.revision, state.revision) : null;
      if (next.at < state.at || order !== null && order < 0 || state.revisions.has(next.revision) && next.revision !== state.revision) {
        output.ignored.push({allyCode: account, reason: 'older-or-replayed-source'}); continue;
      }
      if (!next.valid) {
        if (seconds(next.at) && next.at >= state.barrierAt) {state.barrierAt = next.at; state.barrierRevision = next.revision;}
        gap(account, next.reason, output); continue;
      }
      const barrierOrder = state.barrierRevision ? revisionOrder(next.revision, state.barrierRevision) : null;
      if (state.gap && state.revision && (next.revision === state.revision || next.at < state.barrierAt || barrierOrder !== null && barrierOrder < 0)) {
        output.ignored.push({allyCode: account, reason: 'waiting-for-new-complete-source'}); continue;
      }
      if (next.revision === state.revision && next.signature !== state.signature) {
        gap(account, 'source-revision-content-conflict', output); continue;
      }
      if (next.at === state.at && order === null && state.signature !== null && state.signature !== next.signature) {
        gap(account, 'ambiguous-same-time-observations', output); continue;
      }
      if (next.units.some(unit => state.identities.has(unit.instanceId) && state.identities.get(unit.instanceId) !== unit.definition)) {
        gap(account, 'native-instance-identity-conflict', output); continue;
      }
      if (next.revision === state.revision && !state.gap) continue;
      const baseline = state.gap !== null;
      const continuity = Object.freeze({baseline, generation: state.generation,
        kind: baseline ? state.revision ? 'rebaseline' : 'baseline' : 'continuous', reason: baseline ? state.gap : null});
      const profile = Object.freeze({allyCode: account, snapshotRevision: next.revision, syncedAt: next.at,
        rosterComplete: true, rosterCount: next.units.length, roster: next.units});
      const frame = Object.freeze({source: 'confirmed-snapshot', confirmed: true, profile, continuity,
        provenance: Object.freeze({source: 'native-owned-inventory', revisionField: next.revisionField})});
      state.revision = next.revision; state.at = next.at; state.signature = next.signature; state.gap = null; state.latest = frame;
      state.barrierAt = 0; state.barrierRevision = null;
      state.revisions.add(next.revision);
      while (state.revisions.size > MAX_REVISIONS) state.revisions.delete(state.revisions.values().next().value);
      // Only the current and previous complete roster identities are needed for
      // this projection. Permanent activation dedup belongs to the arrival ledger.
      state.identities = new Map(next.units.map(unit => [unit.instanceId, unit.definition]));
      output.frames.push(frame); onFrame(frame);
    }
    return output;
  }
  const listener = event => update(event.detail);
  eventTarget?.addEventListener('swgoh:resource-status', listener);
  return {update, getLatest: account => accounts.get(code(account))?.latest || null,
    destroy() {
      if (destroyed) return; destroyed = true;
      eventTarget?.removeEventListener('swgoh:resource-status', listener); accounts.clear();
    }};
}
