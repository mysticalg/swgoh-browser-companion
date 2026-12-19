// Exact first-subshader 757/777 equations. Missing native stream defaults are
// REQUIRED injected evidence, not inferred from a white rectangle/reference PNG.
export const SOURCE_SHA256='798e54a2d544ffd31f021274a027feb1c7679f5de725e006eac4b9511ff04c63';
export const sha=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
const require=(v,m)=>{if(!v)throw Error(m);},finiteVector=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite),owners=new WeakMap(),materialOwners=new WeakMap();
export const vertexShader=`
uniform mat4 uObject,uView,uRasterProjection;
uniform vec4 uMainST,uAlphaST,uNativeColor;
uniform vec2 uNativeUV1;
varying vec2 vMain,vAlpha;
varying vec4 vColor;
void main(){
 gl_Position=uRasterProjection*uView*uObject*vec4(position,1.);
 vMain=uv*uMainST.xy+uMainST.zw;
 vAlpha=uNativeUV1*uAlphaST.xy+uAlphaST.zw;
 vColor=uNativeColor;
}`;
export const fragmentShader=`
uniform sampler2D uMain,uAlpha;
uniform vec4 uTint;
varying vec2 vMain,vAlpha;
varying vec4 vColor;
void main(){
 vec4 mainSample=texture2D(uMain,vMain);
 float alphaRed=texture2D(uAlpha,vAlpha).r;
 #if NATIVE_ADDITIVE == 1
  gl_FragColor=(mainSample*alphaRed)*(uTint+uTint);
 #else
  vec4 color=mainSample*(vColor*uTint);
  gl_FragColor=vec4(color.rgb,alphaRed*color.a);
 #endif
}`;
export function beginNativeRGBWrite(renderer){
 const gl=renderer.getContext(),buffer=renderer.state.buffers.color,prior=Array.from(gl.getParameter(gl.COLOR_WRITEMASK));
 require(prior.every(Boolean),'Parent full-RGBA write state required before native draw');buffer.setMask(true);gl.colorMask(true,true,true,false);buffer.setLocked(true);
 let done=false;return()=>{if(done)return;done=true;buffer.setLocked(false);buffer.setMask(false);buffer.setMask(true);};
}

/** Inputs are exact constant values supplied by the native missing-channel
 * stream initializer/capture, NOT a declaration that Unity's absent UV1 is UV0
 * or absent COLOR is white. A missing receipt yields an explicit pending draw.
 * Parent owns source/raw-Gamma output and provides the same source matrix
 * contract as the Holo adapter. Shared textures/geometry are never modified.
 */
export async function createTransparentFactory({THREE:T,sourceBytes,textureProvider,vertexInputProvider,drawContext,outputContract,signal}={}){
 require(T?.ShaderMaterial&&typeof textureProvider==='function'&&typeof drawContext==='function','Inject THREE, exact textures and original draw matrices');
 require(outputContract==='source-raw-gamma','Explicit raw Gamma output contract required');
 require(await sha(sourceBytes)===SOURCE_SHA256,'Pinned transparent source receipt differs');
 if(vertexInputProvider!==undefined)require(typeof vertexInputProvider==='function','Native vertex input evidence callback required');
 const source=JSON.parse(new TextDecoder().decode(sourceBytes)),materials=new Map(source.materials.map(m=>[m.id,m])),meshes=new Map(source.meshes.map(m=>[m.id,m])),bindings=new Map(source.bindings.map(b=>[b.rendererId+':'+b.materialSlot,b]));
 const textures=new Map(),created=new Set(),handles=new Set(),pendingDraws=new Map(),activeMasks=new Set(),controller=new AbortController();let disposed=false,chain=Promise.resolve(),finish;
 const token=Symbol('native-transparent-owner'),check=()=>{if(disposed||signal?.aborted)throw new DOMException('Transparent factory aborted','AbortError');};
 async function texture(id){
  if(textures.has(id))return textures.get(id);const meta=source.textures.find(t=>t.id===id);require(meta,'Original texture slot missing');
  const promise=(async()=>{const lease=await textureProvider(meta,{signal:controller.signal});if(disposed||signal?.aborted){lease?.release?.();check();}
   try{const t=lease?.texture,s=meta.metadata.m_TextureSettings;require(t&&typeof lease.release==='function'&&lease.pngSha256===meta.pngSha256,'Pinned original texture lease differs');require(t.colorSpace===T.NoColorSpace&&t.flipY===false&&t.premultiplyAlpha===false,'Native raw texture RGB/orientation required');require(t.wrapS===({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[s.m_WrapU]&&t.wrapT===({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[s.m_WrapV],'Original sampler wrap required');require(t.magFilter===(s.m_FilterMode===0?T.NearestFilter:T.LinearFilter)&&t.minFilter===t.magFilter&&meta.metadata.m_MipCount===1&&!t.generateMipmaps&&t.anisotropy===s.m_Aniso&&s.m_MipBias===0,'Original no-mip sampler required');return lease;}catch(e){lease?.release?.();throw e;}})();textures.set(id,promise);return promise;
 }
 function inputFor(binding,mesh,receipt){
  if(!receipt)return null;
  const shader=source.shaders[materials.get(binding.materialId).shader.split(':')[1]];
  require(receipt.verified===true&&receipt.rendererId===binding.rendererId&&receipt.materialSlot===binding.materialSlot&&receipt.meshSha256===mesh.sha256&&receipt.shaderSha256===shader.serializedSha256&&typeof receipt.sourceRef==='string'&&receipt.sourceRef.length>8&&/^[a-f0-9]{64}$/.test(receipt.proofSha256||''),'Exact native input receipt identity/provenance required');
  require(finiteVector(receipt.uv1,2)&&(shader.id.endsWith(':757')||finiteVector(receipt.color,4)),'Original missing-channel UV1/COLOR values required');return receipt;
 }
 // Three exposes a boolean colorWrite while native ColorMask RGB preserves
 // destination alpha. Own/restore the exact per-draw state; never leak the lock.
 function maskRGB(renderer){
  const nativeRestore=beginNativeRGBWrite(renderer);const restore=()=>{nativeRestore();activeMasks.delete(restore);};activeMasks.add(restore);return restore;
 }
 async function make(binding,input,restoreSlot){
  const m=materials.get(binding.materialId),shader=source.shaders[m.shader.split(':')[1]],state=shader.parsedForm.m_SubShaders[0].m_Passes[0].m_State;
  require(m.native.m_ValidKeywords.length===0,'Only original non-soft-particle first-subshader variants admitted');
  const main=m.textures.find(t=>t.property==='_MainTex'),alpha=m.textures.find(t=>t.property==='_AlphaTex');require(main?.texture&&alpha?.texture,'Exact main and separate-alpha textures required');
  const mainTex=await texture(main.texture),alphaTex=await texture(alpha.texture);check();
  const c=Object.fromEntries(m.native.m_SavedProperties.m_Colors)._TintColor,additive=m.shader==='resources.assets:757';require(c&&[c.r,c.g,c.b,c.a].every(Number.isFinite),'Original TintColor required');
  const st=slot=>new T.Vector4(slot.native.m_Scale.x,slot.native.m_Scale.y,slot.native.m_Offset.x,slot.native.m_Offset.y);
  const material=new T.ShaderMaterial({vertexShader,fragmentShader,defines:{NATIVE_ADDITIVE:additive?1:0},uniforms:{uMain:{value:mainTex.texture},uAlpha:{value:alphaTex.texture},uMainST:{value:st(main)},uAlphaST:{value:st(alpha)},uTint:{value:new T.Vector4(c.r,c.g,c.b,c.a)},uNativeUV1:{value:new T.Vector2(...input.uv1)},uNativeColor:{value:new T.Vector4(...(input.color||[0,0,0,0]))},uObject:{value:new T.Matrix4()},uView:{value:new T.Matrix4()},uRasterProjection:{value:new T.Matrix4()}},transparent:true,depthWrite:false,depthTest:true,depthFunc:T.LessEqualDepth,side:T.DoubleSide,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:additive?T.OneFactor:T.OneMinusSrcAlphaFactor,blendSrcAlpha:T.SrcAlphaFactor,blendDstAlpha:additive?T.OneFactor:T.OneMinusSrcAlphaFactor,blendEquation:T.AddEquation,blendEquationAlpha:T.AddEquation,toneMapped:false});
  require(state.culling.val===0&&state.zWrite.val===0&&state.zTest.val===4&&state.rtBlend0.colMask.val===14,'Original transparent state changed');material.forceSinglePass=true;
  material.userData={nativeMaterialId:m.id,nativeShader:shader.name,sourceShaderSha256:shader.serializedSha256,coverage:'compiled-757-777-explicit-native-inputs',nativeVertexInputSource:input.sourceRef,nativeVertexInputProof:input.proofSha256};
  material.onBeforeRender=(renderer,_scene,camera,_geometry,object)=>{check();const c=drawContext(object,camera);for(const [key,target]of[['objectToWorld','uObject'],['worldToView','uView'],['rasterProjection','uRasterProjection']]){require(c?.[key]?.isMatrix4&&c[key].elements.every(Number.isFinite),'Explicit source draw matrix required: '+key);material.uniforms[target].value.copy(c[key]);}material.uniformsNeedUpdate=true;restoreSlot.current?.();restoreSlot.current=maskRGB(renderer);};
  created.add(material);return material;
 }
 async function attach(root){
  check();const proposals=[];pendingDraws.clear();root.traverse(object=>{if(!object.isMesh)return;const array=Array.isArray(object.material)?object.material:[object.material];for(let slot=0;slot<array.length;slot++){const binding=bindings.get(object.userData.nativeRendererId+':'+slot);if(binding)proposals.push({object,slot,binding,old:array[slot]});}});
  const accepted=[],built=[],snapshots=new Map();
  try{
   for(const p of proposals){check();require(!owners.has(p.object)&&!materialOwners.has(p.old)&&!p.object.isSkinnedMesh,'Unproved or already-owned transparent renderer');require(p.old.userData.nativeMaterialId===p.binding.materialId,'Original material slot differs');const mesh=meshes.get(p.binding.meshId);
    for(const name of ['position','uv']){const proof=mesh.transparentAttributeProofs[name],a=p.object.geometry.attributes[name];require(a&&proof&&a.itemSize===proof.itemSize&&a.count===proof.count&&await sha(new Uint8Array(a.array.buffer,a.array.byteOffset,a.array.byteLength))===proof.sha256,'Original transparent geometry/UV differs');}
    require(p.object.geometry.index&&await sha(new Uint32Array(p.object.geometry.index.array))===p.binding.indexSha256&&JSON.stringify(p.object.geometry.groups)===JSON.stringify(p.binding.drawGroups),'Original submesh/index differs');
    const input=inputFor(p.binding,mesh,await vertexInputProvider?.(p.binding,{mesh,shader:source.shaders[materials.get(p.binding.materialId).shader.split(':')[1]],signal:controller.signal}));check();
    if(!input){pendingDraws.set(p.binding.rendererId+':'+p.slot,{rendererId:p.binding.rendererId,materialSlot:p.slot,reason:'native-missing-vertex-stream-context-unproved',requires:materials.get(p.binding.materialId).shader.endsWith(':777')?['UV1','COLOR']:['UV1']});continue;}
    if(!snapshots.has(p.object))snapshots.set(p.object,{material:p.object.material,renderOrder:p.object.renderOrder,after:p.object.onAfterRender,restoreSlot:{current:null}});
    p.material=await make(p.binding,input,snapshots.get(p.object).restoreSlot);built.push(p.material);accepted.push(p);
   }
   check();for(const p of accepted)require(!owners.has(p.object)&&(Array.isArray(p.object.material)?p.object.material:[p.object.material])[p.slot]===p.old,'Source material changed during asynchronous admission');
   for(const [object,s]of snapshots){const selected=accepted.filter(p=>p.object===object),array=Array.isArray(s.material)?[...s.material]:[s.material];for(const p of selected)array[p.slot]=p.material;object.material=Array.isArray(s.material)?array:array[0];const queue=materials.get(selected[0].binding.materialId).native.m_CustomRenderQueue;object.renderOrder=queue<0?3001:queue;s.installedOrder=object.renderOrder;s.installedAfter=function(...args){try{s.after?.apply(this,args);}finally{s.restoreSlot.current?.();s.restoreSlot.current=null;}};object.onAfterRender=s.installedAfter;owners.set(object,token);}
   let released=false;const handle={count:accepted.length,pending:proposals.length-accepted.length,release(){if(released)return;released=true;for(const [object,s]of snapshots){s.restoreSlot.current?.();if(owners.get(object)!==token)continue;const current=Array.isArray(object.material)?[...object.material]:[object.material];for(const p of accepted.filter(p=>p.object===object))if(current[p.slot]===p.material)current[p.slot]=p.old;object.material=Array.isArray(s.material)?current.every((m,i)=>m===s.material[i])&&current.length===s.material.length?s.material:current:current[0];if(object.renderOrder===s.installedOrder)object.renderOrder=s.renderOrder;if(object.onAfterRender===s.installedAfter)object.onAfterRender=s.after;owners.delete(object);}for(const material of built){material.dispose();created.delete(material);}handles.delete(handle);}};handles.add(handle);return handle;
  }catch(e){for(const material of built){material.dispose();created.delete(material);}throw e;}
 }
 // Independent, source-proven raster correction when vertex inputs are still
 // unresolved: Cull Off is ONE native pass, not Three's two transparent passes.
 // This deliberately leaves fallback shader equations visibly qualified.
 async function attachRasterState(root){
  check();const proposals=[];root.traverse(object=>{if(!object.isMesh)return;for(const [slot,material]of(Array.isArray(object.material)?object.material:[object.material]).entries()){const b=bindings.get(object.userData.nativeRendererId+':'+slot);if(b)proposals.push({object,material,b});}});
  for(const p of proposals){require(!owners.has(p.object)&&!materialOwners.has(p.material)&&!p.object.isSkinnedMesh&&p.material.userData.nativeMaterialId===p.b.materialId,'Exact unowned transparent draw required');const mesh=meshes.get(p.b.meshId);for(const name of ['position','uv']){const proof=mesh.transparentAttributeProofs[name],a=p.object.geometry.attributes[name];require(a&&a.count===proof.count&&a.itemSize===proof.itemSize&&await sha(new Uint8Array(a.array.buffer,a.array.byteOffset,a.array.byteLength))===proof.sha256,'Original raster geometry/UV differs');}require(await sha(new Uint32Array(p.object.geometry.index.array))===p.b.indexSha256&&JSON.stringify(p.object.geometry.groups)===JSON.stringify(p.b.drawGroups),'Original raster submesh differs');}
  check();const materialStates=new Map(),objectStates=new Map();
  for(const {object,material,b}of proposals){require(!owners.has(object)&&!materialOwners.has(material)&&(Array.isArray(object.material)?object.material:[object.material])[b.materialSlot]===material,'Transparent draw changed/claimed during async raster check');if(!materialStates.has(material))materialStates.set(material,{single:material.forceSinglePass,before:material.onBeforeRender});if(!objectStates.has(object))objectStates.set(object,{after:object.onAfterRender,restore:null});}
  for(const [material,s]of materialStates){material.forceSinglePass=true;s.installed=function(renderer,scene,camera,geometry,object,...args){s.before?.call(this,renderer,scene,camera,geometry,object,...args);const state=objectStates.get(object);if(state){state.restore?.();state.restore=maskRGB(renderer);}};material.onBeforeRender=s.installed;materialOwners.set(material,token);}
  for(const [object,s]of objectStates){s.installed=function(...args){try{s.after?.apply(this,args);}finally{s.restore?.();s.restore=null;}};object.onAfterRender=s.installed;owners.set(object,token);}
  let released=false;const handle={mode:'raster-state-only',count:proposals.length,release(){if(released)return;released=true;for(const [object,s]of objectStates){s.restore?.();if(owners.get(object)===token){if(object.onAfterRender===s.installed)object.onAfterRender=s.after;owners.delete(object);}}for(const [material,s]of materialStates){if(materialOwners.get(material)!==token)continue;if(material.onBeforeRender===s.installed)material.onBeforeRender=s.before;if(material.forceSinglePass===true)material.forceSinglePass=s.single;materialOwners.delete(material);}handles.delete(handle);}};handles.add(handle);return handle;
 }
 const schedule=job=>{const result=chain.then(job);chain=result.catch(()=>{});return result;};
 const api={attach(root){return schedule(()=>attach(root));},attachRasterState(root){return schedule(()=>attachRasterState(root));},restoreDrawState(){for(const restore of [...activeMasks])restore();},diagnostics:()=>({sourceBindings:42,admittedBindings:[...handles].filter(h=>!h.mode).reduce((n,h)=>n+h.count,0),rasterStateBindings:[...handles].filter(h=>h.mode).reduce((n,h)=>n+h.count,0),pending:[...pendingDraws.values()],materials:created.size,textures:textures.size,disposed}),dispose(){if(disposed)return finish;disposed=true;signal?.removeEventListener('abort',onAbort);api.restoreDrawState();for(const handle of [...handles])handle.release();controller.abort();finish=Promise.allSettled([...textures.values()].map(p=>p.then(lease=>lease.release(),()=>{}))).then(()=>{});textures.clear();return finish;}};
 const onAbort=()=>api.dispose();signal?.addEventListener('abort',onAbort,{once:true});if(signal?.aborted){await api.dispose();check();}return api;
}
