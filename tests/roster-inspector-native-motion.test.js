import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createRosterInspectorNativeMotionFactory, mountRosterInspectorNativeMotion} from '../roster-inspector-native-motion.js';

const root = fileURLToPath(new URL('../', import.meta.url)), read = p => fs.readFile(path.join(root, p));
const base = 'assets/cantina/mandalorian-locomotion/', sourceCatalogueBytes = await read('assets/roster-room-source-evidence/catalogue.json');
const packageData = JSON.parse(await read(base + 'manifest.json'));
const selection = (instanceId = 'fixture-native-instance', accountKey = '123456789') => ({definition: 'THEMANDALORIAN', accountKey, instanceId, revision: 'fixture-confirmed-1'});
function textureFree(bytes) {
  const v = new DataView(bytes), size = v.getUint32(12, true), doc = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, size)));
  delete doc.images;delete doc.textures;delete doc.samplers;doc.materials = doc.materials.map(() => ({pbrMetallicRoughness: {baseColorFactor: [.6, .6, .6, 1]}}));
  const text = new TextEncoder().encode(JSON.stringify(doc)), pad = (4 - text.length % 4) % 4, tail = new Uint8Array(bytes, 20 + size), raw = new Uint8Array(20 + text.length + pad + tail.length), h = new DataView(raw.buffer);
  h.setUint32(0, 0x46546c67, true);h.setUint32(4, 2, true);h.setUint32(8, raw.length, true);h.setUint32(12, text.length + pad, true);h.setUint32(16, 0x4e4f534a, true);raw.set(text, 20);raw.fill(32, 20 + text.length, 20 + text.length + pad);raw.set(tail, 20 + text.length + pad);return raw.buffer;
}
async function fixture({tamper, holdParse, maxInstances, prepareAvatarRender} = {}) {
  const calls = [], loader = new GLTFLoader();let parsed = 0;
  const factory = createRosterInspectorNativeMotionFactory({sourceCatalogueBytes, maxInstances, prepareAvatarRender, resolveAsset: p => 'http://fixture.invalid/starwars/' + p,
    loader: {async parseAsync(bytes, path) {parsed++;const gltf = await loader.parseAsync(textureFree(bytes), path);if (holdParse) await holdParse(gltf);return gltf;}},
    async fetcher(url, {signal}) {if (signal.aborted) throw new DOMException('fixture-abort', 'AbortError');const p = decodeURIComponent(new URL(url).pathname.slice('/starwars/'.length));assert.ok(p.startsWith(base));calls.push(p);
      const bytes = tamper?.(p) || await read(p);return new Response(bytes);}});
  return {factory, calls, get parsed() {return parsed;}, acquire: (s = selection(), options = {}) => factory.acquire(s, {confirmedOwned: true, generation: 1, isCurrent: () => true, ...options})};
}
function positions(lease) {const p = [];lease.measure();lease.object.traverse(n => {if (n.isSkinnedMesh) for (let i = 0; i < n.geometry.attributes.position.count; i += 29) p.push(n.getVertexPosition(i, new THREE.Vector3()).applyMatrix4(n.matrixWorld).toArray());});return p;}

test('capability does not establish ownership; exact account/base/instance/current admission is required before loading', async () => {
  const f = await fixture();assert.equal(f.factory.supports('THEMANDALORIAN'), true);assert.equal(f.factory.supports('THEMANDALORIANBESKARARMOR'), false);assert.equal(f.factory.supports('PLAYERPORTRAIT_KELDOR'), false);
  for (const s of [{...selection(), instanceId: ''}, {...selection(), accountKey: ''}, {...selection(), definition: 'THEMANDALORIANBESKARARMOR'}]) await assert.rejects(f.acquire(s));
  await assert.rejects(f.acquire(selection(), {confirmedOwned: false}));await assert.rejects(f.acquire(selection(), {isCurrent: () => false}), {name: 'AbortError'});await assert.rejects(f.acquire(selection(), {isCurrent: () => {throw Error('source unavailable');}}), {name: 'AbortError'});assert.deepEqual(f.calls, []);await f.factory.dispose();
});

test('actual corrected original idle deforms, preserves native units/props/normalization and matches original foot references', {timeout: 60000}, async () => {
  const f = await fixture(), lease = await f.acquire(), mounted = mountRosterInspectorNativeMotion(lease, selection());
  assert.equal(lease.modelSha256, '9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20');assert.equal(lease.pose.baked, false);assert.equal(lease.pose.sha256, packageData.clips.idle.sha256);assert.equal(mounted.soleOffset, 0);assert.equal(mounted.wrapper.position.y, 0);
  assert.ok(Math.abs(lease.scaleContract.outerScale - 1 / .9583063303619814) < 1e-10);assert.equal(lease.scaleContract.roomScale, 1);assert.ok(lease.originalInnerRootScale[0] < 0);assert.ok(lease.originalInnerRootScale[1] > 0);assert.ok(lease.height > 1.7 && lease.height < 1.9);
  let skinned = 0;const partNames = [];lease.object.traverse(n => {if (n.isSkinnedMesh) {skinned++;partNames.push(n.name);}});assert.equal(skinned, 6);assert.ok(partNames.some(n => /pst_mandalorian/.test(n)));assert.ok(partNames.some(n => /rfl_mandalorian/.test(n)));
  const before = positions(lease), initialRoot = lease.wrapper.matrix.elements.slice(), source = JSON.parse(await read(base + 'source/idle-native-reference.json'));let prior = 0, min = Infinity, maxError = 0;
  for (const frame of source.frames) {let delta = frame.time - prior;while (delta > 1e-10) {const step = Math.min(.1, delta);lease.motion.update(step);delta -= step;}prior = frame.time;const measured = lease.measure();min = Math.min(min, measured.lowestSkinY);maxError = Math.max(maxError, Math.abs(measured.lowestSkinY - frame.sole));}
  assert.ok(maxError < 3e-6, 'Native full-idle foot error ' + maxError);assert.ok(min > 0);assert.deepEqual(lease.wrapper.matrix.elements, initialRoot);
  lease.motion.reset();for (let i = 0; i < 15; i++) lease.motion.update(.1);const after = positions(lease);let deformation = 0;for (let i = 0; i < before.length; i++) deformation = Math.max(deformation, new THREE.Vector3(...before[i]).distanceTo(new THREE.Vector3(...after[i])));assert.ok(deformation > .005, String(deformation));
  assert.equal(lease.motion.getState().active, 'idle');assert.equal(lease.motion.getState().mixers, 1);assert.equal(f.calls.some(p => p.endsWith('/walk.json')), false);
  await fs.mkdir(path.join(root, 'work/roster-inspector-native-motion'), {recursive: true});await fs.writeFile(path.join(root, 'work/roster-inspector-native-motion/node-report.json'), JSON.stringify({passed: true, modelSha256: lease.modelSha256, sourceIdleFrames: source.frames.length, maxNativeFootError: maxError, lowestOriginalSkinY: min, maxVertexDeformation: deformation, outerScale: lease.scaleContract.outerScale, sourceAnatomicalHeight: lease.height, parts: partNames}, null, 2));
  lease.release();assert.equal(lease.motion.getState().actions, 0);assert.equal(lease.motion.getState().bindings, 0);assert.equal(lease.motion.getState().mixers, 0);assert.equal(lease.motion.getState().reserved, false);await f.factory.dispose();
});

test('pause/hidden/reduced-motion use only one updater and hold an actual source idle pose', async () => {
  const f = await fixture(), lease = await f.acquire();for (let i = 0; i < 10; i++) lease.motion.update(.1);const phase = lease.motion.getState().sourceTime, updates = lease.motion.getState().updates;
  for (const flags of [{paused: true}, {paused: false, visible: false}]) {lease.motion.setState(flags);for (let i = 0; i < 5; i++) assert.equal(lease.motion.update(.1), false);assert.equal(lease.motion.getState().sourceTime, phase);assert.equal(lease.motion.getState().updates, updates);}
  lease.motion.setState({visible: true, reducedMotion: true});assert.equal(lease.motion.getState().sourceTime, 0);const held = positions(lease);lease.motion.update(2);assert.deepEqual(positions(lease), held);
  lease.motion.setState({reducedMotion: false});assert.equal(lease.motion.update(.1), true);assert.ok(lease.motion.getState().sourceTime > 0);assert.throws(() => lease.motion.update(NaN));assert.throws(() => lease.motion.setState({run: true}));lease.release();await f.factory.dispose();
});

test('exclusive instance/budget and account revocation release own actions without disposing shared resources', async () => {
  let current = true;const f = await fixture({maxInstances: 2}), first = await f.acquire(selection(), {isCurrent: () => current}), second = await f.acquire(selection('other', '987654321'));
  await assert.rejects(f.acquire(selection()), /already-leased/);await assert.rejects(f.acquire(selection('third')), /budget/);let geometry, other;first.object.traverse(n => {if (n.isMesh) geometry = n.geometry;});second.object.traverse(n => {if (n.isMesh) other = n.geometry;});assert.equal(geometry, other);let disposed = 0;geometry.addEventListener('dispose', () => disposed++);
  current = false;assert.equal(first.motion.update(.1), false);assert.equal(first.released, true);assert.equal(disposed, 0);assert.equal(second.motion.update(.1), true);assert.equal(second.released, false);assert.throws(() => mountRosterInspectorNativeMotion(second, selection()), /mismatch/);
  second.release();assert.equal(disposed, 0);assert.equal(f.factory.diagnostics().activeLeases, 0);await f.factory.dispose();assert.equal(disposed, 1);assert.equal(f.parsed, 1);
});

test('old rebaked model, source byte drift and renderer normalization fail without legacy playback', async () => {
  for (const options of [{tamper: p => p.endsWith('.glb') ? read('assets/cantina/avatars/mandalorian.glb') : null}, {tamper: p => p.endsWith('/idle.json') ? Buffer.from('{}') : null}, {prepareAvatarRender: gltf => gltf.scene.scale.setScalar(1.75)}, {prepareAvatarRender: gltf => gltf.scene.traverse(n => {if(n.isSkinnedMesh)n.geometry.attributes.skinWeight.setX(0,.123);})}]) {
    const f = await fixture(options);await assert.rejects(f.acquire(), /fingerprint|preparation/);assert.equal(f.factory.diagnostics().activeLeases, 0);await f.factory.dispose();
  }
});

test('rapid close/selection and late parsing cannot publish stale models or leak a second updater', async () => {
  let resume, reached;const waiting = new Promise(r => reached = r), gate = new Promise(r => resume = r), f = await fixture({holdParse: async () => {reached();await gate;}}), old = new AbortController();
  const a = f.acquire(selection(), {signal: old.signal});await waiting;old.abort();await assert.rejects(a, {name: 'AbortError'});const b = f.acquire(selection('latest'));resume();const lease = await b;assert.equal(lease.selection.instanceId, 'latest');assert.equal(f.factory.diagnostics().loadHighWater, 1);assert.equal(f.factory.diagnostics().activeLeases, 1);lease.release();await f.factory.dispose();
  const g = await fixture(), c = new AbortController(), live = await g.acquire(selection(), {signal: c.signal});c.abort();assert.equal(live.released, true);assert.equal(live.motion.getState().actions, 0);await g.factory.dispose();assert.equal(g.factory.diagnostics().templates, 0);
});

test('cached rapid selection serializes actual mixer binding and close drains an in-progress binding', async () => {
  const f = await fixture(), warm = await f.acquire();warm.release();const controller = new AbortController(), old = f.acquire(selection('old-binding'), {signal: controller.signal});
  for (let i = 0; i < 30 && !f.factory.diagnostics().constructing; i++) await Promise.resolve();assert.equal(f.factory.diagnostics().constructing, 1);controller.abort();
  const oldResult = old.then(v => v, e => e), latest = await f.acquire(selection('latest-binding'));assert.equal((await oldResult).name, 'AbortError');assert.equal(latest.selection.instanceId, 'latest-binding');assert.equal(f.factory.diagnostics().activeLeases, 1);latest.release();
  const pending = f.acquire(selection('closing-binding')), outcome = pending.then(v => v, e => e);for (let i = 0; i < 30 && !f.factory.diagnostics().constructing; i++) await Promise.resolve();assert.equal(f.factory.diagnostics().constructing, 1);await f.factory.dispose();assert.equal((await outcome).name, 'AbortError');assert.equal(f.factory.diagnostics().constructing, 0);assert.equal(f.factory.diagnostics().activeLeases, 0);assert.equal(f.factory.diagnostics().templates, 0);
});
