import {projectOwnedShips} from './ship-hangar/projection.mjs';

const invalid = reason => ({ready: false, reason, ships: [], uniqueShips: 0, ownerships: 0});
const blocked = ['preview', 'loaned', 'borrowed', 'temporary', 'npc', 'isNpc'];

/** Consume the existing normalized complete roster feed. No fetch or polling.
 * locked:false is derived ONLY from confirmed positive native ownership. */
export function projectShipHangarInput(input, {catalogue, definitions, capabilities = {}} = {}) {
  if (!input?.ready || !Array.isArray(input.frames) || !input.scope
      || !['single', 'union'].includes(input.scope.mode) || !Array.isArray(input.scope.accounts)
      || !input.scope.accounts.length || new Set(input.scope.accounts).size !== input.scope.accounts.length)
    return invalid(input?.reason || 'confirmed-roster-scope-required');
  const accounts = [], selected = new Set(input.scope.accounts), seenAccounts = new Set();
  for (const frame of input.frames) {
    const p = frame?.profile;
    if (frame?.source !== 'confirmed-snapshot' || frame.confirmed !== true || !p
        || typeof p.allyCode !== 'string' || !selected.has(p.allyCode) || seenAccounts.has(p.allyCode)
        || !p.snapshotRevision || !Number.isFinite(p.syncedAt) || p.syncedAt <= 0
        || !Array.isArray(p.roster) || p.rosterCount !== p.roster.length || p.rosterPartial)
      return invalid('incomplete-confirmed-account-projection');
    seenAccounts.add(p.allyCode);const units = [], instances = new Set();
    for (const row of p.roster) {
      const identity = row?.definition || row?.definitionId;
      if (typeof identity !== 'string' || blocked.some(key => row[key]) || row.owned === false || row.isOwned === false)
        return invalid('non-owned-or-ambiguous-inventory-row');
      const base = identity.split(':')[0], def = definitions?.byId?.[base];
      if (!def || def.id !== base) return invalid('unknown-unit-definition');
      if (row.definitionId && row.definitionId.split(':')[0] !== base)
        return invalid('definition-identity-drift');
      if (def.type === 2) {
        const exact = row.definitionId || identity;
        if (exact.includes(':') && !def.variants?.some(v => v.definitionId === exact && v.rarity === row.stars))
          return invalid('native-rarity-definition-mismatch');
        if (typeof row.instanceId !== 'string' || !row.instanceId || instances.has(row.instanceId)
            || !Number.isInteger(row.stars) || row.stars < 1 || row.stars > 7)
          return invalid('confirmed-owned-instance-and-stars-required');
        instances.add(row.instanceId);
      }
      units.push({definition: identity, instanceId: row.instanceId, stars: row.stars, locked: false});
    }
    accounts.push({accountId: p.allyCode, confirmed: true, complete: true, partial: false,
      revision: p.snapshotRevision, sourceGeneration: String(p.syncedAt), units});
  }
  if (seenAccounts.size !== selected.size || input.scope.mode === 'single' && selected.size !== 1)
    return invalid('missing-selected-account-snapshot');
  const projection = projectOwnedShips({catalogue, definitions, accounts,
    scope: input.scope.mode === 'single' ? {mode: 'account', accountId: input.scope.accounts[0]}
      : {mode: 'selected', accountIds: input.scope.accounts}});
  // The original projector deliberately rejects this distinct native shader.
  // Admit only the additive producer's exact verified HMP model/program pair;
  // never relabel Generic Master Lit as Master Lit Ship in the old catalogue.
  const hmp = capabilities.hmp;
  if (projection.ready && hmp?.supported === true
      && hmp.prefab === 'unit.ship_hmp_droid_gunship_pre'
      && hmp.modelSha256 === '89e990c83951b7c78ff71b5f6e0195d596245e205f383c25180328e0855636e2'
      && hmp.shaderSha256 === '665ceb1db87150877f558de5fa1b62b56cfb09742935c1c55010a2952e1450ce'
      && hmp.sourceUnitScale === 1) {
    projection.ships = projection.ships.map(s => s.prefab === hmp.prefab && s.modelSha256 === hmp.modelSha256
      ? {...s, available: true, reason: null, capability: 'original-HMP-authored-off'} : s);
  }
  return projection;
}

/** Revisions/wallet ticks update provenance, not exhibition layout/asset loads. */
export function shipHangarContentKey(projection) {
  if (!projection?.ready) return JSON.stringify([false, projection?.reason]);
  return JSON.stringify([projection.selectedAccounts, projection.ships.map(s => [s.definition,
    s.prefab, s.modelSha256, s.available, s.owners.map(o => [o.accountId, o.instanceId, o.stars])])]);
}
