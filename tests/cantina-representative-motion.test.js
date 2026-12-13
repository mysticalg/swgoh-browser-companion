import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import * as THREE from 'three';
import {readRig,weaponHeadDistance} from '../tools/owned-pose-rig.mjs';
import {REPRESENTATIVE_MOTION_MODELS,REPRESENTATIVE_MOTION_CLIPS,resolveRepresentativeMotion,representativePoseClip,createRepresentativePoseSession,loadRepresentativeModel} from '../cantina-representative-motion-catalogue.js';

const base=new URL('../',import.meta.url),read=file=>fs.readFileSync(new URL(file,base));
const manifest=JSON.parse(read('assets/cantina/representative-motion/manifest.json'));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const dataFor=(key,name)=>JSON.parse(read('assets/cantina/representative-motion/'+manifest.rigs[key].clips[name].file));
const options=(key,kind='walk')=>{const r=manifest.rigs[key];return {manifest,portraitId:r.portraitId,definition:r.definition,modelKey:key,modelSha256:r.modelSha256,avatar:r.avatar,avatarSha256:r.avatarSha256,kind,freeRadius:10};};

test('one exact portrait/UnitDef/model/Avatar binding retain installed evidence and output hashes',()=>{
 assert.equal(Object.keys(manifest.rigs).length,1);
 assert.equal(manifest.sourceSha256,'6742c75957d633202d054174914d110ba9df789fdc54fe8c1dec8868765e961b');
 for(const [path,digest] of Object.entries(manifest.pipelineSha256))assert.equal(sha(read(path).toString().replace(/\r\n/g,'\n')),digest);
 for(const [key,r] of Object.entries(manifest.rigs)){
  assert.equal(REPRESENTATIVE_MOTION_MODELS[r.portraitId],key);assert.match(r.avatar,/^-?\d+$/);
  const bytes=read(r.modelFile);assert.equal(sha(bytes),r.modelSha256);
  const rig=readRig(bytes);assert.equal(rig.doc.asset.extras.sourceBundle,r.bundle);
  for(const name of Object.values(REPRESENTATIVE_MOTION_CLIPS)){
   const receipt=r.clips[name],bytes=read('assets/cantina/representative-motion/'+receipt.file),data=JSON.parse(bytes);
   assert.equal(sha(bytes),receipt.sha256);assert.equal(data.rig.avatar,r.avatar);assert.equal(data.provenance.sourceAvatar,manifest.sourceAvatar);
   assert.ok(manifest.nativeClips.some(c=>c.name===name&&c.stop-c.start===data.duration));
   assert.ok(manifest.actors.some(a=>a.active&&a.clips.some(c=>c.name===name)));
   const binding=resolveRepresentativeMotion(options(key,Object.keys(REPRESENTATIVE_MOTION_CLIPS).find(k=>REPRESENTATIVE_MOTION_CLIPS[k]===name)));
   assert.equal(representativePoseClip(rig.root,data,binding).tracks.length,22);
   assert.equal(data.tracks.filter(t=>t.property==='position').length,1);
   assert.ok(data.tracks.every(t=>t.property!=='scale'&&!/wpn/.test(t.bone)));
  }
 }
});

test('native hand and holster prop transforms remain exact; no generic clip animates their bindings',()=>{
 for(const r of Object.values(manifest.rigs)){
  const rig=readRig(read(r.modelFile));
  for(const prop of r.nativeWeaponTransforms.filter(p=>!p.name.includes('shadow'))){
   const node=rig.names.get(prop.name);assert.ok(node,prop.name);
   assert.equal(node.parent.userData.nativeBoneName,prop.ancestors[0]);
   const matrix=new THREE.Matrix4().compose(node.position,node.quaternion,node.scale);
   assert.ok(matrix.elements.every((v,i)=>Math.abs(v-prop.nativeLocalMatrix[i])<1e-6),prop.name);
   assert.ok(prop.ancestors.includes('Right_wrstJNT')||prop.ancestors.includes('Right_hipJNT'));
  }
  const walk=dataFor(REPRESENTATIVE_MOTION_MODELS[r.portraitId],REPRESENTATIVE_MOTION_CLIPS.walk);
  for(const track of walk.tracks.filter(t=>t.property==='quaternion')){
   const first=new THREE.Quaternion().fromArray(track.values),last=new THREE.Quaternion().fromArray(track.values,track.values.length-4);
   assert.ok(first.angleTo(last)<1e-5,'native walk seam changed');
  }
 }
});

test('actual skinned geometry stays on floor between keys with a conservative full weapon/body envelope',()=>{
 for(const [key,r] of Object.entries(manifest.rigs)){
  const rig=readRig(read(r.modelFile));rig.reset();const initial=rig.bounds();
  for(const name of Object.values(REPRESENTATIVE_MOTION_CLIPS)){
   const data=dataFor(key,name),contact=data.contact;
   // Independent dense half-key samples include interpolation, not just receipts.
   for(let i=0;i<=Math.ceil(data.duration*60);i++){
    const t=Math.min(data.duration,i/60);rig.apply(data,t);const bounds=rig.bounds();
    assert.ok(bounds.min.y>=initial.min.y-.015,`${key}/${name} penetrates floor at ${t}: ${bounds.min.y}`);
    assert.ok(Math.abs(bounds.min.y-contact.floorY)<.015,`${key}/${name} floats at ${t}: ${bounds.min.y}`);
    const radius=Math.max(...[bounds.min.x,bounds.max.x].flatMap(x=>[bounds.min.z,bounds.max.z].map(z=>Math.hypot(x,z))));
    assert.ok(radius<contact.clearanceRadius,`${key} clearance excludes geometry`);
    assert.ok(bounds.max.y-bounds.min.y>1.2,`${key} collapsed pose`);
    assert.ok(weaponHeadDistance(rig)>.14,`${key}/${name}: weapon enters head`);
   }
   assert.ok(contact.maxVerticalCorrection<.09);assert.ok(contact.maxSampledSoleError<1e-5);
  }
 }
});

test('unsupported portraits, identity, clearance, slope and every seat/drink request fall back without a prop',()=>{
 const o=options('visas_marr');assert.equal(resolveRepresentativeMotion(o).enabled,true);
 for(const patch of [{portraitId:'PLAYERPORTRAIT_KELDOR'},{portraitId:'PLAYERPORTRAIT_PLOKOON'},{portraitId:'PLAYERPORTRAIT_AHSOKA'},{portraitId:'PLAYERPORTRAIT_JEDICONSULAR'},{portraitId:'__proto__'},{definition:'VADER'},{modelKey:'plokoon'},{modelSha256:'0'.repeat(64)},{avatar:'0'},{avatarSha256:'0'.repeat(64)},{freeRadius:.01},{freeRadius:Infinity},{floorNormal:[0,.9,.1]},{floorNormal:null},{kind:'seated'},{kind:'drinking'},{kind:'hmn_barpatron_sitting_takedrink'}]){
  const result=resolveRepresentativeMotion({...o,...patch});assert.equal(result.enabled,false);assert.equal(result.fallback,'native-idle-standing');assert.equal(result.prop,null);assert.equal(result.chair,null);
 }
 for(const r of Object.values(manifest.rigs)){
  assert.deepEqual(r.prefabContactTransforms,[]);assert.equal(r.contactPolicy.seated,false);assert.equal(r.contactPolicy.drinking,false);
  assert.ok(r.controllerClips.every(c=>!/sitting|takedrink/.test(c.name)));
 }
 const cups=manifest.contacts.filter(c=>c.name.startsWith('home_cantina_cup_mesh'));
 assert.equal(cups.length,2);assert.ok(cups.every(c=>c.ancestors.includes('Right_wrstJNT')));
 assert.ok(cups.some(c=>c.ancestors.includes('unit.char_cantina_keldor_pre')));
 assert.ok(cups.some(c=>c.ancestors.includes('char_barpatron_07_pre')));
 assert.ok(manifest.contacts.some(c=>/stool/.test(c.name)&&c.active));
 assert.ok(manifest.nativeClips.some(c=>c.name==='hmn_barpatron_sitting_takedrink'));
});

test('strict binding rejects wrong portraits and Avatars, partial joints, padding and nonnormalized quaternions',()=>{
 const key='visas_marr',rig=readRig(read(manifest.rigs[key].modelFile)),data=dataFor(key,REPRESENTATIVE_MOTION_CLIPS.walk),binding=resolveRepresentativeMotion(options(key));
 for(const mutate of [d=>d.rig.portraitId='PLAYERPORTRAIT_KELDOR',d=>d.rig.avatar='wrong',d=>d.tracks[0].bone='missing',d=>d.tracks[0].times[0]=-.01,d=>d.tracks[0].times.push(999),d=>d.tracks[0].values[0]=NaN,d=>d.tracks[0].values.fill(0),d=>d.tracks.pop()]){
  const bad=structuredClone(data);mutate(bad);assert.throws(()=>representativePoseClip(rig.root,bad,binding));
 }
});

test('single mixer exits one-shot fidgets and releases representative actions; repeated cancellation leaves no bindings',()=>{
 const key='visas_marr',rig=readRig(read(manifest.rigs[key].modelFile)),mixer=new THREE.AnimationMixer(rig.root);
 const idle=mixer.clipAction(new THREE.AnimationClip('fixture-rest-idle',1,[])).play(),before=rig.root.position.clone();
 for(let repeat=0;repeat<20;repeat++){
  const binding=resolveRepresentativeMotion(options(key,'shoulder')),data=dataFor(key,binding.name);
  const session=createRepresentativePoseSession(rig.root,{mixer,idleAction:idle,binding,data});
  assert.equal(session.play(),true);assert.equal(session.play(),false);
  if(repeat%2===0){for(let i=0;i<220;i++)mixer.update(1/60);assert.equal(session.active,false);}else{mixer.update(.1);session.stop();}
  mixer.update(.4);session.dispose();session.dispose();assert.equal(session.play(),false);
  assert.deepEqual(rig.root.position,before);assert.equal(mixer._actions.length,1);assert.equal((mixer._listeners.finished||[]).length,0);
 }
 mixer.stopAllAction();mixer.uncacheRoot(rig.root);assert.equal(mixer._bindings.length,0);
 const scaled=readRig(read(manifest.rigs[key].modelFile));scaled.root.scale.setScalar(2);
 assert.throws(()=>createRepresentativePoseSession(scaled.root,{mixer:new THREE.AnimationMixer(scaled.root),idleAction:idle,binding:resolveRepresentativeMotion(options(key)),data:dataFor(key,REPRESENTATIVE_MOTION_CLIPS.walk)}));
});


test('grounded native idle retains real weapon tracks and passes independent 120 Hz floor/head/envelope probes',()=>{
 const r=manifest.rigs.visas_marr,bytes=read('assets/cantina/representative-motion/'+r.idle.file),data=JSON.parse(bytes),rig=readRig(read(r.modelFile));
 assert.equal(sha(bytes),r.idle.sha256);assert.equal(data.name,'hmn_sbr_visasmarr_idle');assert.equal(data.rig.portraitId,'PLAYERPORTRAIT_VISAS');
 assert.ok(data.tracks.some(t=>t.bone==='Right_wpnJNT'&&t.property==='position'));
 assert.ok(data.tracks.some(t=>t.bone==='Right_wpn_offsetJNT'&&t.property==='scale'));
 assert.equal(data.tracks.filter(t=>t.bone==='pelvicJNT'&&t.property==='position').length,1);
 for(let i=0;i<=Math.ceil(data.duration*120);i++){
  rig.apply(data,Math.min(data.duration,i/120));const box=rig.bounds();
  assert.ok(Math.abs(box.min.y-r.idle.contact.floorY)<.015);
  assert.ok(weaponHeadDistance(rig)>.14);
  for(const x of [box.min.x,box.max.x])for(const z of [box.min.z,box.max.z])assert.ok(Math.hypot(x,z)<r.idle.contact.clearanceRadius);
 }
 const binding=resolveRepresentativeMotion(options('visas_marr'));
 assert.ok(binding.requiredFreeRadius>r.idle.contact.clearanceRadius);
 assert.equal(binding.ownershipEvidence,false);assert.equal(binding.appearanceOnly,true);
});

test('byte loader validates hashes before parsing and never accepts a substitute portrait',async()=>{
 const r=manifest.rigs.visas_marr;
 let parses=0;
 const loader={async parseAsync(bytes){parses++;return {scene:readRig(new Uint8Array(bytes)).root};}};
 const fetchAsset=async url=>({ok:true,arrayBuffer:async()=>{const bytes=fs.readFileSync(url);return bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);}});
 const loaded=await loadRepresentativeModel({manifest,portraitId:r.portraitId,loader,fetchAsset});
 assert.equal(parses,1);assert.equal(loaded.receipt.ownershipEvidence,false);assert.equal(loaded.idleClip.tracks.length,28);
 const motion=await loaded.loadMotion('walk',{freeRadius:10,portraitId:'PLAYERPORTRAIT_KELDOR',modelKey:'plokoon'});
 assert.equal(motion.binding.portraitId,r.portraitId);assert.equal(motion.binding.enabled,true);
 assert.equal((await loaded.loadMotion('drinking',{freeRadius:10})).binding.enabled,false);
 assert.equal((await loaded.loadMotion('walk',{freeRadius:.01})).binding.enabled,false);
 for(const portraitId of ['PLAYERPORTRAIT_KELDOR','PLAYERPORTRAIT_AHSOKA','PLAYERPORTRAIT_JEDICONSULAR'])await assert.rejects(loadRepresentativeModel({manifest,portraitId,loader,fetchAsset}),/Unsupported/);
 const corruptFetch=async()=>({ok:true,arrayBuffer:async()=>new Uint8Array([1,2,3]).buffer});
 await assert.rejects(loadRepresentativeModel({manifest,portraitId:r.portraitId,loader,fetchAsset:corruptFetch}),/hash mismatch/);
 assert.equal(parses,1,'corrupt model must fail before GLTF parse');
 const corruptIdle=async url=>url.pathname.endsWith('-idle.json')?corruptFetch():fetchAsset(url);
 await assert.rejects(loadRepresentativeModel({manifest,portraitId:r.portraitId,loader,fetchAsset:corruptIdle}),/hash mismatch/);
 const validMotionFetch=async url=>url.pathname.includes('hmn_barpatron_walk')?corruptFetch():fetchAsset(url);
 const badMotion=await loadRepresentativeModel({manifest,portraitId:r.portraitId,loader,fetchAsset:validMotionFetch});
 await assert.rejects(badMotion.loadMotion('walk',{freeRadius:10}),/hash mismatch/);
});
