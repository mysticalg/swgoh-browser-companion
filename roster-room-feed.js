// Projection of the existing confirmed resource feed. No requests or persistence.
const code = value => typeof value === 'string' && /^\d{3}-?\d{3}-?\d{3}$/.test(value) ? value.replaceAll('-', '') : null;
const revision = value => typeof value === 'string' && /^[A-Za-z0-9_.:=+/\-]{1,240}$/.test(value);
const observed = value => typeof value === 'number' && Number.isFinite(value) && value > 0;
const flags = ['rosterPartial', 'preview', 'isOpponent'];
const unitFields = ['definition', 'definitionId', 'instanceId', 'stars', 'type', 'owned', 'isOwned', 'loaned', 'borrowed', 'preview', 'temporary', 'npc', 'isNpc'];
const unavailable = reason => ({ready: false, reason, frames: [], scope: null});

function frameFor(row) {
  if (!row || !code(row.allyCode) || !Array.isArray(row.roster) || row.roster.length > 2048 || row.rosterCount !== row.roster.length || flags.some(key => row[key])) return null;
  // Resource publication deliberately retains the foreground quest revision.
  // Its balanceRevision/balanceSyncedAt identify the SAME newly published
  // complete roster, whereas snapshotRevision can still identify old quests.
  const useBalance = revision(row.balanceRevision) && observed(row.balanceSyncedAt)
    && (!observed(row.syncedAt) || row.balanceSyncedAt >= row.syncedAt);
  const sourceRevision = useBalance ? row.balanceRevision : row.snapshotRevision;
  const sourceTime = useBalance ? row.balanceSyncedAt : row.syncedAt;
  if (!revision(sourceRevision) || !observed(sourceTime)) return null;
  return {source: 'confirmed-snapshot', confirmed: true, profile: {
    allyCode: code(row.allyCode), name: row.name, snapshotRevision: sourceRevision,
    syncedAt: sourceTime, rosterCount: row.rosterCount,
    cantinaUnlockHistory: row.cantinaUnlockHistory,
    roster: row.roster.map(unit => unit && typeof unit === 'object'
      ? Object.fromEntries(unitFields.filter(key => unit[key] !== undefined).map(key => [key, unit[key]])) : null),
  }};
}

export function rosterRoomInput(detail = {}) {
  if (!detail || typeof detail !== 'object' || Array.isArray(detail)) return unavailable('waiting-for-account-status');
  const status = detail.status || {}, saved = status.savedAccounts || [];
  if (!Array.isArray(saved) || saved.length > 64) return unavailable('invalid-saved-account-scope');
  // The pre-multi-account credential has no Ally Code or confirmed roster.
  // It remains available for relinking, but is not a character-feed account.
  const savedCodes = saved.filter(row => !(row?.legacy === true && row?.allyCode === 'legacy')).map(row => code(row?.allyCode));
  let accounts;
  if (detail.all === true) {
    if (!savedCodes.length || savedCodes.some(value => !value)) return unavailable('saved-account-scope-unavailable');
    if (detail.selectedAccountCodes !== undefined) {
      if (!Array.isArray(detail.selectedAccountCodes) || !detail.selectedAccountCodes.length || detail.selectedAccountCodes.some(value => !code(value) || !savedCodes.includes(code(value)))) return unavailable('invalid-selected-account-scope');
      accounts = detail.selectedAccountCodes.map(code);
    } else accounts = savedCodes;
  } else {
    const selected = code(detail.accountCode) || code(detail.selectedProfile?.allyCode) || code(status.profile?.allyCode);
    if (!selected || !savedCodes.includes(selected) && code(status.profile?.allyCode) !== selected) return unavailable('select-an-account');
    accounts = [selected];
  }
  accounts = [...new Set(accounts)];
  const selected = new Set(accounts), newest = new Map();
  const rows = value => Array.isArray(value) && value.length <= 128 ? value : [];
  const sources = [...rows(status.accountBalances?.accounts), ...rows(status.multiRun?.accounts), status.profile, detail.selectedProfile];
  for (const row of sources) {
    if (!selected.has(code(row?.allyCode))) continue;
    const frame = frameFor(row); if (!frame) continue;
    const prior = newest.get(frame.profile.allyCode);
    if (!prior || frame.profile.syncedAt >= prior.profile.syncedAt) newest.set(frame.profile.allyCode, frame);
  }
  return {ready: true, frames: accounts.map(account => newest.get(account)).filter(Boolean),
    scope: {mode: detail.all === true ? 'union' : 'single', accounts}};
}

function contentKey(input) {
  if (!input.ready) return JSON.stringify([false, input.reason]);
  return JSON.stringify([input.scope, input.frames.map(({profile: p}) => [p.allyCode, p.name,
    [...p.roster].map(row => row && unitFields.map(key => row[key] ?? null)).sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)))])]);
}

/** Wallet ticks retain fresh provenance without rebuilding a static collection.
 * getInput always returns the latest confirmed input for reentry. */
export function createRosterRoomFeed({eventTarget = globalThis.window, onInput, onUnavailable = () => {}} = {}) {
  if (!eventTarget?.addEventListener || typeof onInput !== 'function') throw TypeError('Existing resource event target and input callback required');
  let current = unavailable('waiting-for-account-status'), key = '', destroyed = false;
  function update(detail) {
    if (destroyed) return;
    current = rosterRoomInput(detail); const next = contentKey(current);
    if (next === key) return; key = next;
    if (current.ready) onInput(current); else onUnavailable(current.reason);
  }
  const listener = event => update(event.detail);
  eventTarget.addEventListener('swgoh:resource-status', listener);
  return {update, getInput: () => current, destroy() {
    if (destroyed) return; destroyed = true;
    eventTarget.removeEventListener('swgoh:resource-status', listener);
    current = unavailable('destroyed'); key = '';
  }};
}
