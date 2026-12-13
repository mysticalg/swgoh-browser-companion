export const BASE_COMMIT='62c7be0242de0be364b8dd7014bdfa59949ff4d2';
export const CATALOGUE_PATH='assets/cantina-modern-lighting-fx/catalogue.json';
export const CATALOGUE_SHA256='a97ee91268d0c93abed25d3d4d669224a0b6913aeac9e92cf315a63f5cad8d08';
const reservations=new WeakMap(),copy=x=>structuredClone(x);
async function digest(raw){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',raw))].map(x=>x.toString(16).padStart(2,'0')).join('');}
async function bytes(path,expected,{resolveAsset,fetcher,signal}){signal?.throwIfAborted();const r=await fetcher(resolveAsset(path),{signal,credentials:'same-origin'});if(!r.ok)throw new Error('Lighting FX HTTP '+r.status);const raw=await r.arrayBuffer();signal?.throwIfAborted();if(await digest(raw)!==expected)throw new Error('Lighting FX source hash mismatch '+path);signal?.throwIfAborted();return raw;}
export async function loadModernLightingFxCatalogue({resolveAsset,fetcher=globalThis.fetch,signal}={}){
 if(typeof resolveAsset!=='function'||typeof fetcher!=='function')throw new TypeError('Inject synchronous asset resolver and Fetch-compatible fetcher');
 return JSON.parse(new TextDecoder().decode(await bytes(CATALOGUE_PATH,CATALOGUE_SHA256,{resolveAsset,fetcher,signal})));
}
function guard(c){if(c?.schema!==1||c.baseCommit!==BASE_COMMIT||c.shader?.id!=='resources.assets:824'||c.shader.supportedVariant.vertexBlob!==2||c.shader.supportedVariant.fragmentBlob!==6||c.renderers.map(r=>r.id).join(',')!=='3695,3723')throw new Error('Unsupported lighting FX source identity');}
export function validateModernLightingFxInputs({keywordState,missingColorRGBA}={}){
 if(keywordState?.softParticles!==false||!['authored-quality-default','parent-confirmed'].includes(keywordState.authority))throw new Error('Explicit SOFTPARTICLES_OFF required. SOFTPARTICLES_ON needs original scene-depth/projection-Z/depth-fade inputs and is unsupported.');
 if(!Array.isArray(missingColorRGBA)||missingColorRGBA.length!==4||missingColorRGBA.some(x=>!Number.isFinite(x)||x<0||x>1))throw new TypeError('Explicit four-channel [0,1] missing-COLOR0 parent input required; native engine filler is not observed');
 return {keywordState:copy(keywordState),missingColorRGBA:[...missingColorRGBA],nativeMissingColorVerified:false};
}
/** Shader 824 VS2/PS6. Input/output are source-domain, before parent's output transfer. */
export function createNativeCampaignGlowMaterial({THREE:T,catalogue,materialId,texture,missingColorRGBA}={}){
 guard(catalogue);validateModernLightingFxInputs({keywordState:{softParticles:false,authority:'parent-confirmed'},missingColorRGBA});
 const source=catalogue.materials.find(m=>m.id===materialId);if(!source||!texture)throw new Error('Unproved native effect material/texture');
 const tint=source.native.m_SavedProperties.m_Colors.find(([n])=>n==='_TintColor')[1],st=source.textures.find(t=>t.property==='_MainTex').native;
 const p=catalogue.shader.pass.m_State,read=x=>x.val;
 if(read(p.culling)!==2||read(p.zWrite)!==0||read(p.zTest)!==4||read(p.rtBlend0.srcBlend)!==5||read(p.rtBlend0.destBlend)!==1||read(p.rtBlend0.colMask)!==14)throw new Error('Unsupported original effect pass state');
 const material=new T.ShaderMaterial({transparent:true,depthTest:true,depthWrite:false,depthFunc:T.LessEqualDepth,side:T.FrontSide,
  blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneFactor,blendEquation:T.AddEquation,
  // Source ColorMask14 writes RGB only. Equivalent alpha-preserving blend:
  blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.OneFactor,blendEquationAlpha:T.AddEquation,
  uniforms:{uMain:{value:texture},uMainST:{value:new T.Vector4(st.m_Scale.x,st.m_Scale.y,st.m_Offset.x,st.m_Offset.y)},uTint:{value:new T.Vector4(tint.r,tint.g,tint.b,tint.a)},uVertexColor:{value:new T.Vector4(...missingColorRGBA)}},
  vertexShader:`uniform vec4 uMainST,uVertexColor;varying vec2 vMainUV;varying vec4 vSourceColor;
   void main(){vMainUV=uv*uMainST.xy+uMainST.zw;vSourceColor=uVertexColor;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`uniform sampler2D uMain;uniform vec4 uTint;varying vec2 vMainUV;varying vec4 vSourceColor;
   void main(){gl_FragColor=2.*vSourceColor*uTint*texture2D(uMain,vMainUV);
    #include <colorspace_fragment>
   }`});
 material.toneMapped=false;material.userData={nativeMaterialId:materialId,nativeShader:catalogue.shader.name,coverage:'original-824-VS2-PS6-conditional-COLOR0-and-parent-output',sourceColorMask:14,alphaMaskEmulation:'blend alpha Zero/One preserves destination alpha'};return material;
}
/** Only two explicitly referenced source renderers; parent owns scene/context/time. */
export async function attachModernLightingFx({room,THREE:T,resolveAsset,fetcher=globalThis.fetch,signal,keywordState,missingColorRGBA}={}){
 const inputs=validateModernLightingFxInputs({keywordState,missingColorRGBA});
 if(!T?.ShaderMaterial||room?.root?.userData?.sourceRoot!=='env_home_pre'||room.root.userData.baseCommit!=='1e21851b8f3f6ac8711b7c41db4c126d496114c5'||room.getDiagnostics().disposed)throw new TypeError('Pinned Modern room and parent THREE required');
 if(typeof resolveAsset!=='function'||typeof fetcher!=='function')throw new TypeError('Inject resolver/fetcher');signal?.throwIfAborted();
 if(reservations.has(room.root))throw new Error('Lighting FX already attached/loading');
 const token={},controller=new AbortController(),records=[],paths=[],stats={createdMaterials:0,releasedMaterials:0,createdTextures:0,releasedTextures:0,createdImages:0,closedImages:0};let catalogue,texture,image,disposed=false,enabled=false;reservations.set(room.root,token);
 function check(){if(disposed||signal?.aborted||room.getDiagnostics().disposed)throw new DOMException('Lighting FX aborted/disposed','AbortError');}
 function dispose(){if(disposed)return;disposed=true;controller.abort();signal?.removeEventListener('abort',dispose);for(const r of records){if(r.object.material===r.material)r.object.material=r.original;r.material.dispose();stats.releasedMaterials++;}if(texture){texture.dispose();texture=null;stats.releasedTextures++;}if(image){image.close();image=null;stats.closedImages++;}enabled=false;if(reservations.get(room.root)===token)reservations.delete(room.root);}
 signal?.addEventListener('abort',dispose,{once:true});
 try{
  const resolver=path=>{paths.push(path);return resolveAsset(path);};catalogue=await loadModernLightingFxCatalogue({resolveAsset:resolver,fetcher,signal:controller.signal});guard(catalogue);check();
  const objects=new Map();room.root.traverse(o=>{if(o.userData.nativeRendererId)objects.set(o.userData.nativeRendererId,o);});
  const targets=catalogue.renderers.map(source=>{const object=objects.get(source.id),mesh=catalogue.meshes.find(m=>m.id===source.mesh),original=Array.isArray(object?.material)?object.material:[object?.material];
   if(!object||object.userData.nativeNodeId!==source.nodeId||object.userData.staticBatched||object.geometry.attributes.color||object.geometry.attributes.position.count!==mesh.vertexCount||original.length!==1||original[0]?.userData.nativeMaterialId!==source.materials[0])throw new Error('Original Campaign glow renderer/material identity mismatch '+source.id);
   return {source,object,original:object.material};
  });
  const meta=catalogue.texture,raw=await bytes(meta.packagePath,meta.pngSha256,{resolveAsset:resolver,fetcher,signal:controller.signal});check();
  const decoded=await createImageBitmap(new Blob([raw],{type:'image/png'}),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'});
  if(disposed||signal?.aborted||room.getDiagnostics().disposed){decoded.close();throw new DOMException('Lighting FX aborted','AbortError');}image=decoded;stats.createdImages++;
  const createdTexture=new T.Texture(image);stats.createdTextures++;
  if(disposed||signal?.aborted){createdTexture.dispose();stats.releasedTextures++;throw new DOMException('Lighting FX aborted during texture creation','AbortError');}
  texture=createdTexture;const settings=meta.metadata.m_TextureSettings,wrap={0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping};texture.wrapS=wrap[settings.m_WrapU];texture.wrapT=wrap[settings.m_WrapV];texture.magFilter=texture.minFilter=T.LinearFilter;texture.anisotropy=settings.m_Aniso;texture.generateMipmaps=false;texture.flipY=false;texture.colorSpace=T.NoColorSpace;texture.needsUpdate=true;texture.name=meta.name;
  for(const t of targets){check();const material=createNativeCampaignGlowMaterial({THREE:T,catalogue,materialId:t.source.materials[0],texture,missingColorRGBA:inputs.missingColorRGBA});stats.createdMaterials++;
   if(disposed||signal?.aborted){material.dispose();stats.releasedMaterials++;throw new DOMException('Lighting FX aborted during material creation','AbortError');}
   records.push({...t,material});}
  check();for(const r of records)r.object.material=r.material;enabled=true;
  return {update(elapsedSeconds){check();if(!Number.isFinite(elapsedSeconds)||elapsedSeconds<0)throw new TypeError('Nonnegative finite caller time required');return true;},
   setEnabled(value){check();if(typeof value!=='boolean')throw new TypeError('Boolean effect enable required');for(const r of records)if(r.object.material===(enabled?r.material:r.original))r.object.material=value?r.material:r.original;enabled=value;},
   getDiagnostics(){return {baseCommit:BASE_COMMIT,disposed,enabled,rendererIds:records.map(r=>r.source.id),inputs:copy(inputs),requestedPaths:[...paths],resources:{...stats,liveMaterials:disposed?0:records.length,liveTextures:texture?1:0,liveImages:image?1:0},nativePresentedParity:false,coverage:'Only original Campaign rim/glow object pass; no postprocess or global material/output/fog changes',limitations:copy(catalogue?.limitations??[])};},dispose};
 }catch(error){dispose();throw error;}
}
