import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import * as THREE from 'three';
import {attachNativeCups,nativePatronActions} from '../cantina-native-props.js';
import {createNativeIdle,nativeAnimationClip} from '../native-animation.js';

test('native cup meshes keep rest placement and follow the original animated hand, with no detached duplicate',()=>{
 const base=new URL('../assets/cantina/',import.meta.url),manifest=JSON.parse(fs.readFileSync(new URL('patrons/manifest.json',base))),audit=JSON.parse(fs.readFileSync(new URL('poses/audit.json',base)));
 for(const [name,row] of Object.entries(audit.nativeDrinks)){
  const actor=manifest.actors.find(a=>a.name===name),bytes=fs.readFileSync(new URL('patrons/'+actor.model,base)),gltf=JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)).toString());
  const nodes=gltf.nodes.map(n=>{const node=n.mesh===undefined?new THREE.Object3D():new THREE.Mesh();node.name=n.name;node.userData=n.extras||{};if(n.matrix){node.matrix.fromArray(n.matrix);node.matrix.decompose(node.position,node.quaternion,node.scale);}else{if(n.translation)node.position.fromArray(n.translation);if(n.rotation)node.quaternion.fromArray(n.rotation);if(n.scale)node.scale.fromArray(n.scale);}return node;});
  gltf.nodes.forEach((n,i)=>{for(const child of n.children||[])nodes[i].add(nodes[child]);});const root=new THREE.Group();for(const id of gltf.scenes[gltf.scene||0].nodes)root.add(nodes[id]);root.updateMatrixWorld(true);
  const cup=nodes.find(n=>n.isMesh&&n.name.startsWith('home_cantina_cup_mesh')),before=cup.getWorldPosition(new THREE.Vector3());
  const originalName=cup.name;cup.name=originalName.replace(/ /g,'')+'_1';
  const parser={json:gltf,associations:new Map(nodes.map((n,i)=>[n,{nodes:i}]))};
  assert.equal(attachNativeCups(root,parser),1);assert.ok(cup.getWorldPosition(new THREE.Vector3()).distanceTo(before)<1e-5);assert.equal(cup.parent.userData.nativeBoneName,originalName);
  const raw=fs.readFileSync(new URL('poses/'+row.file,base));assert.equal(createHash('sha256').update(raw).digest('hex'),row.sha256);
  const drink=JSON.parse(raw);assert.equal(nativeAnimationClip(root,drink).tracks.length,drink.tracks.length);
  const data=JSON.parse(fs.readFileSync(new URL('patrons/'+actor.animation,base))),actions=nativePatronActions(data,{cups:1,drink}),local=cup.matrix.clone(),playback=createNativeIdle(root,{...actions,alternates:[drink]},0);
  let moved=false;for(let i=0;i<145;i++){playback.sample(i*.1);root.updateMatrixWorld(true);assert.deepEqual(cup.matrix.toArray(),local.toArray());moved||=cup.getWorldPosition(new THREE.Vector3()).distanceTo(before)>.1;}
  assert.ok(moved,'cup should follow wrist animation');assert.equal(nodes.filter(n=>n.isMesh&&n.name===cup.name).length,1);playback.dispose();
 }
});

test('missing/ambiguous native attachment evidence retains idle and noncontact fidgets',()=>{
 const standing={name:'hmn_barpatron_leanatbar_idle',alternates:[{name:'hmn_barpatron_leanatbar_takedrink'},{name:'hmn_barpatron_leanatbar_lookaround'}]},drink={name:'hmn_barpatron_sitting_takedrink'};
 assert.deepEqual(nativePatronActions(standing,{cups:0,drink}).alternates.map(c=>c.name),['hmn_barpatron_leanatbar_lookaround']);
 assert.equal(nativePatronActions(standing,{cups:1,drink}).alternates.length,1);
 assert.equal(nativePatronActions({name:'hmn_barpatron_sitting_idle'},{cups:0,drink}).alternates.length,0);
 assert.equal(attachNativeCups(new THREE.Group()),0);
});
