import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import {createInteractionLibrary, CATALOGUE_SHA256} from './assets/cantina-owned-interactions/player.js';
import {createRosterSourceEvidence, BASIS} from './assets/roster-room-source-evidence/provider-evidence.js';
import {restoreOriginalRosterPose} from './roster-room-source-provider.js';

const IDENTITY = ['definition', 'modelKey', 'modelSha256', 'avatarTreeSha256', 'sourceBundleSha256', 'sourceSkinReceiptSha256'];
const methods = ['getX', 'getY', 'getZ', 'getW'], finite = Number.isFinite;
const fail = code => {const e = new Error(code);e.code = code;throw e;};
const digest = async (bytes, crypto) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(v => v.toString(16).padStart(2, '0')).join('');
const decode = bytes => JSON.parse(new TextDecoder().decode(bytes));
const copy = value => structuredClone(value);
const freeze = value => {if (value && typeof value === 'object') {Object.values(value).forEach(freeze);Object.freeze(value);}return value;};
const text = value => typeof value === 'string' && value.length > 0 && value.length <= 256 && !/[\x00-\x1f\x7f]/.test(value);
const difference = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));
function matrix(values) {
  const a = values?.elements ?? values;
  if (!(Array.isArray(a) || ArrayBuffer.isView(a)) || a.length !== 16 || !Array.from(a).every(finite) || a[3] !== 0 || a[7] !== 0 || a[11] !== 0 || a[15] !== 1) fail('social-affine-matrix-required');
  const m = new THREE.Matrix4().fromArray(a);if (Math.abs(m.determinant()) < 1e-12) fail('social-matrix-singular');return m;
}
function levelScale(m) {
  const e = m.elements, c = [[e[0], e[1], e[2]], [e[4], e[5], e[6]], [e[8], e[9], e[10]]], s = c.map(v => Math.hypot(...v));
  if (s.some(v => v <= 0) || Math.max(...s) - Math.min(...s) > s[0] * 1e-6 || m.determinant() <= 0 || Math.abs(e[4]) + Math.abs(e[6]) > s[0] * 1e-6 || e[5] < 0) fail('social-level-positive-uniform-placement-required');
  for (const [a, b] of [[0, 1], [0, 2], [1, 2]]) if (Math.abs(c[a].reduce((n, v, i) => n + v * c[b][i], 0)) > s[0] ** 2 * 1e-6) fail('social-placement-shear-refused');
  return s[0];
}
function ownership(patron) {
  const proof = patron?.ownership;
  if (!text(patron?.id) || proof?.confirmed !== true || proof.source !== 'confirmed-snapshot' || !text(proof.accountKey) || !text(proof.revision)
      || !text(proof.instanceId) || proof.instanceId === '0' || proof.definition !== patron.definition || proof.type !== 1 || proof.owned === false
      || ['loaned', 'borrowed', 'preview', 'temporary', 'npc', 'isNpc'].some(k => proof[k] === true)) fail('social-confirmed-owned-instance-required');
  return freeze({source: proof.source, confirmed: true, accountKey: proof.accountKey, revision: proof.revision,
    instanceId: proof.instanceId, definition: proof.definition, type: 1});
}
function glbDocument(bytes, key) {
  const v = new DataView(bytes), n = v.getUint32(12, true);
  if (v.byteLength < 20 || v.getUint32(0, true) !== 0x46546c67 || v.getUint32(4, true) !== 2 || v.getUint32(8, true) !== v.byteLength || v.getUint32(16, true) !== 0x4e4f534a || n > v.byteLength - 20) fail('social-glb-header-invalid');
  const doc = decode(new Uint8Array(bytes, 20, n));
  if (doc.asset?.extras?.sourceBundle !== `char_${key}_pre`) fail('social-glb-source-bundle-mismatch');
  if ([...(doc.buffers || []), ...(doc.images || [])].some(r => r.uri && !r.uri.startsWith('data:'))) fail('social-external-glb-resource-refused');
  return doc;
}
function disposeResources(root, skeletonOnly = false) {
  const skeletons = new Set(), geometries = new Set(), materials = new Set(), textures = new Set();
  root?.traverse(n => {if (n.skeleton) skeletons.add(n.skeleton);if (n.geometry) geometries.add(n.geometry);for (const m of [n.material].flat().filter(Boolean)) materials.add(m);});
  skeletons.forEach(s => s.dispose());if (skeletonOnly) return;
  for (const m of materials) for (const t of Object.values(m)) if (t?.isTexture) textures.add(t);
  geometries.forEach(g => g.dispose());materials.forEach(m => m.dispose());const images = new Set();textures.forEach(t => {t.dispose();if (t.source?.data) images.add(t.source.data);});images.forEach(image => image.close?.());
}
function captureNodes(nodes) {return [...nodes.values()].map(n => ({node: n, matrix: n.matrix.clone(), position: n.position.clone(), quaternion: n.quaternion.clone(), scale: n.scale.clone(), auto: n.matrixAutoUpdate}));}
function restoreNodes(snapshot, root) {for (const s of snapshot) {s.node.matrix.copy(s.matrix);s.node.position.copy(s.position);s.node.quaternion.copy(s.quaternion);s.node.scale.copy(s.scale);s.node.matrixAutoUpdate = s.auto;}root.updateMatrixWorld(true);root.traverse(n => n.skeleton?.update());}

/** Only exact original source models are cached. Ownership, room basis and
 * exclusive parent motion authority are explicit per actor, never portraits.
 * This module creates no mixer, animation loop, reservation or game request.
 */
export async function createCantinaSocialActorProvider({manifest, baseURL, loader = new GLTFLoader(), fetcher = globalThis.fetch,
  crypto = globalThis.crypto, prepareAvatarRender, sourceCatalogueBytes, interactionCatalogueBytes, maxActors = 8,
  sourceBaseURL = new URL('../assets/roster-room-source-evidence/', baseURL),
  interactionBaseURL = new URL('../assets/cantina-owned-interactions/', baseURL)} = {}) {
  if (!manifest?.models || !crypto?.subtle || typeof fetcher !== 'function' || typeof loader?.parseAsync !== 'function' || !Number.isInteger(maxActors) || maxActors < 1 || maxActors > 16) throw TypeError('Bounded social actor provider dependencies required');
  const modelBase = new URL('.', baseURL), sourceBase = new URL(sourceBaseURL), socialBase = new URL(interactionBaseURL);
  for (const u of [modelBase, sourceBase, socialBase]) if (u.origin !== modelBase.origin || u.username || u.password || u.search || u.hash || u.pathname.includes('/api/')) fail('social-same-origin-static-base-required');
  if (!modelBase.pathname.endsWith('/character-models/') || !sourceBase.pathname.endsWith('/roster-room-source-evidence/') || !socialBase.pathname.endsWith('/cantina-owned-interactions/')) fail('social-static-package-base-required');
  let dead = false, acquiring = 0, loads = 0, high = 0;const templates = new Map(), pending = new Map(), actors = new Set(), actorIds = new Set();
  async function bytes(root, name, expected, signal) {
    if (typeof name !== 'string' || !/^(?:source\/|poses\/)?[a-z0-9_-]+\.(?:json|glb|f32)$/.test(name)) fail('social-static-asset-path-refused');
    const url = new URL(name, root);if (!url.href.startsWith(root.href)) fail('social-static-asset-path-refused');
    const r = await fetcher(url.href, {signal});if (!r?.ok) fail('social-exact-asset-unavailable');const b = await r.arrayBuffer();
    if (b.byteLength > (name.endsWith('.glb') ? 64 : 16) * 1024 ** 2 || expected && await digest(b, crypto) !== expected) fail('social-asset-fingerprint-mismatch');
    return b;
  }
  const [sourceBytes, socialBytes] = await Promise.all([sourceCatalogueBytes ?? bytes(sourceBase, 'catalogue.json'), interactionCatalogueBytes ?? bytes(socialBase, 'catalogue.json', CATALOGUE_SHA256)]);
  // The evidence adapter validates all source receipts. Identity stage here is
  // for checking metadata only; each actor requires its actual caller basis.
  const evidence = await createRosterSourceEvidence({catalogueBytes: sourceBytes, crypto, parent: {verified: true, basisId: BASIS,
    roomMatrix: new THREE.Matrix4().elements, sourceRef: 'Metadata validation only; no actor world conversion is inferred'}});
  const library = await createInteractionLibrary({catalogueBytes: socialBytes}), records = Object.values(library.catalogue.records), byDefinition = new Map(records.map(r => [r.definition, r]));
  function supports(definition) {return !dead && byDefinition.get(definition)?.enabled === true;}
  async function build(record, signal) {
    let gltf;loads++;high = Math.max(high, loads);
    try {
      const model = manifest.models[record.modelKey];
      if (model?.sha256 !== record.modelSha256 || model.file !== `${record.modelKey}-${record.modelSha256.slice(0, 16)}.glb`) fail('social-manifest-model-identity-mismatch');
      const receiptBytes = await bytes(socialBase, record.file, record.sha256, signal), raw = decode(receiptBytes), clips = {};
      for (const [id, clip] of Object.entries(raw.clips)) clips[id] = await bytes(socialBase, clip.file, clip.sha256, signal);
      const receipt = await library.addTarget(record.modelKey, receiptBytes, clips), row = evidence.receiptFor(record);
      if (row.receiptSha256 !== receipt.basisReceiptSha256 || row.poseEvidence.sha256 !== receipt.sourceSkinReceiptSha256) fail('social-source-basis-or-skin-receipt-mismatch');
      const [modelBytes, skinBytes] = await Promise.all([bytes(modelBase, model.file, record.modelSha256, signal), bytes(sourceBase, row.poseEvidence.file, receipt.sourceSkinReceiptSha256, signal)]);
      await library.verifyModelBytes(record.modelKey, modelBytes);await library.verifySkinReceiptBytes(record.modelKey, skinBytes);
      const prior = decode(skinBytes);
      if (prior.avatarTreeSha256 !== receipt.avatarTreeSha256 || prior.avatarPathId !== receipt.avatarPathId || prior.controllerTreeSha256 !== receipt.ownControllerTreeSha256 || prior.modelSha256 !== receipt.modelSha256) fail('social-own-avatar-controller-identity-mismatch');
      glbDocument(modelBytes, record.modelKey);if (dead || signal.aborted) fail('social-load-cancelled');
      gltf = await loader.parseAsync(modelBytes, modelBase.href);if (dead || signal.aborted) fail('social-load-cancelled');
      const nodes = new Map();for (const [n, a] of gltf.parser.associations) if (a.nodes !== undefined) {if (nodes.has(a.nodes)) fail('social-gltf-node-index-ambiguous');nodes.set(a.nodes, n);n.userData.socialExportNodeIndex = a.nodes;}
      const N = matrix(row.exportNormalizationMatrix), M = matrix(row.nativeRootWorldMatrix), C = matrix(row.modelToNativeMatrix), prefix = N.clone().multiply(M.clone().invert()), sourceIds = new Map(receipt.hierarchy.map(r => [r.transformPathId, r]));
      if (sourceIds.size !== receipt.hierarchy.length || new Set(receipt.exportNodeBindings.map(b => b.nodeIndex)).size !== receipt.exportNodeBindings.length) fail('social-source-id-map-ambiguous');
      gltf.scene.updateMatrixWorld(true);let normalizationRoot;
      for (const b of receipt.exportNodeBindings) {
        const n = nodes.get(b.nodeIndex), src = sourceIds.get(b.transformPathId);
        if (!n || !src || src.path !== b.sourcePath || n.userData.nativeBoneName !== b.bone || src.bone !== b.bone || b.referenceWorldMaxError > 1e-6) fail('social-exact-source-transform-binding-mismatch');
        const expected = N.clone().multiply(matrix(src.referenceActorMatrix));
        if (difference(n.matrixWorld.elements, expected.elements) > 1e-6) fail('social-original-node-reference-mismatch');
        n.userData.socialSourceTransformId = b.transformPathId;
        if (!sourceIds.has(src.parentTransformPathId)) {if (normalizationRoot) fail('social-multiple-normalization-roots');normalizationRoot = n;}
      }
      if (!normalizationRoot || difference(normalizationRoot.matrix.elements, N.elements) > 1e-6) fail('social-original-normalization-root-mismatch');
      const semantics = new Map();gltf.scene.traverse(mesh => {
        if (!mesh.isMesh) return;if (!mesh.isSkinnedMesh) fail('social-unbound-static-renderer-refused');
        const semantic = evidence.semanticFor({entry: {definition: record.definition}, record, mesh});semantics.set(mesh.userData.socialExportNodeIndex, semantic);
        const originals = prior.originalSkinInputs.filter(s => s.renderer === mesh.name);
        if (originals.length) {
          if (originals.length !== 1 || new Set(originals[0].bones.map(b => b.name)).size !== originals[0].bones.length) fail('social-original-skin-palette-ambiguous');
          for (const bone of mesh.skeleton.bones) {
            const src = sourceIds.get(bone.userData.socialSourceTransformId), candidates = originals[0].bones.filter(b => b.name === src?.bone && difference(b.referenceActorMatrix, src.referenceActorMatrix) < 1e-6);
            if (candidates.length !== 1) fail('social-source-id-skin-palette-mismatch');
          }
        }
      });
      const audit = restoreOriginalRosterPose({gltf, row, pose: prior, normalizationRoot});
      gltf.scene.traverse(mesh => {if (mesh.isMesh) {mesh.geometry.computeVertexNormals();mesh.frustumCulled = false;}});
      if (prepareAvatarRender) {
        const protectedScene = gltf.scene, protectedNodes = [];gltf.scene.traverse(n => protectedNodes.push({n, parent: n.parent, p: n.position.toArray(), q: n.quaternion.toArray(), s: n.scale.toArray(), m: n.matrix.elements.slice(), auto: n.matrixAutoUpdate, geometry: n.geometry, attributes: ['position', 'skinWeight', 'skinIndex'].map(k => n.geometry?.attributes[k] ? {key: k, values: Array.from(n.geometry.attributes[k].array)} : null).filter(Boolean), bones: n.skeleton?.boneInverses.map(m => m.elements.slice())}));
        await prepareAvatarRender(gltf);if (gltf.scene !== protectedScene) fail('social-render-preparation-changed-source-rig');
        for (const before of protectedNodes) {const n = before.n;if (n.parent !== before.parent || n.geometry !== before.geometry || n.matrixAutoUpdate !== before.auto
            || JSON.stringify([n.position.toArray(), n.quaternion.toArray(), n.scale.toArray(), n.matrix.elements]) !== JSON.stringify([before.p, before.q, before.s, before.m])
            || JSON.stringify(n.skeleton?.boneInverses.map(m => m.elements)) !== JSON.stringify(before.bones)
            || before.attributes.some(a => {const values = n.geometry?.attributes[a.key]?.array;return !values || values.length !== a.values.length || a.values.some((v, i) => !Object.is(v, values[i]));})) fail('social-render-preparation-changed-source-rig');}
      }
      if (dead || signal.aborted) fail('social-load-cancelled');
      return {gltf, row, receipt, prior, prefix, C, semantics, audit, refs: 0};
    } catch (e) {disposeResources(gltf?.scene);throw e;}finally {loads--;}
  }
  function template(record) {
    if (templates.has(record.modelKey)) return Promise.resolve(templates.get(record.modelKey));
    if (!pending.has(record.modelKey)) {
      const controller = new AbortController(), promise = build(record, controller.signal).then(t => {if (dead) {disposeResources(t.gltf.scene);fail('social-provider-disposed');}templates.set(record.modelKey, t);return t;}).finally(() => pending.delete(record.modelKey));
      pending.set(record.modelKey, {controller, promise});
    }
    return pending.get(record.modelKey).promise;
  }
  async function acquire(patron, {signal, generation, isCurrent, stageBasis, placement, motionAuthority} = {}) {
    const own = ownership(patron), record = byDefinition.get(patron.definition);
    if (dead || !record?.enabled) fail('social-exact-capability-unavailable');
    if (patron.modelKey !== undefined && patron.modelKey !== record.modelKey) fail('social-selected-model-identity-mismatch');
    if (!Number.isSafeInteger(generation) || generation < 0 || typeof isCurrent !== 'function' || typeof motionAuthority?.acquire !== 'function') fail('social-generation-and-motion-authority-required');
    const check = () => {if (dead || signal?.aborted || isCurrent({generation, ownership: own}) !== true) fail('social-generation-cancelled');};check();
    if (stageBasis?.verified !== true || !text(stageBasis.id) || !text(stageBasis.sourceRef)) fail('social-explicit-native-stage-basis-required');
    const stageMatrix = matrix(stageBasis.nativeToStageMatrix), placementMatrix = matrix(placement), outerScale = levelScale(stageMatrix) * levelScale(placementMatrix);
    if (actorIds.has(patron.id)) fail('social-duplicate-actor-id');
    if (actors.size + acquiring >= maxActors) fail('social-actor-budget');actorIds.add(patron.id);acquiring++;
    let t, clone, root, result;
    try {
      t = await template(record);check();clone = cloneSkeleton(t.gltf.scene);const nodes = new Map(), meshes = [];
      clone.traverse(n => {const index = n.userData.socialExportNodeIndex;if (index !== undefined) {if (nodes.has(index)) fail('social-clone-node-index-ambiguous');nodes.set(index, n);}if (n.isMesh) meshes.push(n);});
      for (const b of t.receipt.exportNodeBindings) if (nodes.get(b.nodeIndex)?.userData.socialSourceTransformId !== b.transformPathId) fail('social-clone-exact-source-id-mismatch');
      const native = new THREE.Group();native.name = 'Original native unit conversion';native.matrix.copy(t.C);native.matrixAutoUpdate = false;native.add(clone);
      root = new THREE.Group();root.name = 'Confirmed owned social actor';root.matrix.multiplyMatrices(placementMatrix, stageMatrix);root.matrixAutoUpdate = false;root.add(native);root.updateMatrixWorld(true);t.refs++;
      const nodeParents = new Map([...nodes.values()].map(n => [n, n.parent])), geometries = new Map(meshes.map(m => [m, m.geometry]));
      let released = false, active = null, lastFrame = null;
      function update() {
        // updateWorldMatrix alone bypasses SkinnedMesh.updateMatrixWorld and
        // leaves attached bindMatrixInverse stale when a parent moves.
        root.updateWorldMatrix(true, false);root.updateMatrixWorld(true);for (const m of meshes) m.skeleton.update();
      }
      function validActor() {try {check();root.updateWorldMatrix(true, true);return !released && clone.parent === native && native.parent === root
          && t.receipt.exportNodeBindings.every(b => {const n = nodes.get(b.nodeIndex);return n?.userData.socialSourceTransformId === b.transformPathId && n.userData.socialExportNodeIndex === b.nodeIndex && n.parent === nodeParents.get(n);})
          && meshes.every(m => m.geometry === geometries.get(m)) && Math.abs(levelScale(root.matrixWorld) - outerScale) < outerScale * 1e-6;} catch {return false;}}
      function sourceTransform(mesh) {return root.matrixWorld.clone().invert().multiply(mesh.matrixWorld);}
      function sourcePoint(mesh, index, relative, target = new THREE.Vector3()) {mesh.getVertexPosition(index, target);return target.applyMatrix4(relative);}
      function headAnchor({world = true} = {}) {
        if (!validActor()) fail('social-actor-not-current');update();const points = [];for (const m of meshes) {const relative = sourceTransform(m);for (const i of t.semantics.get(m.userData.socialExportNodeIndex)?.headVertices || []) points.push(sourcePoint(m, i, relative));}
        if (!points.length) fail('social-source-head-probes-unavailable');const p = new THREE.Vector3(points.reduce((n, p) => n + p.x, 0) / points.length, Math.max(...points.map(p => p.y)), points.reduce((n, p) => n + p.z, 0) / points.length);
        return (world ? p.applyMatrix4(root.matrixWorld) : p).toArray();
      }
      const feet = new Map(meshes.map(m => {const indices = [], w = m.geometry.attributes.skinWeight, j = m.geometry.attributes.skinIndex;
        if (t.prior.originalSkinInputs.some(s => s.renderer === m.name)) for (let i = 0; i < w.count; i++) if (methods.some(k => w[k](i) > .1 && /ankle|ball|foot|toe/i.test(m.skeleton.bones[j[k](i)]?.userData.nativeBoneName || ''))) indices.push(i);
        return [m, indices];}));
      function measure({feetOnly = false} = {}) {
        if (!validActor()) fail('social-actor-not-current');update();const bounds = [], all = new THREE.Box3();let lowestFootY = Infinity;
        for (const m of meshes) {const relative = sourceTransform(m);
          for (const i of feet.get(m)) lowestFootY = Math.min(lowestFootY, sourcePoint(m, i, relative).y);
          if (feetOnly) continue;const box = new THREE.Box3();for (let i = 0; i < m.geometry.attributes.position.count; i++) box.expandByPoint(sourcePoint(m, i, relative));all.union(box);bounds.push({nodeIndex: m.userData.socialExportNodeIndex, renderer: m.name, min: box.min.toArray(), max: box.max.toArray()});
        }
        return {space: 'source-native RH authoring units', lowestFootY, ...(feetOnly ? {} : {bounds, total: {min: all.min.toArray(), max: all.max.toArray()}})};
      }
      const adapter = Object.freeze({acquire({owner, identity, restoreRequired} = {}) {
        if (!validActor() || active || restoreRequired !== true || !owner || IDENTITY.some(k => identity?.[k] !== t.receipt[k])) fail('social-exclusive-pose-acquisition-refused');
        const target = library.target(record.modelKey);
        const authority = motionAuthority.acquire({actorId: patron.id, owner, identity: t.receipt, generation, restoreRequired: true});
        if (!authority || authority.exclusive !== true || authority.mixersPaused !== true || !['valid', 'restore', 'release'].every(k => typeof authority[k] === 'function')) {try {authority?.restore?.('invalid-authority');} finally {authority?.release?.();}fail('social-exclusive-parent-mixer-authority-required');}
        const snapshot = captureNodes(nodes), location = root.matrixWorld.clone(), priorFrame = lastFrame;let restored = false, done = false;
        const lease = {valid() {return !done && !restored && active === lease && validActor() && authority.valid() === true && difference(location.elements, root.matrixWorld.elements) < 1e-9;},
          apply(frame, {owner: actualOwner, sourceOnly, phase} = {}) {
            try {
            if (!lease.valid() || actualOwner !== owner || sourceOnly !== true) fail('social-pose-owner-or-generation-invalid');
            const exact = target.frame(frame.clipPathId, frame.sourceTime);
            if (frame.clipTreeSha256 !== exact.clipTreeSha256 || frame.matrixSpace !== exact.matrixSpace || frame.index !== exact.index || frame.sourceTime !== exact.sourceTime
                || JSON.stringify(frame.transformPathIds) !== JSON.stringify(exact.transformPathIds) || !(frame.localMatrices instanceof Float32Array) || frame.localMatrices.length !== exact.localMatrices.length
                || frame.localMatrices.some((v, i) => !Object.is(v, exact.localMatrices[i]))) fail('social-nonnative-frame-refused');
            for (const b of t.receipt.exportNodeBindings) {const offset = exact.transformPathIds.indexOf(b.transformPathId) * 16, n = nodes.get(b.nodeIndex), source = t.receipt.hierarchy.find(h => h.transformPathId === b.transformPathId);
              if (offset < 0) fail('social-exact-source-frame-slot-missing');n.matrix.fromArray(exact.localMatrices, offset);if (!t.receipt.hierarchy.some(h => h.transformPathId === source.parentTransformPathId)) n.matrix.premultiply(t.prefix);n.matrixAutoUpdate = false;}
            update();lastFrame = freeze({clipPathId: exact.clipPathId, clipTreeSha256: exact.clipTreeSha256, sourceTime: exact.sourceTime, index: exact.index, phase: ['idle', 'gesture'].includes(phase) ? phase : 'source'});
            } catch (error) {try {lease.release();} catch (cleanup) {throw new AggregateError([error, cleanup], 'Social apply and restoration failed');}throw error;}
          },
          restore(reason = 'restore') {if (restored) return;restored = true;lastFrame = priorFrame;try {restoreNodes(snapshot, clone);} finally {authority.restore(reason);}},
          release() {if (done) return;try {lease.restore('lease-release');} finally {done = true;if (active === lease) active = null;authority.release();}},
        };active = lease;
        try {if (!lease.valid()) fail('social-parent-authority-revoked');} catch (error) {lease.release();throw error;}return Object.freeze(lease);
      }});
      const swept = {min: [0, 1, 2].map(i => Math.min(...Object.values(t.receipt.clips).map(c => c.bounds.min[i]))), max: [0, 1, 2].map(i => Math.max(...Object.values(t.receipt.clips).map(c => c.bounds.max[i])))};
      function release() {if (released) return;released = true;try {active?.release();} finally {signal?.removeEventListener('abort', release);root.removeFromParent();disposeResources(clone, true);native.remove(clone);actors.delete(result);actorIds.delete(patron.id);t.refs--;}}
      result = Object.freeze({...Object.fromEntries(IDENTITY.map(k => [k, t.receipt[k]])), id: patron.id, ownership: own, root, object: root, adapter, originalSkinVerified: true,
        generation, outerScale, unitContract: freeze({basisReceiptSha256: t.receipt.basisReceiptSha256, sourceBundleSha256: t.row.sourceBundleSha256, modelToNativeMatrix: t.C.elements.slice(), exportNormalizationMatrix: t.row.exportNormalizationMatrix.slice(), nativeRootWorldMatrix: t.row.nativeRootWorldMatrix.slice()}), originalSkinAudit: freeze(copy(t.audit)), stageBasis: freeze({id: stageBasis.id, sourceRef: stageBasis.sourceRef, nativeToStageMatrix: stageMatrix.elements.slice()}),
        capability: freeze({role: t.receipt.role, originalReferenceHeight: t.receipt.originalBodyHeight, nativeHumanScale: t.receipt.nativeHumanScale, clips: Object.keys(t.receipt.clips), sweptBounds: swept, boundsSpace: 'source-native RH authoring units', limits: t.receipt.limits,
          soleRanges: Object.fromEntries(Object.entries(t.receipt.clips).map(([id, c]) => [id, c.lowestFootVertexY.slice()])), zeroPenetrationCertified: false}),
        priorPose: freeze({name: t.prior.clipName, sourceTime: t.prior.sourceTime, clipTreeSha256: t.prior.clipTreeSha256, receiptSha256: t.receipt.sourceSkinReceiptSha256}),
        headAnchor, measure, get currentFrame() {return lastFrame ? {...lastFrame} : null;}, sweptWorldBounds() {if (!validActor()) fail('social-actor-not-current');root.updateWorldMatrix(true, true);const b = new THREE.Box3(new THREE.Vector3(...swept.min), new THREE.Vector3(...swept.max)).applyMatrix4(root.matrixWorld);return {min: b.min.toArray(), max: b.max.toArray(), space: 'world', reservationConfirmed: false};}, valid: validActor, release, get released() {return released;}});
      actors.add(result);signal?.addEventListener('abort', release, {once: true});check();return result;
    } catch (e) {if (result) result.release();else {disposeResources(clone, true);if (root && t) t.refs--;}throw e;}finally {acquiring--;if (!result || result.released) actorIds.delete(patron.id);}
  }
  return Object.freeze({supports, acquire, library,
    diagnostics: () => ({templates: templates.size, actors: actors.size, acquiring, loading: loads, loadHighWater: high, mixers: 0, disposed: dead}),
    dispose() {if (dead) return;dead = true;for (const p of pending.values()) p.controller.abort();const errors = [];for (const a of [...actors]) try {a.release();} catch (e) {errors.push(e);}for (const t of templates.values()) disposeResources(t.gltf.scene);templates.clear();library.dispose();evidence.dispose();if (errors.length) throw new AggregateError(errors, 'Social actor teardown failed');},
  });
}
