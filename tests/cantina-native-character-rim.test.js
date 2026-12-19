import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {execute} from '../work/cantina-modern-matcap/reference.mjs';
import {nativeCharacterRimParameters,nativeCharacterRim,nativeCharacterFragment,prepareNativeCharacterMaterials} from '../cantina-native-character-materials.js';

const assembly=await fs.readFile('assets/cantina-modern-matcap/programs/34-15.asm','utf8');
const source=()=>({shader:'Custom/MatCap/Master Lit',floats:{_RimPower:2.5,_RimSign:.7},colors:{_RimColor:[.22,.324,.492,.8]}});
const vector=value=>new THREE.Vector3(...value);
const close=(a,b,label='')=>a.forEach((n,i)=>assert(Math.abs(n-b[i])<3e-5*(1+Math.abs(b[i])),`${label} channel ${i}: ${n} vs ${b[i]}`));

function originalVertexRim(native,{position=[0,0,0],normal=[.2,.7,.4],model=new THREE.Matrix4(),camera=[0,2,8]}={}){
 const cb={};for(let buffer=0;buffer<5;buffer++)for(let row=0;row<64;row++)cb[`cb${buffer}[${row}]`]=[0,0,0,0];
 const inverse=model.clone().invert(),identity=new THREE.Matrix4();
 for(let column=0;column<4;column++){
  cb[`cb3[${column}]`]=model.elements.slice(column*4,column*4+4);
  cb[`cb3[${column+4}]`]=inverse.elements.slice(column*4,column*4+4);
  cb[`cb4[${column+9}]`]=identity.elements.slice(column*4,column*4+4);
  cb[`cb4[${column+17}]`]=identity.elements.slice(column*4,column*4+4);
 }
 cb['cb1[4]']=[...camera,0];cb['cb0[4]']=[...native.colors._RimColor];cb['cb0[6]']=[1,native.floats._RimPower,native.floats._RimSign,0];
 // Original entire vertex program. SH, forward colors and key color are zero
 // synthetic test inputs, so o2 is independently the native rim contribution.
 return execute(assembly,{cb,inputs:{v0:[...position,1],v2:[...normal,0],v3:[0,0,0,0]}}).o2.slice(0,3);
}
function viewRim(native,{position,normal,model,camera}){
 const mv=new THREE.Matrix4().multiplyMatrices(camera.matrixWorldInverse,model),n=vector(normal).applyMatrix3(new THREE.Matrix3().setFromMatrix4(mv)),v=vector(position).applyMatrix4(mv).negate();
 return nativeCharacterRim(native,{normal:n.toArray(),viewDirection:v.toArray()});
}
function view(position){const camera=new THREE.PerspectiveCamera();camera.position.fromArray(position);camera.lookAt(.3,.7,-.4);camera.updateMatrixWorld(true);return camera;}

test('source rim matches the original vertex registers under rigid camera rotations and negative/nonuniform models',()=>{
 const native=source(),position=[.4,-.1,.7];let cases=0;
 for(const scale of [[1,1,1],[2,.7,.4],[-2,1,.4],[-.8,-1.3,2.7]]){
  const model=new THREE.Matrix4().compose(vector([1.3,-.7,.4]),new THREE.Quaternion().setFromEuler(new THREE.Euler(.2,.3,.4)),vector(scale));
  for(const camera of [view([6,3,8]),view([-8,2,5]),view([.5,-3,-7])])for(const normal of [[1,1,1],[.2,-.8,.3],[-1,0,0]]){
   const expected=originalVertexRim(native,{position,normal,model,camera:camera.position.toArray()});
   close(viewRim(native,{position,normal,model,camera}),expected,scale+' / '+normal);cases++;
  }
 }
 assert.equal(cases,36);
});

test('the native lighting branch must not reuse inverse-transpose MatCap normals for nonuniform scale',()=>{
 const native=source(),model=new THREE.Matrix4().makeScale(2,1,.5),camera=view([0,0,10]),position=[0,0,0],normal=[1,1,1],mv=new THREE.Matrix4().multiplyMatrices(camera.matrixWorldInverse,model);
 const expected=originalVertexRim(native,{model,position,normal,camera:camera.position.toArray()}),wrong=vector(normal).applyMatrix3(new THREE.Matrix3().getNormalMatrix(mv));
 close(viewRim(native,{model,position,normal,camera}),expected);
 const inverseResult=nativeCharacterRim(native,{normal:wrong.toArray(),viewDirection:vector(position).applyMatrix4(mv).negate().toArray()});
 assert(Math.abs(inverseResult[0]-expected[0])>.02);
});

test('native rim keeps its explicit alpha, sign and unclamped register arithmetic',()=>{
 const native=source();native.floats._RimSign=-.6;native.colors._RimColor=[.7,-.1,.3,.45];
 for(const normal of [[0,0,1],[0,1,0],[1,.4,.7]])close(nativeCharacterRim(native,{normal,viewDirection:[0,0,1]}),originalVertexRim(native,{normal,camera:[0,0,10]}));
 assert(nativeCharacterRim(native,{normal:[0,1,0],viewDirection:[0,0,1]})[0]<0,'signed source rim must not acquire an invented max/saturation');
});

function textureFreeGlb(bytes){
 const size=bytes.readUInt32LE(12),doc=JSON.parse(bytes.subarray(20,20+size));doc.images=[];doc.textures=[];doc.materials=doc.materials.map(material=>({name:material.name}));
 let json=JSON.stringify(doc);json+=' '.repeat((4-json.length%4)%4);const text=Buffer.from(json),tail=bytes.subarray(20+size),result=Buffer.alloc(20+text.length+tail.length);
 result.writeUInt32LE(0x46546c67,0);result.writeUInt32LE(2,4);result.writeUInt32LE(result.length,8);result.writeUInt32LE(text.length,12);result.writeUInt32LE(0x4e4f534a,16);text.copy(result,20);tail.copy(result,20+text.length);return result.buffer.slice(result.byteOffset,result.byteOffset+result.byteLength);
}

test('an actual exported character skin supplies the same current deformed normal/position to native-world and view-space rim',async()=>{
 const bytes=await fs.readFile('assets/cantina/avatars/4lom.glb'),gltf=await new GLTFLoader().parseAsync(textureFreeGlb(bytes),'');
 const mesh=gltf.scene.getObjectByProperty('isSkinnedMesh',true);assert(mesh?.geometry.attributes.normal);const geometry=mesh.geometry,skeleton=mesh.skeleton;
 const index=0,joint=geometry.attributes.skinIndex.getX(index),normal=new THREE.Vector3().fromBufferAttribute(geometry.attributes.normal,index),position=new THREE.Vector3().fromBufferAttribute(geometry.attributes.position,index);
 skeleton.bones[joint].rotation.y+=.4;gltf.scene.updateMatrixWorld(true);skeleton.update();
 const skin=new THREE.Matrix4();skin.elements.fill(0);const weights=new THREE.Vector4().fromBufferAttribute(geometry.attributes.skinWeight,index),joints=new THREE.Vector4().fromBufferAttribute(geometry.attributes.skinIndex,index);
 for(let slot=0;slot<4;slot++){
  const bone=joints.getComponent(slot),weight=weights.getComponent(slot),matrix=new THREE.Matrix4().multiplyMatrices(skeleton.bones[bone].matrixWorld,skeleton.boneInverses[bone]);
  matrix.elements.forEach((value,i)=>skin.elements[i]+=value*weight);
 }
 skin.premultiply(mesh.bindMatrixInverse).multiply(mesh.bindMatrix);
 const shaderNormal=new THREE.Vector4(...normal.toArray(),0).applyMatrix4(skin),cpuNormal=mesh.applyBoneTransform(index,new THREE.Vector4(...normal.toArray(),0)),shaderPosition=new THREE.Vector4(...position.toArray(),1).applyMatrix4(skin);
 close(shaderNormal.toArray(),cpuNormal.toArray());assert(shaderNormal.clone().sub(new THREE.Vector4(...normal.toArray(),0)).length()>.0001,'actual weighted normal changed with its posed source joint');
 const model=new THREE.Matrix4().compose(vector([.3,-.2,1]),new THREE.Quaternion().setFromEuler(new THREE.Euler(.4,-.6,.2)),vector([-1.2,.7,2.3])).multiply(mesh.matrixWorld),camera=view([7,3,-8]);
 const inputs={position:shaderPosition.toArray().slice(0,3),normal:shaderNormal.toArray().slice(0,3),model,camera};
 close(viewRim(source(),inputs),originalVertexRim(source(),{...inputs,camera:camera.position.toArray()}));
 assert.equal(mesh.geometry,geometry);assert.equal(mesh.skeleton,skeleton);
});

test('only complete explicit finite rim properties enable the vertex contribution, with diagnostic zero fallback',async()=>{
 const full=source(),missing=source(),invalid=source();delete missing.floats._RimSign;invalid.colors._RimColor[1]=Infinity;
 assert.equal(nativeCharacterRimParameters(full).enabled,true);assert.equal(nativeCharacterRimParameters(missing).reason,'native-rim-properties-missing');assert.equal(nativeCharacterRimParameters(invalid).reason,'native-rim-properties-invalid');
 assert.deepEqual(nativeCharacterRim(missing),[0,0,0]);assert.deepEqual(nativeCharacterRim(invalid),[0,0,0]);
 const scene=new THREE.Group(),originals=[full,missing,invalid].map(native=>{const material=new THREE.MeshStandardMaterial();material.userData.nativeMaterial=native;scene.add(new THREE.Mesh(new THREE.BoxGeometry(),material));return material;});
 const owner=await prepareNativeCharacterMaterials({scene}),diagnostic=owner.diagnostics();assert.equal(diagnostic.rimMaterials,1);assert.equal(diagnostic.zeroRimMaterials,2);assert.equal(diagnostic.zeroRimReasons['native-rim-properties-missing'],1);assert.equal(diagnostic.zeroRimReasons['native-rim-properties-invalid'],1);assert.equal(diagnostic.nativeLiveLightingVerified,false);
 const material=scene.children[0].material,shader={uniforms:{},vertexShader:THREE.ShaderLib.matcap.vertexShader,fragmentShader:THREE.ShaderLib.matcap.fragmentShader};material.onBeforeCompile(shader);
 assert.equal(material.defines.NATIVE_CHARACTER_RIM,1);assert.equal(scene.children[1].material.defines.NATIVE_CHARACTER_RIM,0);assert.deepEqual(shader.uniforms.nativeCharacterRimColor.value.toArray(),full.colors._RimColor);assert.deepEqual(shader.uniforms.nativeCharacterVertexLight.value.toArray(),[1,1,1]);
 assert(shader.vertexShader.indexOf('nativeCharacterRimNormal=')>shader.vertexShader.indexOf('#include <project_vertex>'));
 assert.match(shader.vertexShader,/normalMatrix\*objectNormal/);assert.match(shader.vertexShader,/mat3\(modelViewMatrix\)\*objectNormal/);assert.match(shader.fragmentShader,/tint\*nativeCharacterLighting/);
 owner.dispose();scene.children.forEach((mesh,i)=>assert.equal(mesh.material,originals[i]));
});

test('source rim enters the fragment as vertex lighting and preserves native alpha',async()=>{
 const native=source(),normal=[1,.7,.2],position=[.4,-.1,.7],camera=view([3,2,9]),model=new THREE.Matrix4().makeScale(-1.3,.8,2),rim=originalVertexRim(native,{normal,position,model,camera:camera.position.toArray()}),base=[.3,.5,.7,.63],mask=[.7,.5,.2,1],cap=[.4,.6,.2,.8];
 const lighting=viewRim(native,{normal,position,model,camera}).map(x=>x+1),actual=nativeCharacterFragment(native,{base,mask,capA:cap,vertexLight:lighting}),asm=await fs.readFile('assets/cantina-modern-matcap/programs/458-17.asm','utf8'),cb={};for(let i=0;i<16;i++)cb[`cb0[${i}]`]=[0,0,0,0];cb['cb0[6]']=[1,0,0,0];
 const expected=execute(asm,{cb,inputs:{v1:[0,0,0,0],v2:[...rim.map(x=>x+1),1]},sample:slot=>[base,mask,cap][slot]}).o0;
 close(actual,expected);assert.equal(actual[3],nativeCharacterFragment(native,{base,mask,capA:cap,vertexLight:[1,1,1]})[3]);
});
