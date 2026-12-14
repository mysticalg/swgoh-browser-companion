import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {computeIndexedBounds,installModernStaticBounds} from '../modern-cantina-bounds.js';

function geometry(){const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute([0,0,0,2,0,0,0,2,0,1000,1000,1000,1002,1000,1000,1000,1002,1000],3));g.setIndex([0,1,2]);g.addGroup(0,3,0);return g;}
function mesh(g=geometry()){const material=new T.ShaderMaterial();material.userData={coverage:'native-equations-engine-globals-unverified',nativeShader:'Custom/Env/Lightmap, Emission and Fog'};const object=new T.Mesh(g,material);object.userData.staticBatched=true;return object;}
test('indexed triangles exclude unrelated combined-mesh vertices without changing source data',()=>{
 const g=geometry(),positions=g.attributes.position,index=g.index,positionBytes=positions.array.slice(),indices=index.array.slice(),groups=structuredClone(g.groups);g.computeBoundingSphere();const oldRadius=g.boundingSphere.radius;
 const bounds=computeIndexedBounds(g,T);assert.deepEqual(bounds.box.min.toArray(),[0,0,0]);assert.deepEqual(bounds.box.max.toArray(),[2,2,0]);assert(bounds.sphere.radius<1.415);assert(oldRadius>800);
 for(const vertex of [0,1,2])assert(bounds.sphere.containsPoint(new T.Vector3().fromBufferAttribute(positions,vertex)));
 assert.equal(g.attributes.position,positions);assert.equal(g.index,index);assert.deepEqual(positions.array,positionBytes);assert.deepEqual(index.array,indices);assert.deepEqual(g.groups,groups);
});
test('bounds include all selected indices even beyond current drawRange',()=>{const g=geometry();g.setIndex([0,1,2,3,4,5]);g.setDrawRange(0,3);assert.deepEqual(computeIndexedBounds(g,T).box.max.toArray(),[1002,1002,1000]);});
test('shared native geometry is handled once and its exact prior bound objects restore',()=>{
 const root=new T.Group(),g=geometry();g.computeBoundingBox();g.computeBoundingSphere();const priorBox=g.boundingBox,priorSphere=g.boundingSphere,a=mesh(g),b=mesh(g);root.add(a,b);const originalMaterial=a.material,originalMatrix=a.matrix,originalVisibility=a.visible,originalCull=a.frustumCulled;
 const owner=installModernStaticBounds({root,THREE:T});assert.equal(owner.describe().geometries,1);assert.equal(owner.describe().meshes,2);assert.equal(installModernStaticBounds({root,THREE:T}),owner);assert(g.boundingSphere.radius<2);assert.equal(a.material,originalMaterial);assert.equal(a.matrix,originalMatrix);assert.equal(a.visible,originalVisibility);assert.equal(a.frustumCulled,originalCull);
 owner.restore();owner.restore();assert.equal(g.boundingBox,priorBox);assert.equal(g.boundingSphere,priorSphere);assert(owner.describe().disposed);const next=installModernStaticBounds({root,THREE:T});assert.notEqual(next,owner);next.restore();
});
test('flat and degenerate selected vertices produce valid conservative spheres',()=>{
 const g=geometry();g.setIndex([0,0,0]);const bounds=computeIndexedBounds(g,T);assert.deepEqual(bounds.box.min.toArray(),[0,0,0]);assert.deepEqual(bounds.box.max.toArray(),[0,0,0]);assert(bounds.sphere.radius>0&&bounds.sphere.radius<.001);assert(bounds.sphere.containsPoint(new T.Vector3()));
});
test('empty, non-indexed and malformed inputs preserve existing bounds',()=>{
 for(const mode of ['empty','non-indexed','out-of-range','fractional','nonfinite']){
  const g=geometry(),priorBox=new T.Box3(),priorSphere=new T.Sphere();g.boundingBox=priorBox;g.boundingSphere=priorSphere;
  if(mode==='empty')g.setIndex([]);if(mode==='non-indexed')g.setIndex(null);if(mode==='out-of-range')g.setIndex([0,1,99]);if(mode==='fractional')g.setIndex(new T.Float32BufferAttribute([0,1,.5],1));if(mode==='nonfinite')g.attributes.position.setX(0,NaN);
  assert.equal(computeIndexedBounds(g,T),null,mode);const root=new T.Group();root.add(mesh(g));const owner=installModernStaticBounds({root,THREE:T});assert.equal(owner.describe().geometries,0,mode);assert.equal(g.boundingBox,priorBox);assert.equal(g.boundingSphere,priorSphere);owner.restore();
 }
});
test('skinned, morphing, VFX and geometry shared with displaced draws keep original policy',()=>{
 for(const mode of ['skinned','morph','vfx','shared-vfx']){
  const root=new T.Group(),g=geometry(),a=mesh(g);root.add(a);if(mode==='skinned')a.isSkinnedMesh=true;if(mode==='morph')g.morphAttributes.position=[g.attributes.position.clone()];if(mode==='vfx')a.material.userData.nativeShader='Custom/VFX/Flags with Lightmaps';if(mode==='shared-vfx'){const b=mesh(g);b.material.userData.nativeShader='Custom/VFX/Flags with Lightmaps';root.add(b);}
  const owner=installModernStaticBounds({root,THREE:T});assert.equal(owner.describe().geometries,0,mode);assert.equal(g.boundingSphere,null);owner.restore();
 }
});
test('teardown preserves a later external bound replacement',()=>{const root=new T.Group(),a=mesh();root.add(a);const owner=installModernStaticBounds({root,THREE:T}),external=new T.Sphere(new T.Vector3(),50);a.geometry.boundingSphere=external;owner.restore();assert.equal(a.geometry.boundingSphere,external);});
