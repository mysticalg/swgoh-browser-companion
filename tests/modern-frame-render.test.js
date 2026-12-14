import test from 'node:test';import assert from 'node:assert/strict';import * as THREE from 'three';
import {renderCurrentModernWorld} from '../modern-frame-render.js';
test('explicit source worlds remain exact while an embedded camera moves after the owner refresh',()=>{
 const scene=new THREE.Scene(),room=new THREE.Group(),actor=new THREE.Mesh(new THREE.BoxGeometry(),new THREE.MeshBasicMaterial()),camera=new THREE.PerspectiveCamera();scene.add(room);room.add(actor,camera);room.position.set(1,2,3);room.rotation.y=.3;actor.position.set(4,5,6);scene.updateMatrixWorld(true);const expectedActor=actor.matrixWorld.clone();camera.position.set(-2,3,8);camera.lookAt(new THREE.Vector3(0,0,0));const expectedCamera=new THREE.Matrix4().multiplyMatrices(room.matrixWorld,new THREE.Matrix4().compose(camera.position,camera.quaternion,camera.scale));let called=0;
 renderCurrentModernWorld({render(s,c){called++;assert.equal(s,scene);assert.equal(c,camera);assert.equal(s.matrixWorldAutoUpdate,false);assert(actor.matrixWorld.equals(expectedActor));assert(camera.matrixWorld.equals(expectedCamera));assert(camera.matrixWorldInverse.elements.every((v,i)=>Math.abs(v-expectedCamera.clone().invert().elements[i])<1e-12));}},scene,camera);
 assert.equal(called,1);assert.equal(scene.matrixWorldAutoUpdate,true);
});
test('renderer exceptions restore the caller world-matrix policy',()=>{
 for(const prior of [true,false]){const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera();scene.matrixWorldAutoUpdate=prior;assert.throws(()=>renderCurrentModernWorld({render(){throw Error('render stopped');}},scene,camera),/render stopped/);assert.equal(scene.matrixWorldAutoUpdate,prior);}
});
