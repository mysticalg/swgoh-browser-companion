// Compiled 687/821 equations; no renderer, scene, fetch, time loop or globals.
export const SOURCE_SHA256='3e488eaf80dd52a3ccb92292630e67be8bd2d01770995040c65d6058c95f1261';
export const sha=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
const assert=(v,m)=>{if(!v)throw Error(m);};
const drawOwners=new WeakMap();
export const vertexShader=`
uniform mat4 uObject,uView,uNativeProjection,uRasterProjection;
uniform vec3 uCamera;
uniform vec4 uMainST,uHolo;
uniform vec4 uTime;
uniform float uMorphFPS,uMorphAmt,uEffect,uProjectionSign,uRimPower;
varying vec2 vMain;
varying vec4 vScreen;
varying vec3 vRim;
void main(){
 vec4 world=uObject*vec4(position,1.);
 vec4 view=uView*world;
 // Native VS: view-space Y and seconds; sincos writes SIN to first output.
 view.x+=sin((uMorphFPS*uTime.y)*view.y)*.03125*uMorphAmt*uEffect;
 vec4 clip=uNativeProjection*view;
 gl_Position=uRasterProjection*view;
 vScreen=vec4(clip.xy*vec2(.5,.5*uProjectionSign)+clip.ww*.5,clip.zw);
 vMain=uv*uMainST.xy+uMainST.zw;
 vRim=vec3(0.);
 #if HOLO_RIM == 1
  // Original linear object matrix, deliberately NOT inverse-transpose normalMatrix.
  vec3 n=normalize((uObject*vec4(normal,0.)).xyz);
  float edge=1.-abs(dot(normalize(uCamera-world.xyz),n));
  vRim=(edge*uHolo.rgb)*uHolo.a;
  vRim*=exp2(log2(edge)*uRimPower);
  vRim+=vRim;
 #endif
}`;
export const fragmentShader=`
uniform sampler2D uMain,uScan;
uniform bool uMainDefault,uScanDefault;
uniform vec4 uTint,uHolo;
uniform vec4 uTime;
uniform float uEffect,uTransparency,uScreenHeight;
varying vec2 vMain;
varying vec4 vScreen;
varying vec3 vRim;
void main(){
 vec2 screen=vScreen.xy/vScreen.w;
 vec4 base=(uMainDefault?vec4(1.):texture2D(uMain,vMain))*uTint;
 base.rgb*=2.;
 vec3 slow=uScanDefault?vec3(1.):texture2D(uScan,vec2(screen.x,screen.y*2.+uTime.x*3.)).rgb;
 vec3 fast=uScanDefault?vec3(1.):texture2D(uScan,vec2(screen.x,screen.y*.2+uTime.x*100.)).rgb;
 vec3 effect=(base.rgb*uHolo.rgb+fast*.25+slow*uHolo.rgb+vRim)*1.5;
 float stripeCoord=screen.y*uScreenHeight*.25;
 float signedFrac=sign(stripeCoord)*fract(abs(stripeCoord));
 float stripe=floor(2.*signedFrac);
 float alpha=(1.-uEffect+stripe)*uTransparency;
 #if HOLO_ALPHA == 1
  alpha=clamp(alpha,0.,1.)*base.a;
 #endif
 gl_FragColor=vec4(base.rgb+uEffect*(effect-base.rgb),alpha);
 // Source RAW/Gamma-domain output. No colorspace, fog, tone-map or bloom chunk.
}`;

/** textureProvider(meta,{signal}) returns {texture,pngSha256,release()}; shared
 * textures are validated, never mutated/disposed by this factory. drawContext
 * provides source matrices and camera in original Unity units plus explicit
 * rasterProjection (Unity-view -> current parent's GL clip). */
export async function createHologramFactory({THREE:T,sourceBytes,textureProvider,drawContext,outputContract,signal}={}){
 assert(T?.ShaderMaterial&&typeof textureProvider==='function'&&typeof drawContext==='function','Inject THREE, texture provider and original draw context');
 assert(outputContract==='source-raw-gamma','Explicit source-raw-gamma output contract required; parent owns final output encoding');
 assert(await sha(sourceBytes)===SOURCE_SHA256,'Pinned Modern source/material/geometry receipt mismatch');
 const source=JSON.parse(new TextDecoder().decode(sourceBytes)),materials=new Map(source.materials.map(m=>[m.id,m])),meshes=new Map(source.meshes.map(m=>[m.id,m])),bindings=new Map(source.bindings.map(b=>[b.rendererId+':'+b.materialSlot,b]));
 const textures=new Map(),created=new Set(),attachments=new Set(),ownerToken=Symbol('original-hologram-material-owner'),controller=new AbortController();let disposed=false,frame=null,disposePromise;
 const abort=()=>{throw new DOMException('Hologram factory aborted','AbortError');};
 const check=()=>{if(disposed||signal?.aborted)abort();};
 async function texture(id){
  if(textures.has(id))return textures.get(id);
  const meta=source.textures.find(t=>t.id===id);assert(meta,'Exact source texture required');
  const promise=(async()=>{const lease=await textureProvider(meta,{signal:controller.signal});if(disposed||signal?.aborted){lease?.release?.();abort();}
   try{assert(lease?.texture&&typeof lease.release==='function'&&lease.pngSha256===meta.pngSha256,'Texture bytes/lease mismatch');const t=lease.texture,s=meta.metadata.m_TextureSettings;assert(t.colorSpace===T.NoColorSpace&&t.flipY===false&&t.premultiplyAlpha===false,'Raw native texture RGB/orientation required');assert(t.wrapS===({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[s.m_WrapU]&&t.wrapT===({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[s.m_WrapV],'Native U/V wrap required');assert(t.magFilter===(s.m_FilterMode===0?T.NearestFilter:T.LinearFilter)&&t.minFilter===t.magFilter&&meta.metadata.m_MipCount===1&&t.generateMipmaps===false&&s.m_MipBias===0&&t.anisotropy===s.m_Aniso,'Original no-mip sampler/filter required');return lease;}catch(e){lease?.release?.();throw e;}})();textures.set(id,promise);return promise;
 }
 async function make(id){
  const m=materials.get(id);assert(m,'Non-target material cannot be translated');
  const shader=source.shaders[m.shader.split(':')[1]],p=shader.parsedForm.m_SubShaders[0].m_Passes[0],state=p.m_State,props=new Map(shader.parsedForm.m_PropInfo.m_Props.map(p=>[p.m_Name,p]));
  const floats=Object.fromEntries(m.native.m_SavedProperties.m_Floats),colors=Object.fromEntries(m.native.m_SavedProperties.m_Colors),keywords=m.native.m_ValidKeywords;
  assert(keywords.length===1&&['_RIM_ON','_RIM_OFF'].includes(keywords[0]),'Unsupported native keyword combination');
  const scalar=n=>floats[n]??props.get(n)?.['m_DefValue[0]'];
  const vector=n=>{const c=colors[n],p=props.get(n);return new T.Vector4(...(c?[c.r,c.g,c.b,c.a]:[0,1,2,3].map(i=>p[`m_DefValue[${i}]`])));};
  const main=m.textures.find(t=>t.property==='_MainTex'),scan=m.textures.find(t=>t.property==='_ScanTex');assert(main&&scan,'Original sampler slots must resolve');
  for(const slot of [main,scan])if(!slot.texture)assert(props.get(slot.property)?.m_DefTexture.m_DefaultName==='white','Unproved missing-texture fallback');
  const mainTex=main.texture?await texture(main.texture):null,scanTex=scan.texture?await texture(scan.texture):null;check();
  const material=new T.ShaderMaterial({defines:{HOLO_RIM:keywords[0]==='_RIM_ON'?1:0,HOLO_ALPHA:m.shader==='resources.assets:821'?1:0},vertexShader,fragmentShader,uniforms:{
   uMain:{value:mainTex?.texture??null},uScan:{value:scanTex?.texture??null},uMainDefault:{value:!mainTex},uScanDefault:{value:!scanTex},uMainST:{value:new T.Vector4(main.native.m_Scale.x,main.native.m_Scale.y,main.native.m_Offset.x,main.native.m_Offset.y)},uTint:{value:vector('_Tint')},uHolo:{value:vector('_HoloColor')},uMorphFPS:{value:scalar('_MorphFPS')},uMorphAmt:{value:scalar('_MorphAmt')},uEffect:{value:scalar('_EffectBlend')},uTransparency:{value:scalar('_TransparencyAmt')},uRimPower:{value:scalar('_RimPower')},uTime:{value:new T.Vector4()},uScreenHeight:{value:1},uProjectionSign:{value:1},uObject:{value:new T.Matrix4()},uView:{value:new T.Matrix4()},uNativeProjection:{value:new T.Matrix4()},uRasterProjection:{value:new T.Matrix4()},uCamera:{value:new T.Vector3()},
  },transparent:true,depthWrite:!!state.zWrite.val,depthTest:true,depthFunc:T.LessEqualDepth,side:state.culling.val===0?T.DoubleSide:T.FrontSide,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,blendSrcAlpha:T.SrcAlphaFactor,blendDstAlpha:T.OneMinusSrcAlphaFactor,blendEquation:T.AddEquation,blendEquationAlpha:T.AddEquation,polygonOffset:!!(state.offsetFactor.val||state.offsetUnits.val),polygonOffsetFactor:state.offsetFactor.val,polygonOffsetUnits:state.offsetUnits.val,toneMapped:false});
  // Unity cull-off is one two-sided pass, not Three's default transparent
  // back/front two-pass ordering for DoubleSide materials.
  material.forceSinglePass=true;
  material.userData={nativeMaterialId:id,nativeShader:shader.name,coverage:'compiled-687-821-source-raw-gamma',sourceShaderSha256:shader.serializedSha256};
  material.onBeforeRender=(_renderer,_scene,camera,_geometry,object)=>{check();assert(frame,'Parent must update explicit native time/viewport before draw');const c=drawContext(object,camera);for(const k of ['objectToWorld','worldToView','nativeProjection','rasterProjection'])assert(c?.[k]?.isMatrix4&&c[k].elements.every(Number.isFinite),'Missing finite source matrix '+k);assert(c.cameraPosition?.isVector3&&c.cameraPosition.toArray().every(Number.isFinite),'Explicit source camera position required');const u=material.uniforms;u.uObject.value.copy(c.objectToWorld);u.uView.value.copy(c.worldToView);u.uNativeProjection.value.copy(c.nativeProjection);u.uRasterProjection.value.copy(c.rasterProjection);u.uCamera.value.copy(c.cameraPosition);u.uTime.value.fromArray(frame.nativeTime);u.uScreenHeight.value=frame.height;u.uProjectionSign.value=frame.projectionSign;material.uniformsNeedUpdate=true;};
  created.add(material);return material;
 }
 let pending=Promise.resolve();
 async function attach(root){
  check();const proposals=[];root.traverse(object=>{if(!object.isMesh)return;const array=Array.isArray(object.material)?object.material:[object.material];for(let slot=0;slot<array.length;slot++){const b=bindings.get(object.userData.nativeRendererId+':'+slot);if(b)proposals.push({object,slot,old:array[slot],binding:b});}});
  const built=[];try{
   for(const p of proposals){check();assert(!drawOwners.has(p.object)&&!p.object.isSkinnedMesh,'Already owned/unproved skinned hologram draw');assert(p.old.userData.nativeMaterialId===p.binding.materialId,'Exact original material slot drift');const expected=meshes.get(p.binding.meshId);for(const name of ['position','normal','uv']){const proof=expected.hologramAttributeProofs[name],a=p.object.geometry.attributes[name];assert(proof&&a&&a.itemSize===proof.itemSize&&a.count===proof.count,'Original geometry attribute absent '+name);const raw=new Uint8Array(a.array.buffer,a.array.byteOffset,a.array.byteLength);assert(await sha(raw)===proof.sha256,'Original geometry/normal/UV hash mismatch '+name);}assert(p.object.geometry.index&&await sha(new Uint32Array(p.object.geometry.index.array))===p.binding.indexSha256&&JSON.stringify(p.object.geometry.groups)===JSON.stringify(p.binding.drawGroups),'Original index/submesh binding mismatch');built.push(await make(p.binding.materialId));}
   check();const snapshots=new Map();for(let i=0;i<proposals.length;i++){const p=proposals[i];assert(!drawOwners.has(p.object)&&(Array.isArray(p.object.material)?p.object.material:[p.object.material])[p.slot]===p.old,'Material changed/claimed during async admission');if(!snapshots.has(p.object))snapshots.set(p.object,{material:p.object.material,renderOrder:p.object.renderOrder,slots:new Map()});snapshots.get(p.object).slots.set(p.slot,{before:p.old,owned:built[i]});}
   for(let i=0;i<proposals.length;i++){const p=proposals[i],a=Array.isArray(p.object.material)?[...p.object.material]:[p.object.material];a[p.slot]=built[i];p.object.material=Array.isArray(snapshots.get(p.object).material)?a:a[0];p.object.renderOrder=materials.get(p.binding.materialId).native.m_CustomRenderQueue<0?3000:materials.get(p.binding.materialId).native.m_CustomRenderQueue;snapshots.get(p.object).installedOrder=p.object.renderOrder;drawOwners.set(p.object,ownerToken);}
   let released=false;const handle={count:proposals.length,release(){if(released)return;released=true;for(const [o,s]of snapshots){if(drawOwners.get(o)!==ownerToken)continue;const current=o.material;if(Array.isArray(s.material)&&Array.isArray(current)){const result=[...current];for(const [slot,p]of s.slots)if(result[slot]===p.owned)result[slot]=p.before;o.material=result.length===s.material.length&&result.every((m,i)=>m===s.material[i])?s.material:result;}else if(current===s.slots.get(0)?.owned)o.material=s.material;if(o.renderOrder===s.installedOrder)o.renderOrder=s.renderOrder;drawOwners.delete(o);}for(const m of built){m.dispose();created.delete(m);}attachments.delete(handle);}};attachments.add(handle);return handle;
  }catch(error){for(const m of built){m.dispose();created.delete(m);}throw error;}
 }
 const onAbort=()=>api.dispose();signal?.addEventListener('abort',onAbort,{once:true});
 const api={
  attach(root){const job=pending.then(()=>attach(root));pending=job.catch(()=>{});return job;},
  update({nativeTime,width,height,projectionSign}){check();assert(Array.isArray(nativeTime)&&nativeTime.length===4&&nativeTime.every(Number.isFinite)&&Number.isFinite(width)&&width>0&&Number.isFinite(height)&&height>0&&[-1,1].includes(projectionSign),'Explicit native _Time vector/physical viewport/projection sign required');frame={nativeTime:[...nativeTime],width,height,projectionSign};},
  diagnostics:()=>({admittedBindings:[...attachments].reduce((n,h)=>n+h.count,0),sourceBindings:69,materials:created.size,textures:textures.size,disposed}),
  dispose(){if(disposed)return disposePromise;disposed=true;signal?.removeEventListener('abort',onAbort);let finish;disposePromise=new Promise(resolve=>finish=resolve);for(const h of [...attachments])h.release();controller.abort();Promise.allSettled([...textures.values()].map(p=>p.then(l=>l.release(),()=>{}))).then(finish);textures.clear();return disposePromise;},
 };
 if(signal?.aborted){api.dispose();abort();}return api;
}
