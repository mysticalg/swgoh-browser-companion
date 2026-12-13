import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import {MANDALORIAN_LOCOMOTION as native, verifyMandalorian, createMandalorianLocomotion} from './assets/cantina/mandalorian-locomotion/player.js';
import {createRosterSourceEvidence, BASIS} from './assets/roster-room-source-evidence/provider-evidence.js';
import {createNativeScaleContract, assertNativeSourceNormalization, assertNativeScalePlacement} from './cantina-native-scale.js';

const PACKAGE = 'assets/cantina/mandalorian-locomotion/', SOURCE = 'assets/roster-room-source-evidence/catalogue.json';
const PACKAGE_SHA = 'deaee3d2aff4a6cb2f991c16d5dae49d29bdb94b3bdd70c03b362833f7433a51';
const SOURCE_SHA = 'c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0';
const MODEL_SHA = '9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20';
const supported = 'THEMANDALORIAN', branded = new WeakSet();
const fail = code => {const e = new Error(code);e.code = code;throw e;};
const abort = () => new DOMException('Inspector native motion cancelled', 'AbortError');
const digest = async (b, crypto) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(x => x.toString(16).padStart(2, '0')).join('');
const decode = b => JSON.parse(new TextDecoder().decode(b));
const key = s => [s?.accountKey, s?.instanceId, s?.definition].join(':');
const selectionCopy = s => {
  if (s?.definition !== supported || !/^\d{9}$/.test(s.accountKey || '') || typeof s.instanceId !== 'string' || !s.instanceId || s.instanceId === '0' || s.instanceId.length > 256
      || /[\x00-\x1f\x7f]/.test(s.instanceId) || typeof s.revision !== 'string' || !s.revision || s.revision.length > 256) fail('inspector-native-exact-selection-required');
  return Object.freeze({definition: s.definition, accountKey: s.accountKey, instanceId: s.instanceId, revision: s.revision});
};
function resources(root, onlySkeletons = false) {
  const skeletons = new Set(), geometries = new Set(), materials = new Set(), textures = new Set(), images = new Set();
  root?.traverse(n => {if (n.skeleton) skeletons.add(n.skeleton);if (n.geometry) geometries.add(n.geometry);for (const m of [n.material].flat().filter(Boolean)) materials.add(m);});
  skeletons.forEach(s => s.dispose());if (onlySkeletons) return;
  for (const m of materials) for (const t of Object.values(m)) if (t?.isTexture) textures.add(t);
  geometries.forEach(g => g.dispose());materials.forEach(m => m.dispose());textures.forEach(t => {t.dispose();if (t.source?.data) images.add(t.source.data);});images.forEach(i => i.close?.());
}
function abortable(promise, signal) {
  if (!signal) return promise;if (signal.aborted) return Promise.reject(abort());
  return new Promise((resolve, reject) => {const onAbort = () => {cleanup();reject(abort());}, cleanup = () => signal.removeEventListener('abort', onAbort);signal.addEventListener('abort', onAbort, {once: true});promise.then(v => {cleanup();resolve(v);}, e => {cleanup();reject(e);});});
}
function scaleContract(template, sourceRow) {
  if (sourceRow.modelSha256 !== native.model.ownerGlbSha256 || sourceRow.sourceBundleSha256 !== native.source.bundleSha256 || sourceRow.nativeBasis !== BASIS || sourceRow.nativeActorScale !== 1
      || !sourceRow.animators.some(a => a.avatarTreeSha256 === native.source.avatarSha256 && a.controllerTreeSha256 === native.source.controllerTreeSha256)) fail('inspector-native-original-unit-proof-mismatch');
  let root;template.traverse(n => {if (n.userData.nativeBoneName === native.prefab) {if (root) fail('inspector-native-normalization-ambiguous');root = n;}});
  if (!root || root.scale.x >= 0 || Math.abs(root.scale.y - sourceRow.exporterNormalizationScale) > 1e-9 || root.scale.distanceTo(new THREE.Vector3(-root.scale.y, root.scale.y, root.scale.y)) > 1e-9) fail('inspector-native-original-normalization-required');
  const contract = createNativeScaleContract({source: {verified: true, normalized: true, definition: supported, modelKey: native.modelKey, modelSha256: MODEL_SHA, nodeName: root.name, scale: root.scale.toArray(),
    sourceRef: 'Corrected original-skin Mandalorian byte/model/Avatar/skin proof ' + MODEL_SHA, reflection: {verified: true, axis: 'x', policy: 'preserve-inner-export', sourceRef: 'Unchanged corrected original Mandalorian normalization'}},
    reference: {verified: true, unitBasisVerified: true, forDefinition: supported, forModelSha256: MODEL_SHA, nativeActorId: sourceRow.nativeActorId,
      nativeActorScale: sourceRow.nativeActorScale, nativeActorMatrix: sourceRow.nativeRootWorldMatrix, roomMatrix: new THREE.Matrix4().elements,
      sourceRef: 'Original prefab native-unit basis; authored inspector identity stage, no Classic/Modern multiplier; ' + sourceRow.receiptSha256}});
  assertNativeSourceNormalization(root, contract, {modelSha256: MODEL_SHA});return contract;
}

/** Lazy single-template pool, with independently cloned original skeletons.
 * The owner supplies its already-admitted exact account/base/instance and
 * current-selection callback. Assets never establish ownership themselves.
 */
export function createRosterInspectorNativeMotionFactory({resolveAsset, loader = new GLTFLoader(), fetcher = globalThis.fetch, crypto = globalThis.crypto,
  prepareAvatarRender, sourceCatalogueBytes, maxInstances = 1} = {}) {
  if (typeof resolveAsset !== 'function' || typeof loader?.parseAsync !== 'function' || typeof fetcher !== 'function' || !crypto?.subtle || !Number.isInteger(maxInstances) || maxInstances < 1 || maxInstances > 2) throw TypeError('Bounded inspector native motion dependencies required');
  const base = globalThis.location?.href, first = new URL(resolveAsset(PACKAGE + 'manifest.json'), base), prefix = first.pathname.slice(0, -(PACKAGE + 'manifest.json').length), origin = first.origin;
  if (!['http:', 'https:'].includes(first.protocol) || first.username || first.password || first.search || first.hash || !first.pathname.endsWith('/' + PACKAGE + 'manifest.json') || globalThis.location?.origin && origin !== globalThis.location.origin) fail('inspector-native-same-origin-static-assets-required');
  let dead = false, record = null, loading = null, loads = 0, high = 0, bindingQueue = Promise.resolve();const waiting = new Set(), active = new Map(), constructing = new Set();
  function check(controller) {if (dead || controller?.signal.aborted) throw abort();}
  async function read(path, expected, controller) {
    check(controller);if (!(path === SOURCE || path.startsWith(PACKAGE)) || path.includes('..') || !/\.(json|glb)$/.test(path)) fail('inspector-native-static-path-refused');
    const expectedURL = new URL(prefix + path, origin), target = new URL(resolveAsset(path), base);
    if (target.href !== expectedURL.href || target.search || target.hash || target.username || target.password) fail('inspector-native-resolver-escaped');
    const response = await fetcher(target.href, {signal: controller.signal, credentials: 'same-origin', mode: 'same-origin', redirect: 'error'});check(controller);if (!response?.ok) fail('inspector-native-asset-unavailable');
    const bytes = await response.arrayBuffer();check(controller);if (bytes.byteLength > 32 * 1024 ** 2 || await digest(bytes, crypto) !== expected) fail('inspector-native-asset-fingerprint-mismatch');return bytes;
  }
  async function build(controller) {
    let gltf, evidence;loads++;high = Math.max(high, loads);
    try {
      const rawManifest = await read(PACKAGE + 'manifest.json', PACKAGE_SHA, controller), pkg = decode(rawManifest);
      if (pkg.model.sha256 !== MODEL_SHA || pkg.model.originalSkinRestored !== true || JSON.stringify(pkg) !== JSON.stringify(native)) fail('inspector-native-package-source-drift');
      const rows = [{kind: 'model', path: PACKAGE + pkg.model.file, sha: MODEL_SHA}, ...Object.entries(pkg.clips).filter(([, v]) => v.enabled).map(([kind, v]) => ({kind, path: PACKAGE + v.file, sha: v.sha256}))];
      if (!sourceCatalogueBytes) rows.push({kind: 'source', path: SOURCE, sha: SOURCE_SHA});const bytes = new Map();let cursor = 0, failure, total = rawManifest.byteLength;
      const workers = Array.from({length: 2}, async () => {while (cursor < rows.length && !controller.signal.aborted) {const row = rows[cursor++];try {const raw = await read(row.path, row.sha, controller);total += raw.byteLength;if (total > 32 * 1024 ** 2) fail('inspector-native-byte-budget');bytes.set(row.kind, raw);} catch (e) {failure ??= e;controller.abort();throw e;}}});
      await Promise.allSettled(workers);if (failure) throw failure;check(controller);
      evidence = await createRosterSourceEvidence({catalogueBytes: sourceCatalogueBytes ?? bytes.get('source'), crypto, parent: {verified: true, basisId: BASIS, roomMatrix: new THREE.Matrix4().elements, sourceRef: 'Authored original-prefab-unit individual inspector stage'}});
      const sourceRow = evidence.receiptFor({definition: supported, modelKey: native.modelKey, modelSha256: native.model.ownerGlbSha256, sourceBundleSha256: native.source.bundleSha256, avatarTreeSha256: native.source.avatarSha256});
      const modelBytes = bytes.get('model'), receipt = await verifyMandalorian(modelBytes, {definition: supported, modelKey: native.modelKey, avatarSha256: native.source.avatarSha256});
      gltf = await loader.parseAsync(modelBytes, new URL(prefix + PACKAGE, origin).href);check(controller);
      const protectedNodes = [];gltf.scene.traverse(n => protectedNodes.push({n, parent: n.parent, p: n.position.toArray(), q: n.quaternion.toArray(), s: n.scale.toArray(), m: n.matrix.elements.slice(), auto: n.matrixAutoUpdate, geometry: n.geometry, attributes: Object.entries(n.geometry?.attributes || {}).map(([name,a]) => ({name, values: Array.from(a.array)})), indices: n.geometry?.index ? Array.from(n.geometry.index.array) : null}));
      await prepareAvatarRender?.(gltf);check(controller);
      for (const before of protectedNodes) {const n = before.n;if (n.parent !== before.parent || n.geometry !== before.geometry || n.matrixAutoUpdate !== before.auto || JSON.stringify([n.position.toArray(), n.quaternion.toArray(), n.scale.toArray(), n.matrix.elements]) !== JSON.stringify([before.p, before.q, before.s, before.m]) || before.attributes.some(a => {const values = n.geometry?.attributes[a.name]?.array;return !values || values.length !== a.values.length || a.values.some((v,i)=>!Object.is(v,values[i]));}) || JSON.stringify(n.geometry?.index ? Array.from(n.geometry.index.array) : null) !== JSON.stringify(before.indices)) fail('inspector-native-preparation-changed-rig');}
      const contract = scaleContract(gltf.scene, sourceRow), clipBytes = Object.fromEntries(rows.filter(r => r.kind !== 'model' && r.kind !== 'source').map(r => [r.kind, bytes.get(r.kind)]));
      // The immutable player checks the ACTUAL loaded positions, original normals,
      // original bind matrices and reference bones, including both held weapons.
      const probe = await createMandalorianLocomotion({root: gltf.scene, receipt, clipBytes, outerScale: 1});probe.dispose();check(controller);
      gltf.scene.traverse(n => {if (n.isSkinnedMesh) n.frustumCulled = false;});return {template: gltf.scene, receipt, clipBytes, contract, sourceRow};
    } catch (e) {resources(gltf?.scene);throw e;}finally {evidence?.dispose();loads--;}
  }
  async function template() {
    if (dead) throw abort();if (record) return record;
    if (loading?.controller.signal.aborted) {try {await loading.promise;} catch {}return template();}
    if (!loading) {const controller = new AbortController(), value = {controller};value.promise = build(controller).then(r => {try {check(controller);} catch (e) {resources(r.template);throw e;}record = r;return r;}).finally(() => {if (loading === value) loading = null;});loading = value;}
    return loading.promise;
  }
  function abandon() {if (!waiting.size && !active.size && loading) loading.controller.abort();}
  async function acquire(selection, {confirmedOwned, generation, signal, isCurrent} = {}) {
    const selected = selectionCopy(selection);if (confirmedOwned !== true || !Number.isSafeInteger(generation) || generation < 0 || typeof isCurrent !== 'function') fail('inspector-native-owner-admission-required');
    const token = {}, current = () => {try {return !dead && !signal?.aborted && isCurrent({selection: selected, generation}) === true;} catch {return false;}};
    if (!current()) throw abort();const onAbort = () => {waiting.delete(token);abandon();};waiting.add(token);signal?.addEventListener('abort', onAbort, {once: true});
    let model, player, wrapper, lease, releaseBinding, reservedKey = false;
    try {
      const r = await abortable(template(), signal), contract = r.contract;if (!current()) throw abort();
      const previous = bindingQueue, done = new Promise(resolve => {releaseBinding = resolve;});bindingQueue = previous.catch(() => {}).then(() => done);await abortable(previous, signal);if (!current()) throw abort();
      if (active.has(key(selected)) || constructing.has(key(selected))) fail('inspector-native-instance-already-leased');if (active.size + constructing.size >= maxInstances) fail('inspector-native-instance-budget');constructing.add(key(selected));reservedKey = true;
      model = cloneSkeleton(r.template);wrapper = new THREE.Group();wrapper.name = 'Verified native inspector home idle';wrapper.scale.setScalar(contract.outerScale);wrapper.rotation.y = Math.PI;wrapper.add(model);wrapper.updateMatrixWorld(true);assertNativeScalePlacement(wrapper, contract);
      player = await createMandalorianLocomotion({root: model, receipt: r.receipt, clipBytes: r.clipBytes, outerScale: contract.outerScale});if (!current()) throw abort();
      let reserved = false;const request = {owned: true, eligible: true, reserveClearance: () => {reserved = true;let held = true;return {release() {if (held) {held = false;reserved = false;}}};}};
      if (!player.setMode('idle', request)) fail('inspector-native-idle-unavailable');
      const box = new THREE.Box3(new THREE.Vector3(...native.measurements.idle.bounds.min), new THREE.Vector3(...native.measurements.idle.bounds.max)).applyMatrix4(wrapper.matrixWorld), normalizedRoot = r.template.getObjectByProperty('name', contract.normalizationNodeName);
      let released = false, visible = true, paused = false, reducedMotion = false, updates = 0, postActions = null, postBindings = null, postPlayerState = null;
      function updateMatrices() {wrapper.updateWorldMatrix(true, false);wrapper.updateMatrixWorld(true);model.traverse(n => n.skeleton?.update());}
      function valid() {if (!current() || released) return false;try {wrapper.updateWorldMatrix(true, true);assertNativeScalePlacement(wrapper, contract);return true;} catch {return false;}}
      function release() {if (released) return;released = true;try {player.dispose();postActions = player.mixer._actions.length;postBindings = player.mixer._bindings.length;postPlayerState = player.state();} finally {player = null;signal?.removeEventListener('abort', release);wrapper.removeFromParent();resources(model, true);wrapper.remove(model);active.delete(key(selected));abandon();}}
      function reset() {player.stop('inspector-source-zero');if (!player.setMode('idle', request)) fail('inspector-native-idle-unavailable');player.pause(paused || !visible || reducedMotion);updateMatrices();}
      const motion = Object.freeze({
        update(dt) {if (!Number.isFinite(dt) || dt < 0) throw TypeError('Finite nonnegative inspector delta required');if (!valid()) {release();return false;}if (!visible || paused || reducedMotion) return false;player.update(Math.min(.1, dt), {eligible: true});updates++;updateMatrices();return true;},
        setState(input = {}) {if (!valid()) {release();return false;}for (const k of Object.keys(input)) if (!['visible', 'paused', 'reducedMotion'].includes(k) || typeof input[k] !== 'boolean') throw TypeError('Explicit inspector motion flags required');
          const wasReduced = reducedMotion;if ('visible' in input) visible = input.visible;if ('paused' in input) paused = input.paused;if ('reducedMotion' in input) reducedMotion = input.reducedMotion;
          if (reducedMotion && !wasReduced) reset();else player.pause(paused || !visible || reducedMotion);return true;},
        reset() {if (!valid()) {release();return false;}reset();return true;},
        getState() {const s = player ? player.state() : postPlayerState;return {name: native.clips.idle.name, source: 'corrected-original-native-home-idle', sourceTime: s.times.idle, duration: native.clips.idle.duration, visible, paused: paused || !visible || reducedMotion, reducedMotion, released, updates, active: s.active,
          actions: released ? postActions : player.mixer._actions.length, bindings: released ? postBindings : player.mixer._bindings.length, mixers: released ? 0 : 1, reserved};},
      });
      function measure() {if (!valid()) fail('inspector-native-motion-released');updateMatrices();const inverse = wrapper.matrixWorld.clone().invert(), bounds = new THREE.Box3(), point = new THREE.Vector3();let lowestY = Infinity;
        model.traverse(n => {if (!n.isMesh) return;for (let i = 0; i < n.geometry.attributes.position.count; i++) {n.getVertexPosition(i, point).applyMatrix4(n.matrixWorld).applyMatrix4(inverse);bounds.expandByPoint(point);lowestY = Math.min(lowestY, point.y);}});return {space: 'corrected original model nominal coordinates, before declared native-unit outer conversion', lowestSkinY: lowestY, bounds: {min: bounds.min.toArray(), max: bounds.max.toArray()}};
      }
      lease = Object.freeze({definition: supported, selection: selected, exact: true, inspectorMotionVerified: true, sourceValidated: true, modelKey: native.modelKey, modelSha256: MODEL_SHA, object: model, wrapper, scaleContract: contract,
        anatomy: Object.freeze({verified: true, referenceNativeHeight: r.sourceRow.body.height, sourceRef: 'Original prefab source reference body anatomy; no universal height fit', method: r.sourceRow.body.headMethod}),
        pose: Object.freeze({verified: true, baked: false, source: 'native-home', name: native.clips.idle.name, sha256: native.clips.idle.sha256, binding: 'corrected-original-native-home-idle', qualification: 'Original isolated home idle/default native feet preparation; not full Animator/battle/finger parity'}),
        bounds: box, height: contract.nativeToWorldLength(r.sourceRow.body.height), motion, valid, measure, release, get released() {return released;},
        originalInnerRootScale: Object.freeze(normalizedRoot.scale.toArray()),
      });branded.add(lease);active.set(key(selected), lease);signal?.addEventListener('abort', release, {once: true});if (!current()) {release();throw abort();}return lease;
    } catch (e) {if (lease) lease.release();else {player?.dispose();resources(model, true);wrapper?.removeFromParent();}throw e;}finally {waiting.delete(token);if (reservedKey) constructing.delete(key(selected));releaseBinding?.();signal?.removeEventListener('abort', onAbort);abandon();}
  }
  return Object.freeze({supports: definition => !dead && definition === supported, acquire,
    diagnostics: () => ({disposed: dead, templates: record ? 1 : 0, loading: loads, loadHighWater: high, pending: waiting.size, constructing: constructing.size, activeLeases: active.size, maxInstances}),
    async dispose() {if (dead) return;dead = true;loading?.controller.abort();for (const lease of [...active.values()]) lease.release();try {await loading?.promise;} catch {}await bindingQueue;if (record) {resources(record.template);record = null;}},
  });
}

/** New explicit dynamic branch; never weaken the existing baked-pose guard. */
export function mountRosterInspectorNativeMotion(lease, selection) {
  if (!branded.has(lease) || lease.released || !lease.valid() || key(lease.selection) !== key(selection)) fail('inspector-native-motion-lease-mismatch');
  return {wrapper: lease.wrapper, bounds: lease.bounds.clone(), height: lease.height, outerScale: lease.scaleContract.outerScale, soleOffset: 0,
    modelSha256: lease.modelSha256, modelKey: lease.modelKey, pose: lease.pose, motion: lease.motion};
}
