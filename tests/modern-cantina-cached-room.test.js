import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {createModernCantinaRoom as originalRoom} from '../assets/cantina-modern-runtime/room.mjs';
import {createModernCantinaRoom as cachedRoom} from '../modern-cantina-cached-room.js';
import {attachModernNativeNpcPlayback} from '../assets/cantina-modern-npc-playback/playback.mjs';
import {attachModernNpcPlayback} from '../modern-cantina-npc-playback.js';

const resolveAsset=path=>'https://cached-room.invalid/starwars/'+path;
const payloads=new Map();
function transport(){const paths=[];return {paths,async fetcher(url,{signal}={}){signal?.throwIfAborted();const path=decodeURIComponent(new URL(url).pathname.slice('/starwars/'.length));paths.push(path);if(!payloads.has(path))payloads.set(path,await fs.readFile(path));return new Response(payloads.get(path));}};}
function state(room){const rows=[];room.root.traverse(node=>rows.push({name:node.name,id:node.userData.nativeNodeId,visible:node.visible,trs:[...node.position,...node.quaternion,...node.scale],matrix:node.matrix.toArray(),world:node.matrixWorld.toArray(),auto:node.matrixAutoUpdate,worldAuto:node.matrixWorldAutoUpdate,needs:node.matrixWorldNeedsUpdate,...(node.isCamera?{inverse:node.matrixWorldInverse.toArray()}:{}),...(node.skeleton?{bind:node.bindMatrix.toArray(),bindInverse:node.bindMatrixInverse.toArray(),inverseBinds:node.skeleton.boneInverses.map(m=>m.toArray()),boneMatrices:[...node.skeleton.boneMatrices]}:{})}));return rows;}
async function images(callback){const prior=globalThis.createImageBitmap;globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}});try{return await callback();}finally{globalThis.createImageBitmap=prior;}}
const nativeGlobals={lightmapDecodeMultiplier:5,fog:null};

test('cached wrapper preserves every source state, mounted moving cameras, external edits and full refresh',()=>images(async()=>{
 const ta=transport(),tb=transport(),a=await originalRoom({THREE,resolveAsset,fetcher:ta.fetcher,nativeGlobals});let b;
 try{
  b=await cachedRoom({THREE,resolveAsset,fetcher:tb.fetcher,nativeGlobals,holograms:true,getHologramFrame:()=>({width:1280,height:800,projectionSign:1})});
  assert.equal(tb.paths.filter(p=>p==='assets/cantina-modern/scene-spec.json').length,1);assert.equal(tb.paths.filter(p=>p==='assets/cantina-modern-runtime/support.json').length,1);
  const parents=[new THREE.Group(),new THREE.Group()];parents[0].add(a.root);parents[1].add(b.root);
  const sourceNodes=[];b.root.traverse(node=>{if(node.userData.nativeTransformId){sourceNodes.push(node);assert.equal(Object.hasOwn(node,'updateMatrixWorld'),false);}});
  for(let i=0;i<12;i++){
   for(const [index,room]of [a,b].entries()){
    parents[index].scale.set(i%2?-1.2:1,1.3,.7);parents[index].rotation.set(.01*i,.1*i,.03*i);parents[index].position.set(i*.2,-.1,.4);parents[index].updateWorldMatrix(true,false);
    room.root.position.set(.1,.02*i,-.2);room.root.matrixWorldAutoUpdate=i!==3;room.root.matrixAutoUpdate=i!==5;
    if(i===5)room.root.matrix.compose(room.root.position,new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),.4),new THREE.Vector3(-1,1.1,.9));
    const camera=room.getCameras().find(c=>c.id==='authored').camera;camera.position.x+=.01*i;camera.rotation.y+=.003*i;
    room.update(i*.137);camera.updateWorldMatrix(true,false);
   }
   assert.deepEqual(state(b),state(a));
  }
  assert.equal(b.getDiagnostics().staticTransforms,undefined);assert(b.getDiagnostics().indexedStaticBounds.geometries>0);
  const child=sourceNodes.find(node=>node.userData.nativeNodeId==='520');assert(child);
  let source;a.root.traverse(node=>{if(node.userData.nativeTransformId===child.userData.nativeTransformId)source=node;});source.position.x+=.27;child.position.x+=.27;a.update(2.3);b.update(2.3);assert.deepEqual(state(b),state(a));
  source.scale.z=-.8;child.scale.z=-.8;a.root.updateMatrixWorld(true);b.root.updateMatrixWorld(true);assert.deepEqual(state(b),state(a));
  source.position.z+=.2;child.position.z+=.2;a.root.updateMatrixWorld(true);b.updateSourceWorld(true);assert.deepEqual(state(b),state(a));
  const effectTime=b.getDiagnostics().matcap.time;assert.throws(()=>b.update(NaN),/Finite/);assert.equal(b.getDiagnostics().matcap.time,effectTime);a.update(2.8);b.update(2.8);assert.deepEqual(state(b),state(a));
  b.dispose();b.dispose();assert.equal(b.isDisposed(),true);assert.equal(b.updateSourceWorld(),false);for(const node of sourceNodes)assert.equal(Object.hasOwn(node,'updateMatrixWorld'),false);
 }finally{a.dispose();b?.dispose();}
}));

test('cached wrapper and NPC ownership preserve all worlds and skins after parent-admitted and full refreshes',()=>images(async()=>{
 const ta=transport(),tb=transport(),a=await originalRoom({THREE,resolveAsset,fetcher:ta.fetcher,nativeGlobals});let b,pa,pb;
 try{
  b=await cachedRoom({THREE,resolveAsset,fetcher:tb.fetcher,nativeGlobals,lightingFx:false,matcap:false});pa=await attachModernNativeNpcPlayback({room:a,THREE,resolveAsset,fetcher:ta.fetcher});pb=await attachModernNpcPlayback({room:b,THREE,resolveAsset,fetcher:tb.fetcher});
  let full=0;const refresh=b.updateSourceWorld;b.updateSourceWorld=(...args)=>{full++;return refresh(...args);};
  for(const [i,time]of [0,.01,.13,.75,1.5,4.37,12.345].entries()){a.update(time);b.update(time);pa.update(time);pb.update(time,{parentWorldCurrent:i%2===0});assert.deepEqual(state(b),state(a));assert.equal(Object.hasOwn(b.root,'updateMatrixWorld'),false);}
  assert.equal(full,3);assert.equal(pb.getDiagnostics().refreshPolicy.targetedRefreshes,4);pa.dispose();pb.dispose();assert.equal(full,4);assert.deepEqual(state(b),state(a));
 }finally{pa?.dispose();pb?.dispose();a.dispose();b?.dispose();}
}));

test('abort releases source-world APIs without changing root transform flags',()=>images(async()=>{
 const controller=new AbortController(),t=transport(),room=await cachedRoom({THREE,resolveAsset,fetcher:t.fetcher,nativeGlobals,lightingFx:false,matcap:false,signal:controller.signal});const wrapped=[];room.root.traverse(node=>{if(Object.hasOwn(node,'updateMatrixWorld'))wrapped.push(node);});
 room.root.matrixAutoUpdate=false;room.root.matrixWorldAutoUpdate=false;room.update(.1);controller.abort();assert.equal(room.isDisposed(),true);assert.equal(room.root.matrixAutoUpdate,false);assert.equal(room.root.matrixWorldAutoUpdate,false);for(const node of wrapped)assert.equal(Object.hasOwn(node,'updateMatrixWorld'),false);assert.equal(room.updateSourceWorld(),false);
}));
