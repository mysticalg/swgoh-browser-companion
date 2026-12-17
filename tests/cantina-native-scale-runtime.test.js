import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import * as THREE from 'three';
import {createNativeScaleContract} from '../cantina-native-scale.js';
import {assertOwnedPlacement,createOwnedContactGuard} from '../cantina-owned-motion-catalogue.js';
import {createCantinaWander,sweptActorClear,fixedActorsClear} from '../cantina-wander.js';
import {createCantinaNavigation} from '../cantina-navigation.js';
import {readRig} from '../tools/owned-pose-rig.mjs';
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex'),MODEL='a'.repeat(64),S=.9;
function contract(hash=MODEL){return createNativeScaleContract({source:{verified:true,normalized:true,definition:'TEST_NATIVE_ACTOR',modelKey:'native_fixture',modelSha256:hash,nodeName:'native-reference-root',scale:[-S,S,S],sourceRef:'synthetic normalization fixture',reflection:{verified:true,axis:'x',policy:'preserve-inner-export',sourceRef:'synthetic exact reflection'}},reference:{verified:true,unitBasisVerified:true,forDefinition:'TEST_NATIVE_ACTOR',forModelSha256:hash,nativeActorId:'native-floor-reference',nativeActorScale:2.752976417541504,roomScale:.72,sourceRef:'synthetic scoped reference'}});}
function fixture({receipted=true,scale}={}){
 const c=contract(),root=new THREE.Group(),native=new THREE.Group(),pelvis=new THREE.Bone();native.name='native-reference-root';native.scale.set(-S,S,S);root.add(native);native.add(pelvis);pelvis.userData.nativeBoneName='pelvicJNT';
 const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0,.01,0,0,0,0,.01],3));geometry.setAttribute('skinIndex',new THREE.Uint16BufferAttribute([0,0,0,0,0,0,0,0,0,0,0,0],4));geometry.setAttribute('skinWeight',new THREE.Float32BufferAttribute([1,0,0,0,1,0,0,0,1,0,0,0],4));const mesh=new THREE.SkinnedMesh(geometry,new THREE.MeshBasicMaterial());mesh.name='test_sole';root.add(mesh);root.updateMatrixWorld(true);mesh.bind(new THREE.Skeleton([pelvis]));
 if(receipted){root.userData.ownedMotionIdentity={definition:c.definition,modelKey:c.modelKey,modelSha256:c.modelSha256};root.userData.nativeScaleContract=c;}
 root.scale.setScalar(scale??(receipted?c.outerScale:1));root.updateMatrixWorld(true);return {c,root,pelvis,mesh};
}
test('receipted world K admits exact source reflection; unreceipted roots retain strict unit behavior',()=>{
 const f=fixture();assert.doesNotThrow(()=>assertOwnedPlacement(f.root));assert.deepEqual(f.root.getObjectByName('native-reference-root').scale.toArray(),[-S,S,S]);
 const old=fixture({receipted:false});assert.doesNotThrow(()=>assertOwnedPlacement(old.root));old.root.scale.setScalar(2);assert.throws(()=>assertOwnedPlacement(old.root),/unit scale/);
 f.root.userData.ownedMotionIdentity.modelSha256='b'.repeat(64);assert.throws(()=>assertOwnedPlacement(f.root),/identity/);
});
test('contract/definition mismatch, changed source scale, tilt and nonuniform K fail closed',()=>{
 const f=fixture();f.root.userData.ownedMotionIdentity.definition='OTHER';assert.throws(()=>assertOwnedPlacement(f.root),/identity/);f.root.userData.ownedMotionIdentity.definition=f.c.definition;
 f.root.getObjectByName('native-reference-root').scale.y+=.1;assert.throws(()=>assertOwnedPlacement(f.root),/normalization/);f.root.getObjectByName('native-reference-root').scale.y=S;
 f.root.scale.x*=1.1;assert.throws(()=>assertOwnedPlacement(f.root),/Nonuniform/);f.root.scale.setScalar(f.c.outerScale);f.root.rotation.x=.2;assert.throws(()=>assertOwnedPlacement(f.root),/level yaw/);
});
test('legacy contact correction limits and inverse-parent conversion scale coherently with K',()=>{
 for(const receipted of [false,true]){
  const f=fixture({receipted}),k=receipted?f.c.outerScale:1,guard=createOwnedContactGuard(f.root,{contact:{soles:[{mesh:'test_sole',vertices:[0,1,2]}]}});f.root.position.y=.1*k;f.root.updateMatrixWorld(true);
  assert.equal(guard.afterUpdate(0),true);assert(Math.abs(guard.state.correctionLimit-.15*k)<1e-10);const p=new THREE.Vector3();f.mesh.skeleton.update();f.mesh.getVertexPosition(0,p);p.applyMatrix4(f.mesh.matrixWorld);assert(Math.abs(p.y)<1e-6);
  guard.beforeUpdate();f.root.position.y=.16*k;f.root.updateMatrixWorld(true);assert.equal(guard.afterUpdate(0),false);guard.dispose();
 }
});
test('real corrected Mando and Vader bytes retain exact original inner normalization for outer source conversion',()=>{
 const rows=[['../assets/cantina/avatars/vader.glb','8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b',.9000682593734044],['../assets/cantina/mandalorian-locomotion/mandalorian.glb','9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20',.9583063303619814]];
 for(const [file,hash,s] of rows){const bytes=fs.readFileSync(new URL(file,import.meta.url));assert.equal(sha(bytes),hash);const rig=readRig(bytes),native=rig.nodes.find(n=>/^unit\.char_.*_pre$/.test(n.userData.nativeBoneName||''));assert(native);assert(Math.abs(native.scale.y-s)<1e-12);assert(native.scale.x<0);}
});
test('native entry bridge cannot translate route until playback reports actual run readiness',()=>{
 const nav=createCantinaNavigation({floorRegions:[{minX:-20,maxX:20,minZ:-20,maxZ:20}],obstacles:[]});let ready=false;
 const w=createCantinaWander({navigation:nav,targets:[{x:0,z:-10}],pauseMin:0,pauseMax:0});w.setActors([{id:'native',accountId:'123456789',modelKey:'mandalorian',role:'account',confirmedRoster:true,x:0,z:0,yaw:0,radius:1,presentationScale:2,speed:3,idleClip:'native-home',walkClip:{name:'native-run',verified:true},canAdvance:()=>ready}]);
 for(let i=0;i<100;i++)w.update(.1);const waiting=w.getStates()[0];assert.equal(waiting.phase,'walk');assert.equal(waiting.z,0);assert.equal(waiting.speed,3);
 ready=true;for(let i=0;i<10;i++)w.update(.1);assert(w.getStates()[0].z<-2);w.dispose();assert.deepEqual(w.getStates(),[]);
});
test('scaled independent actor sweep padding prevents near-pass overlap',()=>{
 const start={x:0,z:0,presentationScale:2},end={x:5,z:0},other={x:2,z:1.08,radius:.5,presentationScale:2};assert.equal(sweptActorClear(start,end,other,.5),false);
 other.z=1.11;assert.equal(sweptActorClear(start,end,other,.5),true);
});
test('fixed-yaw full standing envelopes cannot turn, pair or accept a travel command',()=>{
 const nav=createCantinaNavigation({floorRegions:[{minX:-10,maxX:10,minZ:-10,maxZ:10}],obstacles:[]}),w=createCantinaWander({navigation:nav,targets:[{x:5,z:5}],pauseMin:0,pauseMax:0});
 const descriptor={id:'fixed',accountId:'123456789',modelKey:'exact',role:'account',confirmedRoster:true,x:0,z:0,yaw:.4,yawLocked:true,radius:1,presentationScale:2,idleClip:'native-idle',walkClip:{name:'native-run',verified:true}};
 w.setActors([descriptor]);for(let i=0;i<100;i++)w.update(.1);const before=w.getStates()[0];assert.equal(before.x,0);assert.equal(before.z,0);assert.equal(before.yaw,.4);
 w.applyCommands({x:{actorKey:before.key,accountId:descriptor.accountId,command:'route',route:[{x:0,z:0},{x:5,z:5}],walkClip:'native-run',facingYaw:2,phase:'route'}});for(let i=0;i<20;i++)w.update(.1);assert.equal(before.x,0);assert.equal(before.z,0);assert.equal(before.yaw,.4);w.dispose();
});
test('a safe full-circle diagonal start escapes an added actor AABB corner without reducing either radius',()=>{
 const bounds={minX:-10,maxX:10,minZ:-10,maxZ:10},old=createCantinaNavigation({floorRegions:[bounds],obstacles:[{minX:1,maxX:3,minZ:1,maxZ:3}]}),nav=createCantinaNavigation({floorRegions:[bounds],obstacles:[]});
 assert.equal(old.isWalkable({x:0,z:0},1),false,'old stationary square spuriously covers the diagonal circle clearance');
 const w=createCantinaWander({navigation:nav,staticActors:[{x:2,z:2,radius:1}],targets:[{x:-5,z:0}],pauseMin:.1,pauseMax:.2});w.setActors([{id:'mover',accountId:'123456789',modelKey:'native',confirmedRoster:true,x:0,z:0,radius:1,speed:.8,idleClip:'idle',walkClip:{name:'native-run',verified:true}}]);
 for(let i=0;i<100;i++){w.update(.1);const s=w.getStates()[0];assert(Math.hypot(s.x-2,s.z-2)>2+.05);}
 assert(w.getStates()[0].x<-1);assert.equal(w.getStates()[0].radius,1);assert.equal(w.getDiagnostics().actors[0].navigation.reason,'route-accepted-circle-sweep');w.dispose();
});
test('dynamic circle targets use the same full sweep as movement and still reject a crossing actor',()=>{
 const nav=createCantinaNavigation({floorRegions:[{minX:-10,maxX:10,minZ:-10,maxZ:10}],obstacles:[]}),w=createCantinaWander({navigation:nav,targets:[{x:0,z:0}],pauseMin:.1,pauseMax:.2});
 w.setActors([{id:'move',accountId:'123456789',modelKey:'a',confirmedRoster:true,x:-5,z:0,radius:1,speed:.8,idleClip:'idle',walkClip:{name:'run',verified:true}},{id:'stand',accountId:'987654321',modelKey:'b',confirmedRoster:true,x:2,z:2,radius:1,idleClip:'idle'}]);
 let closest=Infinity;for(let i=0;i<110;i++){w.update(.1);const [a,b]=w.getStates();assert(Math.hypot(a.x-b.x,a.z-b.z)>a.radius+b.radius+.05);closest=Math.min(closest,Math.abs(a.x));}
 assert(closest<.1);w.dispose();
});
test('fixed source pose rectangles use exact swept distance with original orientation and prop extents',()=>{
 const fixed={x:2,z:2,radius:3,presentationScale:1,fixedFootprint:{minX:-.3,maxX:.3,minZ:-2,maxZ:2,yaw:0}};
 assert.equal(sweptActorClear({x:0,z:0},{x:0,z:-5},fixed,.5),true,'empty circumcircle space is usable');
 assert.equal(sweptActorClear({x:0,z:0},{x:4,z:0},fixed,.5),false,'original long prop extent remains blocked');
 fixed.fixedFootprint.yaw=Math.PI/2;
 assert.equal(sweptActorClear({x:0,z:0},{x:0,z:4},fixed,.5),false,'native fixed yaw rotates the complete source rectangle');
 assert.equal(sweptActorClear({x:0,z:0},{x:-4,z:0},fixed,.5),true);
});

test('fixed original source rectangles separate by their oriented edges, retaining complete long props',()=>{
 const actor=(x,z,yaw=0)=>({x,z,presentationScale:1,fixedFootprint:{minX:-.4,maxX:.4,minZ:-2,maxZ:2,yaw}}),a=actor(0,0,Math.PI/4),b=actor(1.3,0,Math.PI/4);
 assert.equal(fixedActorsClear(a,b),true,'parallel complete source rectangles can fit within overlapping AABBs');
 b.x=.5;assert.equal(fixedActorsClear(a,b),false);b.x=0;b.z=2.1;b.fixedFootprint.yaw=0;assert.equal(fixedActorsClear(a,b),false,'long native prop extent still collides');
 b.z=5;assert.equal(fixedActorsClear(a,b),true);assert.equal(fixedActorsClear(a,{x:10,z:10}),false,'unknown source pose never establishes clearance');
});

test('a sparse destination sample does not strand an actor away from its verified initial placement',()=>{
 const nav=createCantinaNavigation({floorRegions:[{minX:-10,maxX:10,minZ:-10,maxZ:10}],obstacles:[]}),w=createCantinaWander({navigation:nav,targets:[{x:0,z:0}],pauseMin:.1,pauseMax:.2}),xs=[];
 w.setActors([{id:'return',accountId:'123456789',modelKey:'native',confirmedRoster:true,x:-5,z:0,radius:1,speed:2,idleClip:'idle',walkClip:{name:'run',verified:true}}]);
 for(let i=0;i<240;i++){w.update(.1);xs.push(w.getStates()[0].x);}assert(xs.some(x=>x>-.1));assert(xs.slice(90).some(x=>x< -4.9),'the original full-radius admitted start remains a checked return destination');assert(w.getDiagnostics().actors[0].navigation.attempts>=3);w.dispose();
});

test('return destinations do not bypass a newly occupied initial position',()=>{
 const nav=createCantinaNavigation({floorRegions:[{minX:-10,maxX:10,minZ:-10,maxZ:10}],obstacles:[]}),w=createCantinaWander({navigation:nav,targets:[{x:0,z:0}],pauseMin:2,pauseMax:2}),mover={id:'return',accountId:'123456789',modelKey:'native',confirmedRoster:true,x:-5,z:0,radius:1,speed:2,idleClip:'idle',walkClip:{name:'run',verified:true}};
 w.setActors([mover]);for(let i=0;i<100&&w.getStates()[0].x<-.01;i++)w.update(.1);assert(Math.abs(w.getStates()[0].x)<.01);
 w.setActors([mover,{id:'occupied',accountId:'987654321',modelKey:'other',confirmedRoster:true,x:-5,z:0,radius:1,idleClip:'idle'}]);for(let i=0;i<180;i++){w.update(.1);const a=w.getStates().find(a=>a.id==='return');assert(Math.abs(a.x)<.01);}
 assert(w.getDiagnostics().actors.find(a=>a.key==='123456789:return').navigation.occupied>0);w.dispose();
});

test('destination occupancy and route movement retain the same full-source sweep margin',()=>{
 const nav=createCantinaNavigation({floorRegions:[{minX:-10,maxX:10,minZ:-10,maxZ:10}],obstacles:[]}),fixed={x:2,z:0,radius:3,presentationScale:1,fixedFootprint:{minX:-.9,maxX:.9,minZ:-2,maxZ:2,yaw:0}},w=createCantinaWander({navigation:nav,staticActors:[fixed],targets:[{x:0,z:0}],pauseMin:10,pauseMax:10});
 w.setActors([{id:'source',accountId:'123456789',modelKey:'native',confirmedRoster:true,x:-5,z:0,radius:1,speed:2,idleClip:'idle',walkClip:{name:'run',verified:true}}]);for(let i=0;i<100;i++){w.update(.1);const s=w.getStates()[0];assert(sweptActorClear(s,s,fixed,s.radius));}assert(Math.abs(w.getStates()[0].x)<.01);assert.equal(w.getStates()[0].radius,1);assert.equal(fixed.fixedFootprint.minX,-.9);w.dispose();
});
