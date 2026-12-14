import {createRosterNativeIdleRuntime, NATIVE_IDLE_CATALOGUE_SHA256,NATIVE_SKIN_RECOVERY_CATALOGUE_SHA256,OWNED_IDLE_BINDINGS_CATALOGUE_SHA256,SOURCE_LOOP_POLICY_CATALOGUE_SHA256} from './roster-room/native-idle-runtime.js';
import {createExactBodyPackingEvidence,EXACT_BODY_PACKING_CATALOGUE_SHA256} from './roster-room/native-exact-body-packing.js';
import {loadLoopPlaybackCatalogue} from './assets/roster-room-loop-playback/policy.mjs';
import * as THREE from 'three';
import {createRosterSourceEvidence, BASIS} from './assets/roster-room-source-evidence/provider-evidence.js';
import {createNativeRosterModelProvider} from './roster-room/native-provider.js';
import {createRosterPoseGapOverlay, CATALOGUE_SHA256 as POSE_OVERLAY_SHA256, INPUT_SHA256 as POSE_INPUT_SHA256} from './assets/roster-room-pose-gaps/provider-overlay.js';
import {restoreWeightedSourceSkin} from './roster-room/original-skin.js';
import {restoreRosterPoseOverlay} from './roster-room/source-pose-overlay.js';
import {createRemainingPoseEvidence, CATALOGUE_SHA256 as REMAINING_SHA256, INPUT_SHA256 as REMAINING_INPUT_SHA256, MATH_SHA256} from './assets/roster-room-pose-remaining15/provider-overlay.js';
import {restoreNativeMatrixRosterPose} from './roster-room/source-native-matrices.js';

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
  fetcher = globalThis.fetch, crypto = globalThis.crypto, loader, maxTemplates = 8, prepareGltf,
  maxBytes = 512 * 1024 * 1024, maxTextureSize = 256, referenceBodyPacking = false, exactBodyPacking = false, bodyPackingCatalogueBytes, bodyPackingBaseURL=new URL('../roster-room-body-packing/',evidenceBaseURL), parent = ROSTER_STAGE_BASIS,
  poseOverlay = true, poseOverlayBaseURL = new URL('../roster-room-pose-gaps/', evidenceBaseURL),
  remainingPoseOverlay = poseOverlay, remainingPoseBaseURL = new URL('../roster-room-pose-remaining15/', evidenceBaseURL),
  animateNativeIdles = false, nativeIdleCatalogueBytes, nativeIdleBaseURL = new URL('../roster-room-animated-idles/', evidenceBaseURL),deferLiveSkeletonUpdates=false,
  nativeIdleMaxBytes = Math.min(128 * 1024 * 1024, Math.floor(maxBytes / 4)), allowNativeIdleLoopSeams = false, allowNativeSourceRepeat=false, ownedIdleBindings=true, ownedIdleCatalogueBytes, ownedIdleBaseURL=new URL('../roster-room-owned-idle-bindings/',evidenceBaseURL), loopPolicyBaseURL=new URL('../roster-room-loop-playback/',evidenceBaseURL), recoverNativeIdleSkins=true, nativeSkinRecoveryCatalogueBytes, nativeSkinRecoveryBaseURL=new URL('../roster-room-skin-recovery/',evidenceBaseURL)} = {}) {
  if (!crypto?.subtle || typeof fetcher !== 'function' || ![128, 256, 512, 1024, 2048].includes(maxTextureSize)) throw TypeError('Bounded original-source provider dependencies required');
  if(prepareGltf!==undefined&&typeof prepareGltf!=='function')throw TypeError('Optional GLTF preparation callback required');
  if(typeof deferLiveSkeletonUpdates!=='boolean')throw TypeError('Explicit live native skeleton update policy required');
  const assets = new URL(evidenceBaseURL), origin = new URL(baseURL);
  if (assets.origin !== origin.origin || assets.username || assets.password || assets.search || assets.hash || !assets.pathname.endsWith('/roster-room-source-evidence/')) throw TypeError('Same-origin static original source package required');
  if (typeof poseOverlay !== 'boolean' || typeof remainingPoseOverlay !== 'boolean') throw TypeError('Explicit pose-overlay policy required');
  const overlayAssets = new URL(poseOverlayBaseURL);
  if (overlayAssets.origin !== assets.origin || overlayAssets.username || overlayAssets.password || overlayAssets.search || overlayAssets.hash || !overlayAssets.pathname.endsWith('/roster-room-pose-gaps/')) throw TypeError('Same-origin static pose-overlay package required');
  const remainingAssets = new URL(remainingPoseBaseURL);
  if (remainingAssets.origin !== assets.origin || remainingAssets.username || remainingAssets.password || remainingAssets.search || remainingAssets.hash || !remainingAssets.pathname.endsWith('/roster-room-pose-remaining15/')) throw TypeError('Same-origin static native-matrix package required');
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
  let remaining = null, remainingRecords = {};
  if (remainingPoseOverlay) {
    const [matrixBytes, inputBytes, nativeProofBytes] = await Promise.all([bytesAt('catalogue.json', REMAINING_SHA256, undefined, remainingAssets),
      bytesAt('source/primary-input-scope.json', REMAINING_INPUT_SHA256, undefined, remainingAssets), bytesAt('source/native-math.json', MATH_SHA256, undefined, remainingAssets)]);
    remaining = await createRemainingPoseEvidence({catalogueBytes: matrixBytes, baseCatalogueBytes: intact, inputBytes, nativeProofBytes, crypto});
    remainingRecords = JSON.parse(new TextDecoder().decode(matrixBytes)).records;
  }
  let bodyPacking=null;if(typeof exactBodyPacking!=='boolean')throw TypeError('Explicit exact-cycle body packing policy required');if(exactBodyPacking){const packingAssets=new URL(bodyPackingBaseURL);if(packingAssets.origin!==assets.origin||!packingAssets.pathname.endsWith('/roster-room-body-packing/')||packingAssets.username||packingAssets.password||packingAssets.search||packingAssets.hash)throw TypeError('Same-origin exact body packing package required');bodyPacking=await createExactBodyPackingEvidence({catalogueBytes:bodyPackingCatalogueBytes??await bytesAt('catalogue.json',EXACT_BODY_PACKING_CATALOGUE_SHA256,undefined,packingAssets),crypto});}
  let idleRuntime = null;
  if (typeof animateNativeIdles !== 'boolean') throw TypeError('Explicit original idle animation policy required');
  if (animateNativeIdles) {
    const idleAssets = new URL(nativeIdleBaseURL);
    if (idleAssets.origin !== assets.origin || !idleAssets.pathname.endsWith('/roster-room-animated-idles/') || idleAssets.username || idleAssets.password || idleAssets.search || idleAssets.hash) throw TypeError('Same-origin original idle package required');
    if (!Number.isSafeInteger(nativeIdleMaxBytes) || nativeIdleMaxBytes < 1 || nativeIdleMaxBytes >= maxBytes) throw TypeError('Bounded combined geometry and native idle payload budget required');
    const ownedAssets=new URL(ownedIdleBaseURL),loopAssets=new URL(loopPolicyBaseURL);if(typeof ownedIdleBindings!=='boolean'||typeof allowNativeSourceRepeat!=='boolean'||[ownedAssets,loopAssets].some((u,i)=>u.origin!==assets.origin||!u.pathname.endsWith(i?'/roster-room-loop-playback/':'/roster-room-owned-idle-bindings/')||u.username||u.password||u.search||u.hash))throw TypeError('Same-origin original binding/repeat packages required');const loopCatalogue=allowNativeSourceRepeat?await loadLoopPlaybackCatalogue({resolveAsset:path=>new URL(path.replace(/^assets\/roster-room-loop-playback\//,''),loopAssets).href,expectedSha256:SOURCE_LOOP_POLICY_CATALOGUE_SHA256,fetcher}):undefined;
    const recoveryAssets=new URL(nativeSkinRecoveryBaseURL);if(typeof recoverNativeIdleSkins!=='boolean'||recoveryAssets.origin!==assets.origin||!recoveryAssets.pathname.endsWith('/roster-room-skin-recovery/')||recoveryAssets.username||recoveryAssets.password||recoveryAssets.search||recoveryAssets.hash)throw TypeError('Same-origin original skin recovery package required');
    idleRuntime = await createRosterNativeIdleRuntime({catalogueBytes:nativeIdleCatalogueBytes ?? await bytesAt('catalogue.json', NATIVE_IDLE_CATALOGUE_SHA256, undefined, idleAssets),crypto,fetcher,
      recoveryCatalogueBytes:recoverNativeIdleSkins?(nativeSkinRecoveryCatalogueBytes??await bytesAt('catalogue.json',NATIVE_SKIN_RECOVERY_CATALOGUE_SHA256,undefined,recoveryAssets)):undefined,resolveRecoveryAsset:path=>new URL(path.replace(/^assets\/roster-room-skin-recovery\//,''),recoveryAssets).href,ownedCatalogueBytes:ownedIdleBindings?(ownedIdleCatalogueBytes??await bytesAt('catalogue.json',OWNED_IDLE_BINDINGS_CATALOGUE_SHA256,undefined,ownedAssets)):undefined,resolveOwnedAsset:path=>new URL(path.replace(/^assets\/roster-room-owned-idle-bindings\//,''),ownedAssets).href,allowNativeSourceRepeat,loopCatalogue,maxBytes:nativeIdleMaxBytes,allowLoopSeams:allowNativeIdleLoopSeams,deferLiveSkeletonUpdates,resolveAsset:path=>new URL(path.replace(/^assets\/roster-room-animated-idles\//,''),idleAssets).href});
  }
  let dead = false;const applied = new Map();
  function rowFor(record) {return evidence.receiptFor({definition: record.definition, modelKey: record.modelKey, modelSha256: record.modelSha256});}
  function overlayFor(record) {return overlayDefinitions.has(record.definition) ? overlay.receiptFor({definition: record.definition, modelKey: record.modelKey, modelSha256: record.modelSha256, legacyPoseSha256: record.poseSha256}) : null;}
  function remainingScope(record) {return {definition: record.definition, modelKey: record.modelKey, modelSha256: record.modelSha256,
    legacyPoseSha256: record.poseSha256, sourceTime: remainingRecords[record.definition]?.sourceTime, sourcePoseReceiptSha256: rowFor(record).poseEvidence.sha256};}
  function remainingFor(record) {return remainingRecords[record.definition] ? remaining.receiptFor(remainingScope(record)) : null;}
  function poseAdmissionFor(record) {
    let row;try {row = rowFor(record);} catch {return {reason: 'native-source-exact-model-receipt-unavailable'};}
    let replacement;try {replacement = remainingFor(record) || overlayFor(record);} catch {return {reason: 'native-overlay-source-substitution'};}
    if (replacement) return true;
    const p = row.poseEvidence;
    if (record.poseSha256 !== row.primaryPoseSha256) return {reason: 'native-source-legacy-pose-fingerprint-mismatch'};
    if (!p.ownControllerOrigin) return {reason: 'native-source-own-controller-idle-unavailable'};
    if (!p.sourceZeroAvailable || !p.nativeSingleStateEvaluation) return {reason: 'native-source-exact-pose-sample-unavailable'};
    if (!p.completeDirectBindings) return {reason: 'native-source-direct-bindings-unresolved'};
    return true;
  }
  async function sourcePoseFor({entry, record, gltf, data, normalizationRoot, signal}) {
    const scoped = {...record, definition: entry.definition}, row = rowFor(scoped), nativeMatrix = remainingFor(scoped), replacement = nativeMatrix ? null : overlayFor(scoped);
    const receipt = nativeMatrix || replacement || row.poseEvidence;
    const bytes = await bytesAt(receipt.file, receipt.sha256, signal, nativeMatrix ? remainingAssets : replacement ? overlayAssets : assets);
    if (dead || signal?.aborted) fail('load-cancelled');
    const pose = nativeMatrix ? await remaining.decodePose(remainingScope(scoped), bytes)
      : replacement ? await overlay.decodePose({definition: entry.definition, modelKey: row.modelKey, modelSha256: row.modelSha256, legacyPoseSha256: row.primaryPoseSha256}, bytes) : JSON.parse(new TextDecoder().decode(bytes));
    let audit;
    if (nativeMatrix) {
      if (pose.priorSourcePoseFile !== 'assets/roster-room-source-evidence/' + row.poseEvidence.file) fail('native-matrix-prior-source-path-mismatch');
      const priorBytes = await bytesAt(row.poseEvidence.file, nativeMatrix.sourcePoseReceiptSha256, signal);
      const prior = JSON.parse(new TextDecoder().decode(priorBytes));
      audit = restoreNativeMatrixRosterPose({gltf, basis: row, pose, prior, evidence: remaining, scope: remainingScope(scoped)});
    } else audit = replacement ? restoreRosterPoseOverlay({gltf, basis: row, pose}) : restoreOriginalRosterPose({gltf, row, pose, normalizationRoot});
    const resizedTextures = resizeOverviewTextures(gltf.scene, maxTextureSize);
    applied.set(entry.definition, {definition: entry.definition, modelKey: row.modelKey, modelSha256: row.modelSha256, sourcePoseReceiptSha256: receipt.sha256,
      poseTime: pose.sourceTime, sourceClipSha256: pose.clipTreeSha256, ...audit, resizedTextures,
      soleMethod: row.anatomy.soleMethod, headMethod: row.anatomy.headMethod});
    return {verified: true, applied: true, modelSha256: row.modelSha256, legacyPoseSha256: row.primaryPoseSha256,
      sha256: receipt.sha256, time: pose.sourceTime, clipStart: replacement ? pose.clipStart : 0, clipStop: replacement ? pose.clipStop : data.duration,
      ...(nativeMatrix ? {presentationTime: pose.presentationHoldTime, staticRendererLimitations: pose.staticRendererLimitations} : replacement ? {presentationTime: pose.presentationTime} : {}),
      ...(nativeMatrix && pose.staticRendererLimitations.length ? {renderingNote: 'Helmet retains its source reference pose.'} : {}),
      source: /homescr|detail/i.test(pose.clipName) ? 'native-home' : 'native-standing', name: pose.clipName,
      binding: nativeMatrix ? 'original-native-local-matrix-source' : replacement ? 'original-source-exact-transform-overlay' : 'original-source-posed-restored-weighted-skin',
      sourceRef: (nativeMatrix ? 'roster-room-pose-remaining15/' : replacement ? 'roster-room-pose-gaps/' : 'roster-room-source-evidence/') + receipt.file,
      anatomicalPolicy: {soleMethod: row.anatomy.soleMethod, headMethod: row.anatomy.headMethod},
      qualifications: nativeMatrix ? 'Exact native local-matrix source photo; body/default fingers; no full Animator/finger/world-chain parity' :
        (replacement ? pose.nativeEvaluation.humanoid : pose.legacyHumanoid) ? 'Native source body/default fingers and complete generic channels at proven sample; no full graph/finger/loop parity' : 'Original complete native direct channels at proven sample; no live graph/loop parity'};
  }
  const provider = createNativeRosterModelProvider({catalogue, bindings, manifest, baseURL, loader, fetcher, crypto, maxTemplates, prepareGltf,maxBytes: animateNativeIdles ? maxBytes-nativeIdleMaxBytes : maxBytes, referenceBodyPacking:referenceBodyPacking||exactBodyPacking,
    animatedPoseAdmissionFor: idleRuntime ? record=>idleRuntime.admissionFor(record) : undefined,
    animatedPoseFor: idleRuntime ? async context=>{const basis=rowFor({...context.record,definition:context.entry.definition}),candidate=await idleRuntime.prepare({...context,basis});if(candidate.available===true)try{candidate.resizedTextures=resizeOverviewTextures(context.gltf.scene,maxTextureSize);if(bodyPacking)candidate.packingBounds=await bodyPacking.forCycle({record:{...context.record,definition:context.entry.definition},pose:candidate.nativePose,basis,source:candidate.packingSource,envelope:candidate.envelope});}catch(error){candidate.release();throw error;}return candidate;} : undefined,
    referenceFor: evidence.referenceFor, semanticFor: evidence.semanticFor, poseAdmissionFor, sourcePoseFor,
    poseIdentityFor(record) {return remainingFor(record)?.sha256 || overlayFor(record)?.sha256 || rowFor(record).poseEvidence.sha256;}});
  return Object.freeze({...provider, diagnostics:()=>({...provider.diagnostics(),...(idleRuntime?{idlePayload:idleRuntime.diagnostics(),totalBudgetBytes:maxBytes,estimatedCombinedBytes:provider.diagnostics().retainedBytes+idleRuntime.diagnostics().bytes}: {})}),nativeIdleCoverage:()=>idleRuntime?.coverage()||[], basis: ROSTER_STAGE_BASIS,
    revision: (idleRuntime ? 'native-idle-v1:' : 'native-photo-v4:') + (idleRuntime ? NATIVE_IDLE_CATALOGUE_SHA256 + ':' : '') + (remaining ? REMAINING_SHA256 : 'no-matrix') + ':' + (overlay ? POSE_OVERLAY_SHA256 : 'base4958') + ':texture' + maxTextureSize + (referenceBodyPacking?':reference-body-packing-v1':'')+(exactBodyPacking?':exact-body-x:'+EXACT_BODY_PACKING_CATALOGUE_SHA256:'')+(idleRuntime&&ownedIdleBindings?':owned-binding:'+OWNED_IDLE_BINDINGS_CATALOGUE_SHA256:'')+(idleRuntime&&allowNativeSourceRepeat?':app-source-repeat:'+SOURCE_LOOP_POLICY_CATALOGUE_SHA256:''),
    sourceSummary: {...evidence.summary, poseOverlay: overlay?.coverage || null, remainingPose: remaining?.coverage || null}, sourceReceipt: record => rowFor(record), poseAudit: () => [...applied.values()].map(row => ({...row})),
    destroy() {if (dead) return;dead = true;provider.destroy();idleRuntime?.dispose();applied.clear();remaining?.dispose();overlay?.dispose();evidence.dispose();}});
}
