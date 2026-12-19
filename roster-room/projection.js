// Owned roster projection only: no requests, portrait inference or model choice.
const code = value => typeof value === 'string' && /^\d{9}$/.test(value.replaceAll('-', '')) ? value.replaceAll('-', '') : null;
const id = value => typeof value === 'string' && /^[A-Za-z0-9_.:=+/\-]{1,240}$/.test(value);
const base = value => typeof value === 'string' && /^[A-Za-z0-9_]{1,200}$/.test(value);
const numeric = value => typeof value === 'number' && Number.isFinite(value) && value > 0;
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const name = (value, fallback) => typeof value === 'string' && value.length > 0 && value.length <= 160 && !/[\x00-\x1f\x7f]/.test(value) ? value : fallback;
export const nativeSide = alignment => alignment === 2 ? 'light' : alignment === 3 ? 'dark' : alignment === 1 ? 'neutral' : 'unknown';

export function projectConfirmedRosterScope(frames, scope, catalogue) {
  if (!Array.isArray(frames) || frames.length > 128 || !scope || !['single', 'union'].includes(scope.mode) || !Array.isArray(scope.accounts)
      || scope.accounts.length < 1 || scope.accounts.length > 64 || scope.accounts.some(value => !code(value)) || scope.mode === 'single' && scope.accounts.length !== 1 || !catalogue?.units) throw new TypeError('Explicit confirmed account scope and native unit catalogue required');
  const requested = [...new Set(scope.accounts.map(code))], selected = new Set(requested), candidates = new Map(), diagnostics = [];
  for (const frame of frames) {
    const p = frame?.profile, account = code(p?.allyCode);
    if (!selected.has(account)) continue;
    if (frame?.source !== 'confirmed-snapshot' || frame.confirmed !== true || !numeric(p.syncedAt) || !id(p.snapshotRevision)
        || p.rosterPartial || p.preview || p.isOpponent || !Array.isArray(p.roster) || p.roster.length > 2048 || p.rosterCount !== p.roster.length
        || frame.allyCode !== undefined && code(frame.allyCode) !== account) {diagnostics.push({account, reason: 'complete-confirmed-self-roster-required'});continue;}
    const previous = candidates.get(account);
    if (!previous || p.syncedAt >= previous.syncedAt) candidates.set(account, p);
  }
  const union = new Map(), accounts = [], excluded = {ships: 0, loanedOrPreview: 0, unclassified: 0};
  for (const account of requested) {
    const p = candidates.get(account);
    if (!p) {accounts.push({allyCode: account, confirmed: false, count: null, reason: 'missing-confirmed-roster'});diagnostics.push({account, reason: 'missing-confirmed-roster'});continue;}
    const seenIds = new Set(), seenBases = new Set();let malformed = false;
    for (const row of p.roster) {
      if (!row || !id(row.instanceId) || !base(row.definition) || row.definitionId !== undefined && (typeof row.definitionId !== 'string' || row.definitionId.split(':')[0] !== row.definition)) {malformed = true;break;}
      if (row.loaned || row.borrowed || row.preview || row.temporary || row.npc || row.isNpc || row.owned === false || row.isOwned === false) continue;
      if (seenIds.has(row.instanceId) || seenBases.has(row.definition)) {malformed = true;break;}
      seenIds.add(row.instanceId);seenBases.add(row.definition);
    }
    if (malformed) {accounts.push({allyCode: account, confirmed: false, count: null, reason: 'invalid-or-ambiguous-owned-unit-identity'});diagnostics.push({account, reason: 'invalid-or-ambiguous-owned-unit-identity'});continue;}
    const ownerName = name(p.name, 'Account');let count = 0;
    for (const row of p.roster) {
      if (row.loaned || row.borrowed || row.preview || row.temporary || row.npc || row.isNpc || row.owned === false || row.isOwned === false) {excluded.loanedOrPreview++;continue;}
      const meta = catalogue.units[row.definition];
      if (meta?.type !== 1) {
        if (meta?.type === 2) excluded.ships++;else {excluded.unclassified++;diagnostics.push({account, definition: row.definition, reason: 'native-unit-type-unavailable'});}
        continue;
      }
      if (row.type !== undefined && row.type !== 1) {excluded.unclassified++;diagnostics.push({account, definition: row.definition, reason: 'native-unit-type-mismatch'});continue;}
      count++;
      if (!union.has(row.definition)) union.set(row.definition, {definition: row.definition, name: name(meta.name, row.definition),
        type: 1, alignment: [1, 2, 3].includes(meta.alignment) ? meta.alignment : null, side: nativeSide(meta.alignment), owners: []});
      union.get(row.definition).owners.push({allyCode: account, name: ownerName, instanceId: row.instanceId, revision: p.snapshotRevision, syncedAt: p.syncedAt});
    }
    accounts.push({allyCode: account, name: ownerName, confirmed: true, revision: p.snapshotRevision, syncedAt: p.syncedAt, count});
  }
  const sideOrder = {light: 0, neutral: 1, unknown: 1, dark: 2};
  const entries = [...union.values()].map(row => ({...row, owners: row.owners.sort((a, b) => compare(a.allyCode, b.allyCode)), ownershipCount: row.owners.length}))
    .sort((a, b) => sideOrder[a.side] - sideOrder[b.side] || compare(a.definition, b.definition));
  const confirmed = accounts.filter(row => row.confirmed).length;
  return {scope: {mode: scope.mode, accounts: requested}, entries, accounts, diagnostics, excluded,
    counts: {total: entries.length, ownerships: entries.reduce((sum, row) => sum + row.ownershipCount, 0), requestedAccounts: requested.length, confirmedAccounts: confirmed,
      light: entries.filter(row => row.side === 'light').length, neutral: entries.filter(row => row.side === 'neutral').length,
      dark: entries.filter(row => row.side === 'dark').length, unknown: entries.filter(row => row.side === 'unknown').length},
    completeScope: confirmed === requested.length && excluded.unclassified === 0};
}
