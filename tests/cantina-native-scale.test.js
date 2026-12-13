import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {createNativeScaleContract, assertNativeSourceNormalization, assertNativeScalePlacement,
  assertNativeScaleReference, measureAnatomicalSamples} from '../cantina-native-scale.js';

const PREFAB = 2.752976417541504, ROOM = .72, WORLD = PREFAB * ROOM;
const HASH = '8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b';
function evidence(scale = .900068259, definition = 'VADER') {
  return {source: {verified: true, normalized: true, definition, modelKey: definition.toLowerCase(), modelSha256: HASH,
    nodeName: 'source-actor-root', scale: [-scale, scale, scale], sourceRef: 'held/audited-exact-model-root',
    reflection: {verified: true, axis: 'x', policy: 'preserve-inner-export', sourceRef: 'held/original-export-handedness'}},
  reference: {verified: true, unitBasisVerified: true, forDefinition: definition, forModelSha256: HASH,
    nativeActorId: 'audited-native-standing-actor', nativeActorScale: PREFAB, roomScale: ROOM,
    sourceRef: 'held/native-prefab-and-unchanged-room-reference'}};
}
const contract = (scale, definition) => createNativeScaleContract(evidence(scale, definition));
const near = (a, b, tolerance = 1e-10) => assert.ok(Math.abs(a - b) <= tolerance * Math.max(1, Math.abs(a), Math.abs(b)), `${a} != ${b}`);
function placement(c, yaw = .4) {
  const wrapper = new THREE.Group(); wrapper.position.set(3, 1.061652, -2);
  wrapper.rotation.y = yaw; wrapper.scale.setScalar(c.outerScale);wrapper.updateMatrixWorld(true);return wrapper;
}

test('known actor factors exactly undo their own export normalization, then apply measured native room units', () => {
  for (const [name, sourceScale, expected] of [['VADER', .900068259, 2.202214110], ['JEDIKNIGHTCONSULAR', .948272761, 2.090266749], ['HANSOLO', .935426540, 2.118972401], ['VISASMARR', 1.026291368, 1.931364797]]) {
    const c = contract(sourceScale, name);
    assert.equal(c.nativeWorldScale, WORLD);assert.equal(c.outerScale, PREFAB * ROOM / sourceScale);
    near(c.outerScale, expected, 1e-8);assert.deepEqual(c.outerScaleVector, [c.outerScale, c.outerScale, c.outerScale]);
    assert.equal(c.sourceDeterminantSign, -1);assert.equal(c.sourceReflectionAxis, 'x');
    assert.equal(Object.isFrozen(c.metadata), true);assert.equal(Object.isFrozen(c.exportRootScale), true);
  }
});

test('actual native actor matrix float precision is retained using the measured Y basis length', () => {
  const e = evidence();
  e.reference.nativeActorMatrix = [2.752380371312093, 0, .057310396432266986, 0, 0, PREFAB, 0, 0, -.05731085819623649, 0, 2.752380252367595, 0, 1.988279866961527, -3.7300000190734863, 19.009288095738253, 1];
  const c = createNativeScaleContract(e);
  assert.equal(c.nativeActorScale, PREFAB);assert.equal(c.outerScale, WORLD / e.source.scale[1]);
});

test('a smaller source body remains smaller instead of being universally fitted to the same display height', () => {
  const big = contract(1.75 / 2, 'LARGE_SOURCE_FIXTURE'), small = contract(1.75 / 1, 'SMALL_SOURCE_FIXTURE');
  const sameExportedHeight = 1.75;
  assert.equal(small.toWorldLength(sameExportedHeight) / big.toWorldLength(sameExportedHeight), .5);
  near(big.toWorldLength(sameExportedHeight), 2 * WORLD);near(small.toWorldLength(sameExportedHeight), WORLD);
  assert.notEqual(small.outerScale, big.outerScale);
});

test('semantic anatomical height/head anchor ignore weapons, effects and raised hands', () => {
  const samples = [
    {role: 'anatomy', part: 'sole', point: [-.2, .1, .1]}, {role: 'anatomy', part: 'sole', point: [.2, .12, .1]},
    {role: 'anatomy', part: 'head', point: [-.1, 1.6, 0]}, {role: 'anatomy', part: 'head', point: [.1, 1.7, 0]},
    {role: 'anatomy', part: 'body', point: [1, 2.1, 0]},
    {role: 'prop', part: 'head', point: [4, 99, 0]}, {role: 'prop', part: 'sole', point: [0, -99, 0]},
    {role: 'effect', part: 'head', point: [0, 999, 0]},
  ];
  const observed = measureAnatomicalSamples(samples, {verified: true, sourceRef: 'held/verified-sole-head-probes', modelSha256: HASH, space: 'export-local'});
  near(observed.soleToHead, 1.6);assert.equal(observed.soleY, .1);assert.equal(observed.headY, 1.7);
  assert.deepEqual(observed.headAnchor, [0, 1.7, 0]);assert.equal(observed.ignoredSamples, 3);
  assert.equal(observed.bodyBounds.max[1], 2.1);assert.equal(observed.bodyBounds.min[1], .1);
  assert.deepEqual(samples[5].point, [4, 99, 0]); // Pure sampling; no geometry edit.
});

test('missing semantic evidence does not guess anatomical height for a droid or small species', () => {
  const e = {verified: true, sourceRef: 'held/fixture', modelSha256: HASH, space: 'export-local'};
  assert.throws(() => measureAnatomicalSamples([{role: 'anatomy', part: 'body', point: [0, 1, 0]}], e), /soles\/head unavailable/);
  assert.throws(() => measureAnatomicalSamples([{point: [0, 1, 0]}], e), /renderer role/);
  assert.throws(() => measureAnatomicalSamples([], {...e, verified: false}), /provenance/);
});

test('contact tolerances, inclusive swept footprint and speed round-trip with the same positive factor', () => {
  const c = contract(), contact = {soleTolerance: .003, maxCorrection: .15, penetrationTolerance: .005};
  const world = c.toWorldContact(contact), local = c.toLocalContact(world);
  for (const key in contact) {near(world[key], contact[key] * c.outerScale);near(local[key], contact[key]);}
  const swept = {radius: 1.1, minX: -.8, maxX: 1, minZ: -.5, maxZ: .6};
  const converted = c.toWorldFootprint(swept), round = c.toLocalFootprint(converted);
  for (const key in swept) near(round[key], swept[key]);
  near(converted.radius, 1.1 * c.outerScale); // Keep weapon-inclusive collision radius.
  near(c.toLocalSpeed(c.toWorldSpeed(.65)), .65);
  near(c.nativeToWorldLength(c.toNativeLength(1.6)), c.toWorldLength(1.6));
  assert.throws(() => c.toWorldContact({floorY: 1.061652}), /floorY/);
  for (const invalid of [-1, NaN, Infinity, '1', true]) assert.throws(() => c.toWorldLength(invalid));
  assert.throws(() => c.toWorldLength(Number.MAX_VALUE), /Non-finite/);
});

test('head/sole point conversion includes measured uniform placement yaw/translation and inverses it', () => {
  const c = contract(), wrapper = placement(c), point = new THREE.Vector3(.2, 1.6, -.1), old = point.toArray();
  const world = c.toWorldPoint(point, wrapper), expected = point.clone().applyMatrix4(wrapper.matrixWorld).toArray();
  for (let axis = 0; axis < 3; axis++) near(world[axis], expected[axis]);
  const round = c.toLocalPoint(new THREE.Vector3().fromArray(world), wrapper);
  for (let axis = 0; axis < 3; axis++) near(round[axis], old[axis]);
  assert.deepEqual(point.toArray(), old);
});

test('original room and native NPC references are validated without resizing either object', () => {
  const c = contract(), room = new THREE.Group(), npc = new THREE.Group();room.scale.setScalar(ROOM);npc.scale.setScalar(PREFAB);room.add(npc);room.updateMatrixWorld(true);
  const before = [room.scale.toArray(), npc.scale.toArray(), room.matrix.toArray(), npc.matrix.toArray()];
  assert.equal(assertNativeScaleReference({roomWorldMatrix: room.matrixWorld, nativeActorWorldMatrix: npc.matrixWorld}, c).ok, true);
  assert.deepEqual([room.scale.toArray(), npc.scale.toArray(), room.matrix.toArray(), npc.matrix.toArray()], before);
  room.scale.setScalar(.5);room.updateMatrixWorld(true);
  assert.throws(() => assertNativeScaleReference({roomWorldMatrix: room.matrixWorld, nativeActorWorldMatrix: npc.matrixWorld}, c), /reference changed/);
});

test('known reference cannot silently become a universal human reference for Yoda or droids', () => {
  for (const definition of ['YODA', 'R2D2_LEGENDARY']) {
    const e = evidence(.9, definition);e.reference.forDefinition = 'VADER';
    assert.throws(() => createNativeScaleContract(e), /model-scoped/);
    e.reference.forDefinition = definition;e.reference.unitBasisVerified = false;
    assert.throws(() => createNativeScaleContract(e), /unit-basis/);
  }
  const e = evidence();e.source.role = 'native-room-npc';assert.throws(() => createNativeScaleContract(e), /Original native room NPCs/);
  e.source.role = 'added';e.source.normalized = false;assert.throws(() => createNativeScaleContract(e), /normalized added-model/);
});

test('absent, nonuniform, zero, nonfinite and ambiguous reflected source transforms reject', () => {
  for (const scale of [undefined, [0, 0, 0], [-.9, 1, .9], [NaN, .9, .9], [-1, -1, 1], [-1, -1, -1], [1e-20, 2e-20, 3e-20]]) {
    const e = evidence();e.source.scale = scale;assert.throws(() => createNativeScaleContract(e));
  }
  const e = evidence();delete e.source.reflection;assert.throws(() => createNativeScaleContract(e), /handedness/);
  e.source.reflection = {verified: true, axis: 'z', policy: 'preserve-inner-export', sourceRef: 'held'};
  assert.throws(() => createNativeScaleContract(e), /handedness/);
});

test('a positive export root is supported only as its actual measured positive transform', () => {
  const e = evidence();e.source.scale = [.9, .9, .9];delete e.source.reflection;
  const c = createNativeScaleContract(e);assert.equal(c.sourceDeterminantSign, 1);assert.equal(c.sourceReflectionAxis, null);
  const node = new THREE.Group();node.name = e.source.nodeName;node.scale.setScalar(.9);
  assert.equal(assertNativeSourceNormalization(node, c, {modelSha256: HASH}).preserved, true);
  node.scale.x = -.9;assert.throws(() => assertNativeSourceNormalization(node, c, {modelSha256: HASH}), /normalization changed/);
});

test('declared byte/root identity and observed source scale cannot drift independently', () => {
  const e = evidence(), c = createNativeScaleContract(e), node = new THREE.Group();node.name = e.source.nodeName;node.scale.fromArray(e.source.scale);
  assert.equal(assertNativeSourceNormalization(node, c, {modelSha256: HASH}).determinantSign, -1);
  assert.throws(() => assertNativeSourceNormalization(node, c, {modelSha256: 'f'.repeat(64)}), /fingerprint/);
  node.name = 'some-other-supported-rig';assert.throws(() => assertNativeSourceNormalization(node, c, {modelSha256: HASH}), /fingerprint/);
  node.name = e.source.nodeName;node.scale.y *= 1.1;assert.throws(() => assertNativeSourceNormalization(node, c, {modelSha256: HASH}), /normalization changed/);
});

test('raw source/reference matrices must be uniform affine and match declared handedness', () => {
  const e = evidence();e.source.matrix = new THREE.Matrix4().makeScale(...e.source.scale);
  const c = createNativeScaleContract(e), node = new THREE.Group();node.name = e.source.nodeName;node.matrixAutoUpdate = false;node.matrix.copy(e.source.matrix);
  assert.equal(assertNativeSourceNormalization(node, c, {modelSha256: HASH}).ok, true);
  node.matrix.elements[4] = .2;assert.throws(() => assertNativeSourceNormalization(node, c, {modelSha256: HASH}), /Nonuniform|Sheared/);
  e.source.matrix = new THREE.Matrix4().makeScale(.9, .9, .9);assert.throws(() => createNativeScaleContract(e), /mismatch/);
  delete e.source.matrix;e.reference.nativeActorMatrix = new THREE.Matrix4().makeScale(-PREFAB, PREFAB, PREFAB);assert.throws(() => createNativeScaleContract(e), /reflected/);
});

test('placement rejects miniature/tilted/nonuniform/sheared/reflected wrappers and compensated bad ancestors', () => {
  const c = contract(), wrapper = placement(c);
  assert.equal(assertNativeScalePlacement(wrapper, c).ok, true);
  wrapper.scale.setScalar(1);wrapper.updateMatrixWorld(true);assert.throws(() => assertNativeScalePlacement(wrapper, c), /declared native conversion/);
  wrapper.scale.setScalar(c.outerScale);wrapper.rotation.x = .1;wrapper.updateMatrixWorld(true);assert.throws(() => assertNativeScalePlacement(wrapper, c), /level yaw/);
  wrapper.rotation.x = 0;wrapper.scale.x *= 1.2;wrapper.updateMatrixWorld(true);assert.throws(() => assertNativeScalePlacement(wrapper, c), /Nonuniform/);
  wrapper.scale.set(-c.outerScale, c.outerScale, c.outerScale);wrapper.updateMatrixWorld(true);assert.throws(() => assertNativeScalePlacement(wrapper, c), /reflected/);
  const shear = placement(c).matrixWorld.clone();shear.elements[4] = .2;assert.throws(() => assertNativeScalePlacement(shear, c));
  const parent = new THREE.Group(), compensated = placement(c);parent.scale.set(2, 1, 1);compensated.rotation.y = 0;compensated.scale.x /= 2;parent.add(compensated);parent.updateMatrixWorld(true);
  assert.throws(() => assertNativeScalePlacement(compensated, c), /uniform/);
});

test('a real yaw rotation with positive scales works; negative-axis substitutes are explicitly rejected', () => {
  const c = contract(), yaw = placement(c, Math.PI);assert.equal(assertNativeScalePlacement(yaw, c).ok, true);
  yaw.rotation.y = 0;yaw.scale.set(-c.outerScale, c.outerScale, -c.outerScale);yaw.updateMatrixWorld(true);
  assert.throws(() => assertNativeScalePlacement(yaw, c), /handedness/);
});

test('contract and validation never mutate skeleton locals, source matrices, keyframes or geometry', () => {
  const e = evidence(), originalEvidence = structuredClone(e), c = createNativeScaleContract(e), wrapper = placement(c), rig = new THREE.Group();
  rig.name = e.source.nodeName;rig.scale.fromArray(e.source.scale);wrapper.add(rig);
  const bone = new THREE.Bone();bone.name = 'actual-native-head';bone.position.set(.1, 1.5, .2);rig.add(bone);
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 0, 1, 0], 3));
  const track = new THREE.VectorKeyframeTrack('actual-native-head.position', [0, 1], [.1, 1.5, .2, .1, 1.6, .2]);
  wrapper.updateMatrixWorld(true);
  const capture = () => JSON.stringify({nodes: [wrapper, rig, bone].map(n => [n.position.toArray(), n.quaternion.toArray(), n.scale.toArray(), n.matrix.toArray(), n.matrixWorld.toArray()]), positions: [...geometry.attributes.position.array], times: [...track.times], values: [...track.values]});
  const before = capture();
  assertNativeSourceNormalization(rig, c, {modelSha256: HASH});assertNativeScalePlacement(wrapper, c);c.toWorldPoint([0, 1.5, 0], wrapper);c.toWorldContact({maxCorrection: .15});
  assert.equal(capture(), before);assert.deepEqual(e, originalEvidence);geometry.dispose();
});
