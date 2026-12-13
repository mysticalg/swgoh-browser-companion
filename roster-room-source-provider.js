import * as THREE from 'three';
import {createRosterSourceEvidence, BASIS} from './assets/roster-room-source-evidence/provider-evidence.js';
import {createNativeRosterModelProvider} from './roster-room/native-provider.js';
import {createRosterPoseGapOverlay, CATALOGUE_SHA256 as POSE_OVERLAY_SHA256, INPUT_SHA256 as POSE_INPUT_SHA256} from './assets/roster-room-pose-gaps/provider-overlay.js';
import {restoreWeightedSourceSkin} from './roster-room/original-skin.js';
import {restoreRosterPoseOverlay} from './roster-room/source-pose-overlay.js';

export const ROSTER_STAGE_BASIS = Object.freeze({
  verified: true, basisId: BASIS,
  roomMatrix: Object.freeze([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]),
  sourceRef: 'Authored Roster Room stage v2: one original Unity character-prefab authoring unit per display-stage unit; Y up; no SI metre or original Cantina-room claim',
});
const HASH = /^[a-f0-9]{64}$/, getters = ['getX', 'getY', 'getZ', 'getW'];
const fail = code => {const error = new Error(code);error.code = code;throw error;};
const digest = async (bytes, crypto) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(value => value.toString(16).padStart(2, '0')).join('');
const matrix = values => {
  if (!Array.isArray(values) || values.length !== 16 || !values.every(Number.isFinite)) fail('native-source-matrix-invalid');
  const value = new THREE.Matrix4().fromArray(values);
  if (Math.abs(value.determinant()) < 1e-12) fail('native-source-matrix-singular');
  return value;
};
function rendererReceipt(row, mesh) {
  const p = mesh.geometry?.attributes?.position;
  if (!p) fail('native-source-renderer-position-unavailable');
  const matches = row.semanticRenderers.filter(r => r.signature.count === p.count && r.signature.indices.every((index, n) =>
    [p.getX(index), p.getY(index), p.getZ(index)].every((v, k) => v === r.signature.values[n * 3 + k])));
  if (!matches.length || matches.some(r => r.positionSha256 !== matches[0].positionSha256 || r.name !== matches[0].name)) {
    // Identical repeated source prop meshes are equivalent only with matching
    // source skin matrices as checked by the caller, never arbitrary first-fit.
    if (!matches.length || matches.some(r => JSON.stringify([r.positionSha256, r.role, r.soleVertices, r.headVertices]) !==
        JSON.stringify([matches[0].positionSha256, matches[0].role, matches[0].soleVertices, matches[0].headVertices]))) fail('native-source-renderer-identity-ambiguous');
  }
  return matches[0];
}
function finiteVector(values, width) {return Array.isArray(values) && values.length === width && values.every(Number.isFinite);}

/** Restore each original positive weighted bind, then apply only hash-bound
 * original own-controller evaluated locals. No borrowed Avatar, guessed joint
 * angle, reference-pose natural-idle fallback, or universal body-height fit.
 */
export function restoreOriginalRosterPose({gltf, row, pose, normalizationRoot}) {
  if (!gltf?.scene || pose?.modelSha256 !== row.modelSha256 || pose.poseSha256 !== row.primaryPoseSha256
      || pose.ownAnimatorVerified !== true || !HASH.test(pose.avatarTreeSha256 || '') || !HASH.test(pose.controllerTreeSha256 || '')
      || !HASH.test(pose.clipTreeSha256 || '') || !pose.nativeEvaluation || !Array.isArray(pose.nativeEvaluation.bones)
      || pose.nativeEvaluation.completeDirectBindings !== true || pose.sourceZero?.unresolvedDirect?.length
      || !Number.isFinite(pose.sourceTime) || pose.sourceTime < 0) fail('native-source-own-pose-proof-incomplete');
  const N = matrix(row.exportNormalizationMatrix), nodes = new Map(), sourceMeshes = [];
  gltf.scene.traverse(node => {
    const name = node.userData.nativeBoneName;
    if (name) {if (!nodes.has(name)) nodes.set(name, []);nodes.get(name).push(node);}
    if (node.isMesh && node.geometry?.attributes.position) sourceMeshes.push({mesh: node, receipt: rendererReceipt(row, node)});
  });
  const weightedPaths = [], anatomicalNodes = new Set();
  function relativePath(node) {const parts = [];for (; node && node !== normalizationRoot; node = node.parent) if (node.userData.nativeBoneName) parts.unshift(node.userData.nativeBoneName);return parts.join('/');}
  for (const {mesh, receipt} of sourceMeshes) if (mesh.isSkinnedMesh) {
    const weights = mesh.geometry.attributes.skinWeight, joints = mesh.geometry.attributes.skinIndex, used = new Set();
    if (!weights || !joints) fail('native-source-positive-skin-weights-unavailable');
    for (let i = 0; i < weights.count; i++) for (let k = 0; k < 4; k++) if (weights[getters[k]](i) > 0) used.add(joints[getters[k]](i));
    for (const index of used) {
      const bone = mesh.skeleton.bones[index];if (!bone) fail('native-source-positive-skin-joint-unavailable');
      weightedPaths.push(relativePath(bone));
      if (receipt.role === 'anatomy') for (let node = bone; node && node !== normalizationRoot; node = node.parent) anatomicalNodes.add(node);
    }
  }
  let restoredVertices = 0, rigidAttachmentVertices = 0, maxRoundTripError = 0;
  for (const {mesh, receipt} of sourceMeshes) {
    if (!mesh.isSkinnedMesh) continue;
    const matches = pose.originalSkinInputs?.filter(input => input.renderer === receipt.name);
    if (!matches?.length) {
      // The exporter also represents original rigid MeshRenderers as a
      // 100%-one-node skin. For this exact affine special case rebaking is
      // deformation-equivalent, so preserve its proved inverse-reference bind.
      const authored = row.renderers.filter(r => r.name === receipt.name);
      const weights = mesh.geometry.attributes.skinWeight, joints = mesh.geometry.attributes.skinIndex;let rigidJoint = null;
      if (!authored.length || authored.some(r => r.skinBones?.length !== 1 || r.skinBones[0] !== receipt.name) || row.proof.inverseBindMaxError > 1e-6) fail('native-source-original-skin-inputs-unavailable');
      for (let i = 0; i < weights.count; i++) {
        const active = [];for (let k = 0; k < 4; k++) if (weights[getters[k]](i) > 0) active.push([joints[getters[k]](i), weights[getters[k]](i)]);
        if (active.length !== 1 || active[0][1] !== 1 || rigidJoint !== null && active[0][0] !== rigidJoint) fail('native-source-rigid-attachment-proof-mismatch');
        rigidJoint = active[0][0];
      }
      if (mesh.skeleton.bones[rigidJoint]?.userData.nativeBoneName !== receipt.name) fail('native-source-rigid-attachment-proof-mismatch');
      rigidAttachmentVertices += weights.count;continue;
    }
    if (matches.some(input => JSON.stringify(input.bones) !== JSON.stringify(matches[0].bones))) fail('native-source-original-skin-inputs-unavailable');
    const src = matches[0];
    if (!Array.isArray(src.bones) || !src.bones.length || !HASH.test(src.originalPositionsSha256 || '')
        || !Number.isFinite(src.sourcePositionRecoveryMaxError) || src.sourcePositionRecoveryMaxError > .0001) fail('native-source-original-skin-recovery-unproved');
    const byName = new Map(src.bones.map(b => [b.name, b]));if (byName.size !== src.bones.length) fail('native-source-original-skin-palette-ambiguous');
    const bind = mesh.skeleton.bones.map(bone => byName.get(bone.userData.nativeBoneName));
    const restored = restoreWeightedSourceSkin({mesh, input: src, normalization: N, palette: bind, sourceProofMaxError: src.sourcePositionRecoveryMaxError});
    restoredVertices += restored.restoredVertices;maxRoundTripError = Math.max(maxRoundTripError, restored.maxRoundTripError);
  }
  const ignoredUnexported = [], channels = new Set();
  function apply(channel, group) {
    if (typeof channel.bone !== 'string' || typeof channel.path !== 'string') fail('native-source-pose-path-invalid');
    let matched = nodes.get(channel.bone) || [];
    if (!matched.length) {
      if (!channel.path || weightedPaths.some(path => path === channel.path || path.startsWith(channel.path + '/'))) fail('native-source-weighted-pose-node-unavailable');
      ignoredUnexported.push(channel.path);return;
    }
    if (matched.length > 1) {
      const exact = matched.filter(node => relativePath(node) === channel.path || relativePath(node).endsWith('/' + channel.path));
      if (exact.length === 1) matched = exact;
      else if (group === 'native-evaluation' && pose.legacyHumanoid) {
        const ownBody = matched.filter(node => anatomicalNodes.has(node));
        if (ownBody.length === 1) matched = ownBody;
      }
    }
    if (matched.length !== 1) fail('native-source-pose-node-ambiguous');
    const node = matched[0];
    if (node === normalizationRoot) fail('native-source-pose-overwrites-export-normalization');
    const properties = channel.property ? [[channel.property, channel.value]] : [['position', channel.position], ['quaternion', channel.quaternion], ['scale', channel.scale]];
    for (const [property, values] of properties) {
      const width = property === 'quaternion' ? 4 : 3, key = group + ':' + channel.path + ':' + property;
      if (property === 'euler') fail('native-source-euler-order-proof-unavailable');
      if (!['position', 'quaternion', 'scale'].includes(property) || !finiteVector(values, width) || channels.has(key)) fail('native-source-pose-channel-invalid');
      if (width === 4 && Math.abs(Math.hypot(...values) - 1) > .002) fail('native-source-quaternion-matrix-proof-unavailable');
      channels.add(key);node[property].fromArray(values);
    }
    node.matrixAutoUpdate = true;node.updateMatrix();
  }
  for (const channel of pose.nativeEvaluation.bones) apply(channel, 'native-evaluation');
  if (pose.legacyHumanoid) for (const channel of pose.sourceZero.direct || []) apply(channel, 'source-direct');
  gltf.scene.updateMatrixWorld(true);
  if (maxRoundTripError > .0001) fail('native-source-original-skin-roundtrip-mismatch');
  return {restoredVertices, rigidAttachmentVertices, maxRoundTripError, ignoredUnexported: [...new Set(ignoredUnexported)], poseChannels: channels.size};
}

function resizeOverviewTextures(root, maximum) {
  const textures = new Set(), images = new Map();let resized = 0;
  root.traverse(node => {for (const material of [node.material].flat().filter(Boolean)) for (const value of Object.values(material)) if (value?.isTexture) textures.add(value);});
  for (const texture of textures) {
    const image = texture.source?.data;if (!image || !(image.width > maximum || image.height > maximum)) continue;
    if (!images.has(image)) {
      const ratio = maximum / Math.max(image.width, image.height), w = Math.max(1, Math.round(image.width * ratio)), h = Math.max(1, Math.round(image.height * ratio));
      const canvas = typeof globalThis.OffscreenCanvas === 'function' ? new OffscreenCanvas(w, h) : globalThis.document?.createElement('canvas');
      if (!canvas) fail('native-source-overview-texture-resizer-unavailable');
      canvas.width = w;canvas.height = h;const context = canvas.getContext('2d');
      if (!context) fail('native-source-overview-texture-resizer-unavailable');
      context.imageSmoothingEnabled = true;context.imageSmoothingQuality = 'high';context.drawImage(image, 0, 0, w, h);
      images.set(image, typeof canvas.transferToImageBitmap === 'function' ? canvas.transferToImageBitmap() : canvas);resized++;
    }
    texture.image = images.get(image);texture.needsUpdate = true;
  }
  for (const image of images.keys()) image.close?.();
  return resized;
}

/** Async construction validates one immutable metadata catalogue. Requested
 * models/poses remain lazy and byte-verified. No account data/network endpoint
 * other than caller-held same-origin static assets is accessed here.
 */
export async function createRosterRoomSourceProvider({catalogue, bindings, manifest, baseURL, catalogueBytes,
  evidenceBaseURL = new URL('../assets/roster-room-source-evidence/', baseURL),
  fetcher = globalThis.fetch, crypto = globalThis.crypto, loader, maxTemplates = 8,
  maxBytes = 512 * 1024 * 1024, maxTextureSize = 256, parent = ROSTER_STAGE_BASIS,
  poseOverlay = true, poseOverlayBaseURL = new URL('../roster-room-pose-gaps/', evidenceBaseURL)} = {}) {
  if (!crypto?.subtle || typeof fetcher !== 'function' || ![128, 256, 512, 1024, 2048].includes(maxTextureSize)) throw TypeError('Bounded original-source provider dependencies required');
  const assets = new URL(evidenceBaseURL), origin = new URL(baseURL);
  if (assets.origin !== origin.origin || assets.username || assets.password || assets.search || assets.hash || !assets.pathname.endsWith('/roster-room-source-evidence/')) throw TypeError('Same-origin static original source package required');
  if (typeof poseOverlay !== 'boolean') throw TypeError('Explicit pose-overlay policy required');
  const overlayAssets = new URL(poseOverlayBaseURL);
  if (overlayAssets.origin !== assets.origin || overlayAssets.username || overlayAssets.password || overlayAssets.search || overlayAssets.hash || !overlayAssets.pathname.endsWith('/roster-room-pose-gaps/')) throw TypeError('Same-origin static pose-overlay package required');
  async function bytesAt(path, expected, signal, assetRoot = assets) {
    const url = new URL(path, assetRoot);
    if (url.origin !== assetRoot.origin || !url.href.startsWith(assetRoot.href) || url.search || url.hash || url.username || url.password || !url.pathname.endsWith('.json')) fail('native-source-nonstatic-path-refused');
    const response = await fetcher(url.href, {signal});if (!response?.ok) fail('native-source-receipt-unavailable');
    const bytes = await response.arrayBuffer();
    if (bytes.byteLength > 16 * 1024 * 1024 || expected && await digest(bytes, crypto) !== expected) fail('native-source-receipt-fingerprint-mismatch');
    return bytes;
  }
  const intact = catalogueBytes ?? await bytesAt('catalogue.json');
  const evidence = await createRosterSourceEvidence({catalogueBytes: intact, parent, crypto});
  let overlay = null, overlayDefinitions = new Set();
  if (poseOverlay) {
    const [overlayBytes, gapsBytes] = await Promise.all([bytesAt('catalogue.json', POSE_OVERLAY_SHA256, undefined, overlayAssets),
      bytesAt('source/primary-input-scope.json', POSE_INPUT_SHA256, undefined, overlayAssets)]);
    overlay = await createRosterPoseGapOverlay({catalogueBytes: overlayBytes, baseCatalogueBytes: intact, gapsBytes, crypto});
    overlayDefinitions = new Set(Object.keys(JSON.parse(new TextDecoder().decode(overlayBytes)).records));
  }
  let dead = false;const applied = new Map();
  function rowFor(record) {return evidence.receiptFor({definition: record.definition, modelKey: record.modelKey, modelSha256: record.modelSha256});}
  function overlayFor(record) {return overlayDefinitions.has(record.definition) ? overlay.receiptFor({definition: record.definition, modelKey: record.modelKey, modelSha256: record.modelSha256, legacyPoseSha256: record.poseSha256}) : null;}
  function poseAdmissionFor(record) {
    let row;try {row = rowFor(record);} catch {return {reason: 'native-source-exact-model-receipt-unavailable'};}
    let replacement;try {replacement = overlayFor(record);} catch {return {reason: 'native-overlay-source-substitution'};}
    if (replacement) return true;
    const p = row.poseEvidence;
    if (record.poseSha256 !== row.primaryPoseSha256) return {reason: 'native-source-legacy-pose-fingerprint-mismatch'};
    if (!p.ownControllerOrigin) return {reason: 'native-source-own-controller-idle-unavailable'};
    if (!p.sourceZeroAvailable || !p.nativeSingleStateEvaluation) return {reason: 'native-source-exact-pose-sample-unavailable'};
    if (!p.completeDirectBindings) return {reason: 'native-source-direct-bindings-unresolved'};
    return true;
  }
  async function sourcePoseFor({entry, record, gltf, data, normalizationRoot, signal}) {
    const scoped = {...record, definition: entry.definition}, row = rowFor(scoped), replacement = overlayFor(scoped);
    const receipt = replacement || row.poseEvidence;
    const bytes = await bytesAt(receipt.file, receipt.sha256, signal, replacement ? overlayAssets : assets);
    if (dead || signal?.aborted) fail('load-cancelled');
    const pose = replacement ? await overlay.decodePose({definition: entry.definition, modelKey: row.modelKey, modelSha256: row.modelSha256, legacyPoseSha256: row.primaryPoseSha256}, bytes) : JSON.parse(new TextDecoder().decode(bytes));
    const audit = replacement ? restoreRosterPoseOverlay({gltf, basis: row, pose}) : restoreOriginalRosterPose({gltf, row, pose, normalizationRoot});
    const resizedTextures = resizeOverviewTextures(gltf.scene, maxTextureSize);
    applied.set(entry.definition, {definition: entry.definition, modelKey: row.modelKey, modelSha256: row.modelSha256, sourcePoseReceiptSha256: receipt.sha256,
      poseTime: pose.sourceTime, sourceClipSha256: pose.clipTreeSha256, ...audit, resizedTextures,
      soleMethod: row.anatomy.soleMethod, headMethod: row.anatomy.headMethod});
    return {verified: true, applied: true, modelSha256: row.modelSha256, legacyPoseSha256: row.primaryPoseSha256,
      sha256: receipt.sha256, time: pose.sourceTime, clipStart: replacement ? pose.clipStart : 0, clipStop: replacement ? pose.clipStop : data.duration,
      ...(replacement ? {presentationTime: pose.presentationTime} : {}), source: /homescr|detail/i.test(pose.clipName) ? 'native-home' : 'native-standing', name: pose.clipName,
      binding: replacement ? 'original-source-exact-transform-overlay' : 'original-source-posed-restored-weighted-skin',
      sourceRef: (replacement ? 'roster-room-pose-gaps/' : 'roster-room-source-evidence/') + receipt.file,
      anatomicalPolicy: {soleMethod: row.anatomy.soleMethod, headMethod: row.anatomy.headMethod},
      qualifications: (replacement ? pose.nativeEvaluation.humanoid : pose.legacyHumanoid) ? 'Native source body/default fingers and complete generic channels at proven sample; no full graph/finger/loop parity' : 'Original complete native direct channels at proven sample; no live graph/loop parity'};
  }
  const provider = createNativeRosterModelProvider({catalogue, bindings, manifest, baseURL, loader, fetcher, crypto, maxTemplates, maxBytes,
    referenceFor: evidence.referenceFor, semanticFor: evidence.semanticFor, poseAdmissionFor, sourcePoseFor,
    poseIdentityFor(record) {return overlayFor(record)?.sha256 || rowFor(record).poseEvidence.sha256;}});
  return Object.freeze({...provider, basis: ROSTER_STAGE_BASIS,
    revision: 'native-photo-v3:' + (overlay ? POSE_OVERLAY_SHA256 : 'base4958') + ':texture' + maxTextureSize,
    sourceSummary: {...evidence.summary, poseOverlay: overlay?.coverage || null}, sourceReceipt: record => rowFor(record), poseAudit: () => [...applied.values()].map(row => ({...row})),
    destroy() {if (dead) return;dead = true;provider.destroy();applied.clear();overlay?.dispose();evidence.dispose();}});
}
