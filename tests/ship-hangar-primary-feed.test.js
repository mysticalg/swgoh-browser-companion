import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {projectShipHangarInput, shipHangarContentKey} from '../ship-hangar-primary-feed.js';
import {layoutOwnedShips} from '../ship-hangar/projection.mjs';
const definitions = JSON.parse(fs.readFileSync('assets/ship-hangar-primary-definitions.json'));
const catalogue = JSON.parse(fs.readFileSync('assets/ship-hangar/catalogue.json'));
const opts = {catalogue, definitions};
const ship = (base = 'TIEFIGHTERIMPERIAL', id = 'owned-1') => {
  const def = definitions.byId[base], variant = def.variants.find(v => v.rarity === 1);
  return {definition: base, definitionId: variant.definitionId, stars: 1, instanceId: id};
};
const frame = (account, units) => ({source: 'confirmed-snapshot', confirmed: true,
  profile: {allyCode: account, snapshotRevision: 'sample-1', syncedAt: 1700000000000, rosterCount: units.length, roster: units}});
const input = (...frames) => ({ready: true, frames, scope: {mode: frames.length === 1 ? 'single' : 'union', accounts: frames.map(f => f.profile.allyCode)}});

test('exact original UnitDef table validates all variants, crew and prefabs, including characters', () => {
  assert.equal(definitions.sourceSha256, '74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8');
  assert.deepEqual(definitions.counts, {definitions: 534, characters: 459, ships: 75});
  for (const def of Object.values(definitions.byId)) for (const variant of def.variants) {
    assert.equal(variant.unitPrefab, def.unitPrefab);assert.equal(variant.type, def.type);assert.deepEqual(variant.crew, def.crew);
    if (def.type === 2) assert.deepEqual(variant.categories, def.categories);
  }
  assert.equal(definitions.byId.TIESILENCER.unitPrefab, 'unit.tie_silencer_pre');
});
test('single/subset/union uses confirmed owned instances, exact variants; no character or shard ownership', () => {
  const a = frame('account-a', [ship(), {definition: 'VADER', instanceId: 'char-1'}]);
  const b = frame('account-b', [ship('TIEFIGHTERIMPERIAL', 'owned-2'), ship('CAPITALSTARDESTROYER', 'capital')]);
  const p = projectShipHangarInput(input(a, b), opts);assert.equal(p.ready, true);assert.equal(p.uniqueShips, 2);assert.equal(p.ownerships, 3);
  assert.equal(projectShipHangarInput(input(a), opts).uniqueShips, 1);
  assert.equal(projectShipHangarInput(input(b), opts).uniqueShips, 2);
  assert.equal(p.ignored.length, 1);assert.equal(p.ships.find(s => s.definition === 'CAPITALSTARDESTROYER').capital, true);
  const layout = layoutOwnedShips(p, catalogue);assert.ok(layout.placements.every(p => p.scale === 1));
  assert.equal(layout.placements.find(p => p.definition === 'CAPITALSTARDESTROYER').zone, 'outer-preview');
});
test('partial, preview, unknown, mismatched rarity, duplicate instances and absent stars fail explicitly', () => {
  const base = input(frame('account-a', [ship()]));
  for (const change of [v => {v.frames[0].confirmed = false;}, v => {v.frames[0].profile.rosterCount++;},
    v => {v.frames[0].profile.roster[0].preview = true;}, v => {delete v.frames[0].profile.roster[0].stars;},
    v => {v.frames[0].profile.roster[0].stars = 0;}, v => {v.frames[0].profile.roster[0].stars = 7;},
    v => {v.frames[0].profile.roster[0].definition = 'UNPROVED_SHIP';},
    v => {v.frames[0].profile.roster[0].instanceId = '';}, v => {v.scope.accounts.push('missing');},
    v => {v.frames[0].profile.roster.push(ship('CAPITALSTARDESTROYER'));v.frames[0].profile.rosterCount++;}]) {
    const next = structuredClone(base);change(next);assert.equal(projectShipHangarInput(next, opts).ready, false);
  }
  const missing = projectShipHangarInput(input(frame('account-a', [ship('TIESILENCER')])), opts);
  assert.equal(missing.ready, true);assert.equal(missing.uniqueShips, 1);assert.equal(missing.ships[0].available, false);
});
test('all supported native ships retained without hidden cap; wallet/revision changes do not rebuild layout', () => {
  const ships = Object.values(definitions.byId).filter(d => d.type === 2 && catalogue.models[d.unitPrefab]
    && d.variants.some(v => v.rarity === 1)).map(d => ship(d.id, d.id + '-instance'));
  const next = input(frame('account-a', ships)), first = projectShipHangarInput(next, opts);
  assert.ok(first.uniqueShips > 50);assert.equal(first.ownerships, ships.length);
  assert.equal(layoutOwnedShips(first, catalogue).placements.length, first.ships.filter(s => s.available).length);
  next.frames[0].profile.snapshotRevision = 'new-wallet-revision';next.frames[0].profile.syncedAt++;
  assert.equal(shipHangarContentKey(first), shipHangarContentKey(projectShipHangarInput(next, opts)));
});
