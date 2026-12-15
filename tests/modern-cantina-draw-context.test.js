import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as T from 'three';
import {createModernCantinaDrawContext} from '../modern-cantina-draw-context.js';
import {attachModernHolograms} from '../modern-cantina-holograms.js';
import {attachModernMatcap,modernMatcapReviewFrame} from '../modern-cantina-matcap.js';
import {createModernCantinaRoom} from '../assets/cantina-modern-runtime/room.mjs';

// Keep the original clone/invert sequences independent of the optimized path.
function originalHologram(unity,object,camera){
 const inverse=unity.matrixWorld.clone().invert(),view=camera.matrixWorldInverse.clone().multiply(unity.matrixWorld);
 const nativeProjection=camera.projectionMatrix.clone(),e=nativeProjection.elements;
 for(const i of [2,6,10,14])e[i]=.5*(e[i]+e[i+1]);
 return {objectToWorld:inverse.clone().multiply(object.matrixWorld),worldToView:view,nativeProjection,rasterProjection:camera.projectionMatrix,cameraPosition:camera.getWorldPosition(new T.Vector3()).applyMatrix4(inverse)};
}
function originalMatcap(unity,object,camera,time,size){
 const inverse=unity.matrixWorld.clone().invert(),world=inverse.clone().multiply(object.matrixWorld),view=camera.matrixWorldInverse.clone().multiply(unity.matrixWorld),p=camera.projectionMatrix.clone(),pos=camera.getWorldPosition(new T.Vector3()).applyMatrix4(inverse);
 for(const i of [2,6,10,14])p.elements[i]=.5*(p.elements[i]+p.elements[i+1]);
 if(!size?.every(n=>Number.isFinite(n)&&n>0))throw Error('Actual drawing-buffer dimensions or explicit parent viewport required');
 return {output:'raw-Gamma-no-encoding',coordinates:'Unity-local-LH/column-major/D3D-clip01',named:{unity_ObjectToWorld:world.toArray(),unity_WorldToObject:world.clone().invert().toArray(),unity_MatrixV:view.toArray(),unity_MatrixVP:p.clone().multiply(view).toArray(),glstate_matrix_projection:p.toArray(),_WorldSpaceCameraPos:[...pos.toArray(),1],_Time:[time/20,time,time*2,time*3],_ProjectionParams:[1,camera.near,camera.far,1/camera.far],_ScreenParams:[size[0],size[1],1+1/size[0],1+1/size[1]]}};
}
function setup(){
 const unity=new T.Group(),parent=new T.Group(),camera=new T.PerspectiveCamera(45,1.7,.1,5000),objects=[new T.Object3D(),new T.Object3D()];
 parent.add(camera);camera.position.set(1,2,3);camera.updateWorldMatrix(true,false);
 return {unity,parent,camera,objects};
}
const hologramValues=c=>Object.fromEntries(Object.entries(c).map(([k,v])=>[k,v.toArray()]));
function exact(actual,expected,label){
 assert.deepEqual(actual,expected,label);
 // assert/strict deep equality also distinguishes signed zero and accepts NaN.
}

test('native draw contexts exactly match original operations across changing matrices, camera projections and repeated borrowed-buffer use',()=>{
 const a=setup(),b=setup(),draw=createModernCantinaDrawContext({THREE:T,unity:b.unity});
 let seed=417;const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/2**32);
 for(let i=0;i<180;i++){
  const position=[random()*7-3,random()*4-2,random()*8-4],rotation=[random()-.5,random()-.5,random()-.5];
  const scale=[i%7===0?-1.2:1.1,.3+random()*2,i%11===0?0:.5+random()];
  const world=new T.Matrix4().compose(new T.Vector3(...position),new T.Quaternion().setFromEuler(new T.Euler(...rotation)),new T.Vector3(...scale));
  for(const state of [a,b]){
   if(i%3===0)state.unity.matrixWorld.copy(world);
   if(i%4===0)state.parent.position.set(...rotation);
   if(i%5===0){state.camera.position.set(...position);state.camera.rotation.set(...rotation);}
   if(i%6===0){state.camera.near=.03+i*.001;state.camera.far=300+i*7;state.camera.aspect=.8+i*.01;state.camera.fov=35+i*.1;state.camera.updateProjectionMatrix();}
   if(i%9===0)state.camera.matrixWorldInverse.elements[12]+=.03125;
   state.objects[0].matrixWorld.copy(world);state.objects[1].matrixWorld.makeTranslation(...rotation);
  }
  for(let j=0;j<4;j++){
   const object=j%2,time=i*.137+j*.003,size=[1280+i,720+j];
   if(j%2===0)exact(hologramValues(draw.hologram(b.objects[object],b.camera)),hologramValues(originalHologram(a.unity,a.objects[object],a.camera)),`hologram ${i}/${j}`);
   else exact(draw.matcap(b.objects[object],b.camera,time,size),originalMatcap(a.unity,a.objects[object],a.camera,time,size),`matcap ${i}/${j}`);
  }
 }
 for(const value of [-0,+0,NaN,Infinity,1]){
  a.unity.matrixWorld.elements[12]=value;b.unity.matrixWorld.elements[12]=value;
  exact(draw.matcap(b.objects[0],b.camera,1,[640,480]),originalMatcap(a.unity,a.objects[0],a.camera,1,[640,480]),`special scalar ${String(value)}`);
 }
});

test('MatCap frame arrays remain caller-owned and invalid viewport/camera failures do not poison reuse',()=>{
 const a=setup(),b=setup(),draw=createModernCantinaDrawContext({THREE:T,unity:b.unity});
 const first=draw.matcap(b.objects[0],b.camera,1,[1280,800]),saved=structuredClone(first);
 b.objects[1].matrixWorld.makeTranslation(3,4,5);b.camera.position.x+=2;
 const second=draw.matcap(b.objects[1],b.camera,2,[640,480]);
 exact(first,saved,'retained frame');
 for(const key of Object.keys(first.named))assert.notEqual(first.named[key],second.named[key],key);
 for(const value of Object.values(first.named))value.fill(12345);
 a.objects[1].matrixWorld.makeTranslation(3,4,5);a.camera.position.x+=2;
 // Bring the independent camera through the same two samples, preserving the
 // original getWorldPosition update order before testing recovery.
 originalMatcap(a.unity,a.objects[0],a.camera,2,[640,480]);
 for(const size of [undefined,[0,480],[640,NaN]]){
  assert.throws(()=>draw.matcap(b.objects[1],b.camera,2,size),/Actual drawing-buffer/);
  assert.throws(()=>originalMatcap(a.unity,a.objects[1],a.camera,2,size),/Actual drawing-buffer/);
 }
 const getPosition=b.camera.getWorldPosition;
 b.unity.matrixWorld.makeTranslation(2,3,4);b.camera.getWorldPosition=()=>{throw Error('camera failed');};
 assert.throws(()=>draw.hologram(b.objects[1],b.camera),/camera failed/);
 b.camera.getWorldPosition=getPosition;a.unity.matrixWorld.copy(b.unity.matrixWorld);
 exact(draw.matcap(b.objects[1],b.camera,3,[320,240]),originalMatcap(a.unity,a.objects[1],a.camera,3,[320,240]),'after rejected draws');
});

test('unchanged-camera draws reuse matrix storage while preserving every current object world and shared owner isolation',()=>{
 let constructed=0,inverted=0;
 class Matrix4 extends T.Matrix4{constructor(){super();constructed++;}invert(){inverted++;return super.invert();}}
 const THREE={...T,Matrix4},a=setup(),draw=createModernCantinaDrawContext({THREE,unity:a.unity});
 assert.equal(createModernCantinaDrawContext({THREE,unity:a.unity}),draw);
 draw.hologram(a.objects[0],a.camera);const before={constructed,inverted};
 for(let i=0;i<100;i++){a.objects[0].matrixWorld.elements[12]=i*.01;const c=draw.hologram(a.objects[0],a.camera);assert.equal(c.objectToWorld.elements[12],i*.01);}
 assert.equal(constructed,before.constructed);assert.equal(inverted,before.inverted);
 const other=setup(),otherDraw=createModernCantinaDrawContext({THREE,unity:other.unity});
 assert.notEqual(otherDraw,draw);assert.notEqual(createModernCantinaDrawContext({THREE:T,unity:a.unity}),draw);
 const oldView=draw.hologram(a.objects[0],a.camera).worldToView.toArray();other.camera.position.z=19;otherDraw.hologram(other.objects[0],other.camera);
 exact(draw.hologram(a.objects[0],a.camera).worldToView.toArray(),oldView,'separate room cache');
});

test('injected hologram factories retain fresh matrix and camera-position ownership',async()=>{
 const {unity,camera,objects}=setup(),root=new T.Group();unity.name='unity-native-space';root.add(unity);let drawContext;
 const api=await attachModernHolograms({room:{root},THREE:T,resolveAsset:p=>p,fetcher:async()=>new Response(new Uint8Array()),getFrame:()=>({width:640,height:480,projectionSign:1}),sourceFactory:async options=>{
  drawContext=options.drawContext;return {attach:async()=>{},update(){},diagnostics:()=>({}),dispose(){}};
 }});
 try{
  const first=drawContext(objects[0],camera),saved=hologramValues(first);objects[1].matrixWorld.makeTranslation(2,3,4);
  const second=drawContext(objects[1],camera);
  for(const key of ['objectToWorld','worldToView','nativeProjection','cameraPosition'])assert.notEqual(first[key],second[key],key);
  exact(hologramValues(first),saved,'custom factory retained values');
 }finally{api.dispose();}
});

test('actual MatCap draw hooks preserve custom getFrame ownership and leave uniforms atomic on rejected input',async()=>{
 const resolveAsset=p=>'https://draw-context.invalid/'+p,image=async()=>({width:1,height:1,close(){}}),frames=[];
 const fetcher=async(url,{signal}={})=>{signal?.throwIfAborted();return new Response(await fs.readFile(decodeURIComponent(new URL(url).pathname.slice(1))));};
 const priorImage=globalThis.createImageBitmap;globalThis.createImageBitmap=image;let room,matcap;
 try{
  room=await createModernCantinaRoom({THREE:T,resolveAsset,fetcher,nativeGlobals:{lightmapDecodeMultiplier:5,fog:null}});
  matcap=await attachModernMatcap({room,THREE:T,resolveAsset,fetcher,imageDecoder:image,getFrame:context=>{frames.push(context.derived);return modernMatcapReviewFrame(context);}});
  matcap.update(1.5);const unity=room.root.children.find(o=>o.name==='unity-native-space');let object;
  room.root.traverse(o=>{if(o.userData.nativeRendererId==='4478')object=o;});
  const camera=new T.PerspectiveCamera();camera.position.set(1,2,3);camera.updateMatrixWorld(true);room.root.updateMatrixWorld(true);
  let width=1280;const renderer={getDrawingBufferSize:v=>v.set(width,800)},material=[object.material].flat()[0];
  const draw=()=>object.onBeforeRender(renderer,null,camera,object.geometry,material);
  const uniforms=()=>[0,1,2,3,4].map(c=>material.uniforms['c'+c].value.map(v=>v.toArray()));
  draw();const retained=structuredClone(frames[0]);draw();exact(frames[0],retained,'retained custom frame');
  for(const key of Object.keys(frames[0].named))assert.notEqual(frames[0].named[key],frames[1].named[key],key);
  frames[0].named.unity_MatrixV.fill(12345);draw();exact(frames[2],originalMatcap(unity,object,camera,1.5,[1280,800]),'custom mutation isolated');
  const before=uniforms(),count=frames.length;width=0;
  assert.throws(draw,/Actual drawing-buffer/);assert.equal(frames.length,count);exact(uniforms(),before,'invalid viewport leaves uniforms');width=1280;
  const original=unity.matrixWorld.elements[0];unity.matrixWorld.elements[0]=NaN;
  assert.throws(draw,/Required native input/);exact(uniforms(),before,'invalid native matrix leaves uniforms');unity.matrixWorld.elements[0]=original;
  draw();exact(frames.at(-1),originalMatcap(unity,object,camera,1.5,[1280,800]),'recovery after rejected matrix');
 }finally{matcap?.dispose();room?.dispose();globalThis.createImageBitmap=priorImage;}
});
