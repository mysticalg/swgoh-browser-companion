import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {chooseCantinaSpot,overlaps,furnitureCollider} from '../cantina-layout.js';
import {createCantinaIdle} from '../cantina-idle.js';

test('accounts use distinct table/bar areas with full rotated footprint clearance',()=>{
 const obstacles=[{minX:-5,maxX:-3,minZ:3,maxZ:4},{minX:-2,maxX:3,minZ:-2.5,maxZ:2.7}],placed=[];
 for(let i=0;i<12;i++){
  const spot=chooseCantinaSpot(i,{halfX:.6,halfZ:.8},obstacles,placed);
  assert.ok(spot);assert.ok(![...obstacles,...placed].some(box=>overlaps(spot.bounds,box)));placed.push(spot.bounds);
 }
 assert.ok(new Set(placed.map(box=>box.minZ)).size>3);
 assert.equal(furnitureCollider('cantina_floor_mesh'),false);assert.equal(furnitureCollider('home_dump_bar_mesh'),true);
});
test('large weapon footprints move to clear areas instead of overlapping furniture',()=>{
 const spot=chooseCantinaSpot(0,{halfX:2,halfZ:1},[{minX:-5,maxX:3,minZ:3,maxZ:8}],[]);
 assert.ok(spot);assert.equal(overlaps(spot.bounds,{minX:-5,maxX:3,minZ:3,maxZ:8}),false);
});
test('idle changes rig joints while feet and model location stay planted',()=>{
 const model=new THREE.Group(),spine=new THREE.Bone(),head=new THREE.Bone();spine.name='spine2JNT';head.name='headJNT';head.position.y=1;spine.add(head);model.add(spine);model.position.set(3,1,4);
 const idle=createCantinaIdle(model,2);assert.equal(idle.jointCount,2);idle.sample(1);const first=head.quaternion.clone();idle.sample(5);
 assert.ok(!first.equals(head.quaternion));assert.deepEqual(model.position.toArray(),[3,1,4]);assert.deepEqual(head.position.toArray(),[0,1,0]);
});
