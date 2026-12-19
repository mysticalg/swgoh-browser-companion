import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {reviewedWander,reviewedPopulation,idleMobileEligible,claimIdleMobileHolds} from './review-hooks.mjs';

const root=new URL('../../',import.meta.url);
const wanderBytes=await fs.readFile(new URL('modern-source-wander.js',root));
const populationBytes=await fs.readFile(new URL('cantina-confirmed-population.js',root));
const source=reviewedWander(wanderBytes).replace("'./modern-source-footprint.js'",JSON.stringify(new URL('modern-source-footprint.js',root).href));
const {createModernSourceWander}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const {createCantinaConfirmedPopulation}=await import('data:text/javascript;base64,'+Buffer.from(reviewedPopulation(populationBytes)).toString('base64'));
function fixture(){
 let budget=0,settled=false,clear=true,cancels=0;
 const actor={id:'one',accountId:'111111111',confirmedRoster:true,sourceValidated:true,x:0,y:0,z:0,yaw:0,height:2,speed:1,radius:.2,footprint:{minX:-.1,maxX:.1,minZ:-.1,maxZ:.1},idleClip:'idle',walkClip:'walk',routeTargets:[{x:0,z:-3}],canAdvance:()=>budget>0,getAdvanceBudget:()=>budget,planSharedTravel:()=>({x:0,z:-2}),motionSettled:()=>settled,cancelSharedTravel:()=>{cancels++;},consumeMotionReset:()=>null};
 const wander=createModernSourceWander({actors:[actor],sourceClear:()=>clear,maxMoving:2});
 return {wander,state:()=>wander.getStates()[0],budget:value=>budget=value,settle:value=>settled=value,block:()=>clear=false,cancels:()=>cancels};
}
test('accepted route truncation, zero bridge budget, bounded movement and settle ownership',()=>{
 const f=fixture();for(let i=0;i<100&&f.state().phase!=='walk';i++)f.wander.update(.1);
 assert.equal(f.state().phase,'walk');assert.deepEqual(f.state().target,{x:0,z:-2});
 f.wander.update(.1);assert.equal(f.state().z,0,'Entry bridge must accept no travel');
 f.budget(.025);f.wander.update(.1);assert(Math.abs(f.state().z+.025)<1e-9);
 f.budget(.1);for(let i=0;i<100&&f.state().phase!=='settle';i++)f.wander.update(.1);
 assert.equal(f.state().phase,'settle');assert(Math.abs(f.state().z+2)<1e-7);
 f.wander.update(.1);assert.equal(f.state().phase,'settle');assert.equal(f.wander.getDiagnostics().moving,1);
 f.settle(true);f.wander.update(.1);assert.equal(f.state().phase,'idle');f.wander.dispose();
});
test('blocked route cancels to own idle without further movement',()=>{
 const f=fixture();for(let i=0;i<100&&f.state().phase!=='walk';i++)f.wander.update(.1);
 f.budget(.1);f.block();const before=f.state().z;for(let i=0;i<10;i++)f.wander.update(.1);
 assert.equal(f.state().z,before);assert.equal(f.state().phase,'idle');assert.equal(f.cancels(),1);f.wander.dispose();
});
test('settled mobile actor is eligible, exclusive hold blocks planning, release resumes',()=>{
 const f=fixture();f.settle(true);const handle={id:'111111111:one',mobile:true};const row={motion:{motionState:{active:'idle',pending:null}}};
 assert(idleMobileEligible(handle,row,f.wander));const hold=f.wander.acquireIdleHold(handle.id);assert(hold.valid());
 assert.equal(f.wander.acquireIdleHold(handle.id),null);
 for(let i=0;i<120;i++)f.wander.update(.1);assert.equal(f.state().phase,'idle');assert.equal(f.state().z,0);
 hold.release();hold.release();assert(!hold.valid());for(let i=0;i<100&&f.state().phase==='idle';i++)f.wander.update(.1);assert.notEqual(f.state().phase,'idle');
 assert(!idleMobileEligible(handle,row,f.wander));f.wander.dispose();
});
test('pair claim failure releases earlier hold; teardown invalidates live holds',()=>{
 const f=fixture();f.settle(true);const row={motion:{motionState:{active:'idle',pending:null}}},handles=[{id:'111111111:one',mobile:true},{id:'111111111:missing',mobile:true}];
 assert.equal(claimIdleMobileHolds(handles,{rowFor:()=>row,wanderFor:()=>f.wander}),null);
 const lease=claimIdleMobileHolds(handles.slice(0,1),{rowFor:()=>row,wanderFor:()=>f.wander});assert(lease.valid());f.wander.dispose();assert(!lease.valid());lease.release();
});
test('actual population forwards lifetime context and honest shared-motion metadata',async()=>{
 const root=new THREE.Group();let context,release=0;
 const choose=()=>({x:0,y:0,z:0,yaw:0,sourceFloor:'912'});choose.reset=()=>{};
 const pop=createCantinaConfirmedPopulation({THREE,provider:{coverage:()=>[],acquire(){throw Error('must not use fallback');}},root,choose,roomId:'modern',prepareSpecial:async(item,ctx)=>{context=ctx;return {definition:item.definition,modelSha256:'exact-model',contract:{metadata:{definition:item.definition,modelSha256:'exact-model',sourceRef:'exact-rig'}},radius:1,height:2,footprint:{minX:-1,maxX:1,minZ:-1,maxZ:1},motionSource:'original-shared-walk-mandalorian',sourceCapability:'original-shared-walk-mandalorian',mount:async()=>({head:new THREE.Object3D(),motion:{motionState:{active:'idle'}},idleClip:'idle',walkClip:'walk'}),release(){release++;}};}});
 await pop.reconcile([{accountKey:'111111111',instanceId:'one',id:'111111111:one',definition:'THEMANDALORIAN'}]);
 assert(context.signal instanceof AbortSignal);assert(context.isCurrent(context.generation));
 const handle=pop.handles()[0];assert.equal(handle.sourceCapability,'original-shared-walk-mandalorian');assert.equal(handle.root.userData.motionSource,'original-shared-walk-mandalorian');assert.equal(handle.mobile,true);
 pop.dispose();assert(context.signal.aborted);assert(!context.isCurrent(context.generation));assert.equal(release,1);
});
