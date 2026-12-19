import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {createLiveSkeletonUpdateGuard} from '../roster-room/live-skeleton-updates.js';
import {createSourceNodeFixture,sourceCatalogue} from './fixtures/roster-room/source-node-utils.js';

function skin(){
 const root=new THREE.Group(),bone=new THREE.Bone(),child=new THREE.Bone();child.position.y=1;bone.add(child);root.add(bone);
 const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0,1,0,0,0,1,0],3));geometry.setAttribute('skinIndex',new THREE.Uint16BufferAttribute([0,0,0,0,1,0,0,0,1,0,0,0],4));geometry.setAttribute('skinWeight',new THREE.Float32BufferAttribute([1,0,0,0,1,0,0,0,1,0,0,0],4));
 const mesh=new THREE.SkinnedMesh(geometry,new THREE.MeshBasicMaterial({side:THREE.DoubleSide}));root.add(mesh);root.updateMatrixWorld(true);const skeleton=new THREE.Skeleton([bone,child]);mesh.bind(skeleton);return {root,bone,child,mesh,skeleton};
}
function point(mesh,index){return mesh.getVertexPosition(index,new THREE.Vector3()).toArray();}
function snapshot(root){const rows=[];root.traverse(node=>rows.push({name:node.name,local:node.matrix.toArray(),world:node.matrixWorld.toArray(),auto:node.matrixAutoUpdate,visible:node.visible,bones:node.skeleton?Array.from(node.skeleton.boneMatrices):null}));return rows;}
function renderUpdate(root){root.updateMatrixWorld(true);const seen=new Set();root.traverse(node=>{if(node.skeleton&&!seen.has(node.skeleton)){seen.add(node.skeleton);node.skeleton.update();}});}

test('renderer updates once after pose changes; dirty CPU vertex probes and raycasts synchronize on demand',()=>{
 const a=skin(),b=skin(),geometry=b.mesh.geometry,skeleton=b.skeleton,guard=createLiveSkeletonUpdateGuard(b.root);a.skeleton.update();guard.synchronize();assert.deepEqual(point(a.mesh,1),point(b.mesh,1));
 for(const value of [a,b]){value.child.position.x=.25;value.root.updateMatrixWorld(true);}a.skeleton.update();const before=guard.diagnostics().updates;assert.equal(guard.diagnostics().dirty,1);
 assert.deepEqual(point(a.mesh,1),point(b.mesh,1));assert.equal(guard.diagnostics().updates,before+1);point(b.mesh,2);assert.equal(guard.diagnostics().updates,before+1);
 for(const value of [a,b]){value.child.position.x=.5;value.root.updateMatrixWorld(true);}a.skeleton.update();const ray=new THREE.Raycaster(new THREE.Vector3(.5,.25,3),new THREE.Vector3(0,0,-1)),hitsA=[],hitsB=[];a.mesh.raycast(ray,hitsA);b.mesh.raycast(ray,hitsB);assert.equal(hitsA.length,1);assert.deepEqual(hitsB.map(h=>h.point.toArray()),hitsA.map(h=>h.point.toArray()));
 for(const value of [a,b]){value.child.position.y=1.2;value.root.updateMatrixWorld(true);}a.skeleton.update();const prior=guard.diagnostics().updates;b.skeleton.update();assert.equal(guard.diagnostics().updates,prior+1);assert.equal(guard.diagnostics().dirty,0);assert.deepEqual(Array.from(b.skeleton.boneMatrices),Array.from(a.skeleton.boneMatrices));assert.equal(b.mesh.geometry,geometry);assert.equal(b.skeleton,skeleton);
 guard.dispose();guard.dispose();assert.equal(Object.hasOwn(b.root,'updateMatrixWorld'),false);assert.equal(Object.hasOwn(b.root,'updateWorldMatrix'),false);assert.equal(Object.hasOwn(b.mesh,'raycast'),false);assert.equal(Object.hasOwn(b.mesh,'getVertexPosition'),false);assert.equal(Object.hasOwn(b.skeleton,'update'),false);
});

test('real source-player clone matches eager locals/world/CPU skin over pause, reentry and parent movement',async()=>{
 const fixture=async defer=>(await createSourceNodeFixture({poseOverlay:false,animateNativeIdles:true,deferLiveSkeletonUpdates:defer,allowNativeSourceRepeat:true})).provider;
 const pa=await fixture(false),pb=await fixture(true),entry={definition:sourceCatalogue.models.vader.definitions[0],animationIdentity:'deferred-live-parity'},a=await pa.acquire(entry),b=await pb.acquire(entry);
 try{
  assert.equal(a.pending,undefined,a.reason);assert.equal(b.pending,undefined,b.reason);assert.equal(a.animation.getDiagnostics().liveSkeletonUpdates,undefined);assert.deepEqual(b.animationEnvelope,a.animationEnvelope);assert.deepEqual(b.bodyBounds,a.bodyBounds);assert.deepEqual(b.anatomy,a.anatomy);const meshesA=[],meshesB=[];a.object.traverse(n=>{if(n.isSkinnedMesh)meshesA.push(n);});b.object.traverse(n=>{if(n.isSkinnedMesh)meshesB.push(n);});assert(meshesA.length>0);const original=meshesB.map(mesh=>({mesh,geometry:mesh.geometry,skeleton:mesh.skeleton,bones:[...mesh.skeleton.bones]}));
  // Native player construction includes a first sync before any renderer.
  assert.deepEqual(snapshot(b.object),snapshot(a.object));for(let i=0;i<meshesA.length;i++)assert.deepEqual(point(meshesB[i],0),point(meshesA[i],0));
  for(const dt of [.016,.083,.4,.317]){a.animation.update(dt);b.animation.update(dt);renderUpdate(a.object);renderUpdate(b.object);assert.deepEqual(snapshot(b.object),snapshot(a.object));}
  const held=snapshot(a.object);a.animation.setPaused(true);b.animation.setPaused(true);a.animation.update(.8);b.animation.update(.8);renderUpdate(a.object);renderUpdate(b.object);assert.deepEqual(snapshot(a.object),held);assert.deepEqual(snapshot(b.object),held);a.animation.setPaused(false);b.animation.setPaused(false);
  // Offscreen frames omit rendering, but the first CPU skin query must see the
  // latest exact native source frame rather than the last visible upload.
  for(const dt of [.07,.09,.12]){a.animation.update(dt);b.animation.update(dt);}assert(b.animation.getDiagnostics().liveSkeletonUpdates.dirty>0);
  for(let i=0;i<meshesA.length;i++){const count=meshesA[i].geometry.attributes.position.count;for(const index of [0,Math.floor(count/2),count-1])assert.deepEqual(point(meshesB[i],index),point(meshesA[i],index));}assert.deepEqual(snapshot(b.object),snapshot(a.object));
  const parentA=new THREE.Group(),parentB=new THREE.Group();parentA.add(a.object);parentB.add(b.object);for(const parent of [parentA,parentB]){parent.position.set(.3,.1,-.2);parent.scale.setScalar(1.5);parent.updateMatrixWorld(true);}renderUpdate(a.object);
  for(let i=0;i<meshesA.length;i++)assert.deepEqual(point(meshesB[i],0),point(meshesA[i],0));assert.deepEqual(snapshot(b.object),snapshot(a.object));
  for(const row of original){assert.equal(row.mesh.geometry,row.geometry);assert.equal(row.mesh.skeleton,row.skeleton);assert.deepEqual(row.mesh.skeleton.bones,row.bones);}
  b.release();assert.equal(b.animation.getDiagnostics().liveSkeletonUpdates.disposed,true);for(const row of original){assert.equal(Object.hasOwn(row.mesh,'getVertexPosition'),false);assert.equal(Object.hasOwn(row.skeleton,'update'),false);}
 }finally{a.release();b.release();pa.destroy();pb.destroy();}
 assert.equal(pa.diagnostics().retainedBytes,0);assert.equal(pb.diagnostics().retainedBytes,0);
});

test('failed hook installation restores every earlier method without replacing source objects',()=>{
 const value=skin(),prior=value.skeleton.update,world=value.root.updateMatrixWorld;Object.defineProperty(value.root,'updateMatrixWorld',{value:world,writable:false,configurable:true});assert.throws(()=>createLiveSkeletonUpdateGuard(value.root),TypeError);assert.equal(value.skeleton.update,prior);assert.equal(Object.hasOwn(value.skeleton,'update'),false);assert.equal(value.root.updateMatrixWorld,world);assert.equal(Object.getOwnPropertyDescriptor(value.root,'updateMatrixWorld').writable,false);
});

