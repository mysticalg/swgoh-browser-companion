import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createCantinaSocialActorProvider} from '../cantina-social-actor-provider.js';
import {createStandingPairPlayer} from '../assets/cantina-owned-interactions/player.js';

const root = fileURLToPath(new URL('../', import.meta.url)), read = file => fs.readFile(path.join(root, file));
const manifest = JSON.parse(await read('dist/character-models/manifest.json'));
const sourceCatalogueBytes = await read('assets/roster-room-source-evidence/catalogue.json'), interactionCatalogueBytes = await read('assets/cantina-owned-interactions/catalogue.json');
const stageBasis = {verified: true, id: 'original-native-unit-test-stage', sourceRef: 'Explicit identity authoring-unit fixture, no Cantina scale claim', nativeToStageMatrix: new THREE.Matrix4().elements};
const proof = definition => ({id: `fixture-${definition}`, definition, ownership: {source: 'confirmed-snapshot', confirmed: true, accountKey: 'fixture-own-account', revision: 'confirmed-fixture-1', instanceId: `unit-instance-${definition}`, definition, type: 1}});
function motion() {
  const state = {busy: false, mode: 'original-own-idle', restores: 0, releases: 0};
  return {state, acquire() {if (state.busy) throw Error('Existing motion owner');state.busy = true;const mode = state.mode;state.mode = 'paused-original-owner';let released = false;
    return {exclusive: true, mixersPaused: true, valid: () => !released && state.busy, restore() {state.mode = mode;state.restores++;}, release() {if (!released) {released = true;state.busy = false;state.releases++;}}};}};
}
function textureFree(bytes) {
  const view = new DataView(bytes), size = view.getUint32(12, true), document = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, size)));
  delete document.images;delete document.textures;delete document.samplers;document.materials = document.materials.map(() => ({pbrMetallicRoughness: {baseColorFactor: [.65, .65, .65, 1]}}));
  const json = new TextEncoder().encode(JSON.stringify(document)), padding = (4 - json.length % 4) % 4, rest = new Uint8Array(bytes, 20 + size), output = new Uint8Array(20 + json.length + padding + rest.length), header = new DataView(output.buffer);
  header.setUint32(0, 0x46546c67, true);header.setUint32(4, 2, true);header.setUint32(8, output.length, true);header.setUint32(12, json.length + padding, true);header.setUint32(16, 0x4e4f534a, true);output.set(json, 20);output.fill(32, 20 + json.length, 20 + json.length + padding);output.set(rest, 20 + json.length + padding);return output.buffer;
}
async function fixture({tamper, holdParse, maxActors, prepareAvatarRender} = {}) {
  const requests = [], loader = new GLTFLoader();let parses = 0;
  const provider = await createCantinaSocialActorProvider({manifest, baseURL: 'http://fixture.invalid/character-models/manifest.json', sourceCatalogueBytes, interactionCatalogueBytes, maxActors, prepareAvatarRender,
    loader: {async parseAsync(b, base) {parses++;const parsed = await loader.parseAsync(textureFree(b), base);if (holdParse) await holdParse(parsed);return parsed;}},
    async fetcher(url, {signal} = {}) {if (signal?.aborted) throw Error('Aborted fixture');const pathname = new URL(url).pathname;
      assert.ok(pathname.startsWith('/character-models/') || pathname.startsWith('/assets/cantina-owned-interactions/') || pathname.startsWith('/assets/roster-room-source-evidence/poses/'));requests.push(pathname);
      const bytes = await read(pathname.startsWith('/character-models/') ? 'dist' + pathname : pathname.slice(1));if (tamper?.(pathname)) bytes[3] ^= 1;return new Response(bytes);}});
  return {provider, requests, get parses() {return parses;}, acquire(definition, extra = {}) {return provider.acquire({...proof(definition), ...(extra.patronId ? {id: extra.patronId} : {})}, {stageBasis, generation: 1, isCurrent: () => true, placement: new THREE.Matrix4().makeTranslation(definition === 'VADER' ? 2 : -2, 0, 0), motionAuthority: motion(), ...extra});}};
}
function pose(actor) {const rows = [];actor.root.traverse(n => {if (n.userData.socialExportNodeIndex !== undefined) rows.push({index: n.userData.socialExportNodeIndex, matrix: n.matrix.elements.slice(), p: n.position.toArray(), q: n.quaternion.toArray(), s: n.scale.toArray(), auto: n.matrixAutoUpdate});});return rows.sort((a, b) => a.index - b.index);}

test('capability is never ownership: portrait/shards/loaned/variant/baseline and missing stage/motion proof reject before model loading', async () => {
  const f = await fixture();assert.equal(f.provider.supports('AHSOKATANO'), true);assert.equal(f.provider.supports('PLAYERPORTRAIT_VISAS'), false);
  for (const change of [{ownership: null}, {ownership: {...proof('AHSOKATANO').ownership, instanceId: ''}}, {ownership: {...proof('AHSOKATANO').ownership, loaned: true}}, {definition: 'FULCRUMAHSOKA'}, {modelKey: 'vader'}]) await assert.rejects(f.provider.acquire({...proof('AHSOKATANO'), ...change}, {generation: 1, isCurrent: () => true, stageBasis, placement: new THREE.Matrix4(), motionAuthority: motion()}));
  await assert.rejects(f.acquire('AHSOKATANO', {stageBasis: undefined}));await assert.rejects(f.acquire('AHSOKATANO', {motionAuthority: undefined}));await assert.rejects(f.acquire('AHSOKATANO', {placement: new THREE.Matrix4().makeScale(1, 2, 1)}));
  assert.deepEqual(f.requests, []);f.provider.dispose();
});

test('both original weighted rigs match all28 independent native source bounds and restore their actual prior own pose exactly', {timeout: 60000}, async () => {
  const f = await fixture(), actors = await Promise.all(['AHSOKATANO', 'VADER'].map(d => f.acquire(d)));let maxError = 0, frames = 0;
  for (const actor of actors) {
    const before = pose(actor), target = f.provider.library.target(actor.modelKey), owner = Symbol('fixture-exclusive'), lease = actor.adapter.acquire({owner, identity: target.receipt, restoreRequired: true});
    assert.ok(actor.originalSkinAudit.restoredVertices > 1000);assert.ok(actor.originalSkinAudit.maxRoundTripError < 1e-10);let dynamicMeshes = 0;actor.root.traverse(n => {if (n.isSkinnedMesh) dynamicMeshes++;});assert.ok(dynamicMeshes > 0);
    for (const [id, clip] of target.clips) for (const reference of clip.row.frames) {
      lease.apply(target.frame(id, reference.time), {owner, sourceOnly: true});const actual = actor.measure();
      for (const row of actual.bounds) {const expected = reference.bounds.find(b => b.nodeIndex === row.nodeIndex);assert.ok(expected);for (let i = 0; i < 3; i++) maxError = Math.max(maxError, Math.abs(row.min[i] - expected.min[i]), Math.abs(row.max[i] - expected.max[i]));}
      assert.ok(actual.lowestFootY >= clip.row.lowestFootVertexY[0] - 3e-6 && actual.lowestFootY <= clip.row.lowestFootVertexY[1] + 3e-6);frames++;
    }
    assert.ok(actor.headAnchor().every(Number.isFinite));assert.equal(actor.capability.zeroPenetrationCertified, false);lease.restore('exact-prior');lease.release();assert.deepEqual(pose(actor), before);actor.release();
  }
  assert.equal(frames, 28);assert.ok(maxError < 3e-5, String(maxError));assert.equal(f.provider.diagnostics().mixers, 0);assert.ok(f.provider.diagnostics().loadHighWater <= 2);assert.equal(f.provider.diagnostics().templates, 2);assert.equal(f.provider.diagnostics().actors, 0);assert.equal(f.parses, 2);
  await fs.mkdir(path.join(root, 'work/cantina-social-actor-provider'), {recursive: true});await fs.writeFile(path.join(root, 'work/cantina-social-actor-provider/node-report.json'), JSON.stringify({passed: true, actualModels: 2, originalNativeBoundsFrames: frames, maximumOriginalBoundsError: maxError}, null, 2));f.provider.dispose();assert.equal(f.provider.diagnostics().templates, 0);
});

test('full source foot cycles retain original native sole overlap without normalization flattening or floor lift', {timeout: 90000}, async () => {
  const f = await fixture(), report = [];
  for (const definition of ['AHSOKATANO', 'VADER']) {
    const actor = await f.acquire(definition), target = f.provider.library.target(actor.modelKey), owner = Symbol('foot-audit'), lease = actor.adapter.acquire({owner, identity: target.receipt, restoreRequired: true});
    const fixed = actor.root.matrix.elements.slice();
    for (const [id, {row}] of target.clips) {
      const range = [Infinity, -Infinity];for (const time of row.times) {lease.apply(target.frame(id, time), {owner, sourceOnly: true});const y = actor.measure({feetOnly: true}).lowestFootY;range[0] = Math.min(range[0], y);range[1] = Math.max(range[1], y);}
      assert.ok(Math.abs(range[0] - row.lowestFootVertexY[0]) < 3e-6);assert.ok(Math.abs(range[1] - row.lowestFootVertexY[1]) < 3e-6);if (id === '918') assert.ok(range[0] < -.03);report.push({definition, clip: id, frames: row.frameCount, range});
    }
    assert.deepEqual(actor.root.matrix.elements, fixed);lease.release();actor.release();
  }
  await fs.writeFile(path.join(root, 'work/cantina-social-actor-provider/foot-report.json'), JSON.stringify(report, null, 2));f.provider.dispose();
});

test('exclusive mixer owner, exact frame bits, moving parents, shared geometry and player error cleanup remain bounded', async () => {
  const f = await fixture(), authority = motion(), a = await f.acquire('AHSOKATANO', {motionAuthority: authority}), b = await f.acquire('VADER'), target = f.provider.library.target(a.modelKey), initial = pose(a), owner = Symbol('owner');
  authority.state.busy = true;assert.throws(() => a.adapter.acquire({owner, identity: target.receipt, restoreRequired: true}), /Existing motion/);authority.state.busy = false;
  let lease = a.adapter.acquire({owner, identity: target.receipt, restoreRequired: true});assert.throws(() => a.adapter.acquire({owner, identity: target.receipt, restoreRequired: true}));
  const frame = target.frame('914', 1);frame.localMatrices[2] += .01;assert.throws(() => lease.apply(frame, {owner, sourceOnly: true}), /nonnative/);assert.deepEqual(pose(a), initial);assert.equal(lease.valid(), false);lease = a.adapter.acquire({owner, identity: target.receipt, restoreRequired: true});
  lease.apply(target.frame('914', 1), {owner, sourceOnly: true});const headBefore = a.headAnchor();const parent = new THREE.Group();parent.add(a.root);parent.position.x = 1;const headAfter = a.headAnchor();assert.ok(Math.abs(headAfter[0] - headBefore[0] - 1) < 1e-7, JSON.stringify({headBefore,headAfter,delta:headAfter[0]-headBefore[0]}));assert.equal(lease.valid(), false);lease.restore();lease.release();assert.deepEqual(pose(a), initial);assert.equal(authority.state.mode, 'original-own-idle');
  parent.position.x = 0;parent.updateMatrixWorld(true);const player = createStandingPairPlayer(f.provider.library, {eligible: actor => actor.valid(), reserve: () => ({fullFootprintReserved: true, valid: () => true, release() {}})});
  const before = [pose(a), pose(b)];player.begin([a, b]);player.update(2);player.pause();const time = player.state.time;player.update(1);assert.equal(player.state.time, time);player.resume();player.update(.1);player.cancel('native-owner-resume');assert.deepEqual([pose(a), pose(b)], before);
  player.begin([a, b], {reducedMotion: true});player.update(2);const held = [pose(a), pose(b)];player.update(2);assert.deepEqual([pose(a), pose(b)], held);player.dispose();
  const another = await f.acquire('AHSOKATANO', {patronId: 'second-exact-Ahsoka'});let geometry, otherGeometry;a.root.traverse(n => {if (n.isSkinnedMesh) geometry = n.geometry;});another.root.traverse(n => {if (n.isSkinnedMesh) otherGeometry = n.geometry;});assert.equal(geometry, otherGeometry);let disposed = 0;geometry.addEventListener('dispose', () => disposed++);a.release();assert.equal(disposed, 0);assert.equal(another.valid(), true);another.release();b.release();f.provider.dispose();assert.equal(disposed, 1);assert.equal(f.parses, 2);
});

test('tampered GLB/skin bytes fail before readiness and generation/abort releases late parsed rigs', async () => {
  for (const tamper of [p => p.endsWith('.glb'), p => p.endsWith('/poses/ahsoka.json')]) {const f = await fixture({tamper});await assert.rejects(f.acquire('AHSOKATANO'), /fingerprint/);assert.equal(f.provider.diagnostics().actors, 0);assert.equal(f.parses, 0);f.provider.dispose();}
  let resume, reached;const parsed = new Promise(r => reached = r), gate = new Promise(r => resume = r), f = await fixture({holdParse: async () => {reached();await gate;}}), controller = new AbortController();
  const acquiring = f.acquire('AHSOKATANO', {signal: controller.signal});await parsed;controller.abort();resume();await assert.rejects(acquiring, /cancelled/);assert.equal(f.provider.diagnostics().actors, 0);f.provider.dispose();
  const other = await fixture(), c = new AbortController(), actor = await other.acquire('AHSOKATANO', {signal: c.signal});const owner = Symbol(), lease = actor.adapter.acquire({owner, identity: other.provider.library.target('ahsoka').receipt, restoreRequired: true});c.abort();assert.equal(actor.released, true);assert.equal(lease.valid(), false);lease.release();other.provider.dispose();assert.equal(other.provider.diagnostics().actors, 0);
});


test('account generations revoke both social leases, actor IDs/budgets stay bounded and captured library handles fail safely', async () => {
  let generation = 1;const f = await fixture({maxActors: 2}), a = await f.acquire('AHSOKATANO', {isCurrent: ({generation: g}) => g === generation}), b = await f.acquire('VADER', {isCurrent: ({generation: g}) => g === generation});
  await assert.rejects(f.acquire('AHSOKATANO'), /duplicate-actor-id/);
  const before = [pose(a), pose(b)], player = createStandingPairPlayer(f.provider.library, {eligible: a => a.valid(), reserve: () => ({fullFootprintReserved: true, valid: () => true, release() {}})});
  player.begin([a, b]);player.update(2);generation = 2;assert.equal(player.update(0), false);assert.deepEqual([pose(a), pose(b)], before);assert.equal(player.state, null);assert.throws(() => a.headAnchor(), /not-current/);
  generation = 1;const owner = Symbol(), lease = a.adapter.acquire({owner, identity: f.provider.library.target('ahsoka').receipt, restoreRequired: true});f.provider.library.dispose();assert.throws(() => lease.apply({clipPathId: '914', sourceTime: 0}, {owner, sourceOnly: true}), /disposed/);assert.deepEqual(pose(a), before[0]);assert.equal(lease.valid(), false);
  player.dispose();a.release();b.release();f.provider.dispose();assert.equal(f.provider.diagnostics().actors, 0);
  const bounded = await fixture({maxActors: 1}), only = await bounded.acquire('AHSOKATANO');await assert.rejects(bounded.acquire('VADER'), /actor-budget/);only.release();assert.throws(() => only.measure(), /not-current/);bounded.provider.dispose();
});

test('external restore failure still releases ownership and provider disposal cleans a parse finishing after teardown', async () => {
  const f = await fixture();let released = 0;const actor = await f.acquire('AHSOKATANO', {motionAuthority: {acquire: () => ({exclusive: true, mixersPaused: true, valid: () => true, restore() {throw Error('Original mixer restore failure');}, release() {released++;}})}}), owner = Symbol();
  const lease = actor.adapter.acquire({owner, identity: f.provider.library.target('ahsoka').receipt, restoreRequired: true});lease.apply(f.provider.library.target('ahsoka').frame('914', 1), {owner, sourceOnly: true});assert.throws(() => lease.release(), /restore failure/);assert.equal(released, 1);assert.equal(lease.valid(), false);actor.release();f.provider.dispose();
  let resume, reached;const parsed = new Promise(r => reached = r), gate = new Promise(r => resume = r), late = await fixture({holdParse: async () => {reached();await gate;}});const loading = late.acquire('AHSOKATANO');await parsed;late.provider.dispose();resume();await assert.rejects(loading, /cancelled|disposed/);assert.equal(late.provider.diagnostics().loading, 0);assert.equal(late.provider.diagnostics().actors, 0);assert.equal(late.provider.diagnostics().templates, 0);
});


test('renderer preparation cannot normalize, retarget or replace the exact native rig', async () => {
  for (const prepareAvatarRender of [gltf => gltf.scene.scale.setScalar(1.75), gltf => {gltf.scene.traverse(n => {if(n.isBone)n.position.x+=.1;});}, gltf => {gltf.scene.traverse(n => {if(n.isMesh)n.geometry.attributes.position.setX(0, .123);});}]) {
    const f = await fixture({prepareAvatarRender});await assert.rejects(f.acquire('AHSOKATANO'), /preparation-changed-source-rig/);assert.equal(f.provider.diagnostics().actors, 0);f.provider.dispose();
  }
});


test('explicit uniform world units preserve original inner normalization, native measurements and full swept envelopes', async () => {
  const f = await fixture(), placement = new THREE.Matrix4().makeRotationY(.35).setPosition(4, 0, 2), stage = {...stageBasis, nativeToStageMatrix: new THREE.Matrix4().makeScale(2, 2, 2).elements};
  const actor = await f.acquire('VADER', {placement, stageBasis: stage});assert.equal(actor.outerScale, 2);
  const nativeHead = actor.headAnchor({world: false}), worldHead = new THREE.Vector3(...nativeHead).applyMatrix4(placement.clone().multiply(new THREE.Matrix4().fromArray(stage.nativeToStageMatrix)));
  assert.ok(worldHead.distanceTo(new THREE.Vector3(...actor.headAnchor())) < 1e-10);
  const expected = new THREE.Box3(new THREE.Vector3(...actor.capability.sweptBounds.min), new THREE.Vector3(...actor.capability.sweptBounds.max)).applyMatrix4(actor.root.matrixWorld);
  assert.deepEqual(actor.sweptWorldBounds().min, expected.min.toArray());assert.deepEqual(actor.sweptWorldBounds().max, expected.max.toArray());assert.equal(actor.sweptWorldBounds().reservationConfirmed, false);
  assert.ok(actor.unitContract.exportNormalizationMatrix[10] < 0);assert.ok(actor.capability.originalReferenceHeight > 1.9);assert.equal(actor.root.matrix.elements[13], 0);
  actor.release();f.provider.dispose();
});
