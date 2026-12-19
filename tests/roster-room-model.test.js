import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {projectConfirmedRosterScope, nativeSide} from '../roster-room/projection.js';
import {layoutSchoolPhoto} from '../roster-room/layout.js';
import {createRosterResources} from '../roster-room/resources.js';
import {enumerateRosterModelCoverage} from '../roster-room/coverage.js';
import {verifiedRosterLodLevels} from '../roster-room/lod.js';

const A = '111222333', B = '444555666', catalogue = {units: {ALPHA: {type: 1, name: 'Same displayed name', alignment: 2}, ALPHA_VARIANT: {type: 1, name: 'Same displayed name', alignment: 3}, NEUTRAL: {type: 1, name: 'Neutral', alignment: 1}, UNKNOWN: {type: 1, name: 'Unknown'}, SHIP: {type: 2}}};
const unit = (definition, instanceId = definition.toLowerCase(), extra = {}) => ({definition, instanceId, definitionId: `${definition}:SEVEN_STAR`, ...extra});
const frame = (account, roster, extra = {}) => ({source: 'confirmed-snapshot', confirmed: true, profile: {allyCode: account, name: `Private ${account}`, snapshotRevision: 'epoch:1', syncedAt: 1800000000, rosterCount: roster.length, roster, ...extra}});
const scope = accounts => ({mode: accounts.length === 1 ? 'single' : 'union', accounts});
const tick = async () => {for (let i = 0; i < 5; i++) await Promise.resolve();};
const deferred = () => {let resolve;return {promise: new Promise(done => resolve = done), resolve};};

test('single/subset/all union uses exact bases and distinct confirmed per-account ownership', () => {
  const frames = [frame(A, [unit('ALPHA'), unit('ALPHA_VARIANT')]), frame(B, [unit('ALPHA', 'b-alpha'), unit('NEUTRAL')])];
  const single = projectConfirmedRosterScope(frames, scope([A]), catalogue);assert.equal(single.counts.total, 2);
  const union = projectConfirmedRosterScope(frames, scope([A, B]), catalogue);
  assert.equal(union.counts.total, 3);assert.equal(union.counts.ownerships, 4);assert.equal(union.entries.find(e => e.definition === 'ALPHA').ownershipCount, 2);
  assert.equal(union.entries.filter(e => e.name === 'Same displayed name').length, 2);assert.equal(union.completeScope, true);
});

test('native Light2/Dark3/Neutral1 are separated, missing alignment remains honest unknown', () => {
  assert.deepEqual([1, 2, 3, 0, null, '2'].map(nativeSide), ['neutral', 'light', 'dark', 'unknown', 'unknown', 'unknown']);
  const p = projectConfirmedRosterScope([frame(A, [unit('ALPHA'), unit('ALPHA_VARIANT'), unit('NEUTRAL'), unit('UNKNOWN')])], scope([A]), catalogue);
  assert.deepEqual(p.entries.map(e => e.side), ['light', 'neutral', 'unknown', 'dark']);assert.equal(p.counts.unknown, 1);
});

test('shards, ships, borrowed/previews/NPCs are not owned character proxies', () => {
  const source = frame(A, [unit('ALPHA'), unit('SHIP'), unit('NEUTRAL', 'n', {loaned: true}), unit('UNKNOWN', 'u', {npc: true})], {inventoryItems: [{id: 'ALPHA_VARIANT', quantity: 1000, category: 'UnitShards'}]});
  const p = projectConfirmedRosterScope([source], scope([A]), catalogue);assert.deepEqual(p.entries.map(e => e.definition), ['ALPHA']);assert.equal(p.excluded.ships, 1);assert.equal(p.excluded.loanedOrPreview, 2);
});

test('zero/missing instance IDs, incomplete snapshots and other accounts cannot become confirmed ownership', () => {
  for (const source of [frame(A, [unit('ALPHA', '')]), frame(A, [{definition: 'ALPHA'}]), frame(A, [unit('ALPHA')], {rosterCount: 2}), frame(A, [unit('ALPHA')], {rosterPartial: true}), {...frame(A, [unit('ALPHA')]), source: 'log'}]) {
    const p = projectConfirmedRosterScope([source], scope([A]), catalogue);assert.equal(p.counts.total, 0);assert.equal(p.completeScope, false);assert.ok(p.diagnostics.length);
  }
  const partial = projectConfirmedRosterScope([frame(A, [unit('ALPHA')])], scope([A, B]), catalogue);assert.equal(partial.counts.confirmedAccounts, 1);assert.equal(partial.completeScope, false);
});

test('duplicate account snapshots/rows do not inflate collection counts or merge real variants', () => {
  const p = projectConfirmedRosterScope([frame(A, [unit('ALPHA')]), frame(A, [unit('ALPHA'), unit('ALPHA_VARIANT')], {snapshotRevision: 'epoch:2', syncedAt: 1800000001})], scope([A]), catalogue);
  assert.equal(p.counts.total, 2);
  const bad = projectConfirmedRosterScope([frame(A, [unit('ALPHA'), unit('ALPHA', 'another')])], scope([A]), catalogue);assert.equal(bad.completeScope, false);assert.equal(bad.counts.total, 0);
});

test('school-photo placement uses measured heights shortest-front/tallest-back with deterministic ties and safe radius spacing', () => {
  const rows = Array.from({length: 60}, (_, i) => ({definition: `UNIT_${String(i).padStart(2, '0')}`, side: i < 24 ? 'light' : i < 36 ? 'neutral' : 'dark', height: 1 + (i % 10) * .4, radius: .6 + (i % 3) * .1, measured: true}));
  const first = layoutSchoolPhoto(rows, {maxColumns: 4}), second = layoutSchoolPhoto([...rows].reverse(), {maxColumns: 4});assert.deepEqual(first, second);
  for (const side of ['light', 'neutral', 'dark']) {
    const placements = Object.values(first.placements).filter(p => p.side === side);
    for (const a of placements) for (const b of placements) {
      if (a.row < b.row) assert.ok(a.height <= b.height);
      if (a.definition !== b.definition) assert.ok(Math.hypot(a.x - b.x, a.z - b.z) >= a.radius + b.radius - 1e-9);
    }
  }
  assert.ok(Object.values(first.placements).filter(p => p.side === 'light').every(p => p.x < 0));assert.ok(Object.values(first.placements).filter(p => p.side === 'dark').every(p => p.x > 0));
  assert.throws(() => layoutSchoolPhoto([{definition: 'YODA', side: 'light', height: 1.75, radius: 1}]), /verified anatomical/);
});

test('whole published catalogue enumeration reports assets separately from pose/scale admission', async t => {
  const read = path => fs.readFile(new URL(path, import.meta.url), 'utf8').then(JSON.parse);
  let native, mapping, manifest;
  try {[native, mapping, manifest] = await Promise.all([read('../assets/roster/catalogue.json'), read('../assets/cantina/roster-models.json'), read('../dist/character-models/manifest.json')]);} catch {t.skip('Local native model manifest not available');return;}
  const coverage = enumerateRosterModelCoverage({catalogue: native, bindings: mapping, manifest, baseURL: 'http://127.0.0.1/character-models/manifest.json'});
  assert.equal(coverage.length, Object.values(native.units).filter(v => v.type === 1).length);assert.equal(coverage.length, 351);assert.equal(coverage.filter(v => v.modelAvailable).length, 351);assert.equal(coverage.filter(v => v.poseSidecarAvailable).length, 351);
  const realDefinitions = ['VADER', 'HANSOLO', ...coverage.map(v => v.definition).filter(v => !['VADER', 'HANSOLO'].includes(v))].slice(0, 230);
  const projection = projectConfirmedRosterScope([frame(A, realDefinitions.slice(0, 180).map(def => unit(def, `fixture-a-${def}`))), frame(B, realDefinitions.slice(120).map(def => unit(def, `fixture-b-${def}`)))], scope([A, B]), native);
  assert.equal(projection.counts.total, 230);assert.equal(projection.counts.ownerships, 290);assert.equal(projection.entries.find(e => e.definition === realDefinitions[120]).ownershipCount, 2);
});

test('bounded queue loads only resident budget and counts every remaining entry as pending', async () => {
  let made = 0, released = 0, concurrent = 0, high = 0;
  const provider = {supports: () => true, async acquire(entry) {made++;concurrent++;high = Math.max(high, concurrent);await Promise.resolve();concurrent--;return {definition: entry.definition, release() {released++;}};}};
  const q = createRosterResources({provider, maxConcurrent: 2, maxResident: 3, maxCache: 1});q.setEntries(Array.from({length: 230}, (_, i) => ({definition: `U${i}`})), 1);await q.whenIdle();
  const snapshot = q.snapshot();assert.equal(made, 3);assert.ok(high <= 2);assert.equal(snapshot.resident, 3);assert.equal(snapshot.entries.length, 230);assert.equal(snapshot.entries.filter(e => e.reason === 'render-budget').length, 227);
  q.destroy();assert.equal(released, 3);
});

test('unsupported original assets retain precise proof reason and do not block later admissible models', async () => {
  const provider = {supports: () => true, async acquire(entry) {return entry.definition === 'READY' ? {release() {}} : {pending: true, reason: 'native-unit-basis-evidence-unavailable'};}};
  const q = createRosterResources({provider, maxConcurrent: 2, maxResident: 2});q.setEntries([{definition: 'MISSING'}, {definition: 'READY'}], 1);await q.whenIdle();
  assert.equal(q.snapshot().resident, 1);assert.equal(q.snapshot().entries[0].reason, 'native-unit-basis-evidence-unavailable');q.destroy();
});

test('generation cancellation keeps global queue bound and releases ignored stale results exactly once', async () => {
  const tasks = [], released = [];
  const provider = {supports: () => true, acquire(entry, {signal}) {const held = deferred();tasks.push({entry, signal, ...held});return held.promise;}};
  const q = createRosterResources({provider, maxConcurrent: 1, maxResident: 1});q.setEntries([{definition: 'OLD'}], 1);await tick();assert.equal(tasks.length, 1);
  q.setEntries([{definition: 'NEW'}], 2);await tick();assert.equal(tasks.length, 1);assert.equal(tasks[0].signal.aborted, true);
  tasks[0].resolve({release() {released.push('OLD');}});await tick();assert.equal(tasks.length, 2);assert.deepEqual(released, ['OLD']);
  q.destroy();tasks[1].resolve({release() {released.push('NEW');}});await q.whenIdle();assert.deepEqual(released, ['OLD', 'NEW']);assert.equal(q.snapshot().resident, 0);
});

test('cache/reentry and provider revision invalidation respect shared lease ownership', async () => {
  const released = [], detached = [], calls = [];
  const q = createRosterResources({provider: {supports: () => true, async acquire(entry) {calls.push(entry.definition);return {definition: entry.definition, release() {released.push(entry.definition);}};}}, maxResident: 1, maxCache: 1, onDetach: def => detached.push(def)});
  q.setEntries([{definition: 'A'}], 1);await q.whenIdle();q.setEntries([], 2);q.setEntries([{definition: 'A'}], 3);await q.whenIdle();assert.deepEqual(calls, ['A']);
  q.refreshEntries([{definition: 'A', ownershipCount: 2}]);assert.equal(q.getReady()[0].entry.ownershipCount, 2);
  q.setEntries([{definition: 'A'}], 4, {reuse: false});await q.whenIdle();assert.deepEqual(calls, ['A', 'A']);assert.deepEqual(released, ['A']);q.destroy();assert.deepEqual(released, ['A', 'A']);assert.ok(detached.length >= 2);
});

test('LOD supports only verified geometry from the same native identity and pose, never proxy characters', () => {
  const lease = {object: {isObject3D: true}, definition: 'ALPHA', modelSha256: 'a'.repeat(64), pose: {sha256: 'b'.repeat(64)}};
  assert.deepEqual(verifiedRosterLodLevels(lease), []);
  const level = {object: {isObject3D: true}, verified: true, baked: true, definition: 'ALPHA', sourceModelSha256: lease.modelSha256, poseSha256: lease.pose.sha256, provenance: 'native source LOD geometry receipt', distanceInHeights: 20};
  assert.equal(verifiedRosterLodLevels({...lease, lods: [level]})[0].distanceInHeights, 20);
  assert.throws(() => verifiedRosterLodLevels({...lease, lods: [{...level, definition: 'ARBITRARY_SUPPORTED_PROXY'}]}), /identity/);
  assert.throws(() => verifiedRosterLodLevels({...lease, lods: [{...level, verified: false}]}));
});

test('LOD distances and shared lease object ownership remain bounded and unambiguous', () => {
  const lease = {object: {isObject3D: true}, definition: 'ALPHA', modelSha256: 'a'.repeat(64), pose: {sha256: 'b'.repeat(64)}};
  const level = {object: {isObject3D: true}, verified: true, baked: true, definition: lease.definition, sourceModelSha256: lease.modelSha256, poseSha256: lease.pose.sha256, provenance: 'fixture', distanceInHeights: 20};
  assert.throws(() => verifiedRosterLodLevels({...lease, lods: [{...level, object: lease.object}]}));
  assert.throws(() => verifiedRosterLodLevels({...lease, lods: [level, {...level, object: {isObject3D: true}, distanceInHeights: 10}]}));
  assert.throws(() => verifiedRosterLodLevels({...lease, lods: Array(4).fill(level)}));
});
