// Positive OUTER presentation conversion only. Never normalizes/edits a rig.
const EPSILON = 1e-5;
const HASH = /^[a-f0-9]{64}$/;
const BODY = /^[A-Za-z0-9_]{1,200}$/;
const MARKER = Symbol('verified-native-scale-contract');
const finite = value => typeof value === 'number' && Number.isFinite(value);
const text = value => typeof value === 'string' && value.length > 0 && value.length <= 1024 && !/[\x00-\x1f\x7f]/.test(value);
const close = (left, right, tolerance = EPSILON) => Math.abs(left - right) <= tolerance * Math.max(Number.MIN_VALUE, Math.abs(left), Math.abs(right));
const freeze = value => Object.freeze(value);

function vector(value, label = 'vector') {
  const result = Array.isArray(value) || ArrayBuffer.isView(value) ? Array.from(value) : value && [value.x, value.y, value.z];
  if (!result || result.length !== 3 || !result.every(finite)) throw new TypeError(`Finite ${label} required`);
  return result;
}
function length(value) {
  if (!finite(value) || value < 0) throw new TypeError('Finite nonnegative distance/tolerance/speed required');
  return value;
}
function scaled(value, factor, signed = false) {
  if (!signed) length(value);
  const result = value * factor;
  if (!finite(value) || !finite(result)) throw new TypeError('Non-finite unit conversion');
  return result;
}
function uniformScale(value, {allowReflection = false, reflection} = {}) {
  const signed = typeof value === 'number' ? [value, value, value] : vector(value, 'scale');
  const magnitudes = signed.map(Math.abs);
  if (magnitudes.some(v => !finite(v) || v <= 0) || !close(magnitudes[0], magnitudes[1]) || !close(magnitudes[1], magnitudes[2])) throw new TypeError('Measured nonzero uniform scale required');
  const negative = signed.map((v, index) => v < 0 ? index : -1).filter(index => index >= 0);
  if (negative.length) {
    const axis = ['x', 'y', 'z'][negative[0]];
    if (!allowReflection || negative.length !== 1 || reflection?.verified !== true || reflection.axis !== axis || reflection.policy !== 'preserve-inner-export' || !text(reflection.sourceRef)) throw new TypeError('Reflected source requires exact preserved-handedness evidence');
  } else if (reflection !== undefined && reflection !== null) throw new TypeError('Reflection receipt conflicts with positive source scale');
  return {signed, magnitude: magnitudes[1], determinantSign: negative.length ? -1 : 1,
    reflectionAxis: negative.length ? ['x', 'y', 'z'][negative[0]] : null};
}
function matrix(value) {
  const supplied = value?.elements ?? value;
  if (!Array.isArray(supplied) && !ArrayBuffer.isView(supplied)) throw new TypeError('Measured column-major affine matrix required');
  const result = Array.from(supplied);
  if (result.length !== 16 || !result.every(finite) || Math.abs(result[3]) > EPSILON || Math.abs(result[7]) > EPSILON || Math.abs(result[11]) > EPSILON || !close(result[15], 1)) throw new TypeError('Finite affine matrix required');
  return result;
}
function matrixScale(value, {allowReflection = false} = {}) {
  const e = matrix(value), columns = [[e[0], e[1], e[2]], [e[4], e[5], e[6]], [e[8], e[9], e[10]]];
  const dot = (a, b) => a.reduce((sum, v, index) => sum + v * b[index], 0);
  const scales = columns.map(column => Math.hypot(...column));
  if (scales.some(v => !finite(v) || v <= 0) || !close(scales[0], scales[1]) || !close(scales[1], scales[2])) throw new TypeError('Nonuniform/degenerate matrix is unsupported');
  for (const [a, b] of [[0, 1], [0, 2], [1, 2]]) if (Math.abs(dot(columns[a], columns[b])) > EPSILON * scales[a] * scales[b]) throw new TypeError('Sheared matrix is unsupported');
  const [x, y, z] = columns;
  const determinant = x[0] * (y[1] * z[2] - y[2] * z[1]) - y[0] * (x[1] * z[2] - x[2] * z[1]) + z[0] * (x[1] * y[2] - x[2] * y[1]);
  if (!finite(determinant) || determinant === 0 || determinant < 0 && !allowReflection) throw new TypeError('Ambiguous/reflected placement or reference matrix');
  return {elements: e, magnitude: scales[1], determinantSign: determinant < 0 ? -1 : 1};
}
function referenceScale(scale, measuredMatrix, label) {
  if (scale === undefined && measuredMatrix === undefined) throw new TypeError(`Verified ${label} transform required`);
  const scalar = scale === undefined ? null : uniformScale(scale).magnitude;
  const observed = measuredMatrix === undefined ? null : matrixScale(measuredMatrix).magnitude;
  if (scalar !== null && observed !== null && !close(scalar, observed)) throw new TypeError(`Conflicting ${label} evidence`);
  return observed ?? scalar;
}
function checkedContract(contract) {
  if (!contract || contract[MARKER] !== true) throw new TypeError('Constructed native scale contract required');
  return contract;
}

/** All evidence is supplied by the exact-byte loader/audit owner. No species or
 * universal-height default exists. Reference scope must bind the exact model.
 */
export function createNativeScaleContract({source, reference} = {}) {
  if (source?.verified !== true || source.normalized !== true || typeof source.definition !== 'string' || !BODY.test(source.definition) || !text(source.modelKey) || typeof source.modelSha256 !== 'string' || !HASH.test(source.modelSha256) || !text(source.nodeName) || !text(source.sourceRef)) throw new TypeError('Verified normalized added-model identity/evidence required');
  if (source.role === 'native-room-npc') throw new TypeError('Original native room NPCs retain their existing authored matrix');
  const root = uniformScale(source.scale, {allowReflection: true, reflection: source.reflection});
  if (source.matrix !== undefined) {
    const observed = matrixScale(source.matrix, {allowReflection: root.determinantSign < 0});
    if (!close(observed.magnitude, root.magnitude) || observed.determinantSign !== root.determinantSign) throw new TypeError('Export-root matrix/scale evidence mismatch');
  }
  if (reference?.verified !== true || reference.unitBasisVerified !== true || reference.forDefinition !== source.definition || reference.forModelSha256 !== source.modelSha256 || !text(reference.nativeActorId) || !text(reference.sourceRef)) throw new TypeError('Exact model-scoped native actor/room unit-basis reference required');
  const actorScale = referenceScale(reference.nativeActorScale, reference.nativeActorMatrix, 'native actor');
  const roomScale = referenceScale(reference.roomScale, reference.roomMatrix, 'room');
  const nativeWorldScale = actorScale * roomScale, outerScale = nativeWorldScale / root.magnitude;
  if (!finite(nativeWorldScale) || nativeWorldScale <= 0 || !finite(outerScale) || outerScale <= 0) throw new TypeError('Unusable measured native conversion');
  const metadata = freeze({version: 1, definition: source.definition, modelKey: source.modelKey,
    modelSha256: source.modelSha256, normalizationNodeName: source.nodeName,
    exportRootScale: freeze([...root.signed]), normalizationScale: root.magnitude,
    sourceDeterminantSign: root.determinantSign, sourceReflectionAxis: root.reflectionAxis,
    nativeActorId: reference.nativeActorId, nativeActorScale: actorScale, roomScale, nativeWorldScale,
    outerScale, outerScaleVector: freeze([outerScale, outerScale, outerScale]),
    sourceRef: source.sourceRef, referenceRef: reference.sourceRef});
  const multiply = factor => value => scaled(value, factor);
  const mapContact = (value, factor) => {
    if (!value || typeof value !== 'object' || Array.isArray(value) || !Object.keys(value).length || Object.keys(value).some(key => !['soleTolerance', 'maxCorrection', 'penetrationTolerance'].includes(key))) throw new TypeError('Local contact tolerances only; scene floorY is already world-space');
    return freeze(Object.fromEntries(Object.entries(value).map(([key, amount]) => [key, scaled(amount, factor)])));
  };
  const mapFootprint = (value, factor) => {
    if (!value || typeof value !== 'object' || Array.isArray(value) || Object.keys(value).some(key => !['radius', 'minX', 'maxX', 'minZ', 'maxZ'].includes(key))) throw new TypeError('Measured inclusive swept footprint required');
    const result = {radius: scaled(value.radius, factor)}, bounds = ['minX', 'maxX', 'minZ', 'maxZ'];
    if (bounds.some(key => key in value)) {
      if (!bounds.every(key => finite(value[key])) || value.minX > value.maxX || value.minZ > value.maxZ) throw new TypeError('Complete finite footprint bounds required');
      for (const key of bounds) result[key] = scaled(value[key], factor, true);
    }
    return freeze(result);
  };
  const point = (value, placement, inverse) => {
    const [x, y, z] = vector(value), {elements: e, worldScale} = assertNativeScalePlacement(placement, result);
    if (!inverse) return freeze(vector([e[0] * x + e[4] * y + e[8] * z + e[12], e[1] * x + e[5] * y + e[9] * z + e[13], e[2] * x + e[6] * y + e[10] * z + e[14]], 'converted point'));
    const delta = [x - e[12], y - e[13], z - e[14]], squared = worldScale * worldScale;
    return freeze(vector([(delta[0] * e[0] + delta[1] * e[1] + delta[2] * e[2]) / squared,
      (delta[0] * e[4] + delta[1] * e[5] + delta[2] * e[6]) / squared,
      (delta[0] * e[8] + delta[1] * e[9] + delta[2] * e[10]) / squared], 'converted point'));
  };
  const result = {...metadata, metadata, [MARKER]: true,
    toWorldLength: multiply(outerScale), toLocalLength: multiply(1 / outerScale),
    toWorldSpeed: multiply(outerScale), toLocalSpeed: multiply(1 / outerScale),
    toNativeLength: multiply(1 / root.magnitude), nativeToWorldLength: multiply(nativeWorldScale),
    toWorldContact: value => mapContact(value, outerScale), toLocalContact: value => mapContact(value, 1 / outerScale),
    toWorldFootprint: value => mapFootprint(value, outerScale), toLocalFootprint: value => mapFootprint(value, 1 / outerScale),
    toWorldPoint: (value, placement) => point(value, placement, false), toLocalPoint: (value, placement) => point(value, placement, true)};
  return freeze(result);
}

/** Read-only exact normalization-root assertion after the loader checked bytes.
 * Pass the actual root node, not a bounds-derived replacement or another rig.
 */
export function assertNativeSourceNormalization(node, contract, {modelSha256} = {}) {
  checkedContract(contract);
  if (!node || node.name !== contract.normalizationNodeName || modelSha256 !== contract.modelSha256) throw new TypeError('Loaded model/root fingerprint mismatch');
  if (node.matrixAutoUpdate === false) {
    const observed = matrixScale(node.matrix, {allowReflection: contract.sourceDeterminantSign < 0});
    if (!close(observed.magnitude, contract.normalizationScale) || observed.determinantSign !== contract.sourceDeterminantSign) throw new TypeError('Loaded source matrix normalization mismatch');
  } else {
    const actual = vector(node.scale, 'loaded export scale');
    if (actual.some((value, index) => !close(value, contract.exportRootScale[index]))) throw new TypeError('Loaded source normalization changed');
  }
  return freeze({ok: true, modelSha256, nodeName: node.name, normalizationScale: contract.normalizationScale,
    determinantSign: contract.sourceDeterminantSign, preserved: true});
}

/** Caller updates matrixWorld before validation. This never updates/writes a
 * bone, skeleton, source scale, room, NPC, matrix, curve or rendering object.
 */
export function assertNativeScalePlacement(placement, contract) {
  checkedContract(contract);
  const isNode = placement && !Array.isArray(placement) && !ArrayBuffer.isView(placement) && 'matrixWorld' in placement;
  const observed = matrixScale(isNode ? placement.matrixWorld : placement);
  if (!close(observed.magnitude, contract.outerScale)) throw new TypeError('Placement world scale does not match declared native conversion');
  const e = observed.elements, scale = observed.magnitude;
  if (Math.abs(e[4] / scale) + Math.abs(e[6] / scale) > EPSILON || e[5] / scale < 1 - EPSILON) throw new TypeError('Native placement requires level yaw without tilt');
  if (isNode) {
    const seen = new Set();
    for (let node = placement; node; node = node.parent) {
      if (seen.has(node) || seen.size >= 64) throw new TypeError('Ambiguous placement ancestry');
      seen.add(node);
      if (node.matrixAutoUpdate === false && node.matrix) matrixScale(node.matrix);
      else uniformScale(node.scale);
    }
  }
  return freeze({ok: true, worldScale: scale, yaw: Math.atan2(e[8], e[10]),
    position: freeze([e[12], e[13], e[14]]), elements: freeze(e)});
}

/** Optional live reference check; validates existing transforms, never resizes.
 * Native actor matrix here is its rendered WORLD matrix (already below room).
 */
export function assertNativeScaleReference({roomWorldMatrix, nativeActorWorldMatrix}, contract) {
  checkedContract(contract);
  if (!close(matrixScale(roomWorldMatrix).magnitude, contract.roomScale)
      || !close(matrixScale(nativeActorWorldMatrix).magnitude, contract.nativeWorldScale)) throw new TypeError('Live native actor/room reference changed');
  return freeze({ok: true, roomScale: contract.roomScale, nativeWorldScale: contract.nativeWorldScale});
}

/** Semantic samples must already be evaluated in the declared coordinate
 * space. Anatomical sole/head labels come from verified probes/skin semantics;
 * prop/effect vertices cannot affect anatomy even if they are taller/lower.
 */
export function measureAnatomicalSamples(samples, evidence) {
  if (evidence?.verified !== true || !text(evidence.sourceRef) || typeof evidence.modelSha256 !== 'string' || !HASH.test(evidence.modelSha256) || !['export-local', 'world'].includes(evidence.space)) throw new TypeError('Verified semantic sample provenance/space required');
  if (!Array.isArray(samples) || samples.length > 200000) throw new TypeError('Bounded anatomical samples required');
  let sole = Infinity, head = -Infinity, soleCount = 0, headCount = 0, ignored = 0;
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity], headSum = [0, 0];
  for (const sample of samples) {
    if (!sample || !['anatomy', 'prop', 'effect'].includes(sample.role)) throw new TypeError('Explicit renderer role required; no all-renderer height fallback');
    const point = vector(sample.point, 'sample position');
    if (sample.role !== 'anatomy') {ignored++; continue;}
    if (!['sole', 'head', 'body'].includes(sample.part)) throw new TypeError('Verified anatomical part labels required');
    for (let axis = 0; axis < 3; axis++) {min[axis] = Math.min(min[axis], point[axis]); max[axis] = Math.max(max[axis], point[axis]);}
    if (sample.part === 'sole') {sole = Math.min(sole, point[1]); soleCount++;}
    if (sample.part === 'head') {head = Math.max(head, point[1]); headSum[0] += point[0]; headSum[1] += point[2]; headCount++;}
  }
  if (!soleCount || !headCount || !(head > sole)) throw new TypeError('Verified anatomical soles/head unavailable; no humanoid/bounding-box fallback');
  return freeze({space: evidence.space, modelSha256: evidence.modelSha256, sourceRef: evidence.sourceRef,
    soleY: sole, headY: head, soleToHead: head - sole, soleCount, headCount, ignoredSamples: ignored,
    bodyBounds: freeze({min: freeze(min), max: freeze(max)}),
    headAnchor: freeze([headSum[0] / headCount, head, headSum[1] / headCount])});
}
