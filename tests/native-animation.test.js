import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from 'three';
import {nativeAnimationClip,createNativeIdle} from '../native-animation.js';
import {publishedAnimationUrls} from '../roster-models.js';

test('native clips animate only the selected rig and freeze long background gaps',()=>{
 const root=new THREE.Group(),bone=new THREE.Bone();bone.userData.nativeBoneName='head.JNT';root.add(bone);
 const data={version:1,name:'native-idle',duration:2,tracks:[{bone:'head.JNT',property:'quaternion',times:[0,1,2],values:[0,0,0,1,0,.70710678,0,.70710678,0,0,0,1]}]};
 const playback=createNativeIdle(root,data);playback.sample(0);for(let i=1;i<=5;i++)playback.sample(i*.1);
 assert.ok(bone.quaternion.y>.3);const before=playback.mixer.time;playback.sample(100);assert.ok(playback.mixer.time-before<=.101);
 playback.dispose();assert.equal(root.children.length,1);
 assert.throws(()=>nativeAnimationClip(root,{...data,tracks:[{...data.tracks[0],values:[NaN]}]}));
});

test('animation manifest rejects external, unversioned and mismatched sidecars',()=>{
 const hash='a'.repeat(64),row={animation:{sha256:hash,file:`luke_ep4-idle-${hash.slice(0,16)}.json`}},base='http://localhost/character-models/manifest.json';
 assert.equal(publishedAnimationUrls({version:1,models:{luke_ep4:row}},base).size,1);
 assert.equal(publishedAnimationUrls({version:1,models:{luke_ep4:{animation:{...row.animation,file:'../luke.json'}}}},base).size,0);
});

test('native patron fidgets blend back to idle without moving the actor',()=>{
 const root=new THREE.Group(),bone=new THREE.Bone();bone.userData.nativeBoneName='head';root.add(bone);
 const track=values=>({bone:'head',property:'quaternion',times:[0,1],values});
 const data={version:1,name:'idle',duration:1,tracks:[track([0,0,0,1,0,0,0,1])],alternates:[{version:1,name:'take-drink',duration:1,tracks:[track([0,.70710678,0,.70710678,0,.70710678,0,.70710678])]}]};
 const idle=createNativeIdle(root,data);for(let i=0;i<=84;i++)idle.sample(i*.1);
 assert.ok(bone.quaternion.y>.3);for(let i=85;i<=100;i++)idle.sample(i*.1);
 assert.ok(Math.abs(bone.quaternion.y)<.01);assert.deepEqual(root.position.toArray(),[0,0,0]);idle.dispose();
});

test('Luke native sidecar contains finite normalized changing joint rotations',()=>{
 const data=JSON.parse(fs.readFileSync(new URL('../assets/cantina/animations/luke_ep4.json',import.meta.url)));
 assert.equal(data.name,'hmn_rfl_luke_ep4_detail_idle');assert.ok(data.tracks.length>=20);
 let moving=0;
 for(const track of data.tracks){assert.ok(track.values.every(Number.isFinite));if(track.property!=='quaternion')continue;
  for(let i=0;i<track.values.length;i+=4)assert.ok(Math.abs(Math.hypot(...track.values.slice(i,i+4))-1)<.002);
  if(track.values.some((v,i)=>Math.abs(v-track.values[i%4])>.001))moving++;
 }
 assert.ok(moving>=10);
});


test('every published character idle binds to its own exported rig',()=>{
 const base=new URL('../assets/cantina/',import.meta.url),catalogue=JSON.parse(fs.readFileSync(new URL('animation-catalogue.json',base)));
 assert.equal(Object.keys(catalogue.models).length,351);
 for(const key of Object.keys(catalogue.models)){
  const descriptor=fs.openSync(new URL(`avatars/${key}.glb`,base),'r'),header=Buffer.alloc(20);fs.readSync(descriptor,header,0,20,0);
  const json=Buffer.alloc(header.readUInt32LE(12));fs.readSync(descriptor,json,0,json.length,20);fs.closeSync(descriptor);
  const gltf=JSON.parse(json.toString()),root=new THREE.Group();
  for(const node of gltf.nodes){const joint=new THREE.Object3D();joint.userData.nativeBoneName=node.extras?.nativeBoneName;root.add(joint);}
  const data=JSON.parse(fs.readFileSync(new URL(`animations/${key}.json`,base))),clip=nativeAnimationClip(root,data);
  assert.equal(clip.tracks.length,data.tracks.length,`${key}: unmatched native joints`);
  assert.ok(clip.validate(),`${key}: invalid native keyframes`);
 }
});


test('Cantina patrons and fidgets bind to the authored actor rigs',()=>{
 const base=new URL('../assets/cantina/patrons/',import.meta.url),manifest=JSON.parse(fs.readFileSync(new URL('manifest.json',base)));
 assert.equal(manifest.actors.length,12);assert.deepEqual(manifest.failures,{});let variations=0;
 for(const actor of manifest.actors){
  assert.ok(actor.matrix.every(Number.isFinite));assert.ok(Math.abs(new THREE.Matrix4().fromArray(actor.matrix).determinant())>.001);
  const bytes=fs.readFileSync(new URL(actor.model,base)),gltf=JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)).toString()),root=new THREE.Group();
  for(const node of gltf.nodes){const joint=new THREE.Object3D();joint.userData.nativeBoneName=node.extras?.nativeBoneName;root.add(joint);}
  const data=JSON.parse(fs.readFileSync(new URL(actor.animation,base)));
  for(const clip of [data,...data.alternates||[]]){const animation=nativeAnimationClip(root,clip);assert.equal(animation.tracks.length,clip.tracks.length,actor.name);assert.ok(animation.validate());}
  variations+=(data.alternates||[]).length;
 }
 assert.ok(variations>=12);
});
