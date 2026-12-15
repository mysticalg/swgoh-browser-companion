import {createModernMatcapSupport,selectedPrograms,sha256} from './assets/cantina-modern-matcap/adapter.mjs';
import {MODERN_SUPPORT_SHA256} from './modern-cantina-asset-cache.js';
import {createModernCantinaDrawContext} from './modern-cantina-draw-context.js';
import {createModernMatcapPackedUpdate} from './modern-cantina-matcap-pack.js';

export const MODERN_MATCAP_MANIFEST_SHA256='583a10672b6f846faeb839789589fe524a30bf0d76c155cef1d6132e0cfe207c';
const PREFIX='assets/cantina-modern-matcap/',owners=new WeakMap();
const identity=m=>m.elements.every((v,i)=>v===(i%5===0?1:0));
const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
const stop=()=>{throw new DOMException('Modern MatCap attachment aborted','AbortError');};

/** Verify actual ORIGINAL payload weights/index expansion, source bone objects
 * and bind poses before granting the immutable factory's pose-lease contract.
 * Bones/animation remain owned by the existing room; no boolean attestation. */
export function verifyModernMatcapSkin({THREE:T,object,renderer,mesh,bytes,sourceNodes,singleIndexProof}){
 if(!object?.isSkinnedMesh||!object.skeleton||!identity(object.bindMatrix))throw Error('Original room attached skin/bind space required');
 const geometry=object.geometry,skeleton=object.skeleton,index=geometry.getAttribute('skinIndex'),weight=geometry.getAttribute('skinWeight'),raw=new Uint8Array(bytes),si=mesh.attributes.skinIndex,sw=mesh.attributes.skinWeight;
 if(!si||!index||!weight||!(index.array instanceof Uint16Array)||!(weight.array instanceof Float32Array)||index.itemSize!==4||weight.itemSize!==4||index.count!==mesh.vertexCount||weight.count!==mesh.vertexCount)throw Error('Original source skin attributes required');
 const indices=new Uint16Array(raw.buffer,raw.byteOffset+si.offset,si.bytes/2);
 if(![1,4].includes(si.itemSize)||si.type!=='<u2')throw Error('Unimplemented original source skin format');
 const weights=sw?new Float32Array(raw.buffer,raw.byteOffset+sw.offset,sw.bytes/4):null;
 if(!sw&&!(si.itemSize===1&&singleIndexProof?.rigidSingleIndex&&singleIndexProof.rendererId===renderer.id))throw Error('Pinned native single-index weight proof required');
 for(let i=0;i<mesh.vertexCount;i++)for(let c=0;c<4;c++){
  if(index.array[i*4+c]!== (si.itemSize===1?(c===0?indices[i]:0):indices[i*4+c]))throw Error('Original source skin index mismatch');
  if(weight.array[i*4+c]!== (weights?weights[i*4+c]:(c===0?1:0)))throw Error('Original source skin weight mismatch');
 }
 if(skeleton.bones.length!==renderer.native.m_Bones.length||skeleton.boneInverses.length!==mesh.bindPoses.length)throw Error('Original source skeleton count mismatch');
 for(let i=0;i<skeleton.bones.length;i++){
  const id=renderer.native.m_Bones[i].m_PathID,bone=sourceNodes.get(id),bp=mesh.bindPoses[i],expected=new T.Matrix4().set(...Array.from({length:16},(_,j)=>bp[`e${Math.floor(j/4)}${j%4}`]));
  if(!bone?.isBone||skeleton.bones[i]!==bone||bone.userData.nativeTransformId!==id||!same(skeleton.boneInverses[i].elements,expected.elements))throw Error('Original source bone/bind pose mismatch');
 }
 const indexData=index.array,weightData=weight.array,bones=[...skeleton.bones],inverses=skeleton.boneInverses.map(m=>m.elements.slice());
 return Object.freeze({assertOriginalSource(request){
  if(request.meshSha256!==mesh.sha256||request.meshId!==mesh.id||request.rendererId!==renderer.id||object.geometry!==geometry||object.skeleton!==skeleton||geometry.getAttribute('skinIndex')!==index||geometry.getAttribute('skinWeight')!==weight||index.array!==indexData||weight.array!==weightData||!identity(object.bindMatrix)||bones.some((b,i)=>skeleton.bones[i]!==b||!same(skeleton.boneInverses[i].elements,inverses[i])))throw Error('Original source pose lease drift');
 },receipt:Object.freeze({source:'hash-verified original mesh + ordered native bone objects + exact source bind poses',meshSha256:mesh.sha256,rendererId:renderer.id,meshId:mesh.id,weights:sw?'original weighted payload':'pinned original rigid single-index proof',newMixer:false,newSkeleton:false})});
}

/** Explicit APP review illumination, native shader equations. This is not an
 * observation of the live Home packed SH/forward-light buffers. */
export function modernMatcapReviewFrame({derived}){
 return {...derived,provenance:'APP fixed MatCap review SH .18/key .45; original equations/assets; active native Home buffers unobserved',named:{...derived.named,_LightColor0:[.45,.45,.45,1],_WorldSpaceLightPos0:[.2,.8,.5,0],unity_4LightPosX0:[0,0,0,0],unity_4LightPosY0:[0,0,0,0],unity_4LightPosZ0:[0,0,0,0],unity_4LightAtten0:[0,0,0,0],unity_LightColor:Array(32).fill(0),unity_SHAr:[0,0,0,.18],unity_SHAg:[0,0,0,.18],unity_SHAb:[0,0,0,.18],unity_SHBr:[0,0,0,0],unity_SHBg:[0,0,0,0],unity_SHBb:[0,0,0,0],unity_SHC:[0,0,0,0]}};
}

/** One material owner, borrowing the exact current room geometry/skeletons.
 * No RAF/renderer/mixer, game call, actor transform, global color/output change. */
export async function attachModernMatcap({room,THREE:T,resolveAsset,fetcher=globalThis.fetch,assetFetcher=fetcher,signal,getFrame=modernMatcapReviewFrame,imageDecoder=async bytes=>createImageBitmap(new Blob([bytes],{type:'image/png'}),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'})}={}){
 const unity=room?.root?.children.find(o=>o.name==='unity-native-space');
 if(!unity||room.root.userData.nativeRoomVariant!=='modern'||typeof getFrame!=='function'||typeof resolveAsset!=='function'||!T?.Matrix4)throw TypeError('Original Modern room and explicit MatCap frame/asset dependencies required');
 if(owners.has(room.root))throw Error('Modern MatCap already attached or loading');
 const nativeDrawContext=createModernCantinaDrawContext({THREE:T,unity});
 const token={},controller=new AbortController();owners.set(room.root,token);let dead=false,support,time=0;const handles=[],restored=[],beforeHooks=[],packedHooks=[],viewports=new WeakMap(),owned=new Map(),borrowed=new Map(),proofs=[],unavailable=[];let refs=0,reads=0;
 const check=()=>{if(dead||signal?.aborted||(room.isDisposed?room.isDisposed():room.getDiagnostics().disposed))stop();};
 function dispose(){if(dead)return;dead=true;for(const h of packedHooks)if(h.object.onBeforeRender===h.installed)h.object.onBeforeRender=h.native;controller.abort();signal?.removeEventListener('abort',dispose);support?.dispose();for(const h of beforeHooks)if(h.object.onBeforeRender===h.installed)h.object.onBeforeRender=h.prior;for(const r of restored)if(r.object.userData.nativeMatcapPoseLease===r.installed){if(r.prior===undefined)delete r.object.userData.nativeMatcapPoseLease;else r.object.userData.nativeMatcapPoseLease=r.prior;}for(const v of owned.values()){v.texture.dispose();v.image?.close();}owned.clear();borrowed.clear();handles.length=0;restored.length=0;beforeHooks.length=0;packedHooks.length=0;if(owners.get(room.root)===token)owners.delete(room.root);}
 const drawContext=({object,renderer,camera})=>{
  check();const derived=nativeDrawContext.matcap(object,camera,time,viewports.get(object)||camera.userData?.matcapViewport);
  return getFrame({object,renderer,camera,time,derived});
 };
 signal?.addEventListener('abort',dispose,{once:true});
 const read=async(path,expected,loader=fetcher)=>{check();reads++;const r=await loader(resolveAsset(path),{signal:controller.signal,credentials:'same-origin'});if(!r.ok)throw Error('MatCap static asset HTTP '+r.status);const b=await r.arrayBuffer();check();if(b.byteLength>32*1024**2||expected&&await sha256(b)!==expected)throw Error('MatCap pinned asset mismatch '+path);check();return b;};
 try{
  const manifest=JSON.parse(new TextDecoder().decode(await read(PREFIX+'manifest.json',MODERN_MATCAP_MANIFEST_SHA256))),sourceBytes=await read(PREFIX+'source.json',manifest.files['source.json'].sha256),programBytes=await read(PREFIX+'programs.json',manifest.files['programs.json'].sha256),source=JSON.parse(new TextDecoder().decode(sourceBytes));
  const roomSupport=JSON.parse(new TextDecoder().decode(await read('assets/cantina-modern-runtime/support.json',MODERN_SUPPORT_SHA256,assetFetcher)));
  if(roomSupport.sceneSpecSha256!==source.sceneSpecSha256||room.getDiagnostics().baseCommit!==roomSupport.baseCommit)throw Error('Original Modern MatCap room identity mismatch');
  const objects=new Map(),sourceNodes=new Map();room.root.traverse(o=>{if(o.userData.nativeTransformId){const id=o.userData.nativeTransformId;if(sourceNodes.has(id))throw Error('Ambiguous native source transform');sourceNodes.set(id,o);}if(o.isMesh){const id=o.userData.nativeRendererId;if(objects.has(id))throw Error('Ambiguous original renderer');objects.set(id,o);for(const m of [o.material].flat())for(const v of [...Object.values(m),...Object.values(m.uniforms||{}).map(u=>u.value)])if(v?.isTexture&&v.userData.nativeTextureId)borrowed.set(v.userData.nativeTextureId,v);}});
  support=await createModernMatcapSupport({THREE:T,sourceBytes,programBytes,expectedSourceSha256:manifest.files['source.json'].sha256,expectedProgramSha256:manifest.files['programs.json'].sha256,
   drawContext,async acquireTexture(meta,{signal:loadSignal}){
    check();loadSignal?.throwIfAborted();const key=meta.id??'builtin:'+meta.sourceBuiltinDefault;let texture=borrowed.get(key)||owned.get(key)?.texture;
    if(!texture){let image;if(meta.id){const b=await read('assets/cantina-modern/'+meta.path,meta.pngSha256,assetFetcher);image=await imageDecoder(b);if(dead||loadSignal?.aborted){image.close();stop();}texture=new T.Texture(image);}else{if(meta.sourceBuiltinDefault!=='white')throw Error('Unsupported original builtin texture');texture=new T.DataTexture(new Uint8Array([255,255,255,255]),1,1);}
     const st=meta.metadata?.m_TextureSettings;texture.flipY=false;texture.colorSpace=T.NoColorSpace;texture.generateMipmaps=false;texture.magFilter=texture.minFilter=st?.m_FilterMode===0?T.NearestFilter:T.LinearFilter;texture.wrapS=[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping][st?.m_WrapU??1];texture.wrapT=[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping][st?.m_WrapV??1];texture.needsUpdate=true;owned.set(key,{texture,image});
    }refs++;let released=false;return {texture,pngSha256:meta.pngSha256,sourceBuiltinDefault:meta.sourceBuiltinDefault,coordinateContract:'Unity-UV/image-flipped-once',release(){if(!released){released=true;refs--;}}};
   }});
  for(const r of source.renderers){check();const capability=support.capability(r.id);if(!capability.supported){unavailable.push(capability);continue;}const object=objects.get(r.id),mesh=source.meshes.find(m=>m.id===r.mesh);if(!object)throw Error('Original target renderer missing '+r.id);const raw=await read('assets/cantina-modern/'+mesh.path,mesh.sha256,assetFetcher),geometryToken=await support.verifyGeometry({meshId:mesh.id,bytes:raw});
   if(r.type==='SkinnedMeshRenderer'){const prior=object.userData.nativeMatcapPoseLease;if(prior)throw Error('Existing MatCap pose owner requires explicit handoff');const installed=verifyModernMatcapSkin({THREE:T,object,renderer:r,mesh,bytes:raw,sourceNodes,singleIndexProof:roomSupport.skin.find(s=>s.rendererId===r.id)});object.userData.nativeMatcapPoseLease=installed;restored.push({object,prior,installed});proofs.push(installed.receipt);}
   const prior=object.onBeforeRender,installed=function(renderer,...args){const size=renderer.getDrawingBufferSize(new T.Vector2());viewports.set(object,size.toArray());prior?.call(this,renderer,...args);};object.onBeforeRender=installed;beforeHooks.push({object,prior,installed});
   const handle=await support.attach({object,rendererId:r.id,geometryToken,poseMode:r.type==='SkinnedMeshRenderer'?'three-native-skin':'rigid',signal:controller.signal});check();handles.push(handle);
   // Only the owned default frame path replaces packing, after the immutable
   // factory has admitted geometry, programs, textures and the source pose lease.
   // Injected getFrame callbacks retain the original callback/update ownership.
   if(getFrame===modernMatcapReviewFrame){
    const renderer=support.source.renderers.find(item=>item.id===r.id),nativeMaterials=renderer.materials.map(id=>support.source.materials.find(m=>m.id===id)),selected=nativeMaterials.map(m=>selectedPrograms(support.source,m));
    const update=createModernMatcapPackedUpdate(support.source,nativeMaterials,selected,handle.materials),native=object.onBeforeRender;
    const packed=function(webgl,scene,camera,...rest){installed.call(this,webgl,scene,camera,...rest);update(drawContext({object,renderer,camera}));};
    packedHooks.push({object,native,installed:packed});object.onBeforeRender=packed;
   }
  }
  check();return {update(elapsed){if(dead)return false;if(!Number.isFinite(elapsed)||elapsed<0)throw TypeError('Existing physical nonnegative room clock required');time=elapsed;return true;},diagnostics:()=>({disposed:dead,time,admitted:handles.map(h=>h.rendererId),unavailable,sourceSkinProofs:proofs,textureRefs:refs,ownedTextures:owned.size,reads,newMixer:false,newRenderer:false,nativeActiveLightingVerified:false,framePolicy:getFrame===modernMatcapReviewFrame?'explicit APP review SH .18/key .45':'injected parent explicit frame',output:'raw-Gamma-no-encoding',support:support.diagnostics()}),dispose,settled:()=>support.settled()};
 }catch(e){dispose();await support?.settled();throw e;}
}
