// Maps the primary's strict complete Inventory.Unit projection to the isolated
// arrival reducer. These are application delivery witnesses, not game event IDs.
const text = value => typeof value === 'string' && /^[A-Za-z0-9_.:=+/\-]{1,240}$/.test(value);
const account = value => typeof value === 'string' && /^\d{9}$/.test(value);

export function createCantinaArrivalFeedAdapter({sourceGeneration, presentationSessionId} = {}) {
  if (!text(sourceGeneration) || !text(presentationSessionId)) throw TypeError('Explicit owner delivery generation and presentation session required');
  const states = new Map(); let destroyed = false;
  function normalize(frame) {
    const p = frame?.profile, continuity = frame?.continuity;
    if (destroyed || frame?.source !== 'confirmed-snapshot' || frame.confirmed !== true
      || frame.provenance?.source !== 'native-owned-inventory' || !account(p?.allyCode) || !text(p.snapshotRevision)
      || !Number.isFinite(p.syncedAt) || p.syncedAt <= 0 || p.rosterComplete !== true
      || !Array.isArray(p.roster) || p.roster.length > 2048 || p.rosterCount !== p.roster.length
      || typeof continuity?.baseline !== 'boolean' || !Number.isSafeInteger(continuity.generation) || continuity.generation < 0)
      throw TypeError('Strict primary confirmed owned-roster frame required');
    const ids = new Set(), bases = new Set();
    const units = p.roster.map(unit => {
      if (!text(unit?.instanceId) || !/^[A-Z0-9_]{1,200}$/.test(unit?.definition || '') || ![1, 2].includes(unit.type)
        || !Number.isInteger(unit.stars) || unit.stars < 1 || unit.stars > 7 || ids.has(unit.instanceId) || bases.has(unit.definition))
        throw TypeError('Exact positive-rarity native owned unit required');
      ids.add(unit.instanceId); bases.add(unit.definition);
      // This is a normalized ownership fact: this row is an activated unit in
      // the SAME native Inventory.Unit container, not a shard/catalogue row.
      // There is no claim that the wire schema contains a locked=false field.
      return Object.freeze({accountId: p.allyCode, definition: unit.definition, instanceId: unit.instanceId,
        stars: unit.stars, locked: false, source: 'confirmed-inventory-unit'});
    });
    units.sort((a, b) => a.instanceId < b.instanceId ? -1 : a.instanceId > b.instanceId ? 1 : 0);
    const signature = JSON.stringify([p.snapshotRevision, p.syncedAt, units]);
    let state = states.get(p.allyCode);
    if (!state) {
      if (states.size >= 64) throw RangeError('Saved-account delivery capacity exceeded');
      if (!continuity.baseline) throw TypeError('First account delivery must be a silent baseline');
      state = {sequence: -1, gap: true, latest: null, signature: null, at: 0}; states.set(p.allyCode, state);
    }
    if (!state.gap && state.signature === signature) return state.latest;
    if (p.syncedAt < state.at) throw TypeError('Older source observation cannot replace arrival input');
    if (state.gap && !continuity.baseline) throw TypeError('Source continuity gap requires a silent rebaseline');
    // A barrier skips one delivery ordinal. The reducer therefore baselines
    // without changing the global presentation/source context of other accounts.
    state.sequence += state.sequence >= 0 && continuity.baseline ? 2 : 1;
    if (!Number.isSafeInteger(state.sequence)) throw RangeError('Arrival delivery sequence exhausted');
    const sample = Object.freeze({schema: 'confirmed-account-roster/v1', confirmed: true, accountId: p.allyCode,
      scopeKey: 'account-owned-roster/full/v1', sourceGeneration, presentationSessionId,
      revision: p.snapshotRevision, sequence: state.sequence, observedAt: p.syncedAt,
      complete: true, cached: false, restored: false, partial: false, expectedCount: units.length, units: Object.freeze(units)});
    state.gap = false; state.latest = sample; state.signature = signature; state.at = p.syncedAt;
    return sample;
  }
  return {normalize, breakContinuity(gap) {
    if (destroyed || !account(gap?.allyCode)) return;
    const state = states.get(gap.allyCode);
    if (state) {state.gap = true; state.latest = null;}
  }, getLatest: code => states.get(code)?.latest || null,
  destroy() {if (destroyed) return; destroyed = true; states.clear();}};
}
