import * as THREE from 'three';
const HASH = /^[a-f0-9]{64}$/, getters = ['getX', 'getY', 'getZ', 'getW'];
const fail = code => {const error = new Error(code);error.code = code;throw error;};
function matrix(values) {
  if (!Array.isArray(values) || values.length !== 16 || !values.every(Number.isFinite)) fail('native-source-matrix-invalid');
  const value = new THREE.Matrix4().fromArray(values);if (Math.abs(value.determinant()) < 1e-12) fail('native-source-matrix-singular');return value;
}
/** Shared per-vertex inverse of the original positive weighted reference bind.
 * Caller proves exact model/renderer/palette identity and supplies the scoped
 * independently measured original-source recovery/replay error. No pose fit.
 */
export function restoreWeightedSourceSkin({mesh, input, normalization, palette, sourceProofMaxError}) {
  if (!mesh?.isSkinnedMesh || !HASH.test(input?.originalPositionsSha256 || '') || !Array.isArray(palette) || palette.length !== mesh.skeleton.bones.length
      || !Number.isFinite(sourceProofMaxError) || sourceProofMaxError > .0001 || sourceProofMaxError < 0) fail('native-source-original-skin-recovery-unproved');
  const N = normalization, Ni = N.clone().invert(), kernels = palette.map(b => b ? matrix(b.referenceActorMatrix).multiply(matrix(b.originalBindMatrix)) : null);
  const originalGeometry = mesh.geometry;mesh.geometry = originalGeometry.clone();originalGeometry.dispose();
  const position = mesh.geometry.attributes.position, weights = mesh.geometry.attributes.skinWeight, joints = mesh.geometry.attributes.skinIndex;
  if (!weights || !joints || weights.count !== position.count || joints.count !== position.count) fail('native-source-positive-skin-weights-unavailable');
  const sum = new THREE.Matrix4(), forward = new THREE.Matrix4(), point = new THREE.Vector3(), reference = new THREE.Vector3(), roundTrip = new THREE.Vector3();let maxRoundTripError = 0;
  for (let i = 0; i < position.count; i++) {
    sum.elements.fill(0);let totalWeight = 0;
    for (let k = 0; k < 4; k++) {
      const weight = weights[getters[k]](i), joint = joints[getters[k]](i);
      if (!Number.isFinite(weight) || weight < 0 || !Number.isInteger(joint)) fail('native-source-positive-skin-weight-invalid');
      if (!weight) continue;if (!kernels[joint]) fail('native-source-positive-skin-palette-mismatch');
      totalWeight += weight;for (let n = 0; n < 16; n++) sum.elements[n] += kernels[joint].elements[n] * weight;
    }
    if (Math.abs(totalWeight - 1) > .001 || Math.abs(sum.determinant()) < 1e-10) fail('native-source-weighted-bind-singular');
    point.fromBufferAttribute(position, i).applyMatrix4(Ni);reference.copy(point);forward.copy(sum);
    point.applyMatrix4(sum.invert());roundTrip.copy(point).applyMatrix4(forward);maxRoundTripError = Math.max(maxRoundTripError, reference.distanceTo(roundTrip));
    point.applyMatrix4(N);position.setXYZ(i, point.x, point.y, point.z);
  }
  if (maxRoundTripError > .0001) fail('native-source-original-skin-roundtrip-mismatch');
  position.needsUpdate = true;mesh.skeleton.boneInverses = palette.map((b, i) => b ? matrix(b.originalBindMatrix).multiply(Ni) : mesh.skeleton.boneInverses[i].clone());
  return {restoredVertices: position.count, maxRoundTripError};
}
