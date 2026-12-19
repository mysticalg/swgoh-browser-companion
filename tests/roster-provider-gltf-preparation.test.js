import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {createSourceNodeFixture,sourceCatalogue} from './fixtures/roster-room/source-node-utils.js';

const definition=sourceCatalogue.models.vader.definitions[0];
function preparationFixture({gate,mutateGeometry=false}={}){
 const state={parsed:false,prepared:0,adopted:0,released:0,closed:0,disposed:new Map(),resources:[],images:[],oldGeometry:[],newGeometry:[]};
 const track=value=>{if(state.disposed.has(value))return value;state.resources.push(value);state.disposed.set(value,0);value.addEventListener('dispose',()=>state.disposed.set(value,state.disposed.get(value)+1));return value;};
 const image=()=>{const value={width:16,height:16,close(){state.closed++;}};state.images.push(value);return value;};
 return {state,onParsed(gltf){state.parsed=true;const texture=track(new THREE.Texture(image()));gltf.scene.traverse(node=>{if(!node.isMesh)return;for(const material of [node.material].flat()){material.map=texture;track(material);}state.oldGeometry.push(node.geometry);});},
  async prepareGltf(gltf,context){
   state.prepared++;assert.equal(state.parsed,true);assert.equal(gltf.asset.extras.nativeRig,true);assert.equal(context.entry.definition,definition);assert(context.scaleContract.outerScale>0);
   assert(gltf.scene.getObjectByProperty('isSkinnedMesh',true),'Hook must precede static pose baking');
   const originalMaterials=new Set(),textureRefs=new Set(),source=[];gltf.scene.traverse(node=>{if(node.isMesh){source.push({node,geometry:node.geometry,skeleton:node.skeleton});for(const material of [node.material].flat())originalMaterials.add(material);}});
   const original=[...originalMaterials][0].map,raw=track(original.clone()),unused=track(new THREE.Texture(image())),made=new Set(),converted=new Map();textureRefs.add(original);textureRefs.add(raw);textureRefs.add(unused);
   for(const material of originalMaterials){const next=track(new THREE.MeshBasicMaterial({map:raw}));next.nativeAuxiliary=raw;made.add(next);converted.set(material,next);}
   gltf.scene.traverse(node=>{if(node.isMesh)node.material=Array.isArray(node.material)?node.material.map(m=>converted.get(m)):converted.get(node.material);});
   for(const row of source){assert.equal(row.node.geometry,row.geometry);assert.equal(row.node.skeleton,row.skeleton);}
   if(mutateGeometry){const mesh=source[0].node,next=mesh.geometry.clone();state.newGeometry.push(next);track(mesh.geometry);track(next);mesh.geometry=next;}
   if(gate)await gate();let adopted=false,released=false;
   return {adoptForProvider(){adopted=true;state.adopted++;return {materials:[...originalMaterials,...made],textures:[...textureRefs]};},dispose(){if(released)return;released=true;state.released++;assert.equal(adopted,true,'Provider must adopt resource ownership before cleanup');},diagnostics:()=>({converted:made.size})};
  }};
}
function once(state){for(const value of new Set(state.resources))assert.equal(state.disposed.get(value),1,value.type+' must be disposed once');assert.equal(state.closed,state.images.length,'Shared images close once, including unused parser assets');assert.equal(state.released,1);}

test('optional prepared materials run after provenance checks and before baking, retained until template release',async()=>{
 const fixture=preparationFixture(),{provider}=await createSourceNodeFixture({poseOverlay:false,onParsed:fixture.onParsed,prepareGltf:fixture.prepareGltf});
 const lease=await provider.acquire({definition});assert.equal(lease.pending,undefined,lease.reason);assert.equal(fixture.state.prepared,1);assert.equal(fixture.state.adopted,1);assert.equal(fixture.state.closed,0);assert(lease.object.children.every(node=>!node.isSkinnedMesh));
 for(const resource of new Set(fixture.state.resources))assert.equal(fixture.state.disposed.get(resource),0);
 lease.release();once(fixture.state);provider.destroy();once(fixture.state);assert.equal(provider.diagnostics().retainedBytes,0);
});

test('pose-evidence rejection and memory rejection clean original, converted and hidden resources',async()=>{
 const before=preparationFixture(),bad=await createSourceNodeFixture({poseOverlay:false,tamperPose:true,onParsed:before.onParsed,prepareGltf:before.prepareGltf});assert.equal((await bad.provider.acquire({definition})).pending,true);assert.equal(before.state.prepared,1);once(before.state);bad.provider.destroy();
 const fixture=preparationFixture(),{provider}=await createSourceNodeFixture({poseOverlay:false,maxBytes:1024,onParsed:fixture.onParsed,prepareGltf:fixture.prepareGltf});const result=await provider.acquire({definition});assert.equal(result.reason,'native-static-view-memory-budget');once(fixture.state);provider.destroy();once(fixture.state);
});

test('late cancellation and provider destroy release adopted materials and images exactly once',async()=>{
 for(const mode of ['abort','destroy']){
  let entered,finish;const arrived=new Promise(resolve=>entered=resolve),waiting=new Promise(resolve=>finish=resolve),fixture=preparationFixture({gate:()=>{entered();return waiting;}}),{provider}=await createSourceNodeFixture({poseOverlay:false,onParsed:fixture.onParsed,prepareGltf:fixture.prepareGltf}),signal=new AbortController();
  const pending=provider.acquire({definition},{signal:signal.signal});await arrived;if(mode==='abort')signal.abort();else provider.destroy();finish();const result=await pending;assert.equal(result.pending,true);assert.equal(result.reason,'load-cancelled');once(fixture.state);provider.destroy();once(fixture.state);assert.equal(provider.diagnostics().retainedBytes,0);
 }
});

test('material preparation cannot substitute source geometry or skeleton identity',async()=>{
 const fixture=preparationFixture({mutateGeometry:true}),{provider}=await createSourceNodeFixture({poseOverlay:false,onParsed:fixture.onParsed,prepareGltf:fixture.prepareGltf});const result=await provider.acquire({definition});assert.equal(result.reason,'native-material-preparation-changed-source-geometry-or-skin');once(fixture.state);provider.destroy();
});
