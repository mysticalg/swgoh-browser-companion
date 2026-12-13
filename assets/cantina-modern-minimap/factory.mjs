export const SOURCE_SHA256='3af407cb4927f25530f33bff07723d5b9ec97b4feefb90927762fb57440f3fa7';
export const sha=async raw=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',raw))].map(v=>v.toString(16).padStart(2,'0')).join('');
const require=(v,m)=>{if(!v)throw Error(m);},owners=new WeakMap(),finiteVector=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite);
export const vertexShader=`
uniform mat4 uObject,uView,uNativeProjection,uRasterProjection;
uniform vec3 uCamera;
uniform vec4 uTime,uHolo;
uniform float uMorphFPS,uMorphAmt,uEffect,uProjectionSign,uRimPower;
varying vec2 vUV;
varying vec4 vScreen,vNativeColor;
varying vec3 vRim;
void main(){
 vec4 world=uObject*vec4(position,1.);
 vec4 view=uView*world;
 view.x+=sin((uMorphFPS*uTime.y)*view.y)*.03125*uMorphAmt*uEffect;
 vec4 clip=uNativeProjection*view;
 gl_Position=uRasterProjection*view;
 vScreen=vec4(clip.xy*vec2(.5,.5*uProjectionSign)+clip.ww*.5,clip.zw);
 vUV=uv;vNativeColor=color;
 vRim=vec3(0.);
 #if MINIMAP_RIM == 1
  vec3 n=normalize((uObject*vec4(normal,0.)).xyz);
  float edge=1.-abs(dot(normalize(uCamera-world.xyz),n));
  vRim=(edge*uHolo.rgb)*uHolo.a;
  vRim*=exp2(log2(edge)*uRimPower);vRim+=vRim;
 #endif
}`;
export const fragmentShader=`
uniform sampler2D uScan,uZonePalette;
uniform vec4 uTint,uHolo,uTime;
uniform float uEffect,uTransparency,uScreenHeight;
varying vec2 vUV;
varying vec4 vScreen,vNativeColor;
varying vec3 vRim;
vec4 zone(int slot){return texture2D(uZonePalette,vec2((float(slot)+.5)/256.,.5));}
void main(){
 int slot=int(clamp(vUV.x,0.,1.)*128.)*2;
 vec4 center=zone(slot+1);
 vec4 selected=center+step(.5,vUV.y)*(zone(slot)-center);
 vec4 base=(selected*vNativeColor)*uTint;base.rgb+=base.rgb;
 vec2 screen=vScreen.xy/vScreen.w;
 vec3 slow=texture2D(uScan,vec2(screen.x,screen.y*2.+uTime.x*3.)).rgb;
 vec3 fast=texture2D(uScan,vec2(screen.x,screen.y*.2+uTime.x*100.)).rgb;
 vec3 effect=(base.rgb*uHolo.rgb+fast*.25+slow*uHolo.rgb+vRim)*1.5;
 float coord=screen.y*uScreenHeight*.25;
 float signedFrac=sign(coord)*fract(abs(coord));
 float alpha=(1.-uEffect+floor(2.*signedFrac))*uTransparency*base.a;
 gl_FragColor=vec4(base.rgb+uEffect*(effect-base.rgb),alpha);
 // Original raw Gamma-domain output; no extra encoding/tone map/bloom/fog.
}`;

/** EXACT source constructor phase is a zero-initialized Vector4[256]. Rendering
 * the ORIGINAL shader with that palette yields alpha0; the node is NOT hidden.
 * This is NOT an invented active map. Parent must provide confirmed native
 * territory vectors to leave the explicit constructor/not-ready phase.
 * Float32 nearest texture is a lossless storage bridge for the native CB array.
 */
export async function createModernMinimapFactory({THREE:T,sourceBytes,textureProvider,drawContext,outputContract,signal}={}){
 require(T?.ShaderMaterial&&typeof textureProvider==='function'&&typeof drawContext==='function','Inject THREE, original scan texture lease and source matrices');
 require(outputContract==='source-raw-gamma','Explicit original Gamma output required');require(await sha(sourceBytes)===SOURCE_SHA256,'Pinned Minimap source receipt differs');
 const source=JSON.parse(new TextDecoder().decode(sourceBytes)),m=source.material,phase=source.controller.constructorPhase;
 require(source.shader.id==='resources.assets:809'&&source.renderer.id==='3915'&&m.id==='sharedassets2.assets:29'&&phase.zoneVectorCount===256&&phase.kind==='native-constructor-not-applied','Exact original Minimap/controller required');
 require(m.native.m_ValidKeywords.length===1&&m.native.m_ValidKeywords[0]==='_RIM_ON','Exact original RIM_ON variant required');
 const data=new Float32Array(256*4),palette=new T.DataTexture(data,256,1,T.RGBAFormat,T.FloatType);palette.colorSpace=T.NoColorSpace;palette.flipY=false;palette.generateMipmaps=false;palette.magFilter=palette.minFilter=T.NearestFilter;palette.wrapS=palette.wrapT=T.ClampToEdgeWrapping;palette.needsUpdate=true;
 const controller=new AbortController(),materials=new Set(),handles=new Set();let dead=false,scanLease,scanPromise,account=null,sequence=-1,ready=false,revision=null,frame=null,chain=Promise.resolve(),disposal;
 const check=()=>{if(dead||signal?.aborted)throw new DOMException('Minimap adapter aborted','AbortError');};
 function reset(keepSequence=false){data.fill(0);palette.needsUpdate=true;ready=false;if(!keepSequence)sequence=-1;revision=null;}
 async function scan(){
  if(!scanPromise)scanPromise=(async()=>{const lease=await textureProvider(source.texture,{signal:controller.signal});if(dead||signal?.aborted){lease?.release?.();check();}
   try{const t=lease?.texture,s=source.texture.metadata.m_TextureSettings;require(t&&typeof lease.release==='function'&&lease.pngSha256===source.texture.pngSha256,'Exact scan texture lease required');require(t.colorSpace===T.NoColorSpace&&t.flipY===false&&!t.premultiplyAlpha&&!t.generateMipmaps&&t.minFilter===T.NearestFilter&&t.magFilter===T.NearestFilter&&t.wrapS===T.RepeatWrapping&&t.wrapT===T.RepeatWrapping&&t.anisotropy===s.m_Aniso,'Original raw scan sampler required');scanLease=lease;return lease;}catch(e){lease?.release?.();throw e;}})();return scanPromise;
 }
 const api={
  setAccount(value){check();require(value===null||typeof value==='string'&&value.length>0&&value.length<=128,'Stable single account key or null required');if(value!==account){account=value;reset();}return api.diagnostics();},
  setZoneState(receipt,{expectedAccountId=account}={}){check();
   if(receipt===null){reset(true);return {accepted:true,phase:'native-constructor-not-applied'};}
   require(receipt?.schema==='confirmed-native-zone-vectors/v1'&&receipt.source==='confirmed-native-territory-state'&&receipt.confirmed===true&&receipt.controllerSha256===source.controller.component.nativeSha256&&typeof receipt.revision==='string'&&receipt.revision.length>0&&receipt.revision.length<=128&&Number.isSafeInteger(receipt.sequence)&&receipt.sequence>=0&&Number.isFinite(receipt.observedAt)&&receipt.observedAt>0,'Authoritative exact native zone-state receipt required');
   require((Array.isArray(receipt.values)||receipt.values instanceof Float32Array)&&receipt.values.length===1024&&Array.from(receipt.values).every(v=>Number.isFinite(v)&&Number.isFinite(Math.fround(v))),'Exact 256 Float32 zone vectors required');
   if(account===null||expectedAccountId!==account||receipt.accountId!==account)return {accepted:false,reason:'account-context-changed'};
   if(receipt.sequence<=sequence)return {accepted:false,reason:'stale-or-replayed-zone-state'};
   data.set(receipt.values);palette.needsUpdate=true;sequence=receipt.sequence;revision=receipt.revision;ready=true;return {accepted:true};
  },
  update(value){check();require(finiteVector(value?.nativeTime,4)&&Number.isFinite(value.width)&&value.width>0&&Number.isFinite(value.height)&&value.height>0&&[-1,1].includes(value.projectionSign),'Parent native clock/physical viewport/projection sign required');frame={...value,nativeTime:[...value.nativeTime]};},
  attach(root){const job=chain.then(async()=>{
   check();const matches=[];root.traverse(o=>{if(o.isMesh&&o.userData.nativeRendererId==='3915')matches.push(o);});require(matches.length===1,'One exact original Minimap renderer required');const object=matches[0],array=Array.isArray(object.material)?object.material:[object.material],old=array[0];require(!owners.has(object)&&!object.isSkinnedMesh&&array.length===1&&old.userData.nativeMaterialId===m.id,'Unowned exact Minimap material slot required');
   for(const name of ['position','normal','uv','color']){const a=object.geometry.attributes[name],p=source.geometryProofs[name];require(a&&a.itemSize===p.itemSize&&a.count===p.count&&await sha(new Uint8Array(a.array.buffer,a.array.byteOffset,a.array.byteLength))===p.sha256,'Original Minimap geometry/color differs: '+name);}
   const uv=object.geometry.attributes.uv;for(let i=0;i<uv.count;i++)require(uv.getX(i)>=0&&uv.getX(i)<1,'Native zone index outside pinned palette');
   require(object.geometry.index&&await sha(new Uint32Array(object.geometry.index.array))===source.indexSha256&&JSON.stringify(object.geometry.groups)===JSON.stringify(source.drawGroups),'Exact Minimap source submesh required');
   check();const lease=await scan();check();require(!owners.has(object)&&(Array.isArray(object.material)?object.material:[object.material])[0]===old,'Minimap changed during async admission');const colors=Object.fromEntries(m.native.m_SavedProperties.m_Colors),floats=Object.fromEntries(m.native.m_SavedProperties.m_Floats),vec=n=>{const c=colors[n];return new T.Vector4(c.r,c.g,c.b,c.a);};
   const material=new T.ShaderMaterial({vertexShader,fragmentShader,defines:{MINIMAP_RIM:1},vertexColors:true,uniforms:{uScan:{value:lease.texture},uZonePalette:{value:palette},uTint:{value:vec('_Tint')},uHolo:{value:vec('_HoloColor')},uMorphFPS:{value:floats._MorphFPS},uMorphAmt:{value:floats._MorphAmt},uEffect:{value:floats._EffectBlend},uTransparency:{value:floats._TransparencyAmt},uRimPower:{value:floats._RimPower},uTime:{value:new T.Vector4()},uScreenHeight:{value:1},uProjectionSign:{value:1},uObject:{value:new T.Matrix4()},uView:{value:new T.Matrix4()},uNativeProjection:{value:new T.Matrix4()},uRasterProjection:{value:new T.Matrix4()},uCamera:{value:new T.Vector3()}},transparent:true,side:T.DoubleSide,depthWrite:false,depthTest:true,depthFunc:T.LessEqualDepth,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,blendSrcAlpha:T.SrcAlphaFactor,blendDstAlpha:T.OneMinusSrcAlphaFactor,blendEquation:T.AddEquation,blendEquationAlpha:T.AddEquation,toneMapped:false});material.forceSinglePass=true;
   material.userData={nativeMaterialId:m.id,nativeShader:source.shader.name,sourceShaderSha256:source.shader.sha256,coverage:'original-809-verified-constructor-or-confirmed-zone-vectors'};
   material.onBeforeRender=(_renderer,_scene,camera,_geometry,object)=>{check();require(frame,'Parent clock/frame required before Minimap draw');const c=drawContext(object,camera),u=material.uniforms;for(const [key,target]of[['objectToWorld','uObject'],['worldToView','uView'],['nativeProjection','uNativeProjection'],['rasterProjection','uRasterProjection']]){require(c?.[key]?.isMatrix4&&c[key].elements.every(Number.isFinite),'Exact source matrix required: '+key);u[target].value.copy(c[key]);}require(c.cameraPosition?.isVector3&&c.cameraPosition.toArray().every(Number.isFinite),'Source camera position required');u.uCamera.value.copy(c.cameraPosition);u.uTime.value.fromArray(frame.nativeTime);u.uScreenHeight.value=frame.height;u.uProjectionSign.value=frame.projectionSign;material.uniformsNeedUpdate=true;};
   check();require(!owners.has(object)&&(Array.isArray(object.material)?object.material:[object.material])[0]===old,'Minimap changed during async admission');const before=object.material,order=object.renderOrder;object.material=Array.isArray(before)?[material]:material;object.renderOrder=m.native.m_CustomRenderQueue;owners.set(object,api);materials.add(material);
   let released=false;const handle={count:1,release(){if(released)return;released=true;if(owners.get(object)===api){const current=Array.isArray(object.material)?object.material[0]:object.material;if(current===material)object.material=before;if(object.renderOrder===m.native.m_CustomRenderQueue)object.renderOrder=order;owners.delete(object);}material.dispose();materials.delete(material);handles.delete(handle);}};handles.add(handle);return handle;
  });chain=job.catch(()=>{});return job;},
  diagnostics:()=>({sourceRenderer:'3915',phase:ready?'confirmed-native-zone-vectors':'native-constructor-not-applied',ready,reason:ready?null:'confirmed-native-territory-zone-vectors-unavailable',nativeConstructorVectorCount:256,accountScoped:account!==null,sequence,revision,admittedBindings:handles.size,materials:materials.size,disposed:dead}),
  dispose(){if(dead)return disposal;dead=true;signal?.removeEventListener('abort',onAbort);controller.abort();for(const handle of [...handles])handle.release();palette.dispose();disposal=Promise.resolve(scanPromise).then(()=>{scanLease?.release();scanLease=null;},()=>{});return disposal;},
 };
 const onAbort=()=>api.dispose();signal?.addEventListener('abort',onAbort,{once:true});if(signal?.aborted){await api.dispose();check();}return api;
}
