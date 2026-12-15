import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as T from 'three';
import {WebGLUniforms} from 'three/src/renderers/webgl/WebGLUniforms.js';
import {attachModernHolograms} from '../modern-cantina-holograms.js';
import {createHologramFactory} from '../assets/cantina-modern-hologram-shaders/factory.mjs';
import {installModernHologramUploadPolicy} from '../modern-cantina-hologram-uploads.js';

const source=JSON.parse(await fs.readFile('assets/cantina-modern-hologram-shaders/source.json'));
const resolveAsset=p=>'https://native-upload.invalid/'+p;
const fetcher=async url=>new Response(await fs.readFile(decodeURIComponent(new URL(url).pathname.slice(1))));

function textures(){
 const result=new Map();
 for(const meta of source.textures){
  // Synthetic sampler identities only; no raster or texture-quality claim.
  const t=new T.DataTexture(new Uint8Array([255,255,255,255]),1,1),s=meta.metadata.m_TextureSettings;
  t.colorSpace=T.NoColorSpace;t.flipY=false;t.generateMipmaps=false;t.minFilter=t.magFilter=s.m_FilterMode===0?T.NearestFilter:T.LinearFilter;
  t.wrapS=[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping][s.m_WrapU];t.wrapT=[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping][s.m_WrapV];t.anisotropy=s.m_Aniso;t.userData.nativeTextureId=meta.id;
  result.set(meta.id,t);
 }
 return result;
}
async function fixture(shared,{original=false,signal}={}){
 const b=source.bindings.find(b=>b.meshId==='unity default resources:10209'),m=source.meshes.find(m=>m.id===b.meshId),bytes=await fs.readFile('assets/cantina-modern/'+m.path),raw=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),geometry=new T.BufferGeometry();
 for(const name of ['position','normal','uv']){
  const a=m.attributes[name];let data=new Float32Array(raw,a.offset,a.count*a.itemSize),size=a.itemSize;
  if(name==='normal'&&size===4){data=Float32Array.from({length:a.count*3},(_,i)=>data[Math.floor(i/3)*4+i%3]);size=3;}
  geometry.setAttribute(name,new T.BufferAttribute(data,size));
 }
 const a=m.attributes.index,indices=new (a.type==='<u2'?Uint16Array:Uint32Array)(raw,a.offset,a.count*a.itemSize),selected=[];
 for(let i=0;i<b.groups.count;i++){const group=m.groups[b.groups.first+i];selected.push(...indices.slice(group.start,group.start+group.count));}
 geometry.setIndex(selected);for(const group of b.drawGroups)geometry.addGroup(group.start,group.count,group.materialIndex);
 const old=new T.MeshBasicMaterial();old.userData.nativeMaterialId=b.materialId;let i=0;for(const texture of shared.values())old['fixtureTexture'+i++]=texture;
 const object=new T.Mesh(geometry,[old]);object.userData.nativeRendererId=b.rendererId;
 const root=new T.Group(),unity=new T.Group(),scene=new T.Scene();unity.name='unity-native-space';unity.scale.z=-1;root.add(unity);unity.add(object);scene.add(root);scene.updateMatrixWorld(true);
 const frame={width:1280,height:720,projectionSign:1},before=new Map([[object,[old]]]);
 const api=await attachModernHolograms({room:{root},THREE:T,resolveAsset,fetcher,getFrame:()=>frame,signal,...(original?{sourceFactory:options=>createHologramFactory(options)}:{})});
 return {api,root,unity,scene,object,geometry,old,before,frame,material:object.material[0],group:geometry.groups[0],dispose(){api.dispose();geometry.dispose();old.dispose();}};
}
function renderer(){return {isWebGLRenderer:true,render(){},renderBufferDirect(){},info:{autoReset:true,render:{frame:1,calls:1}}};}
function hook(f,r,camera,object=f.object,group=f.group){return f.material.onBeforeRender(r,f.scene,camera,f.geometry,object,group);}
function values(material){return Object.fromEntries(Object.entries(material.uniforms).map(([key,{value}])=>[key,value?.isTexture?value:value?.toArray?value.toArray():value]));}

// Exercise Three's actual uniform serializers with an in-memory GL transport.
// The ordering models r187's material/camera refresh block followed by its
// uniformsNeedUpdate block. This establishes transport equivalence, not FPS.
function device(material){
 const state=new Map(),bound=new Map(),samplers=new Set(['uMain','uScan']);let unit=0,current=-1,currentCamera=null,uploads=0;
 const metadata=Object.entries(material.uniforms).map(([name,{value}])=>({name,size:1,type:samplers.has(name)?0x8b5e:value?.isMatrix4?0x8b5c:value?.isVector4?0x8b52:value?.isVector3?0x8b51:typeof value==='boolean'?0x8b56:0x1406}));
 const numbers=(name,args)=>state.set(name,args.map(Math.fround));
 const gl={ACTIVE_UNIFORMS:0x8b86,SAMPLER_2D_SHADOW:0x8b62,getProgramParameter:()=>metadata.length,getActiveUniform:(_,i)=>metadata[i],getUniformLocation:(_,name)=>name,
  uniform1f:(name,value)=>state.set(name,Math.fround(value)),uniform1i:(name,value)=>state.set(name,Number(value)),uniform3f:(name,...args)=>numbers(name,args),uniform4f:(name,...args)=>numbers(name,args),uniformMatrix4fv:(name,transpose,value)=>numbers(name,[...value])};
 const uniforms=new WebGLUniforms(gl,{}),seq=WebGLUniforms.seqWithValue(uniforms.seq,material.uniforms),transport={allocateTextureUnit:()=>unit++,setTexture2D:(texture,slot)=>bound.set(slot,texture)},r=renderer();
 const upload=()=>{uploads++;WebGLUniforms.upload(gl,seq,material.uniforms,transport);};
 return {r,get uploads(){return uploads;},begin({priorDraw=true,normalPreviousEnd=true}={}){r.info.render.frame++;r.info.render.calls=priorDraw?1:0;if(normalPreviousEnd){current=priorDraw?'other':-1;currentCamera=null;}},
  draw(f,camera){hook(f,r,camera);unit=0;const refresh=current!==material.id||currentCamera!==camera;current=material.id;currentCamera=camera;if(refresh)upload();if(material.uniformsNeedUpdate){upload();material.uniformsNeedUpdate=false;}r.info.render.calls++;
   return Object.fromEntries(metadata.map(({name})=>[name,samplers.has(name)?bound.get(state.get(name)):state.get(name)]));},
 };
}
function equalTransport(a,b){for(const key of Object.keys(a))if(a[key]?.isTexture)assert.equal(a[key],b[key],key);else assert.deepEqual(a[key],b[key],key);}

test('actual pinned factory preserves every current uniform and effective sampler binding while omitting only the first redundant upload',async()=>{
 const shared=textures(),samples=[...shared.values()],a=await fixture(shared,{original:true}),b=await fixture(shared),camera=new T.PerspectiveCamera(45,1.7,.1,5000),other=new T.PerspectiveCamera(51,1.2,.03,700),da=device(a.material),db=device(b.material);
 try{
  for(let i=0;i<16;i++){
   for(const f of [a,b]){f.root.position.set(i*.1,-.2,.3);f.unity.rotation.set(.02*i,.03*i,.01*i);f.unity.scale.set(.9,1.3,-.7);f.object.position.set(.2,.01*i,-.1);f.scene.updateMatrixWorld(true);f.frame.width=640+i;f.frame.height=480+i;f.frame.projectionSign=i%2?-1:1;f.api.update(i*.137);f.material.uniforms.uTint.value.set(.2+i*.01,.4,.6,.8);f.material.uniforms.uMain.value=samples[i%samples.length];}
   camera.position.set(.3+i*.01,1.2,3);camera.aspect=1.2+i*.01;camera.near=.01+i*.001;camera.far=400+i;camera.updateProjectionMatrix();camera.updateMatrixWorld(true);other.updateMatrixWorld(true);
   da.begin();db.begin();let ca=da.uploads,cb=db.uploads;
   equalTransport(da.draw(a,camera),db.draw(b,camera));assert.equal(da.uploads-ca,2);assert.equal(db.uploads-cb,1);assert.deepEqual(values(a.material),values(b.material));
   // A second same-camera pass needs the explicit upload even without a
   // material/camera change; a later camera pass retains the original flag.
   for(const [pass,passCamera] of [camera,other].entries()){
    for(const f of [a,b]){f.object.position.y+=.007;f.scene.updateMatrixWorld(true);f.frame.width++;f.api.update(i*.137+(pass+1)*.005);f.material.uniforms.uTint.value.w-=.01;f.material.uniforms.uMain.value=samples[(i+pass+1)%samples.length];}
    ca=da.uploads;cb=db.uploads;equalTransport(da.draw(a,passCamera),db.draw(b,passCamera));assert.equal(da.uploads-ca,db.uploads-cb);
   }
  }
  const secondA=device(a.material),secondB=device(b.material);secondA.begin();secondB.begin();equalTransport(secondA.draw(a,camera),secondB.draw(b,camera));assert.equal(secondA.uploads,2);assert.equal(secondB.uploads,1);
  assert.equal(a.material.vertexShader,b.material.vertexShader);assert.equal(a.material.fragmentShader,b.material.fragmentShader);
 }finally{a.dispose();b.dispose();for(const texture of shared.values())texture.dispose();}
});

test('unknown renderer/frame, first scene draw, foreign owner and later multipasses keep the native explicit-upload path',async()=>{
 const shared=textures(),f=await fixture(shared),camera=new T.PerspectiveCamera();camera.updateMatrixWorld(true);
 try{
  const cases=[{},Object.assign(renderer(),{isWebGLRenderer:false}),Object.assign(renderer(),{info:{autoReset:false,render:{frame:1,calls:3}}}),Object.assign(renderer(),{info:{autoReset:true,render:{frame:0,calls:3}}}),Object.assign(renderer(),{info:{autoReset:true,render:{frame:NaN,calls:3}}}),Object.assign(renderer(),{info:{autoReset:true,render:{frame:1,calls:0}}}),Object.assign(renderer(),{info:{autoReset:true,render:{frame:1}}})];
  for(const r of cases){f.material.uniformsNeedUpdate=false;hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true);}
  const r=renderer(),foreign=new T.Mesh(f.geometry,f.material);foreign.updateMatrixWorld(true);hook(f,r,camera,foreign);assert.equal(f.material.uniformsNeedUpdate,true);
  hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true,'foreign first draw prevents later owner clearing');
  r.info.render.frame++;hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,false);hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true,'same-frame second pass');
  r.info.render.frame++;f.material.forceSinglePass=false;hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true);f.material.forceSinglePass=true;
  const uncertain=renderer();uncertain.info.render.frame=NaN;hook(f,uncertain,camera);uncertain.info.render.frame=20;hook(f,uncertain,camera);assert.equal(f.material.uniformsNeedUpdate,true,'invalid frame history remains conservative');
 }finally{f.dispose();for(const texture of shared.values())texture.dispose();}
});

test('a render exception cannot strand uniforms when this material is first in the next frame',async()=>{
 const shared=textures(),a=await fixture(shared,{original:true}),b=await fixture(shared),camera=new T.PerspectiveCamera(),da=device(a.material),db=device(b.material);camera.updateMatrixWorld(true);
 try{
  da.begin();db.begin();da.draw(a,camera);db.draw(b,camera);
  // No successful end/reset: material ID and camera remain current.
  da.begin({priorDraw:false,normalPreviousEnd:false});db.begin({priorDraw:false,normalPreviousEnd:false});
  a.api.update(2);b.api.update(2);camera.position.x=.7;camera.updateMatrixWorld(true);
  const ca=da.uploads,cb=db.uploads;equalTransport(da.draw(a,camera),db.draw(b,camera));assert.equal(da.uploads-ca,1);assert.equal(db.uploads-cb,1);
 }finally{a.dispose();b.dispose();for(const texture of shared.values())texture.dispose();}
});

test('failed native validation is atomic, changing render context is conservative, and disposal restores the prior hook',async()=>{
 const shared=textures(),f=await fixture(shared,{original:true}),camera=new T.PerspectiveCamera(),r=renderer();camera.updateMatrixWorld(true);
 const prior=f.material.onBeforeRender,restore=installModernHologramUploadPolicy({THREE:T,root:f.root,before:f.before,source}),installed=f.material.onBeforeRender;
 try{
  assert.notEqual(installed,prior);hook(f,r,camera);const saved=values(f.material);f.material.uniformsNeedUpdate=false;
  f.unity.matrixWorld.elements[0]=NaN;r.info.render.frame++;
  assert.throws(()=>hook(f,r,camera),/Missing finite source matrix/);assert.deepEqual(values(f.material),saved);assert.equal(f.material.uniformsNeedUpdate,false);
  f.scene.updateMatrixWorld(true);hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true,'failed first hook does not allow later first-draw optimization');
  r.info.render.frame++;const position=camera.getWorldPosition;camera.getWorldPosition=function(value){r.info.render.frame++;return position.call(this,value);};
  hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true);camera.getWorldPosition=position;hook(f,r,camera);assert.equal(f.material.uniformsNeedUpdate,true);
  restore();assert.equal(f.material.onBeforeRender,prior);restore();
  const again=installModernHologramUploadPolicy({THREE:T,root:f.root,before:f.before,source});f.material.dispose();assert.equal(f.material.onBeforeRender,prior);again();
 }finally{restore();f.dispose();for(const texture of shared.values())texture.dispose();}
});

test('default bridge cleanup restores native hooks while custom factories and pre-shared materials stay untouched',async()=>{
 const shared=textures(),controller=new AbortController(),f=await fixture(shared,{signal:controller.signal}),custom=await fixture(shared,{original:true}),camera=new T.PerspectiveCamera();camera.updateMatrixWorld(true);
 try{
  const installed=f.material.onBeforeRender;let disposedWithNativeHook=false;f.material.addEventListener('dispose',()=>{disposedWithNativeHook=f.material.onBeforeRender!==installed;});controller.abort();assert(disposedWithNativeHook);assert.equal(f.object.material[0],f.old);
  hook(custom,renderer(),camera);assert.equal(custom.material.uniformsNeedUpdate,true,'custom sourceFactory retains native flag');
  const prior=custom.material.onBeforeRender,alias=new T.Mesh(custom.geometry,[custom.material]);custom.root.add(alias);
  const restore=installModernHologramUploadPolicy({THREE:T,root:custom.root,before:custom.before,source});assert.equal(custom.material.onBeforeRender,prior);restore();custom.root.remove(alias);
  const policy=installModernHologramUploadPolicy({THREE:{...T,REVISION:'188'},root:custom.root,before:custom.before,source});assert.equal(custom.material.onBeforeRender,prior);policy();
  const restoreExternal=installModernHologramUploadPolicy({THREE:T,root:custom.root,before:custom.before,source}),external=()=>{};custom.material.onBeforeRender=external;restoreExternal();assert.equal(custom.material.onBeforeRender,external);custom.material.onBeforeRender=prior;
 }finally{f.dispose();custom.dispose();for(const texture of shared.values())texture.dispose();}
});
