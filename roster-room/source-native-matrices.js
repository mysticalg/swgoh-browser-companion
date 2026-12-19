import * as THREE from 'three';
import {restoreWeightedSourceSkin} from './original-skin.js';
const get = ['getX', 'getY', 'getZ', 'getW'];
const fail = code => {const error = new Error(code);error.code = code;throw error;};
const matrix = values => {
  if (!Array.isArray(values) || values.length !== 16 || !values.every(Number.isFinite)) fail('native-local-matrix-invalid');
  return new THREE.Matrix4().fromArray(values);
};
const difference = (a, b) => Math.max(...a.map((value, i) => Math.abs(value - b[i])));

/** Exact native source-local columns are copied unchanged. No decomposition,
 * generic TRS, JS quaternion normalization or name-based skeletal targeting.
 * Caller supplies only decodePose()-trusted data and its pinned prior skin.
 */
export function restoreNativeMatrixRosterPose({gltf, basis, pose, prior, evidence, scope}) {
  if (!gltf?.parser?.associations || pose.modelSha256 !== basis.modelSha256 || pose.sourcePoseReceiptSha256 !== basis.poseEvidence.sha256
      || prior.modelSha256 !== basis.modelSha256 || prior.poseSha256 !== basis.primaryPoseSha256 || pose.sourceBundleSha256 !== basis.sourceBundleSha256
      || pose.presentationHoldTime !== 0 || pose.geometryProof.maxOriginalSourceReplayError > .0001) fail('native-matrix-source-identity-mismatch');
  const N = matrix(basis.exportNormalizationMatrix), M = matrix(basis.nativeRootWorldMatrix), C = matrix(basis.modelToNativeMatrix);
  const prefix = N.clone().multiply(M.clone().invert()), hierarchy = new Map(pose.hierarchy.map(n => [n.transformPathId, n]));
  const bindings = new Map(pose.exportNodeBindings.map(b => [b.nodeIndex, b])), nodes = new Map();
  for (const [object, association] of gltf.parser.associations) if (association.nodes !== undefined) nodes.set(association.nodes, object);
  let appliedMatrices = 0;
  for (const local of pose.localMatrices) {
    const input = {position: local.rawPosition, quaternion: local.rawQuaternion, scale: local.rawScale,
      ...(local.sourceEuler ? {eulerDegrees: local.sourceEuler.degrees, rotationOrder: 4, units: 'degrees'} : {})};
    const columns = evidence.matrixFor(scope, pose, local.transformPathId, input), source = hierarchy.get(local.transformPathId);
    if (!source || columns !== local.nativeLocalMatrix) fail('native-local-matrix-source-slot-invalid');
    for (const binding of evidence.boneTargetsFor(scope, pose, local.transformPathId)) {
      const object = nodes.get(binding.nodeIndex);
      if (!object || object.userData.nativeBoneName !== binding.bone) fail('native-matrix-exact-bone-association-missing');
      object.matrix.fromArray(columns);
      if (!hierarchy.has(source.parentTransformPathId)) object.matrix.premultiply(prefix);
      object.matrixAutoUpdate = false;appliedMatrices++;
    }
  }
  function nodeIndex(object) {for (; object; object = object.parent) {const index = gltf.parser.associations.get(object)?.nodes;if (index !== undefined) return index;}return null;}
  const proofs = new Map(pose.geometryProof.renderers.map(r => [r.gltfNodeIndex, r]));
  const roles = new Map(pose.rendererBindings.map(r => [r.gltfNodeIndex, r]));
  if (proofs.size !== pose.geometryProof.renderers.length || roles.size !== pose.rendererBindings.length) fail('native-matrix-renderer-association-ambiguous');
  const meshes = [];gltf.scene.traverse(node => {if (node.isMesh) meshes.push(node);});let restoredVertices = 0, rigidAttachmentVertices = 0, staticReferenceVertices = 0, maxRoundTripError = 0;
  for (const mesh of meshes) {
    const index = nodeIndex(mesh), proof = proofs.get(index), role = roles.get(index);
    if (!proof || !role || proof.renderer !== role.renderer || proof.vertices !== mesh.geometry?.attributes.position?.count || proof.maxOriginalSourceReplayError > .0001) fail('native-matrix-renderer-source-proof-missing');
    if (proof.kind === 'original-weighted-source-bind') {
      if (!mesh.isSkinnedMesh || role.kind !== 'original-skinned') fail('native-matrix-original-skin-kind-mismatch');
      const matches = prior.originalSkinInputs.filter(s => s.renderer === proof.renderer);
      if (matches.length !== 1) fail('native-matrix-original-skin-input-ambiguous');
      const input = matches[0], palette = mesh.skeleton.bones.map(bone => {
        const binding = bindings.get(nodeIndex(bone)), original = hierarchy.get(binding?.transformPathId);
        if (!original) return null;
        const options = input.bones.filter(b => b.name === bone.userData.nativeBoneName && difference(b.referenceActorMatrix, original.referenceActorMatrix) < 1e-6);
        if (options.length > 1) fail('native-matrix-original-reference-palette-ambiguous');
        return options[0] || null;
      });
      const restored = restoreWeightedSourceSkin({mesh, input, normalization: N, palette, sourceProofMaxError: proof.maxOriginalSourceReplayError});
      restoredVertices += restored.restoredVertices;maxRoundTripError = Math.max(maxRoundTripError, restored.maxRoundTripError);
    } else if (proof.kind === 'original-rigid-attachment') {
      if (!mesh.isSkinnedMesh || role.kind !== 'original-rigid-attachment') fail('native-matrix-rigid-kind-mismatch');
      const weights = mesh.geometry.attributes.skinWeight, joints = mesh.geometry.attributes.skinIndex;
      if (!weights || !joints) fail('native-matrix-rigid-weights-unavailable');
      for (let i = 0; i < weights.count; i++) {
        const positive = [];for (let k = 0; k < 4; k++) if (weights[get[k]](i) > 0) positive.push([joints[get[k]](i), weights[get[k]](i)]);
        const binding = positive.length === 1 ? bindings.get(nodeIndex(mesh.skeleton.bones[positive[0][0]])) : null;
        const candidates = pose.rigidAttachments.filter(r => r.transformPathId === binding?.transformPathId);
        if (positive.length !== 1 || positive[0][1] !== 1 || candidates.length !== 1 || candidates[0].renderer !== proof.renderer) fail('native-matrix-exact-rigid-source-mismatch');
      }
      rigidAttachmentVertices += weights.count;
    } else {
      const qualification = pose.staticRendererLimitations.find(q => q.gltfNodeIndex === index && q.renderer === proof.renderer);
      if (role.kind !== 'static-pinned-export' || !qualification || mesh.isSkinnedMesh || mesh.geometry.attributes.skinWeight || mesh.geometry.attributes.skinIndex
          || proof.kind !== 'static-reference-only; no skin/weights certified') fail('native-matrix-static-photo-qualification-missing');
      // Preserve the exact captured static part. No invented weights, dynamic
      // attachment or generic body retarget; the receipt explicitly limits it.
      staticReferenceVertices += proof.vertices;
    }
  }
  gltf.scene.updateMatrixWorld(true);let maxSourceBoundsError = 0;const point = new THREE.Vector3();
  for (const mesh of meshes) {
    mesh.skeleton?.update();const proof = proofs.get(nodeIndex(mesh)), box = new THREE.Box3();
    for (let i = 0; i < mesh.geometry.attributes.position.count; i++) {mesh.getVertexPosition(i, point);point.applyMatrix4(mesh.matrixWorld).applyMatrix4(C);box.expandByPoint(point);}
    for (let axis = 0; axis < 3; axis++) maxSourceBoundsError = Math.max(maxSourceBoundsError, Math.abs(box.min.getComponent(axis) - proof.bounds.min[axis]), Math.abs(box.max.getComponent(axis) - proof.bounds.max[axis]));
  }
  if (maxSourceBoundsError > .00002) fail('native-matrix-original-source-bounds-mismatch');
  return {restoredVertices, rigidAttachmentVertices, staticReferenceVertices, maxRoundTripError, maxSourceBoundsError,
    nativeLocalMatrices: pose.localMatrices.length, appliedMatrices, sourceTime: pose.sourceTime, presentationTime: pose.presentationHoldTime,
    staticRendererLimitations: pose.staticRendererLimitations.map(q => ({...q})), nativeLimits: pose.nativeLimits};
}
