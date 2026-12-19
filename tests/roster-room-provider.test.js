import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash, webcrypto} from 'node:crypto';
import * as THREE from 'three';
import {createNativeRosterModelProvider} from '../roster-room/native-provider.js';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
function binaryDocument(extra = {}) {
  let json = JSON.stringify({asset: {version: '2.0', extras: {sourceBundle: 'char_test_pre', nativeRig: true}}, ...extra});json += ' '.repeat((4 - json.length % 4) % 4);
  const bytes = Buffer.alloc(20 + Buffer.byteLength(json));bytes.writeUInt32LE(0x46546c67, 0);bytes.writeUInt32LE(2, 4);bytes.writeUInt32LE(bytes.length, 8);bytes.writeUInt32LE(Buffer.byteLength(json), 12);bytes.writeUInt32LE(0x4e4f534a, 16);bytes.write(json, 20);return bytes;
}
function makeScene() {
  const scene = new THREE.Group(), source = new THREE.Bone(), foot = new THREE.Bone(), head = new THREE.Bone();source.name = 'unit_char_test_pre';source.userData.nativeBoneName = 'unit.char_test_pre';source.scale.set(-1, 1, 1);foot.name = 'foot';foot.userData.nativeBoneName = 'footJNT';head.name = 'head';head.userData.nativeBoneName = 'headJNT';head.position.y = 1.8;source.add(foot, head);scene.add(source);
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-.2, 0, .1, .2, 0, .1, -.1, 1.8, 0, .1, 1.8, 0], 3))
    .setAttribute('skinIndex', new THREE.Uint16BufferAttribute([0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0], 4))
    .setAttribute('skinWeight', new THREE.Float32BufferAttribute([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0], 4)).setIndex([0, 1, 2, 1, 3, 2]);
  const mesh = new THREE.SkinnedMesh(geometry, new THREE.MeshStandardMaterial());mesh.name = 'test_body';scene.add(mesh);scene.updateMatrixWorld(true);mesh.bind(new THREE.Skeleton([foot, head]));scene.updateMatrixWorld(true);
  return {scene, asset: {extras: {sourceBundle: 'char_test_pre', nativeRig: true}}};
}
function setup({posePatch, modelDocument, reference = true, snapshot, urlOverride, badHash = false, providerOptions = {}} = {}) {
  const model = binaryDocument(modelDocument), pose = {version: 1, name: 'fixture_homescreen_idle', source: 'Native AnimationClip and character Avatar', humanoid: false, duration: 1,
    tracks: [{bone: 'headJNT', property: 'quaternion', times: [0, 1], values: [0, 0, 0, 1, 0, 0, 0, 1]}], ...posePatch}, poseBytes = Buffer.from(JSON.stringify(pose)), modelHash = digest(model), poseHash = digest(poseBytes), requested = [];
  const baseURL = 'http://127.0.0.1/character-models/manifest.json', modelFile = `test-${modelHash.slice(0, 16)}.glb`, poseFile = `test-idle-${poseHash.slice(0, 16)}.json`;
  let parsed = 0;
  const provider = createNativeRosterModelProvider({catalogue: {units: {TEST: {type: 1}}}, bindings: {units: {TEST: 'test'}},
    manifest: {version: 1, models: {test: {file: modelFile, sha256: modelHash, animation: {file: poseFile, sha256: poseHash}}}}, baseURL,
    provenance: {verified: true, originalCharacterAnimator: true, ownAvatar: true, sourceRef: 'synthetic unit-test producer', exporterSha256: '1'.repeat(64), converterSha256: '2'.repeat(64)},
    records: urlOverride ? {TEST: {modelURL: urlOverride}} : {}, crypto: webcrypto, maxTemplates: 0,
    referenceFor: ctx => reference ? {verified: true, unitBasisVerified: true, forDefinition: ctx.definition, forModelSha256: ctx.modelSha256, nativeActorScale: 2.752976417541504, roomScale: .72, nativeActorId: 'test-reference', sourceRef: 'synthetic test reference'} : null,
    poseSnapshotFor: snapshot ? () => ({verified: true, modelSha256: modelHash, poseSha256: poseHash, time: 0, ...snapshot}) : undefined,
    ...providerOptions,loader: {async parseAsync() {parsed++;return makeScene();}},
    async fetcher(url) {requested.push(url);return new Response(url.endsWith('.glb') ? badHash ? Buffer.from('wrong bytes') : model : poseBytes, {status: 200});}});
  return {provider, requested, parsed: () => parsed};
}

test('general pipeline admits supplied original exact-key bone records, bakes pose and releases shared resources', async () => {
  const s = setup(), lease = await s.provider.acquire({definition: 'TEST'});
  assert.equal(lease.pending, undefined);assert.equal(lease.definition, 'TEST');assert.equal(lease.pose.baked, true);assert.equal(lease.pose.binding, 'original-direct-native-bone');
  assert.equal(lease.object.children.every(node => node.isMesh && !node.isSkinnedMesh), true);assert.ok(lease.anatomy.soleToHead > 1.7);assert.ok(lease.radius > .2);assert.equal(s.parsed(), 1);
  lease.release();lease.release();assert.equal(s.provider.diagnostics().activeLeases, 0);assert.equal(s.provider.diagnostics().templates, 0);s.provider.destroy();
});

test('missing exact native unit-basis evidence stops before loading any model or pose', async () => {
  const s = setup({reference: false}), result = await s.provider.acquire({definition: 'TEST'});
  assert.equal(result.reason, 'native-unit-basis-evidence-unavailable');assert.equal(s.requested.length, 0);assert.equal(s.parsed(), 0);s.provider.destroy();
});

test('all original own-Avatar humanoid records can use the same validation pipeline without borrowed retarget permission', async () => {
  const s = setup({posePatch: {humanoid: true}}), result = await s.provider.acquire({definition: 'TEST'});assert.equal(result.pose.binding, 'original-own-avatar-humanoid');result.release();s.provider.destroy();
  const borrowed = setup({posePatch: {sourceAvatar: 'barpatron'}}), denied = await borrowed.provider.acquire({definition: 'TEST'});assert.equal(denied.reason, 'native-idle-origin-or-own-avatar-evidence-unavailable');borrowed.provider.destroy();
});

test('missing exact bones and changed asset hashes fail without another rig or bind-pose fallback', async () => {
  const wrongBone = setup({posePatch: {tracks: [{bone: 'not-present', property: 'quaternion', times: [0], values: [0, 0, 0, 1]}]}});
  assert.equal((await wrongBone.provider.acquire({definition: 'TEST'})).reason, 'native-idle-skeleton-or-track-binding-mismatch');wrongBone.provider.destroy();
  const changed = setup({badHash: true});assert.equal((await changed.provider.acquire({definition: 'TEST'})).reason, 'exact-native-asset-sha256-mismatch');assert.equal(changed.parsed(), 0);changed.provider.destroy();
});

test('matching native pose snapshot must include every animated channel and agree with sampled values', async () => {
  const good = setup({snapshot: {bones: [{name: 'headJNT', quaternion: [0, 0, 0, 1]}]}}), lease = await good.provider.acquire({definition: 'TEST'});assert.equal(lease.pose.baked, true);lease.release();good.provider.destroy();
  for (const snapshot of [{bones: []}, {bones: [{name: 'footJNT', quaternion: [0, 0, 0, 1]}]}, {bones: [{name: 'headJNT', quaternion: [Math.sin(.1), 0, 0, Math.cos(.1)]}]}]) {
    const s = setup({snapshot}), denied = await s.provider.acquire({definition: 'TEST'});assert.match(denied.reason, /^native-pose-snapshot-/);s.provider.destroy();
  }
});

test('only local static asset URLs and embedded verified GLB resources can be requested', async () => {
  for (const urlOverride of ['http://127.0.0.1/api/status.glb', 'https://outside.invalid/model.glb']) {
    const s = setup({urlOverride});assert.equal((await s.provider.acquire({definition: 'TEST'})).reason, 'non-asset-or-cross-origin-url-refused');assert.ok(s.requested.every(url => url.endsWith('.json')));s.provider.destroy();
  }
  const linked = setup({modelDocument: {images: [{uri: 'https://outside.invalid/texture.png'}]}});assert.equal((await linked.provider.acquire({definition: 'TEST'})).reason, 'unverified-external-native-buffer-or-texture-refused');assert.equal(linked.parsed(), 0);linked.provider.destroy();
});


test('cache eviction cannot dispose templates reserved by concurrent acquire continuations',async()=>{
 const definitions=Array.from({length:24},(_,i)=>'TEST'+i),prepared=[];
 const s=setup({providerOptions:{catalogue:{units:Object.fromEntries(definitions.map(k=>[k,{type:1}]))},bindings:{units:Object.fromEntries(definitions.map(k=>[k,'test']))},maxTemplates:2,
  animatedPoseAdmissionFor:()=>true,async animatedPoseFor({record}){let released=false;const row={clones:0,released:()=>released};prepared.push(row);return {available:true,envelope:{min:[-.2,0,0],max:[.2,1.8,.1],body:{min:[-.2,0,0],max:[.2,1.8,.1]}},nativePose:{verified:true,applied:true,source:'native-home',name:'synthetic-lifetime-only',sha256:'3'.repeat(64),modelSha256:record.modelSha256,legacyPoseSha256:record.poseSha256,time:0,clipStart:0,clipStop:1},
   async createAnimation(){if(released)throw Object.assign(new Error('template disposed before acquire continuation'),{code:'native-idle-template-released'});row.clones++;let dead=false;return {update(){assert(!released,'live clone template disposed');},setPaused(){},setVisible(){},dispose(){if(!dead){dead=true;row.clones--;}}};},release(){assert.equal(row.clones,0,'template released with live clone');released=true;}};}}});
 const held=await Promise.all(definitions.map(definition=>s.provider.acquire({definition})));assert(held.every(l=>!l.pending),JSON.stringify(held.filter(l=>l.pending)));assert.equal(s.provider.diagnostics().activeLeases,24);assert.equal(s.provider.diagnostics().acquiring,0);held.forEach(l=>l.animation.update(.1));assert(prepared.every(p=>!p.released()));
 // Scope subset leaves the remaining live clones safe while evicting retired
 // templates; reacquisition of the subset is a separate independent clone.
 held.slice(0,12).forEach(l=>l.release());const reused=await s.provider.acquire({definition:definitions[23]});reused.animation.update(.1);reused.release();held.slice(12).forEach(l=>l.animation.update(.1));held.slice(12).forEach(l=>l.release());
 assert(s.provider.diagnostics().templates<=2);s.provider.destroy();assert(prepared.every(p=>p.released()));assert.equal(s.provider.diagnostics().retainedBytes,0);
});
