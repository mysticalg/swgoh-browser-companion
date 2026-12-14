import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {nativeMaterialKind,menuInterval,menuPixelRatio,nextPixelRatio,prepareCantinaRender,cantinaModelKey,advanceMenuClock,applyCantinaTextureFiltering} from '../cantina-render.js';

test('texture filtering respects hardware limits, mode changes and shared maps',()=>{
 const texture=new THREE.Texture(),material=new THREE.MeshBasicMaterial({map:texture}),root=new THREE.Group();root.add(new THREE.Mesh(new THREE.PlaneGeometry(),material),new THREE.Mesh(new THREE.PlaneGeometry(),material));const renderer={capabilities:{getMaxAnisotropy:()=>4}};
 assert.equal(applyCantinaTextureFiltering(root,renderer,'high'),1);assert.equal(texture.anisotropy,4);const version=texture.version;applyCantinaTextureFiltering(root,renderer,'high');assert.equal(texture.version,version);applyCantinaTextureFiltering(root,renderer,'economy');assert.equal(texture.anisotropy,1);
 const imageTexture=new THREE.Texture({width:256,height:128});imageTexture.minFilter=THREE.LinearFilter;const shader=new THREE.ShaderMaterial({uniforms:{nativeImage:{value:imageTexture}}});root.add(new THREE.Mesh(new THREE.PlaneGeometry(),shader));applyCantinaTextureFiltering(root,renderer,'high');assert.equal(imageTexture.minFilter,THREE.LinearMipmapLinearFilter);assert.equal(imageTexture.generateMipmaps,true);assert.equal(imageTexture.anisotropy,4);
});
test('native shader families and adaptive cadence retain inexpensive unlit rendering',()=>{
 assert.equal(nativeMaterialKind({shader:'Custom/Holo/Holo Unlit(No Lightmap)'}),'hologram');
 assert.equal(nativeMaterialKind({shader:'Custom/Unlit/Texture (Lightmap)'}),'unlit');
 assert.equal(nativeMaterialKind({shader:'Custom/MatCap/Master Lit'}),'lit');
 assert.equal(menuInterval(true),menuInterval(false));assert.equal(Math.round(1000/menuInterval(false)),60);assert.equal(Math.round(1000/menuInterval(false,'economy')),30);
 assert.equal(nextPixelRatio(1.25,1.25,80,33),1.15);assert.equal(nextPixelRatio(.5,1.25,80,33),.5);
});

test('frame pacing retains the requested cadence on 60, 75 and 144 Hz displays',()=>{
 for(const hz of [60,75,144])for(const fps of [30,60]){
  let clock=0,frames=0;
  for(let i=1;i<=hz*10;i++){const next=advanceMenuClock(i*1000/hz,clock,1000/fps);if(next!==null){clock=next;frames++;}}
  assert.ok(Math.abs(frames-fps*10)<=2,`${hz} Hz / ${fps} FPS produced ${frames} frames`);
 }
});

test('live GP and level updates retain models while portrait and account changes replace them',()=>{
 const account={allyCode:'123',name:'Alt',level:12,highestGalacticPower:900,portraitId:'portrait1'};
 const key=rows=>cantinaModelKey(rows,row=>row.portraitId);
 assert.equal(key([account]),key([{...account,level:13,highestGalacticPower:1100,name:'Changed'}]));
 assert.notEqual(key([account]),key([{...account,portraitId:'portrait2'}]));
 assert.notEqual(key([account]),key([{...account,allyCode:'456'}]));
});

test('native terrain layers retain independent transforms and single-pass unlit materials',async()=>{
 const root=new THREE.Group(),material=new THREE.MeshStandardMaterial({map:new THREE.Texture()});
 material.userData.nativeMaterial={shader:'Custom/Env/3Tex Masked Mixer',colors:{},textures:{_MaskTex:{index:0},_Layer2Tex:{index:1,scale:[2,3],offset:[.1,.2]},_Layer3Tex:{index:2}}};
 const mesh=new THREE.Mesh(new THREE.PlaneGeometry(),material);root.add(mesh);
 const textures=[new THREE.Texture(),new THREE.Texture(),new THREE.Texture()];
 await prepareCantinaRender({scene:root,parser:{getDependency:async(_,index)=>textures[index]},asset:{}},new THREE.Scene());
 assert.ok(mesh.material.isMeshBasicMaterial);assert.equal(root.matrixWorldAutoUpdate,false);
 const shader={uniforms:{},vertexShader:'#include <uv_vertex>',fragmentShader:'#include <map_fragment>'};mesh.material.onBeforeCompile(shader);
 assert.deepEqual(shader.uniforms.cantinaLayer2TexST.value.toArray(),[2,3,.1,-2.2]);
 assert.equal(textures[1].colorSpace,THREE.NoColorSpace);assert.equal(textures[0].colorSpace,THREE.NoColorSpace);
 assert.match(shader.fragmentShader,/layerMask.r/);assert.match(shader.fragmentShader,/layerMask.g/);
});
test('native mesh culling and collision nodes survive material conversion',async()=>{
 const scene=new THREE.Scene(),root=new THREE.Group();scene.add(root);root.position.x=5;
 const material=new THREE.MeshStandardMaterial();material.userData.nativeMaterial={shader:'Custom/Unlit/Texture (Lightmap)',colors:{_Tint:[.5,.5,.5,1]},floats:{},textures:{}};
 const meshes=[];for(const x of [1,4]){const mesh=new THREE.Mesh(new THREE.BoxGeometry(),material);mesh.position.x=x;root.add(mesh);meshes.push(mesh);}
 scene.updateMatrixWorld(true);const expected=new THREE.Box3().setFromObject(root);
 const result=await prepareCantinaRender({scene:root,asset:{}},scene);
 assert.equal(result.batches,0);assert.ok(meshes.every(mesh=>mesh.visible&&mesh.frustumCulled));assert.equal(meshes.length,root.children.length);
 assert.ok(expected.equals(new THREE.Box3().setFromObject(root)));
 assert.ok(meshes.every(mesh=>mesh.material.isMeshBasicMaterial&&!mesh.matrixAutoUpdate));
});

test('native hologram pass uses back-face culling and writes depth',async()=>{
 const scene=new THREE.Scene(),root=new THREE.Group();scene.add(root);
 const material=new THREE.MeshStandardMaterial({side:THREE.DoubleSide});
 material.userData.nativeMaterial={shader:'Custom/Holo/Holo Unlit(No Lightmap)',colors:{},floats:{},textures:{}};
 const mesh=new THREE.Mesh(new THREE.BoxGeometry(),material);root.add(mesh);
 await prepareCantinaRender({scene:root,asset:{}},scene);
 assert.ok(mesh.material.transparent);assert.ok(mesh.material.forceSinglePass);assert.equal(mesh.material.depthWrite,true);assert.equal(mesh.material.side,THREE.FrontSide);
});

test('3D pixel budget bounds high-DPI and large displays without upscaling small screens',()=>{
 for(const [width,height,dpr] of [[1920,1080,2],[3840,2160,2],[7680,4320,1],[2560,1440,1.5],[900,600,1]]){
  const ratio=menuPixelRatio(width,height,dpr,'balanced');
  assert.ok(width*height*ratio*ratio<=1920*1080+1);
  assert.ok(ratio<=dpr&&ratio<=1.25);
 }
 assert.equal(menuPixelRatio(900,600,1),1);
 assert.equal(menuPixelRatio(3840,2160,2,'balanced'),.5);
 assert.equal(menuPixelRatio(7680,4320,1,'balanced'),.25);
 assert.equal(menuPixelRatio(3840,2160,1,'high'),1);
 assert.equal(nextPixelRatio(1,1,45,1000/60,'high'),1);
});
test('adaptive resolution reacts to missed idle frames without exceeding a small pixel ceiling',()=>{
 assert.equal(nextPixelRatio(1,1,42,1000/30),.9);
 assert.equal(nextPixelRatio(.5,.5,70,1000/30),.5);
 assert.equal(nextPixelRatio(.25,.25,70,1000/30),.25);
 assert.equal(nextPixelRatio(.9,1,35,1000/30),.9);
 assert.equal(nextPixelRatio(.9,1,33.3,1000/30),.95);
});

test('holograms use extracted tint and opacity instead of fixed browser values',async()=>{
 const root=new THREE.Group(),source=new THREE.MeshStandardMaterial({color:0xffffff});
 source.userData.nativeMaterial={shader:'Custom/Holo/Holo Unlit(No Lightmap)',colors:{_Tint:[.25,.5,.75,1]},floats:{_TransparencyAmt:.4},textures:{}};
 const mesh=new THREE.Mesh(new THREE.BoxGeometry(),source);root.add(mesh);
 await prepareCantinaRender({scene:root,asset:{}},new THREE.Scene());
 assert.deepEqual(mesh.material.color.toArray(),[.5,1,1.5]);
 assert.equal(mesh.material.opacity,.4);
 assert.equal(mesh.material.forceSinglePass,true);
});
