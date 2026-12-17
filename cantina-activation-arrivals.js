// Pure, bounded arrival ledger. Scene/model/navigation ownership stays outside.
const TERMINAL = new Set(['completed', 'cancelled', 'expired']);
const CODE = /^\d{9}$/;
const BASE = /^[A-Za-z0-9_]{1,200}$/;
const ID = /^[A-Za-z0-9_.:=+/\-]{1,240}$/;
const validId = value => typeof value === 'string' && ID.test(value);
const validBase = value => typeof value === 'string' && BASE.test(value);
const clone = value => JSON.parse(JSON.stringify(value));
const accountCode = value => typeof value === 'string' && CODE.test(value.replaceAll('-', '')) ? value.replaceAll('-', '') : null;
const text = (value, max = 240) => typeof value === 'string' && value.length > 0 && value.length <= max && !/[\x00-\x1f\x7f]/.test(value);
const finite = value => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= Number.MAX_SAFE_INTEGER;
const bounded = (value, fallback, min, max) => value === undefined ? fallback : Number.isInteger(value) && value >= min && value <= max ? value : (() => { throw new TypeError('Invalid arrival bound'); })();
const entryId = (account, definition, instanceId) => JSON.stringify([account, definition, instanceId]);
const own = (object, allowed) => object && typeof object === 'object' && !Array.isArray(object) && Object.keys(object).every(key => allowed.includes(key));

export function createCantinaActivationArrivals({clock, catalogue, unitType, storage = null,
  storageKey = 'swgoh:cantina-activation-arrivals:v1', savedLedger,
  maxAccounts = 32, maxKnown = 1024, maxEntries = 256, maxPending,
  maxReceipts = 128, maxAgeMs = 600000, reservationTimeoutMs = 10000,
  clockSkewMs = 10000} = {}) {
  if (typeof clock !== 'function' || !text(storageKey)) throw new TypeError('Injected epoch-millisecond clock and bounded storage key required');
  maxAccounts = bounded(maxAccounts, 32, 1, 64); maxKnown = bounded(maxKnown, 1024, 1, 2048);
  maxEntries = bounded(maxEntries, 256, 1, 512); maxPending = bounded(maxPending, Math.min(16, maxEntries), 1, maxEntries);
  maxReceipts = bounded(maxReceipts, 128, 1, 512); maxAgeMs = bounded(maxAgeMs, 600000, 1000, 86400000);
  reservationTimeoutMs = bounded(reservationTimeoutMs, 10000, 100, 60000); clockSkewMs = bounded(clockSkewMs, 10000, 0, 60000);
  const getType = typeof unitType === 'function' ? unitType : definition => (catalogue?.units || catalogue)?.[definition]?.type;
  const accounts = new Map(), entries = new Map(), receipts = new Map(), sessionSeen = new Set();
  let serial = 0, order = 0, generation = 'initial', visible = null, active = null, persistenceError = null, restoreError = null, blockingReason = null;

  function now() {const value = clock(); if (!finite(value)) throw new TypeError('Invalid injected epoch-millisecond clock'); return value;}
  function exported() {
    return {version: 1, serial, order,
      accounts: [...accounts].map(([account, row]) => ({account, at: row.at, revision: row.revision, revisions: [...row.revisions], known: [...row.known]})),
      entries: [...entries.values()].map(row => {const {rosterProven, ...saved} = row; return saved;}),
      receipts: [...receipts.values()].map(clone)};
  }
  function save() {
    if (!storage) return;
    try {
      const encoded = JSON.stringify(exported());
      if (encoded.length > 4194304) {persistenceError = 'ledger-storage-capacity'; return;}
      storage.setItem(storageKey, encoded); persistenceError = null;
    }
    catch {persistenceError = 'storage-write-failed';}
  }
  function restore(value) {
    if (typeof value === 'string') {if (value.length > 4194304) throw new TypeError(); value = JSON.parse(value);}
    if (!own(value, ['version', 'serial', 'order', 'accounts', 'entries', 'receipts']) || value.version !== 1 || !Number.isSafeInteger(value.serial) || value.serial < 0 || !Number.isSafeInteger(value.order) || value.order < 0
      || !Array.isArray(value.accounts) || value.accounts.length > maxAccounts || !Array.isArray(value.entries) || value.entries.length > maxEntries || !Array.isArray(value.receipts) || value.receipts.length > maxReceipts) throw new TypeError();
    const restoredAccounts = new Map(), restoredEntries = new Map(), restoredReceipts = new Map();
    for (const row of value.accounts) {
      if (!own(row, ['account', 'at', 'revision', 'revisions', 'known']) || !accountCode(row.account) || accountCode(row.account) !== row.account || !finite(row.at) || !text(row.revision) || !Array.isArray(row.revisions) || row.revisions.length > 64 || row.revisions.some(v => !text(v)) || !Array.isArray(row.known) || row.known.length > maxKnown || restoredAccounts.has(row.account)) throw new TypeError();
      const known = new Map();
      for (const pair of row.known) {if (!Array.isArray(pair) || pair.length !== 2 || !validId(pair[0]) || !validBase(pair[1]) || known.has(pair[0])) throw new TypeError(); known.set(...pair);}
      restoredAccounts.set(row.account, {at: row.at, revision: row.revision, revisions: [...new Set(row.revisions)], known});
    }
    const entryFields = ['id', 'account', 'definition', 'instanceId', 'at', 'revision', 'proofRevision', 'proofAt', 'order', 'status', 'reason', 'source', 'receiptId', 'actorKey', 'finishedAt'];
    for (const row of value.entries) {
      if (!own(row, entryFields) || !restoredAccounts.has(row.account) || !validBase(row.definition) || !validId(row.instanceId) || row.id !== entryId(row.account, row.definition, row.instanceId) || !finite(row.at) || !finite(row.proofAt) || !text(row.revision) || !text(row.proofRevision) || !Number.isSafeInteger(row.order) || row.order < 0 || !['waiting', 'deferred', 'reserved', 'entering', 'cancelling', ...TERMINAL].includes(row.status) || !text(row.reason, 100) || !['confirmed-owned-addition', 'confirmed-character-activation'].includes(row.source) || row.receiptId !== null && !text(row.receiptId) || row.actorKey !== null && !text(row.actorKey) || row.finishedAt !== null && !finite(row.finishedAt) || restoredEntries.has(row.id)) throw new TypeError();
      const known = restoredAccounts.get(row.account).known;
      if (known.get(row.instanceId) !== row.definition) throw new TypeError();
      restoredEntries.set(row.id, {...clone(row), rosterProven: false, ...(!TERMINAL.has(row.status) ? {status: 'waiting', reason: 'resume-roster-proof-required', actorKey: null} : {})});
    }
    const receiptFields = ['id', 'account', 'definition', 'instanceId', 'at', 'afterRevision', 'status', 'reason'];
    for (const row of value.receipts) {
      if (!own(row, receiptFields) || !text(row.id) || !restoredAccounts.has(row.account) || !validBase(row.definition) || !validId(row.instanceId) || !finite(row.at) || !text(row.afterRevision) || !['waiting', 'matched', 'ignored', 'expired'].includes(row.status) || !text(row.reason, 100) || restoredReceipts.has(JSON.stringify([row.account, row.id]))) throw new TypeError();
      restoredReceipts.set(JSON.stringify([row.account, row.id]), clone(row));
    }
    for (const [key, row] of restoredAccounts) accounts.set(key, row);
    for (const [key, row] of restoredEntries) entries.set(key, row);
    for (const [key, row] of restoredReceipts) receipts.set(key, row);
    serial = value.serial; order = value.order;
  }
  try {const held = savedLedger ?? storage?.getItem(storageKey); if (held !== undefined && held !== null) restore(held);}
  catch {restoreError = 'invalid-or-unreadable-ledger';}

  function compact(needed = 0) {
    const finished = [...entries.values()].filter(row => TERMINAL.has(row.status)).sort((a, b) => a.order - b.order);
    if (entries.size - finished.length + needed > maxEntries) return false;
    while (entries.size + needed > maxEntries && finished.length) entries.delete(finished.shift().id);
    return entries.size + needed <= maxEntries;
  }
  function reflow() {
    let count = active ? 1 : 0;
    for (const row of [...entries.values()].sort((a, b) => a.order - b.order)) {
      if (TERMINAL.has(row.status) || active?.id === row.id) continue;
      if (count++ < maxPending) {if (row.status === 'deferred') {row.status = 'waiting'; if (row.reason === 'pending-capacity') row.reason = 'readiness-required';}}
      else if (row.status !== 'deferred') {row.status = 'deferred'; if (['readiness-required', 'entrance-retry-after-release'].includes(row.reason)) row.reason = 'pending-capacity';}
    }
  }
  function cancelCommand() {
    if (!active || entries.get(active.id)?.status !== 'cancelling') return null;
    return Object.freeze({command: 'cancel-arrival', token: active.token, generation: active.generation,
      id: active.id, account: entries.get(active.id).account, definition: entries.get(active.id).definition,
      instanceId: entries.get(active.id).instanceId, actorKey: entries.get(active.id).actorKey, reason: active.cancelReason});
  }
  function sweep() {
    const at = now(); let changed = false;
    for (const row of entries.values()) {
      if (TERMINAL.has(row.status) || at - row.at <= maxAgeMs) continue;
      if (active?.id === row.id) {
        if (row.status !== 'cancelling') {row.status = 'cancelling'; row.reason = 'stale-arrival'; active.cancelReason = 'stale-arrival'; active.retry = false; changed = true;}
      } else {row.status = 'expired'; row.reason = 'stale-arrival'; row.finishedAt = at; changed = true;}
    }
    if (active && entries.get(active.id)?.status === 'reserved' && at - active.reservedAt > reservationTimeoutMs) {
      const row = entries.get(active.id); row.status = 'cancelling'; row.reason = 'reservation-timeout'; active.cancelReason = row.reason; active.retry = true; changed = true;
    }
    for (const row of receipts.values()) if (row.status === 'waiting' && at - row.at > maxAgeMs) {row.status = 'expired'; row.reason = 'stale-activation-receipt'; changed = true;}
    if (changed) {reflow(); save();}
  }
  function receipt(frame) {
    const account = accountCode(frame?.allyCode), at = typeof frame?.observedAt === 'number' ? frame.observedAt * 1000 : NaN;
    if (frame?.source !== 'confirmed-character-activation' || frame.confirmed !== true || !account || !text(frame.eventId) || !validBase(frame.definition) || !validId(frame.instanceId) || !finite(at) || getType(frame.definition) !== 1) return {accepted: false, reason: 'invalid-confirmed-activation'};
    const key = JSON.stringify([account, frame.eventId]);
    if (receipts.has(key)) return {accepted: false, reason: 'receipt-replay'};
    const state = accounts.get(account), time = now();
    if (!state || !sessionSeen.has(account)) return {accepted: false, reason: 'account-baseline-required'};
    if (time - at > maxAgeMs || at > time + clockSkewMs) return {accepted: false, reason: 'stale-or-future-activation'};
    for (const [id, old] of receipts) if (receipts.size >= maxReceipts && old.status !== 'waiting') receipts.delete(id);
    if (receipts.size >= maxReceipts) return {accepted: false, reason: 'receipt-capacity', deferred: true};
    const alreadyOwned = [...state.known.values()].includes(frame.definition);
    receipts.set(key, {id: frame.eventId, account, definition: frame.definition, instanceId: frame.instanceId, at,
      afterRevision: state.revision, status: alreadyOwned ? 'ignored' : 'waiting', reason: alreadyOwned ? 'already-owned-baseline' : 'subsequent-roster-proof-required'});
    save(); return {accepted: true, reason: alreadyOwned ? 'already-owned-baseline' : 'subsequent-roster-proof-required'};
  }
  function observation(frame) {
    if (frame?.source === 'confirmed-character-activation') return receipt(frame);
    const profile = frame?.profile, account = accountCode(profile?.allyCode), headerAccount = frame?.allyCode ?? frame?.account?.allyCode;
    if (frame?.source !== 'confirmed-snapshot' || frame.confirmed !== true || !profile || !account || headerAccount !== undefined && accountCode(headerAccount) !== account || !text(profile.snapshotRevision) || !finite(profile.syncedAt) || profile.syncedAt <= 0 || profile.rosterPartial || profile.inspectionCached) return {accepted: false, reason: 'invalid-confirmed-roster'};
    const roster = profile.roster, at = profile.syncedAt * 1000, time = now();
    if (!Array.isArray(roster) || roster.length > maxKnown || profile.rosterCount !== roster.length || roster.length === 0 && frame.rosterComplete !== true || !finite(at) || at > time + clockSkewMs) return {accepted: false, reason: 'incomplete-or-future-roster'};
    const units = new Map(), definitions = new Set();
    for (const row of roster) {
      if (!row || !validId(row.instanceId) || !validBase(row.definition) || row.definitionId !== undefined && (typeof row.definitionId !== 'string' || row.definitionId.split(':')[0] !== row.definition) || row.type !== undefined && row.type !== getType(row.definition)) return {accepted: false, reason: 'invalid-owned-unit-identity'};
      if (row.loaned || row.borrowed || row.preview || row.temporary || row.owned === false || row.isOwned === false) continue;
      if (units.has(row.instanceId) || definitions.has(row.definition)) return {accepted: false, reason: 'ambiguous-owned-roster'};
      units.set(row.instanceId, row.definition); definitions.add(row.definition);
    }
    let state = accounts.get(account);
    if (!state && accounts.size >= maxAccounts) return {accepted: false, deferred: true, reason: 'account-capacity'};
    if (state && at < state.at) return {accepted: false, reason: 'out-of-order-snapshot'};
    if (state) for (const [instanceId, definition] of units) if (state.known.has(instanceId) && state.known.get(instanceId) !== definition) return {accepted: false, reason: 'instance-identity-conflict'};
    const first = !sessionSeen.has(account), knownDefinitions = new Set(state ? state.known.values() : []);
    const matchReceipt = (instanceId, definition) => [...receipts.values()].find(row => row.account === account && row.definition === definition && row.instanceId === instanceId && row.status === 'waiting' && row.at <= at + 1000 && row.afterRevision !== profile.snapshotRevision);
    // A cold initial roster never emits additions. An already-saved, fresh
    // confirmed activation waiting for roster proof may resume after reload.
    const additions = [...units].filter(([instanceId, definition]) => !knownDefinitions.has(definition) && getType(definition) === 1 && (!first || matchReceipt(instanceId, definition)));
    const knownSize = new Set([...(state?.known.keys() || []), ...units.keys()]).size;
    if (knownSize > maxKnown) return {accepted: false, deferred: true, reason: 'known-identity-capacity'};
    const fresh = time - at <= maxAgeMs;
    if (!first && state.revisions.includes(profile.snapshotRevision)) {
      // A cached status replay cannot renew freshness or change owned identity.
      // The silent first frame after restore separately re-proves pending rows.
      return {accepted: false, reason: 'snapshot-replay'};
    }
    if (!compact(additions.length)) return {accepted: false, deferred: true, reason: 'arrival-ledger-capacity', additions: additions.length};
    if (!state) {state = {known: new Map(), at, revision: profile.snapshotRevision, revisions: []}; accounts.set(account, state);}
    sessionSeen.add(account);
    for (const [instanceId, definition] of units) state.known.set(instanceId, definition);
    state.at = at; state.revision = profile.snapshotRevision;
    state.revisions = [...state.revisions.filter(v => v !== profile.snapshotRevision), profile.snapshotRevision].slice(-64);
    for (const row of entries.values()) if (row.account === account && !TERMINAL.has(row.status)) {
      row.rosterProven = fresh && units.get(row.instanceId) === row.definition;
      if (row.rosterProven) {row.proofRevision = profile.snapshotRevision; row.proofAt = at; if (['resume-roster-proof-required', 'fresh-roster-proof-required'].includes(row.reason)) row.reason = 'readiness-required';}
      if (active?.id === row.id && !row.rosterProven && row.status !== 'cancelling') {
        row.status = 'cancelling'; row.reason = 'owned-roster-proof-lost'; active.cancelReason = row.reason; active.retry = true;
      }
    }
    for (const [instanceId, definition] of additions) {
      const id = entryId(account, definition, instanceId);
      if (entries.has(id)) continue;
      const matched = matchReceipt(instanceId, definition);
      if (matched) {matched.status = 'matched'; matched.reason = 'confirmed-subsequent-roster';}
      entries.set(id, {id, account, definition, instanceId, at: matched?.at ?? at, revision: profile.snapshotRevision,
        proofRevision: profile.snapshotRevision, proofAt: at, order: ++order, status: fresh ? 'waiting' : 'expired',
        reason: fresh ? 'readiness-required' : 'stale-observation', source: matched ? 'confirmed-character-activation' : 'confirmed-owned-addition',
        receiptId: matched?.id ?? null, actorKey: null, finishedAt: fresh ? null : time, rosterProven: fresh});
    }
    reflow(); save();
    return {accepted: true, account, baseline: first, queued: fresh ? additions.length : 0, expired: fresh ? 0 : additions.length};
  }
  function observe(frames) {
    sweep(); const batch = Array.isArray(frames) ? frames : [frames];
    if (batch.length > maxAccounts + maxReceipts) return [{accepted: false, deferred: true, reason: 'observation-batch-capacity'}];
    return batch.map(observation);
  }

  function readinessReason(row, supplied) {
    if (!row.rosterProven) return 'fresh-roster-proof-required';
    if (visible && !visible.has(row.account)) return 'account-not-visible';
    if (getType(row.definition) !== 1) return 'character-type-not-verified';
    const source = supplied?.source;
    if (source?.confirmed !== true || source.account !== row.account || source.definition !== row.definition || source.instanceId !== row.instanceId || source.revision !== row.proofRevision) return 'source-identity-not-ready';
    const model = supplied?.model;
    if (model?.ready !== true || model.verified !== true || model.definition !== row.definition || !text(model.modelKey)) return 'exact-model-not-ready';
    const walk = supplied?.walk;
    if (walk?.ready !== true || walk.verified !== true || walk.definition !== row.definition || walk.modelKey !== model.modelKey || !text(walk.id)) return 'exact-walk-not-ready';
    if (supplied?.door?.ready !== true || supplied.door.verified !== true || !text(supplied.door.id)) return 'verified-door-not-ready';
    if (supplied?.path?.ready !== true || supplied.path.verified !== true || !text(supplied.path.id)) return 'safe-path-not-ready';
    return null;
  }
  function switchGeneration(value, selectedAccounts = null) {
    if (Number.isSafeInteger(value) && value >= 0) value = String(value);
    if (!text(value, 100) || selectedAccounts !== null && (!Array.isArray(selectedAccounts) || selectedAccounts.length > maxAccounts || selectedAccounts.some(code => !accountCode(code)))) throw new TypeError('Explicit scene generation and account scope required');
    const changed = value !== generation;
    generation = value; visible = selectedAccounts === null ? null : new Set(selectedAccounts.map(accountCode));
    if (active && (changed || visible && !visible.has(entries.get(active.id).account))) {
      const row = entries.get(active.id); row.status = 'cancelling'; row.reason = changed ? 'generation-switch' : 'account-scope-switch';
      active.cancelReason = row.reason; active.retry = true;
    }
    save(); return cancelCommand();
  }
  function next({availableMovers = 0, readiness, reserveActor} = {}) {
    sweep();
    if (active) {blockingReason = entries.get(active.id).status === 'cancelling' ? 'awaiting-owner-release' : 'arrival-in-flight'; return cancelCommand();}
    if (!Number.isInteger(availableMovers) || availableMovers < 1) {blockingReason = 'global-mover-budget'; return null;}
    let dirty = false;
    const pending = [...entries.values()].filter(row => !TERMINAL.has(row.status)).sort((a, b) => a.order - b.order);
    for (const row of pending) {
      const precondition = !row.rosterProven ? 'fresh-roster-proof-required' : visible && !visible.has(row.account) ? 'account-not-visible' : getType(row.definition) !== 1 ? 'character-type-not-verified' : null;
      if (precondition) {if (row.reason !== precondition) {row.reason = precondition; dirty = true;} continue;}
      let resources;
      try {resources = typeof readiness === 'function' ? readiness(clone(row)) : null;}
      catch {resources = null;}
      const reason = readinessReason(row, resources);
      if (reason) {if (row.reason !== reason) {row.reason = reason; dirty = true;} continue;}
      let reservation = resources.slot ?? null;
      if (typeof reserveActor === 'function') {
        try {reservation = reserveActor(clone(row), resources);}
        catch {reservation = false;}
        if (!reservation) {row.reason = 'actor-slot-not-ready'; dirty = true; continue;}
      }
      if (reservation && (!text(reservation.actorKey) || reservation.id !== undefined && !text(reservation.id))) {row.reason = 'invalid-actor-reservation'; dirty = true; continue;}
      row.status = 'reserved'; row.reason = 'awaiting-entrance-acknowledgement'; row.actorKey = reservation?.actorKey ?? null;
      const token = JSON.stringify([generation, ++serial, row.id]);
      active = {id: row.id, token, generation, reservedAt: now(), retry: false, cancelReason: null};
      blockingReason = 'arrival-in-flight';
      reflow(); save();
      return Object.freeze({command: 'enter-arrival', token, generation, id: row.id, account: row.account,
        definition: row.definition, instanceId: row.instanceId, actorKey: row.actorKey, slotId: reservation?.id ?? null,
        source: row.source, receiptId: row.receiptId, revision: row.proofRevision,
        modelKey: resources.model.modelKey, walkId: resources.walk.id, doorId: resources.door.id, pathId: resources.path.id});
    }
    if (dirty) save();
    blockingReason = pending.length ? 'arrival-readiness' : null;
    return null;
  }
  function acknowledge(token, {accepted, actorKey} = {}) {
    if (!active || active.token !== token || active.generation !== generation || entries.get(active.id).status !== 'reserved' || typeof accepted !== 'boolean') return false;
    const row = entries.get(active.id);
    if (accepted && !text(actorKey ?? row.actorKey)) return false;
    if (accepted && row.actorKey !== null && actorKey !== undefined && actorKey !== row.actorKey) return false;
    if (accepted) {row.status = 'entering'; row.reason = 'native-entrance-in-progress'; row.actorKey = actorKey ?? row.actorKey;}
    else {row.status = 'waiting'; row.reason = 'entrance-rejected'; row.actorKey = null; active = null; reflow();}
    save(); return true;
  }
  function complete(token, identity = {}) {
    sweep();
    if (!active || active.token !== token || active.generation !== generation) return false;
    const row = entries.get(active.id);
    if (row.status !== 'entering' || ['account', 'definition', 'instanceId', 'actorKey'].some(key => identity[key] !== undefined && identity[key] !== row[key])) return false;
    row.status = 'completed'; row.reason = 'entrance-complete'; row.finishedAt = now(); active = null; reflow(); save(); return true;
  }
  function cancel(token, {released = false, terminal = false, retry: requestRetry = false} = {}) {
    if (!active || active.token !== token || released !== true) return false;
    const row = entries.get(active.id), stale = now() - row.at > maxAgeMs, retry = (active.retry || requestRetry === true) && !terminal && !stale;
    row.status = retry ? 'waiting' : stale ? 'expired' : 'cancelled';
    row.reason = retry ? 'entrance-retry-after-release' : stale ? 'stale-arrival' : active.cancelReason ?? 'owner-cancelled';
    row.actorKey = null; row.finishedAt = retry ? null : now(); active = null; reflow(); save(); return true;
  }
  function inspect() {
    return {generation, active: active ? {token: active.token, id: active.id, generation: active.generation} : null,
      entries: [...entries.values()].map(clone), receipts: [...receipts.values()].map(clone),
      accounts: [...accounts.keys()], persistenceError, restoreError, blockingReason};
  }
  return Object.freeze({observe, next, acknowledge, complete, cancel, switchGeneration, inspect,
    exportLedger: () => clone(exported())});
}
