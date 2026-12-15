import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as T from 'three';
import {createModernCantinaRoom} from '../assets/cantina-modern-runtime/room.mjs';
import {attachModernPlanets,planet837MaterialValues,PLANET837_BINDINGS} from '../modern-cantina-planets.js';
import {packPlanet837Uniforms} from '../modern-cantina-planet-shaders.js';
const source=JSON.parse(await fs.readFile('assets/cantina-modern/scene-spec.json')),shader=source.shaders.find(s=>s.id==='resources.assets:837'),meta=source.meshes.find(m=>m.id==='unity default resources:10207'),raw=await fs.readFile('assets/cantina-modern/'+meta.path),buffer=raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),cache=new Map();
const resolveAsset=p=>'https://planet.invalid/starwars/'+p;
async function fetcher(url,{signal}={}){signal?.throwIfAborted();const u=new URL(url);assert.equal(u.origin,'https://planet.invalid');assert(u.pathname.startsWith('/starwars/assets/cantina-modern/'));const path=decodeURIComponent(u.pathname.slice(10));if(!cache.has(path))cache.set(path,await fs.readFile(path));return new Response(cache.get(path));}
const image=async raw=>{const b=new DataView(raw);return {width:b.getUint32(16),height:b.getUint32(20),close(){}};};
function fixture(){
 const root=new T.Group(),unity=new T.Group();unity.name='unity-native-space';unity.scale.z=-1;root.add(unity);root.userData={nativeRoomVariant:'modern',sourceRoot:'env_home_pre',baseCommit:'1e21851b8f3f6ac8711b7c41db4c126d496114c5'};let dead=false;
 const objects=new Map();
 for(const binding of PLANET837_BINDINGS){
  const g=new T.BufferGeometry();for(const name of ['position','normal','uv']){const a=meta.attributes[name];g.setAttribute(name,new T.BufferAttribute(new Float32Array(new Float32Array(buffer,a.offset,a.bytes/4)),a.itemSize));}
  const a=meta.attributes.index;g.setIndex(Array.from(new Uint32Array(buffer,a.offset,a.bytes/4)));g.addGroup(0,2304,0);
  const m=new T.MeshBasicMaterial();m.userData.nativeMaterialId=binding.material;const o=new T.Mesh(g,[m]);o.userData={nativeRendererId:binding.renderer,nativeNodeId:binding.node,staticBatched:false};o.visible=false;const r=source.renderers.find(r=>r.id===binding.renderer);o.matrixAutoUpdate=false;o.matrix.fromArray(r.geometryWorldMatrix);unity.add(o);objects.set(binding.renderer,o);
 }
 root.updateMatrixWorld(true);
 return {root,objects,isDisposed:()=>dead,dispose(){dead=true;root.traverse(o=>{o.geometry?.dispose();for(const m of [o.material].flat().filter(Boolean))m.dispose();});}};
}
export function reviewFrame({derived}){
 return {policy:'APP-explicit-review',provenance:'Synthetic controlled test lighting; active native Home buffers unobserved',coordinates:derived.coordinates,named:{...derived.named,
  _LightColor0:[.41,.32,.23,1],_WorldSpaceLightPos0:[.2,.8,.5,0],glstate_lightmodel_ambient:[.02,.03,.04,1],
  unity_SHAr:[.01,.02,.03,.18],unity_SHAg:[.02,.01,.03,.16],unity_SHAb:[.01,.03,.02,.14],unity_SHBr:[.01,.01,.02,.01],unity_SHBg:[.01,.02,.01,.01],unity_SHBb:[.02,.01,.01,.01],unity_SHC:[.01,.02,.03,0]}};
}
function draw(room,id='3498',width=320,height=200){
 const o=room.objects?.get(id)||(()=>{let result;room.root.traverse(n=>{if(n.userData.nativeRendererId===id)result=n;});return result;})(),camera=new T.PerspectiveCamera(40,width/height,.1,5000);camera.position.set(2,3,-4);camera.lookAt(0,1,3);camera.updateMatrixWorld(true);
 o.onBeforeRender({getDrawingBufferSize:v=>v.set(width,height)},null,camera,o.geometry,[o.material].flat()[0]);return [o.material].flat()[0];
}
const attach=(r,extra={})=>attachModernPlanets({room:r,THREE:T,resolveAsset,fetcher,imageDecoder:image,getFrame:reviewFrame,...extra});
test('all actual source material values and complete current frame buffers pack native offsets, f32 and owned storage',()=>{
 const frame=reviewFrame({derived:{coordinates:'Unity-local-LH/column-major/D3D-clip01',named:{unity_ObjectToWorld:new T.Matrix4().toArray(),unity_MatrixVP:new T.Matrix4().toArray(),_WorldSpaceCameraPos:[2,3,4,1],_Time:[-0,1,2,3],_ProjectionParams:[1,.1,5000,.0002],_ScreenParams:[320,200,1+1/320,1+1/200]}}});
 for(const id of ['resources.assets:20','resources.assets:21','resources.assets:26']){
  const values=planet837MaterialValues(source.materials.find(m=>m.id===id),shader),p=packPlanet837Uniforms(values,frame);
  assert.equal(p.cb0[72],Math.fround(.15199999511241913));assert.equal(p.cb0[52],Math.fround(values._RimPower));assert.equal(p.cb0[53],Math.fround(values._AtmoMaskScale));assert.equal(p.cb0[65],Math.fround(values._CoastHard));assert.equal(p.cb0[66],Math.fround(values._BlendOffset));assert(Object.is(p.cb1[0],-0));assert.deepEqual([...p.cb3],frame.named.unity_ObjectToWorld);assert.deepEqual([...p.cb4.slice(68)],frame.named.unity_MatrixVP);assert.deepEqual([...p.cb2.slice(156,160)],frame.named.unity_SHAr.map(Math.fround));
  p.cb0[0]=900;assert.notEqual(packPlanet837Uniforms(values,frame).cb0[0],900);
 }
 for(const key of ['unity_SHC','_ScreenParams','glstate_lightmodel_ambient','_Time']){
  const bad=structuredClone(frame);delete bad.named[key];assert.throws(()=>packPlanet837Uniforms(planet837MaterialValues(source.materials.find(m=>m.id==='resources.assets:20'),shader),bad),/Complete/);
 }
 const dynamic=structuredClone(frame);let reads=0;Object.defineProperty(dynamic.named._Time,'0',{get(){reads++;return reads===1?-0:Infinity;}});
 const once=packPlanet837Uniforms(planet837MaterialValues(source.materials.find(m=>m.id==='resources.assets:20'),shader),dynamic);assert.equal(reads,1);assert(Object.is(once.cb1[0],-0));
});
test('three bindings retain geometry, visibility and hooks; physical viewport/time and original pass state reach uniforms',async()=>{
 const r=fixture(),original=new Map([...r.objects].map(([id,o])=>[id,{material:o.material,geometry:o.geometry,visible:o.visible,hook:o.onBeforeRender}]));let disposed=0;for(const o of r.objects.values()){o.geometry.addEventListener('dispose',()=>disposed++);o.material[0].addEventListener('dispose',()=>disposed++);}
 const p=await attach(r);assert.equal(p.diagnostics().rendererIds.length,3);assert.equal(p.diagnostics().visibilityChanged,false);await assert.rejects(attach(r),/already/);
 p.update(2.3);for(const id of r.objects.keys()){
  const m=draw(r,id);assert(m.isShaderMaterial);assert.equal(m.depthWrite,true);assert.equal(m.depthFunc,T.LessEqualDepth);assert.equal(m.side,T.FrontSide);assert.equal(m.blendSrc,T.SrcAlphaFactor);assert.equal(m.blendDst,T.OneMinusSrcAlphaFactor);assert.equal(m.blendSrcAlpha,T.SrcAlphaFactor);assert.equal(m.blendDstAlpha,T.OneMinusSrcAlphaFactor);assert.equal(m.toneMapped,false);assert.equal(m.uniforms.cb1.value[1],Math.fround(2.3));assert.equal(m.uniforms.cb1.value[24],320);assert.equal(m.uniforms.cb1.value[25],200);assert.equal(m.uniforms.pScan.value.magFilter,T.NearestFilter);
  assert.equal(r.objects.get(id).geometry,original.get(id).geometry);assert.equal(r.objects.get(id).visible,original.get(id).visible);
 }
 assert.equal(p.diagnostics().nativeActiveLightingVerified,false);assert.equal(p.diagnostics().lastFrame.policy,'APP-explicit-review');assert.throws(()=>p.update(-1),/clock/);p.dispose();p.dispose();assert.equal(disposed,0);assert.equal(p.diagnostics().ownedTextures,0);assert.equal(p.diagnostics().ownedImages,0);
 for(const[id,o]of r.objects){assert.equal(o.material,original.get(id).material);assert.equal(o.onBeforeRender,original.get(id).hook);}r.dispose();
});
test('original prior hook precedes complete frame callback; failure commits no partial material uniforms',async()=>{
 const r=fixture(),o=r.objects.get('3498'),order=[];o.onBeforeRender=()=>order.push('prior');let broken=false;
 const p=await attach(r,{getFrame:args=>{order.push('frame');const f=reviewFrame(args);if(broken)f.named.unity_SHBb=[0,0,Infinity,0];return f;}});const m=draw(r);assert.deepEqual(order,['prior','frame']);const before=Object.fromEntries(['cb0','cb1','cb2','cb3','cb4'].map(k=>[k,[...m.uniforms[k].value]]));broken=true;p.update(12);
 assert.throws(()=>draw(r),/finite/);for(const[k,a]of Object.entries(before))assert.deepEqual([...m.uniforms[k].value],a);
 broken=false;o.geometry.attributes.position.array[0]+=.01;assert.throws(()=>draw(r),/attribute values/);p.dispose();r.dispose();
});
test('bad source hash, changed source geometry, frame overflow and physical viewport mismatch fail closed',async()=>{
 const r=fixture(),o=r.objects.get('3498'),before=o.material;
 await assert.rejects(attach(r,{fetcher:async(url,opts)=>{const res=await fetcher(url,opts);return url.endsWith('scene-spec.json')?new Response((await res.text())+' '):res;}}),/hash/);assert.equal(o.material,before);
 o.geometry.index.array[0]=500;await assert.rejects(attach(r),/indices/);assert.equal(o.material,before);r.dispose();
 for(const mode of ['overflow','viewport']){const r=fixture(),p=await attach(r,{getFrame:args=>{const f=reviewFrame(args);if(mode==='overflow')f.named._Time[0]=1e40;else f.named._ScreenParams[0]=111;return f;}});assert.throws(()=>draw(r),mode==='overflow'?/finite/:/viewport/);p.dispose();r.dispose();}
});
test('frame callbacks cannot commit to disposed materials or replace canonical uniform bindings',async()=>{
 for(const mode of ['dispose','uniform','sampler']){
  const r=fixture();let p,trigger=false;
  p=await attach(r,{getFrame:args=>{const f=reviewFrame(args);if(trigger){const m=r.objects.get('3498').material[0];if(mode==='dispose')p.dispose();else if(mode==='uniform')m.uniforms.cb2.value=new Float32Array(184);else m.uniforms.pScan.value=new T.Texture();}return f;}});
  const m=draw(r),before=[...m.uniforms.cb0.value];trigger=true;p.update(3.7);
  assert.throws(()=>draw(r),mode==='dispose'?/aborted/:/uniform ownership/);assert.deepEqual([...m.uniforms.cb0.value],before);p.dispose();r.dispose();
 }
});
test('later native sampler/image mutations reject before any current-frame uniform commit',async()=>{
 for(const key of ['anisotropy','wrapS','magFilter','colorSpace','image']){
  const r=fixture(),p=await attach(r),m=draw(r),before=[...m.uniforms.cb1.value],texture=m.uniforms.pAtmo.value;
  if(key==='image')texture.image={width:64,height:64};else if(key==='colorSpace')texture.colorSpace=T.SRGBColorSpace;else if(key==='wrapS')texture.wrapS=T.ClampToEdgeWrapping;else if(key==='magFilter')texture.magFilter=T.NearestFilter;else texture.anisotropy=16;
  p.update(9);assert.throws(()=>draw(r),/sampler\/image ownership drift/);assert.deepEqual([...m.uniforms.cb1.value],before);p.dispose();r.dispose();
 }
});
test('abort during image decode rolls back resources before attaching; later external owners survive disposal',async()=>{
 const r=fixture(),before=[...r.objects.values()].map(o=>[o,o.material,o.onBeforeRender]),controller=new AbortController();let closed=0;
 await assert.rejects(attach(r,{signal:controller.signal,imageDecoder:async raw=>{const im=await image(raw);im.close=()=>closed++;controller.abort();return im;}}),/aborted/);
 assert.equal(closed,1);for(const[o,m,h]of before){assert.equal(o.material,m);assert.equal(o.onBeforeRender,h);}const p=await attach(r),o=r.objects.get('3498'),foreign=new T.MeshBasicMaterial(),hook=()=>{};o.material=foreign;o.onBeforeRender=hook;p.dispose();assert.equal(o.material,foreign);assert.equal(o.onBeforeRender,hook);r.dispose();
});
test('disposal preserves changed and added material-array slots from later owners',async()=>{
 for(const mode of ['changed','added','changed-and-added','empty','metadata','accessor']){
  const r=fixture(),o=r.objects.get('3498'),original=o.material,originalSlot=original[0],p=await attach(r),replacement=o.material,owned=replacement[0],foreign=new T.MeshBasicMaterial(),extra=new T.MeshBasicMaterial();let released=0;owned.addEventListener('dispose',()=>released++);
  if(mode==='changed'||mode==='changed-and-added')replacement[0]=foreign;
  if(mode==='added'||mode==='changed-and-added')replacement.push(extra);
  if(mode==='empty')replacement.length=0;
  if(mode==='metadata')replacement.foreignOwner='retained';
  if(mode==='accessor')Object.defineProperty(replacement,'0',{get:()=>foreign,configurable:true});
  p.dispose();p.dispose();assert.equal(o.material,replacement);assert.equal(released,1);
  if(mode==='changed'||mode==='changed-and-added')assert.equal(replacement[0],foreign);
  if(mode==='added')assert.equal(replacement[0],originalSlot);
  if(mode==='added'||mode==='changed-and-added')assert.equal(replacement[1],extra);
  if(mode==='empty')assert.equal(replacement.length,0);
  if(mode==='metadata'){assert.equal(replacement.foreignOwner,'retained');assert.equal(replacement[0],originalSlot);}
  if(mode==='accessor'){assert.equal(replacement[0],foreign);assert.equal(typeof Object.getOwnPropertyDescriptor(replacement,'0').get,'function');}
  r.dispose();foreign.dispose();extra.dispose();
 }
});
test('same-container source slot edits during awaited decode abort attachment without overwriting a later owner',async()=>{
 for(const mode of ['changed','added']){
  const r=fixture(),o=r.objects.get('3498'),original=o.material,foreign=new T.MeshBasicMaterial(),before=[...r.objects.values()].map(o=>[o,o.material,o.onBeforeRender]);let resume,entered,first=true,created=0,closed=0;
  const waiting=new Promise(resolve=>entered=resolve),released=new Promise(resolve=>resume=resolve);
  const pending=attach(r,{imageDecoder:async raw=>{if(first){first=false;entered();await released;}const im=await image(raw);created++;im.close=()=>closed++;return im;}});
  await waiting;if(mode==='changed')original[0]=foreign;else original.push(foreign);resume();
  await assert.rejects(pending,/source material slots changed/);assert.equal(created,closed);assert.equal(o.material,original);assert.equal(mode==='changed'?original[0]:original[1],foreign);
  for(const[node,material,hook]of before){assert.equal(node.material,material);assert.equal(node.onBeforeRender,hook);}r.dispose();foreign.dispose();
 }
});
test('wrong preexisting images and duplicate nativeTextureId tags are ignored in favor of owned verified PNG decodes',async()=>{
 const r=fixture(),foreignImages=[{width:2,height:3,close(){throw Error('Foreign image closed');}},{width:99,height:88,close(){throw Error('Foreign image closed');}}],foreignTextures=foreignImages.map(image=>new T.Texture(image));let foreignDisposals=0,created=0,closed=0;
 for(const t of foreignTextures){t.userData.nativeTextureId='resources.assets:298';t.anisotropy=16;t.addEventListener('dispose',()=>foreignDisposals++);}
 r.objects.get('3498').material[0].map=foreignTextures[0];r.objects.get('3679').material[0].map=foreignTextures[1];
 const p=await attach(r,{imageDecoder:async raw=>{const im=await image(raw);created++;im.close=()=>closed++;return im;}}),m=draw(r);
 assert.equal(created,8);assert.equal(p.diagnostics().ownedImages,8);assert(!foreignTextures.includes(m.uniforms.pAtmo.value));assert.equal(m.uniforms.pAtmo.value.image.width,64);assert.equal(m.uniforms.pAtmo.value.image.height,64);assert.equal(m.uniforms.pAtmo.value.anisotropy,1);
 p.dispose();assert.equal(closed,8);assert.equal(foreignDisposals,0);r.dispose();for(const t of foreignTextures)t.dispose();
});
test('actual immutable room admits the exact three original draws without changing native state or resources',async()=>{
 const prior=globalThis.createImageBitmap;globalThis.createImageBitmap=async blob=>image(await blob.arrayBuffer());let room,p;
 const actualFetcher=async(url,opts={})=>{opts.signal?.throwIfAborted();const u=new URL(url),path=decodeURIComponent(u.pathname.slice(10));assert(path.startsWith('assets/cantina-modern/')||path==='assets/cantina-modern-runtime/support.json');return new Response(await fs.readFile(path));};
 try{
  room=await createModernCantinaRoom({THREE:T,resolveAsset,fetcher:actualFetcher,nativeGlobals:{lightmapDecodeMultiplier:5,fog:null}});let dead=false;const release=room.dispose;room.dispose=()=>{dead=true;release();};room.isDisposed=()=>dead;
  const before=[];room.root.traverse(o=>{if(PLANET837_BINDINGS.some(b=>b.renderer===o.userData.nativeRendererId))before.push([o,o.material,o.geometry,o.visible,o.onBeforeRender]);});
  p=await attachModernPlanets({room,THREE:T,resolveAsset,fetcher:actualFetcher,imageDecoder:image,getFrame:reviewFrame});assert.equal(before.length,3);p.update(.71);for(const[o,,g,v]of before){draw(room,o.userData.nativeRendererId);assert.equal(o.geometry,g);assert.equal(o.visible,v);}p.dispose();
  for(const[o,m,g,v,h]of before){assert.equal(o.material,m);assert.equal(o.geometry,g);assert.equal(o.visible,v);assert.equal(o.onBeforeRender,h);}assert.equal(room.getDiagnostics().resources.live.skeletons,9);
 }finally{p?.dispose();room?.dispose();globalThis.createImageBitmap=prior;}
});
