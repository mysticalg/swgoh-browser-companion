import * as THREE from 'three';
import {restoreWeightedSourceSkin} from './original-skin.js';
const getters = ['getX', 'getY', 'getZ', 'getW'];
const fail = code => {const error = new Error(code);error.code = code;throw error;};
function matrix(values) {
  if (!Array.isArray(values) || values.length !== 16 || !values.every(Number.isFinite)) fail('native-overlay-source-matrix-invalid');
  return new THREE.Matrix4().fromArray(values);
}
function vector(values, width) {return Array.isArray(values) && values.length === width && values.every(Number.isFinite);}

/** Receives only decodePose()-validated immutable overlay data. Replays the
 * exact original hierarchy/GLB node associations, including roots/ancestors,
 * before checking every posed renderer against independent source bounds.
 */
export function restoreRosterPoseOverlay({gltf, basis, pose}) {
  if (!gltf?.parser?.associations || pose?.modelSha256 !== basis.modelSha256 || pose.priorSourceReceiptSha256 !== basis.poseEvidence.sha256
      || pose.sourceBundleSha256 !== basis.sourceBundleSha256 || pose.presentationTime !== 0 || !pose.nativeEvaluation.completeDirectBindings
      || pose.sourceSample.unresolvedDirect.length || pose.geometryProof.maxSourceReplayError > .0001) fail('native-overlay-source-identity-mismatch');
  const hierarchy = new Map(pose.hierarchy.map(n => [n.transformPathId, n])), paths = new Set(pose.hierarchy.map(n => n.path)), props = new Map();
  for (const n of pose.hierarchy) {
    const position = new THREE.Vector3(), quaternion = new THREE.Quaternion(), scale = new THREE.Vector3();matrix(n.localMatrix).decompose(position, quaternion, scale);
    props.set(n.transformPathId, {position, quaternion, scale});
  }
  const ignoredAvatarPaths = [];
  if (pose.nativeEvaluation.humanoid) for (const n of pose.nativeEvaluation.bones) {
    if (!n.transformPathId) {
      if (paths.has(n.path) || [...paths].some(path => path.endsWith('/' + n.path))) fail('native-overlay-unresolved-own-avatar-target');
      ignoredAvatarPaths.push(n.path);continue;
    }
    const property = props.get(n.transformPathId);
    if (!property || !vector(n.position, 3) || !vector(n.quaternion, 4) || !vector(n.scale, 3)) fail('native-overlay-own-avatar-target-invalid');
    // Preserve the exact native output, including small non-unit components.
    // This overlay additionally proves every posed original renderer's bounds;
    // no normalization is fitted. Base records without that proof stay gated.
    if (Math.hypot(...n.quaternion) < 1e-8) fail('native-overlay-source-quaternion-invalid');
    property.position.fromArray(n.position);property.quaternion.fromArray(n.quaternion);property.scale.fromArray(n.scale);
  }
  const weighted = new Set(pose.weightedAncestorTransformIds), avatarIds = new Set(pose.avatarSkeletonIds), crcs = new Set(pose.hierarchy.map(n => n.pathCrc));
  for (const n of pose.sourceSample.unboundDirect) {
    if (n.status !== 'unbound-original-channel' || n.affectsExportedSkin !== false || n.transformPathId !== null || crcs.has(n.pathCrc) || avatarIds.has(n.pathCrc)) fail('native-overlay-nonbinding-proof-invalid');
  }
  for (const component of pose.sourceSample.otherBindings || []) {
    if (component.status !== 'unbound-original-component' || component.sourcePath !== null || component.affectsExportedSkin !== false
        || crcs.has(component.binding.path) || avatarIds.has(component.binding.path)) fail('native-overlay-component-target-unproved');
  }
  for (const n of pose.sourceSample.direct) {
    const property = props.get(n.transformPathId), source = hierarchy.get(n.transformPathId);
    if (!property || !source || n.status !== 'bound' || n.affectsExportedSkin !== weighted.has(n.transformPathId)) fail('native-overlay-bound-target-invalid');
    if (n.property === 'euler') {
      const conversion = n.nativeEulerConversion;
      if (!conversion || conversion.icallRva !== '0xB37D0' || !vector(conversion.quaternion, 4)) fail('native-source-euler-order-proof-unavailable');
      property.quaternion.fromArray(conversion.quaternion);
    } else {
      if (!['position', 'quaternion', 'scale'].includes(n.property) || !vector(n.value, n.property === 'quaternion' ? 4 : 3)) fail('native-overlay-source-channel-invalid');
      if (n.property === 'quaternion' && Math.hypot(...n.value) < 1e-8) fail('native-overlay-source-quaternion-invalid');
      property[n.property].fromArray(n.value);
    }
  }
  const N = matrix(basis.exportNormalizationMatrix), M = matrix(basis.nativeRootWorldMatrix), C = matrix(basis.modelToNativeMatrix);
  const normalizationPrefix = N.clone().multiply(M.clone().invert()), bindings = new Map(pose.exportNodeBindings.map(b => [b.nodeIndex, b])), nodes = new Map();
  for (const [object, association] of gltf.parser.associations) if (association.nodes !== undefined) nodes.set(association.nodes, object);
  for (const binding of pose.exportNodeBindings) {
    const object = nodes.get(binding.nodeIndex), property = props.get(binding.transformPathId), source = hierarchy.get(binding.transformPathId);
    if (!object || !property || !source || object.userData.nativeBoneName !== binding.bone) fail('native-overlay-exact-node-association-missing');
    object.matrix.compose(property.position, property.quaternion, property.scale);
    if (!props.has(source.parentTransformPathId)) object.matrix.premultiply(normalizationPrefix);
    object.matrixAutoUpdate = false;
  }
  const rendererProofs = new Map(pose.geometryProof.renderers.map(r => [r.gltfNodeIndex, r]));
  if (rendererProofs.size !== pose.geometryProof.renderers.length) fail('native-overlay-renderer-proof-ambiguous');
  const meshes = [];gltf.scene.traverse(object => {if (object.isMesh) meshes.push(object);});let restoredVertices = 0, rigidAttachmentVertices = 0, maxRoundTripError = 0;
  function nodeIndex(object) {for (; object; object = object.parent) {const index = gltf.parser.associations.get(object)?.nodes;if (index !== undefined) return index;}return null;}
  for (const mesh of meshes) {
    const proof = rendererProofs.get(nodeIndex(mesh));
    if (!proof || proof.vertices !== mesh.geometry?.attributes.position?.count || proof.maxSourceReplayError > .0001 || !mesh.isSkinnedMesh) fail('native-overlay-renderer-source-proof-missing');
    if (proof.originalSkinInputIndex !== null) {
      const input = pose.originalSkinInputs[proof.originalSkinInputIndex];
      if (!input || input.rendererPathId !== proof.sourceRendererPathId) fail('native-overlay-original-skin-source-substitution');
      const palette = mesh.skeleton.bones.map(bone => {
        const binding = bindings.get(nodeIndex(bone));
        const matches = input.bones.filter(b => b.transformPathId === binding?.transformPathId);
        if (matches.length > 1) fail('native-overlay-exact-skin-palette-ambiguous');return matches[0] || null;
      });
      const result = restoreWeightedSourceSkin({mesh, input, normalization: N, palette, sourceProofMaxError: proof.maxSourceReplayError});
      restoredVertices += result.restoredVertices;maxRoundTripError = Math.max(maxRoundTripError, result.maxRoundTripError);
    } else {
      const rigid = pose.rigidAttachments[proof.rigidAttachmentIndex], joints = mesh.geometry.attributes.skinIndex, weights = mesh.geometry.attributes.skinWeight;
      if (!rigid || rigid.rendererPathId !== proof.sourceRendererPathId || !joints || !weights) fail('native-overlay-rigid-source-substitution');
      for (let i = 0; i < weights.count; i++) {
        const positive = [];for (let k = 0; k < 4; k++) if (weights[getters[k]](i) > 0) positive.push([joints[getters[k]](i), weights[getters[k]](i)]);
        const own = positive.length === 1 ? bindings.get(nodeIndex(mesh.skeleton.bones[positive[0][0]])) : null;
        if (positive.length !== 1 || positive[0][1] !== 1 || own?.transformPathId !== rigid.transformPathId) fail('native-overlay-rigid-weighted-target-mismatch');
      }
      rigidAttachmentVertices += weights.count;
    }
  }
  gltf.scene.updateMatrixWorld(true);let maxSourceBoundsError = 0;const point = new THREE.Vector3();
  for (const mesh of meshes) {
    const proof = rendererProofs.get(nodeIndex(mesh)), box = new THREE.Box3();mesh.skeleton.update();
    for (let i = 0; i < mesh.geometry.attributes.position.count; i++) {mesh.getVertexPosition(i, point);point.applyMatrix4(mesh.matrixWorld).applyMatrix4(C);box.expandByPoint(point);}
    for (let axis = 0; axis < 3; axis++) maxSourceBoundsError = Math.max(maxSourceBoundsError, Math.abs(box.min.getComponent(axis) - proof.bounds.min[axis]), Math.abs(box.max.getComponent(axis) - proof.bounds.max[axis]));
  }
  if (maxSourceBoundsError > .00002) fail('native-overlay-original-source-bounds-mismatch');
  return {restoredVertices, rigidAttachmentVertices, maxRoundTripError, maxSourceBoundsError, ignoredUnexported: ignoredAvatarPaths,
    ownBoundChannels: pose.sourceSample.direct.length, provedUnboundChannels: pose.sourceSample.unboundDirect.length, sourceTime: pose.sourceTime, presentationTime: pose.presentationTime};
}
