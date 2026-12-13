import test from 'node:test';import assert from 'node:assert/strict';import * as THREE from 'three';
import {createRosterDisplayLighting} from '../roster-room/display-lighting.js';
import {layoutSchoolPhoto} from '../roster-room/layout.js';
const sample=layoutSchoolPhoto(Array.from({length:214},(_,i)=>({definition:'U'+i,side:i%2?'light':'dark',height:1+i%3*.3,radius:.4,measured:true,bounds:{min:[-.3,0,-.2],max:[.3,1+i%3*.3,.4]}})));
test('authored key/fill/rim plus one bounded cached map and contact instance per actor',()=>{
  const light=createRosterDisplayLighting(),scene=new THREE.Scene(),renderer={shadowMap:{}};scene.add(light.root);light.configureRenderer(renderer);light.update(sample);
  const lights=light.root.children.filter(n=>n.isLight),key=lights.find(n=>n.castShadow),contacts=light.root.children.find(n=>n.isInstancedMesh);
  assert.equal(lights.length,4);assert.equal(lights.filter(n=>n.castShadow).length,1);assert.equal(renderer.shadowMap.enabled,true);assert.equal(renderer.shadowMap.autoUpdate,false);assert.equal(renderer.shadowMap.type,THREE.PCFShadowMap);
  assert.equal(contacts.count,214);assert.equal(key.shadow.mapSize.x,2048);assert.equal(light.diagnostics().animatedActors,0);
  assert.equal(contacts.material.depthWrite,false);const matrix=new THREE.Matrix4();contacts.getMatrixAt(0,matrix);assert(matrix.elements.every(Number.isFinite));
  key.shadow.camera.updateMatrixWorld(true);const box=sample.bounds;
  for(const x of[box.min[0],box.max[0]])for(const y of[0,box.max[1]])for(const z of[box.min[2],box.max[2]]){const p=new THREE.Vector3(x,y,z).project(key.shadow.camera);assert(Math.abs(p.x)<1.001&&Math.abs(p.y)<1.001&&Math.abs(p.z)<1.001);}
  renderer.shadowMap.needsUpdate=false;assert.equal(renderer.shadowMap.needsUpdate,false);light.update(sample);assert.equal(renderer.shadowMap.needsUpdate,true);
  light.dispose();light.dispose();assert.equal(light.root.parent,null);assert.equal(light.diagnostics().contactCount,0);assert.equal(light.diagnostics().disposed,true);
});
test('mesh flags restore without disposing shared provider buffers/materials on detach or teardown',()=>{
  const light=createRosterDisplayLighting(),geometry=new THREE.BoxGeometry(),material=new THREE.MeshStandardMaterial(),mesh=new THREE.Mesh(geometry,material);let disposed=0;geometry.addEventListener('dispose',()=>disposed++);material.addEventListener('dispose',()=>disposed++);
  const release=light.configureActor(mesh);assert(mesh.castShadow&&mesh.receiveShadow);release();release();assert.equal(mesh.castShadow,false);assert.equal(mesh.receiveShadow,false);
  light.configureActor(mesh);light.dispose();assert.equal(mesh.castShadow,false);assert.equal(disposed,0);geometry.dispose();material.dispose();
});
test('unbounded shadow/contact budgets reject before allocation',()=>{for(const options of[{shadowMapSize:8192},{maxActors:2048},{maxActors:0}])assert.throws(()=>createRosterDisplayLighting(options));const light=createRosterDisplayLighting({maxActors:1});assert.throws(()=>light.update(sample));light.dispose();});
