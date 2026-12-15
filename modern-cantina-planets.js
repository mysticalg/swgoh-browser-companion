import {createModernCantinaDrawContext} from './modern-cantina-draw-context.js';
import {planet837VertexShader,planet837FragmentShader,packPlanet837Uniforms,PLANET837_PROGRAM_PINS} from './modern-cantina-planet-shaders.js';
const PREFIX='assets/cantina-modern/',BASE='1e21851b8f3f6ac8711b7c41db4c126d496114c5';
export const PLANET837_SCENE_SHA256='aa715118ac31d1cc748de516a9422d5859a219970299edff22589d33e4e6acd1';
export const PLANET837_SHADER_SHA256='305b058e1cd92f2d4ff7e1e8c6064ec4f8f934a1cc651e070266eb12bad6922f';
export const PLANET837_BINDINGS=Object.freeze([Object.freeze({renderer:'3498',node:'254',material:'resources.assets:21'}),Object.freeze({renderer:'3679',node:'240',material:'resources.assets:20'}),Object.freeze({renderer:'3799',node:'1736',material:'resources.assets:26'})]);
const meshPin='5d82b035606707d3a6a36da5ce68fc8861b2b54990cae3db4813a070528d0f1c',owners=new WeakMap();
const assert=(value,message)=>{if(!value)throw Error(message);};
const hash=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
const abort=()=>new DOMException('Planet837 attachment aborted/disposed','AbortError');
const scalars=['_BlendAmount','_AtmoShadow','_RimPower','_AtmoMaskScale','_SeaLevel','_CoastHard','_BlendOffset','_EffectBlend'];
const colors=['_SurfaceScroll','_AtmoScroll','_AtmoOffset','_IllumTint','_RimColor','_SeaColor','_AtmoColor','_HoloColor'];
const slots=[['_BlendTex1','pBlend1'],['_BlendTex2','pBlend2'],['_SeaTex','pSea'],['_Heightfield','pHeight'],['_AtmoTex','pAtmo'],['_IllumTex','pIllum'],['_ScanTex','pScan']];
const wrap=(T,n)=>({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[n];

export function planet837MaterialValues(material,shader){
 const props=new Map(shader.parsedForm.m_PropInfo.m_Props.map(p=>[p.m_Name,p])),saved=material.native.m_SavedProperties,floats=Object.fromEntries(saved.m_Floats),vectors=Object.fromEntries(saved.m_Colors),result={};
 for(const name of scalars)result[name]=floats[name]??props.get(name)?.['m_DefValue[0]'];
 for(const name of colors){const c=vectors[name],p=props.get(name);result[name]=Object.freeze(c?[c.r,c.g,c.b,c.a]:[0,1,2,3].map(i=>p?.['m_DefValue['+i+']']));}
 for(const name of ['_Heightfield','_BlendTex1','_AtmoTex','_IllumTex','_SeaTex']){const s=material.textures.find(t=>t.property===name)?.native;assert(s,'Pinned planet texture ST missing');result[name+'_ST']=Object.freeze([s.m_Scale.x,s.m_Scale.y,s.m_Offset.x,s.m_Offset.y]);}
 return Object.freeze(result);
}
function sourceSelection(shader){
 assert(shader.id==='resources.assets:837'&&shader.sha256===PLANET837_SHADER_SHA256,'Pinned planet shader differs');
 const f=shader.parsedForm,p=f.m_SubShaders[0]?.m_Passes[0],state=p?.m_State;
 assert(f.m_SubShaders.length===1&&f.m_SubShaders[0].m_Passes.length===1&&f.m_KeywordNames[4]==='_HOLOGRAM_ON','Unsupported planet pass/keyword');
 for(const[name,blob,param]of [['progVertex',2,0],['progFragment',6,4]]){
  const stage=p[name],variants=stage.m_PlayerSubPrograms[3],i=variants.findIndex(v=>v.m_BlobIndex===blob);
  assert(i>=0&&variants[i].m_KeywordIndices.join(',')==='4'&&stage.m_ParameterBlobIndices[3][i]===param,'Unsupported planet original program');
 }
 const val=x=>x?.val,b=state.rtBlend0;
 assert(val(state.culling)===2&&val(state.zWrite)===1&&val(state.zTest)===4&&val(state.zClip)===1&&val(b.srcBlend)===5&&val(b.destBlend)===10&&val(b.srcBlendAlpha)===5&&val(b.destBlendAlpha)===10&&val(b.blendOp)===0&&val(b.blendOpAlpha)===0&&val(b.colMask)===15,'Unsupported planet original pass state');
 return p;
}
function geometryLease(object,meta,bytes){
 const geometry=object.geometry,arrays={};
 assert(geometry?.isBufferGeometry&&!object.isSkinnedMesh,'Original rigid planet geometry required');
 for(const name of ['position','normal','uv']){
  const a=meta.attributes[name],actual=geometry.attributes[name],expected=new Float32Array(bytes,a.offset,a.bytes/4);
  assert(actual?.array instanceof Float32Array&&actual.itemSize===a.itemSize&&actual.count===515&&!actual.isInterleavedBufferAttribute,'Original planet attribute layout differs');
  arrays[name]={actual,buffer:actual.array,expected};
 }
 const ix=meta.attributes.index,index=geometry.index,expectedIndex=new Uint32Array(bytes,ix.offset,ix.bytes/4);
 assert(index&&(index.array instanceof Uint16Array||index.array instanceof Uint32Array)&&index.count===2304&&index.itemSize===1,'Original planet index layout differs');
 const indices=index.array;
 const check=()=>{
  assert(object.geometry===geometry&&geometry.index===index&&index.array===indices&&index.count===2304&&index.itemSize===1&&geometry.drawRange.start===0&&geometry.drawRange.count===Infinity&&geometry.groups.length===1&&geometry.groups[0].start===0&&geometry.groups[0].count===2304&&geometry.groups[0].materialIndex===0,'Original planet geometry/group ownership drift');
  for(const[name,a]of Object.entries(arrays)){
   assert(geometry.attributes[name]===a.actual&&a.actual.array===a.buffer&&a.actual.itemSize===meta.attributes[name].itemSize&&a.actual.count===515,'Original planet attribute ownership drift');
   for(let i=0;i<a.expected.length;i++)assert(Object.is(a.buffer[i],a.expected[i]),'Original planet attribute values differ');
  }
  for(let i=0;i<expectedIndex.length;i++)assert(indices[i]===expectedIndex[i],'Original planet indices differ');
 };
 check();return check;
}

/** Unintegrated, exact three-draw material owner. Complete caller lighting is
 * mandatory. The adapter never changes visibility, transforms or the room clock. */
export async function attachModernPlanets({room,THREE:T,resolveAsset,fetcher=globalThis.fetch,signal,getFrame,
 imageDecoder=async bytes=>createImageBitmap(new Blob([bytes],{type:'image/png'}),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'})}={}){
 assert(T?.ShaderMaterial&&typeof resolveAsset==='function'&&typeof fetcher==='function'&&typeof getFrame==='function'&&typeof imageDecoder==='function','Inject planet THREE/assets/complete frame inputs');
 const root=room?.root,unity=root?.children.find(n=>n.name==='unity-native-space');
 assert(root?.userData.nativeRoomVariant==='modern'&&root.userData.sourceRoot==='env_home_pre'&&root.userData.baseCommit===BASE&&unity&&typeof room.isDisposed==='function','Pinned Modern room with parent lifetime probe required');
 assert(!owners.has(root),'Planet837 already attached/loading');
 const token={},controller=new AbortController(),records=[],textures=new Map(),textureProofs=new Map(),ownedTextures=new Set(),ownedImages=new Set(),materials=new Set(),paths=[];
 let dead=false,time=0,lastProvenance=null;owners.set(root,token);
 const check=()=>{if(dead||signal?.aborted||room.isDisposed())throw abort();};
 function dispose(){
  if(dead)return;dead=true;controller.abort();signal?.removeEventListener('abort',dispose);
  for(const r of records){
   if(r.object.onBeforeRender===r.installed)r.object.onBeforeRender=r.prior;
   if(r.object.material!==r.replacement)continue;
   if(!Array.isArray(r.replacement)){r.object.material=r.original;continue;}
   // A later owner can edit this same public array in place. Restore the
   // original array identity only while its complete contents remain ours.
   const slot=Object.getOwnPropertyDescriptor(r.replacement,'0'),ownsSlot=slot?.value===r.material&&slot.writable;
   if(ownsSlot&&r.replacement.length===1&&Reflect.ownKeys(r.replacement).length===2&&slot.enumerable&&slot.configurable)r.object.material=r.original;
   else if(ownsSlot)r.replacement[0]=Array.isArray(r.original)?r.original[0]:r.original;
  }
  for(const m of materials)m.dispose();materials.clear();
  for(const t of ownedTextures)t.dispose();ownedTextures.clear();
  for(const image of ownedImages)image.close();ownedImages.clear();textures.clear();textureProofs.clear();
  if(owners.get(root)===token)owners.delete(root);
 }
 signal?.addEventListener('abort',dispose,{once:true});
 const read=async(path,expected)=>{
  check();assert(path.startsWith(PREFIX)&&!path.includes('..'),'Unpinned planet asset path');paths.push(path);
  const response=await fetcher(resolveAsset(path),{signal:controller.signal,credentials:'same-origin'});check();assert(response.ok,'Planet asset HTTP '+response.status);
  const bytes=await response.arrayBuffer();check();assert(bytes.byteLength<=8*1024**2&&await hash(bytes)===expected,'Pinned planet asset hash differs');check();return bytes;
 };
 try{
  check();const bytes=await read(PREFIX+'scene-spec.json',PLANET837_SCENE_SHA256),source=JSON.parse(new TextDecoder().decode(bytes)),shader=source.shaders.find(s=>s.id==='resources.assets:837');
  sourceSelection(shader);await read(PREFIX+shader.originalSerializedPath,PLANET837_SHADER_SHA256);
  const meta=source.meshes.find(m=>m.id==='unity default resources:10207');assert(meta?.sha256===meshPin&&meta.vertexCount===515,'Pinned planet sphere differs');
  const meshBytes=await read(PREFIX+meta.path,meshPin),objects=new Map();
  root.traverse(o=>{
   if(o.isMesh){const id=o.userData.nativeRendererId;assert(!id||!objects.has(id),'Ambiguous original renderer');if(id)objects.set(id,o);}
  });
  const acquire=async slot=>{
   const key=slot.texture||'builtin:'+slot.property;if(textures.has(key))return textures.get(key);
   let texture;
   if(slot.texture){
    const tm=source.textures.find(t=>t.id===slot.texture),raw=await read(PREFIX+tm.path,tm.pngSha256),settings=tm.metadata.m_TextureSettings;
    // A nativeTextureId tag is not decoded-pixel provenance. Own these eight
    // tiny, hash-verified source images rather than trusting ambient textures.
    const image=await imageDecoder(raw);try{check();assert(image?.width===tm.metadata.m_Width&&image?.height===tm.metadata.m_Height,'Decoded planet image dimensions differ');}catch(error){image?.close?.();throw error;}
    ownedImages.add(image);texture=new T.Texture(image);ownedTextures.add(texture);
    texture.flipY=false;texture.premultiplyAlpha=false;texture.colorSpace=T.NoColorSpace;texture.wrapS=wrap(T,settings.m_WrapU);texture.wrapT=wrap(T,settings.m_WrapV);
    texture.magFilter=texture.minFilter=settings.m_FilterMode===0?T.NearestFilter:T.LinearFilter;texture.generateMipmaps=false;texture.anisotropy=settings.m_Aniso;texture.name=tm.name;texture.userData.nativeTextureId=tm.id;texture.needsUpdate=true;
    assert(texture.colorSpace===T.NoColorSpace&&texture.flipY===false&&texture.premultiplyAlpha===false&&texture.wrapS===wrap(T,settings.m_WrapU)&&texture.wrapT===wrap(T,settings.m_WrapV)&&texture.magFilter===(settings.m_FilterMode===0?T.NearestFilter:T.LinearFilter)&&texture.minFilter===texture.magFilter&&texture.generateMipmaps===false&&tm.metadata.m_MipCount===1&&settings.m_MipBias===0&&texture.anisotropy===settings.m_Aniso,'Original planet sampler/texture contract differs');
   }else{
    const prop=shader.parsedForm.m_PropInfo.m_Props.find(p=>p.m_Name===slot.property),name=prop?.m_DefTexture.m_DefaultName;
    assert(['white','black'].includes(name),'Unproven planet missing texture default');
    texture=new T.DataTexture(new Uint8Array(name==='white'?[255,255,255,255]:[0,0,0,255]),1,1);ownedTextures.add(texture);texture.colorSpace=T.NoColorSpace;texture.generateMipmaps=false;texture.flipY=false;texture.needsUpdate=true;
   }
   check();
   const fields=['colorSpace','flipY','premultiplyAlpha','wrapS','wrapT','magFilter','minFilter','generateMipmaps','anisotropy','source','image','mipmaps'],proof=Object.fromEntries(fields.map(name=>[name,texture[name]])),imageData=texture.image?.data;
   const width=texture.image?.width,height=texture.image?.height,mipCount=texture.mipmaps.length,defaultBytes=imageData instanceof Uint8Array?new Uint8Array(imageData):null;
   textureProofs.set(texture,()=>{
    assert(fields.every(name=>Object.is(texture[name],proof[name]))&&texture.image?.width===width&&texture.image?.height===height&&texture.mipmaps.length===mipCount,'Planet native sampler/image ownership drift; parent native-sampler policy required');
    if(defaultBytes){assert(texture.image.data===imageData,'Planet builtin image ownership drift');for(let i=0;i<defaultBytes.length;i++)assert(imageData[i]===defaultBytes[i],'Planet builtin texture values differ');}
   });
   textures.set(key,texture);return texture;
  };
  const context=createModernCantinaDrawContext({THREE:T,unity});
  for(const binding of PLANET837_BINDINGS){
   check();const object=objects.get(binding.renderer),native=source.renderers.find(r=>r.id===binding.renderer),materialSource=source.materials.find(m=>m.id===binding.material),original=object?.material,originals=[original].flat();
   assert(object?.isMesh&&!object.isSkinnedMesh&&!object.isInstancedMesh&&object.userData.nativeNodeId===binding.node&&!object.userData.staticBatched&&native?.mesh===meta.id&&native.materials.join(',')===binding.material&&originals.length===1&&originals[0]?.userData.nativeMaterialId===binding.material,'Original planet renderer/material binding differs');
   const originalKeys=Array.isArray(original)?Reflect.ownKeys(original):null,originalDescriptors=originalKeys?.map(key=>[key,Object.getOwnPropertyDescriptor(original,key)]);
   assert(!Array.isArray(original)||original.length===1&&originalDescriptors.every(([,d])=>'value' in d),'Original planet material slots require source data properties');
   const originalSlotCheck=()=>!originalKeys||Reflect.ownKeys(original).length===originalKeys.length&&originalKeys.every((key,i)=>Reflect.ownKeys(original)[i]===key)&&originalDescriptors.every(([key,before])=>{const current=Object.getOwnPropertyDescriptor(original,key);return current&&'value' in current&&Object.is(current.value,before.value)&&current.writable===before.writable&&current.enumerable===before.enumerable&&current.configurable===before.configurable;});
   const invalid=binding.material==='resources.assets:20'?['_EMISSIVEOCEAN_OFF']:[];
   assert(materialSource.shader===shader.id&&materialSource.native.m_ValidKeywords.join(',')==='_HOLOGRAM_ON'&&JSON.stringify(materialSource.native.m_InvalidKeywords)===JSON.stringify(invalid)&&materialSource.native.m_CustomRenderQueue===-1&&!materialSource.native.disabledShaderPasses.length,'Unsupported planet material state');
   const geometryCheck=geometryLease(object,meta,meshBytes),values=planet837MaterialValues(materialSource,shader),uniforms={cb0:{value:new Float32Array(76)},cb1:{value:new Float32Array(28)},cb2:{value:new Float32Array(184)},cb3:{value:new Float32Array(16)},cb4:{value:new Float32Array(84)}};
   for(const[property,name]of slots){const slot=materialSource.textures.find(s=>s.property===property);assert(slot,'Missing pinned planet texture slot');uniforms[name]={value:await acquire(slot)};check();}
   const material=new T.ShaderMaterial({name:materialSource.name+' native837',uniforms,vertexShader:planet837VertexShader,fragmentShader:planet837FragmentShader,transparent:true,side:T.FrontSide,depthTest:true,depthWrite:true,depthFunc:T.LessEqualDepth,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,blendSrcAlpha:T.SrcAlphaFactor,blendDstAlpha:T.OneMinusSrcAlphaFactor,blendEquation:T.AddEquation,blendEquationAlpha:T.AddEquation,toneMapped:false});
   materials.add(material);material.userData={nativeMaterialId:binding.material,nativeShader:shader.name,coverage:'original-837-VS2-PS6-explicit-frame',output:'source-raw-gamma',nativeActiveLightingVerified:false};
   const rows=Object.fromEntries(Object.keys(uniforms).map(name=>[name,{uniform:uniforms[name],array:uniforms[name].value}]));
   const stateKeys=['vertexShader','fragmentShader','transparent','side','depthTest','depthWrite','depthFunc','blending','blendSrc','blendDst','blendSrcAlpha','blendDstAlpha','blendEquation','blendEquationAlpha','colorWrite','stencilWrite','toneMapped','wireframe'],state=Object.fromEntries(stateKeys.map(key=>[key,material[key]]));
   const uniformCheck=()=>{assert(stateKeys.every(key=>Object.is(material[key],state[key])),'Planet native pass/shader ownership drift');assert(material.uniforms===uniforms&&Object.entries(rows).every(([name,row])=>uniforms[name]===row.uniform&&row.uniform.value===row.array),'Planet uniform ownership drift');for(const[,name]of slots)textureProofs.get(uniforms[name].value)();};
   const replacement=Array.isArray(original)?[material]:material,prior=object.onBeforeRender;
   const materialOwned=()=>object.material===replacement&&(!Array.isArray(replacement)||Object.getOwnPropertyDescriptor(replacement,'0')?.value===material);
   const installed=function(renderer,scene,camera,geometry,drawMaterial,...rest){
    if(this!==object)return prior?.call(this,renderer,scene,camera,geometry,drawMaterial,...rest);
    prior?.call(this,renderer,scene,camera,geometry,drawMaterial,...rest);
    if(drawMaterial!==material)return;
    check();assert(materialOwned(),'Planet material ownership drift');uniformCheck();
    const size=renderer.getDrawingBufferSize(new T.Vector2()),derived=context.matcap(object,camera,time,[size.x,size.y]),frame=getFrame({object,renderer,camera,time,derived});
    check();
    const staged=packPlanet837Uniforms(values,frame);
    check();assert(materialOwned(),'Planet material ownership drift');uniformCheck();geometryCheck();
    assert(staged.cb1[24]===size.x&&staged.cb1[25]===size.y,'Planet frame must use actual physical viewport');
    for(const[name,array]of Object.entries(staged))uniforms[name].value.set(array);
    material.uniformsNeedUpdate=true;lastProvenance=staged.frame;
   };
   records.push({object,original,replacement,prior,installed,material,geometryCheck,originalSlotCheck});
  }
  check();for(const r of records){r.geometryCheck();assert(r.object.material===r.original&&r.object.onBeforeRender===r.prior,'Planet source owner changed during attachment');assert(r.originalSlotCheck(),'Planet source material slots changed during attachment');}
  for(const r of records){r.object.material=r.replacement;r.object.onBeforeRender=r.installed;}
  return {
   update(elapsed){check();assert(Number.isFinite(elapsed)&&elapsed>=0,'Finite nonnegative parent planet clock required');time=elapsed;},
   diagnostics:()=>({disposed:dead,time,rendererIds:records.map(r=>r.object.userData.nativeRendererId),programs:PLANET837_PROGRAM_PINS,nativeActiveLightingVerified:false,nativeFinalTargetVerified:false,visibilityChanged:false,texturePolicy:'owned decode of eight hash-verified PNGs; ambient nativeTextureId tags ignored',nativeSamplerPolicy:'source-exact; external display-policy changes reject; no shared mutation',geometryGuard:{scalarComparisonsPerDraw:6424,maximumPerThreeDrawFrame:19272,mode:'in-place bit-equivalent values plus references/groups'},lastFrame:lastProvenance?{...lastProvenance}:null,ownedTextures:ownedTextures.size,ownedImages:ownedImages.size,paths:[...paths]}),
   dispose
  };
 }catch(error){dispose();throw error;}
}
