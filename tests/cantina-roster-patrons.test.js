import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from 'three';
import {selectWanderingPatrons} from '../cantina-roster-patrons.js';
import {createNativeMotion} from '../native-animation.js';

test('only confirmed owned supported units enter the bounded patron selection',()=>{
 const a={allyCode:'111222333',rosterConfirmed:true,ownedDefinitions:['VADER']};
 assert.equal(selectWanderingPatrons([{...a,rosterConfirmed:false}]).length,0);
 assert.equal(selectWanderingPatrons([{...a,ownedDefinitions:[],portraitTexture:'tex.vanity_vader'}]).length,0);
 assert.deepEqual(selectWanderingPatrons([a],{limit:1}).map(row=>row.modelKey),['vader']);
 assert.equal(selectWanderingPatrons([a,{...a,allyCode:'444555666'}],{limit:1}).length,1);
});

test('native walk sidecars bind changing normalized rotations to their exact rig',()=>{
 for(const key of ['jediconsular','vader','ahsoka']){
  const bytes=fs.readFileSync(new URL(`../assets/cantina/avatars/${key}.glb`,import.meta.url)),gltf=JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)).toString()),root=new THREE.Group();
  for(const node of gltf.nodes){if(node.extras?.nativeBoneName){const bone=new THREE.Bone();bone.userData.nativeBoneName=node.extras.nativeBoneName;root.add(bone);}}
  const walk=JSON.parse(fs.readFileSync(new URL(`../assets/cantina/locomotion/${key}.json`,import.meta.url))),idle=JSON.parse(fs.readFileSync(new URL(`../assets/cantina/animations/${key}.json`,import.meta.url)));
  assert.equal(walk.name,'hmn_barpatron_walk');assert.ok(Math.abs(walk.duration-1.333333492)<.00001);assert.ok(walk.tracks.length>=18);
  for(const track of walk.tracks)for(let i=0;i<track.values.length;i+=4)assert.ok(Math.abs(Math.hypot(...track.values.slice(i,i+4))-1)<.002);
  const motion=createNativeMotion(root,idle,walk);motion.sample(0);assert.equal(motion.play(walk.name),true);assert.equal(motion.play(walk.name),false);
  for(let i=1;i<=6;i++)motion.sample(i*.1);assert.ok(root.children.some(bone=>Math.abs(bone.quaternion.x)>.01));
  const before=motion.mixer.time;motion.sample(100);assert.ok(motion.mixer.time-before<=.101);motion.play(idle.name);motion.dispose();
 }
});
