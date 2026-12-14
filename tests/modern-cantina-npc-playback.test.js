import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {createModernCantinaRoom} from '../assets/cantina-modern-runtime/room.mjs';
import {attachModernNativeNpcPlayback} from '../assets/cantina-modern-npc-playback/playback.mjs';
import {attachModernNpcPlayback} from '../modern-cantina-npc-playback.js';

const resolveAsset=path=>'https://fixture.invalid/starwars/'+path;
const fetcher=async(url,{signal}={})=>{signal?.throwIfAborted();const path=decodeURIComponent(new URL(url).pathname.slice('/starwars/'.length));return new Response(await fs.readFile(path));};
async function room(){const previous=globalThis.createImageBitmap;globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}});try{const value=await createModernCantinaRoom({THREE,resolveAsset,fetcher,nativeGlobals:{lightmapDecodeMultiplier:5,fog:null}});let disposed=false;const release=value.dispose;value.isDisposed=()=>disposed;value.dispose=()=>{disposed=true;release();};return value;}finally{globalThis.createImageBitmap=previous;}}
function snapshot(value){const result=[];value.root.traverse(node=>{result.push({name:node.name,visible:node.visible,matrix:node.matrix.toArray(),world:node.matrixWorld.toArray(),trs:[...node.position,...node.quaternion,...node.scale],bindInverse:node.bindMatrixInverse?.toArray(),bones:node.skeleton?Array.from(node.skeleton.boneMatrices):null});});return result;}

test('targeted NPC refresh exactly retains all source world/skin matrices, TRS, visibility and native clock',async()=>{
 const original=await room(),optimized=await room(),a=await attachModernNativeNpcPlayback({room:original,THREE,resolveAsset,fetcher}),b=await attachModernNpcPlayback({room:optimized,THREE,resolveAsset,fetcher});
 try{
  assert.equal(b.getDiagnostics().refreshPolicy.reason,null);
  const pa=new THREE.Group(),pb=new THREE.Group();pa.add(original.root);pb.add(optimized.root);
  for(const [index,time] of [0,.017,.75,1.123,5.8,12.345].entries()){
   for(const [parent,value] of [[pa,original],[pb,optimized]]){parent.position.set(index*.13,-index*.04,.2);parent.rotation.set(.01*index,.04*index,0);value.root.position.set(.1,.2*index,-.2);value.root.scale.set(1+.02*index,1-.01*index,1.05);value.root.updateWorldMatrix(true,false);value.update(time);}
   a.update(time);b.update(time,{parentWorldCurrent:true});assert.deepEqual(snapshot(optimized),snapshot(original));assert.equal(b.getDiagnostics().time,time);assert.equal(Object.hasOwn(optimized.root,'updateMatrixWorld'),false);
  }
  assert.equal(b.getDiagnostics().refreshPolicy.actorRootCount,2);assert.equal(b.getDiagnostics().refreshPolicy.targetedRefreshes,6);
  a.dispose();b.dispose();assert.deepEqual(snapshot(optimized),snapshot(original));
 }finally{a.dispose();b.dispose();original.dispose();optimized.dispose();}
});

test('only explicit parent admission skips a full refresh; errors restore the original root method',async()=>{
 const value=await room(),originalUpdate=value.root.updateMatrixWorld,player=await attachModernNpcPlayback({room:value,THREE,resolveAsset,fetcher});let full=0;const observe=function(force){full++;return originalUpdate.call(this,force);};value.root.updateMatrixWorld=observe;
 try{
  value.update(.2);full=0;player.update(.2);assert.equal(full,1);full=0;player.update(.3,{parentWorldCurrent:true});assert.equal(full,0);assert.equal(value.root.updateMatrixWorld,observe);
  assert.throws(()=>player.update(NaN,{parentWorldCurrent:true}),/Finite/);assert.equal(value.root.updateMatrixWorld,observe);
  const describe=value.getDiagnostics;value.getDiagnostics=()=>{throw Error('diagnostic catalogue on hot path');};player.update(.4,{parentWorldCurrent:true});value.getDiagnostics=describe;
  player.dispose();assert.equal(value.root.updateMatrixWorld,observe);assert.equal(player.getDiagnostics().ownership.activeLease,false);
 }finally{player.dispose();value.dispose();}
});

test('parent teardown and abort retain immutable ownership and restoration behavior',async()=>{
 const value=await room(),signal=new AbortController(),player=await attachModernNpcPlayback({room:value,THREE,resolveAsset,fetcher,signal:signal.signal});value.update(.4);player.update(.4,{parentWorldCurrent:true});signal.abort();assert.equal(player.update(.5,{parentWorldCurrent:true}),false);assert.equal(player.getDiagnostics().reason,'signal');assert.equal(player.getDiagnostics().ownership.activeLease,false);value.dispose();
 const next=await room(),p=await attachModernNpcPlayback({room:next,THREE,resolveAsset,fetcher});next.dispose();assert.equal(p.update(1,{parentWorldCurrent:true}),false);assert.equal(p.getDiagnostics().reason,'parent-disposed');
});
