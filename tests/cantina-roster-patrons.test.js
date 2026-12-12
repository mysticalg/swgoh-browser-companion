import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from 'three';
import {selectWanderingPatrons,latestConfirmedUnlocks} from '../cantina-roster-patrons.js';
import {createHash} from 'node:crypto';
import {createNativeMotion} from '../native-animation.js';

test('only confirmed owned supported units enter the bounded patron selection',()=>{
 const a={allyCode:'111222333',rosterConfirmed:true,ownedDefinitions:['VADER']};
 assert.equal(selectWanderingPatrons([{...a,rosterConfirmed:false}]).length,0);
 assert.equal(selectWanderingPatrons([{...a,ownedDefinitions:[],portraitTexture:'tex.vanity_vader'}]).length,0);
 assert.equal(selectWanderingPatrons([{...a,ownedDefinitions:['__proto__','toString']}]).length,0);
 assert.deepEqual(selectWanderingPatrons({accounts:[a]}),[]);
 assert.deepEqual(selectWanderingPatrons([a],{limit:1}).map(row=>row.modelKey),['vader']);
 assert.equal(selectWanderingPatrons([a,{...a,allyCode:'444555666'}],{limit:1}).length,1);
});

test('recent confirmed additions outrank owned fallback without treating baseline or portraits as history',()=>{
 const event=(definition,sequence)=>({definition,sequence,observedAt:100+sequence,revision:'r'+sequence});
 const a={allyCode:'111222333',rosterConfirmed:true,ownedDefinitions:['VADER','JEDIKNIGHTCONSULAR','AHSOKATANO'],cantinaUnlockHistory:{source:'confirmed-owned-additions',baselineEstablished:true,events:[event('VADER',2),event('AHSOKATANO',4),event('VADER',2),event('NOT_OWNED',10),event('JEDIKNIGHTCONSULAR',3)]}};
 assert.deepEqual(latestConfirmedUnlocks(a).map(e=>e.definition),['AHSOKATANO','JEDIKNIGHTCONSULAR','VADER']);
 assert.deepEqual(selectWanderingPatrons([a,a]).map(e=>e.definition),['AHSOKATANO','JEDIKNIGHTCONSULAR','VADER']);
 assert.ok(selectWanderingPatrons([a]).every(e=>e.selectionReason==='Confirmed recent owned addition'));
 assert.ok(selectWanderingPatrons([{...a,cantinaUnlockHistory:null}]).every(e=>e.selectionReason.startsWith('Owned-roster fallback')));
 const b={...a,allyCode:'444555666'};assert.equal(selectWanderingPatrons([a,b],{limit:99}).length,4);assert.equal(selectWanderingPatrons([a,b])[1].account.allyCode,b.allyCode);
 const seven={...a,ownedDefinitions:Array.from({length:7},(_,i)=>'UNIT'+i),cantinaUnlockHistory:{...a.cantinaUnlockHistory,events:Array.from({length:7},(_,i)=>event('UNIT'+i,i+1))}};
 assert.deepEqual(latestConfirmedUnlocks(seven,{limit:4}).map(e=>e.sequence),[7,6,5,4]);assert.equal(latestConfirmedUnlocks(seven).length,5);
 assert.deepEqual(latestConfirmedUnlocks({...a,cantinaUnlockHistory:{...a.cantinaUnlockHistory,source:'inventory'}}),[]);
});

test('exported standing clips have recorded hashes, complete bindings and finite normalized rotations',()=>{
 const base=new URL('../assets/cantina/',import.meta.url),audit=JSON.parse(fs.readFileSync(new URL('poses/audit.json',base)));
 assert.equal(audit.sourceSha256,'6742c75957d633202d054174914d110ba9df789fdc54fe8c1dec8868765e961b');
 for(const [key,rows] of Object.entries(audit.models)){
  const bytes=fs.readFileSync(new URL(`avatars/${key}.glb`,base)),gltf=JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)).toString()),root=new THREE.Group();
  for(const node of gltf.nodes){const joint=new THREE.Bone();joint.userData.nativeBoneName=node.extras?.nativeBoneName;root.add(joint);}
  const extras=rows.map(row=>{const bytes=fs.readFileSync(new URL('poses/'+row.file,base));assert.equal(createHash('sha256').update(bytes).digest('hex'),row.sha256);const data=JSON.parse(bytes);assert.equal(data.tracks.length,21);for(const t of data.tracks){assert.equal(t.property,'quaternion');for(let i=0;i<t.values.length;i+=4)assert.ok(Math.abs(Math.hypot(...t.values.slice(i,i+4))-1)<.002);}return data;});
  const motion=createNativeMotion(root,JSON.parse(fs.readFileSync(new URL(`animations/${key}.json`,base))),JSON.parse(fs.readFileSync(new URL(`locomotion/${key}.json`,base))),0,extras);
  for(const clip of extras){assert.equal(motion.play(clip.name),true);motion.sample(0);for(let i=1;i<=60;i++)motion.sample(i*.1);assert.deepEqual(root.position.toArray(),[0,0,0]);}
  motion.dispose();assert.equal(motion.mixer._actions.length,0);
 }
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
