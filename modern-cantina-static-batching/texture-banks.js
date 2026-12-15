// Correctness gate only. No scene/shader/batch integration or render loop.
const transactions=new WeakSet(),hash=/^[a-f0-9]{64}$/;
const fail=message=>{throw Error('Modern texture banks: '+message);};
const same=(a,b)=>a.length===b.length&&a.every((value,i)=>Object.is(value,b[i]));
const abort=signal=>{if(signal?.aborted)throw new DOMException('Texture bank staging aborted','AbortError');};
const fields=['version','format','type','internalFormat','normalized','colorSpace','flipY','premultiplyAlpha','unpackAlignment','magFilter','minFilter','wrapS','wrapT','anisotropy','generateMipmaps','mipmapsAutoUpdate','onUpdate'];
const fingerprint=texture=>[texture.image,texture.image?.width,texture.image?.height,texture.source,texture.source?.version,texture.source?.dataReady,texture.mipmaps,texture.mipmaps?.length,texture.userData.nativeTextureId,...fields.map(key=>texture[key])];

function sourcePlan(T,renderer,gl,entry){
 const {texture,source}=entry||{},meta=source?.metadata,image=texture?.image;
 if(!texture||Object.getPrototypeOf(texture)!==T.Texture.prototype||!source?.id||texture.userData.nativeTextureId!==source.id||!hash.test(source.pngSha256||''))fail('pinned native image texture/identity required');
 if(!meta||source.size?.length!==2||!Number.isSafeInteger(image?.width)||!Number.isSafeInteger(image?.height)||image.width<=0||image.height<=0||source.size[0]!==image.width||source.size[1]!==image.height||meta.m_Width!==image.width||meta.m_Height!==image.height)fail('exact source image dimensions required');
 if(texture.format!==T.RGBAFormat||texture.type!==T.UnsignedByteType||texture.normalized!==false||![null,'RGBA8'].includes(texture.internalFormat)||texture.colorSpace!==T.NoColorSpace||texture.flipY!==false||texture.premultiplyAlpha!==false||texture.unpackAlignment!==4||texture.onUpdate!==null||texture.source.dataReady!==true||texture.mipmaps.length)fail('unsupported decoded source storage/upload policy');
 const wraps=[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping],mins=[T.NearestFilter,T.LinearFilter,T.NearestMipmapNearestFilter,T.NearestMipmapLinearFilter,T.LinearMipmapNearestFilter,T.LinearMipmapLinearFilter];
 if(![T.NearestFilter,T.LinearFilter].includes(texture.magFilter)||!mins.includes(texture.minFilter)||!wraps.includes(texture.wrapS)||!wraps.includes(texture.wrapT)||!Number.isFinite(texture.anisotropy)||texture.anisotropy<1||texture.anisotropy>renderer.capabilities.getMaxAnisotropy()||typeof texture.generateMipmaps!=='boolean'||texture.generateMipmaps&&texture.mipmapsAutoUpdate!==true||meta.m_TextureSettings?.m_MipBias!==0||meta.m_MipsStripped!==0)fail('unsupported live sampler/mipmap policy');
 // Use LIVE fields: High display policy can generate full mip chains and raise
 // anisotropy after native asset creation. Never infer levels from native JSON.
 const levels=texture.generateMipmaps?Math.floor(Math.log2(Math.max(image.width,image.height)))+1:1;
 if(!texture.generateMipmaps&&![T.NearestFilter,T.LinearFilter].includes(texture.minFilter))fail('mip filter without admitted generated source levels');
 if(image.width>gl.getParameter(gl.MAX_TEXTURE_SIZE)||image.height>gl.getParameter(gl.MAX_TEXTURE_SIZE))fail('texture dimensions exceed GPU capability');
 const wrapR=wraps[meta.m_TextureSettings?.m_WrapW];if(wrapR===undefined)fail('native wrap W unavailable');
 const sampler={format:texture.format,type:texture.type,internalFormat:texture.internalFormat,normalized:texture.normalized,colorSpace:texture.colorSpace,magFilter:texture.magFilter,minFilter:texture.minFilter,wrapS:texture.wrapS,wrapT:texture.wrapT,wrapR,anisotropy:texture.anisotropy,generateMipmaps:texture.generateMipmaps};
 const bytes=Array.from({length:levels},(_,level)=>Math.max(1,image.width>>level)*Math.max(1,image.height>>level)*4).reduce((a,b)=>a+b,0);
 return {texture,source,width:image.width,height:image.height,levels,bytes,sampler,key:JSON.stringify([image.width,image.height,levels,sampler]),initial:fingerprint(texture)};
}

function capture(T,renderer,gl){
 if(renderer.xr?.isPresenting||renderer.getRenderTarget()!==null||renderer.getActiveCubeFace()!==0||renderer.getActiveMipmapLevel()!==0||gl.getParameter(gl.READ_FRAMEBUFFER_BINDING)!==null||gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING)!==null)fail('outside-render default framebuffer required');
 const viewport=renderer.getViewport(new T.Vector4()),scissor=renderer.getScissor(new T.Vector4()),ratio=renderer.getPixelRatio(),physical=viewport.clone().multiplyScalar(ratio).round(),physicalScissor=scissor.clone().multiplyScalar(ratio).round(),scissorTest=renderer.getScissorTest();
 if(!same(physical.toArray(),renderer.getCurrentViewport(new T.Vector4()).toArray())||!same(physical.toArray(),Array.from(gl.getParameter(gl.VIEWPORT)))||!same(physicalScissor.toArray(),Array.from(gl.getParameter(gl.SCISSOR_BOX)))||scissorTest!==gl.getParameter(gl.SCISSOR_TEST))fail('configured/current viewport or scissor differs');
 const defaults={PACK_ALIGNMENT:4,PACK_ROW_LENGTH:0,PACK_SKIP_PIXELS:0,PACK_SKIP_ROWS:0,UNPACK_ALIGNMENT:4,UNPACK_FLIP_Y_WEBGL:false,UNPACK_PREMULTIPLY_ALPHA_WEBGL:false,UNPACK_ROW_LENGTH:0,UNPACK_IMAGE_HEIGHT:0,UNPACK_SKIP_PIXELS:0,UNPACK_SKIP_ROWS:0,UNPACK_SKIP_IMAGES:0};
 for(const [name,value]of Object.entries(defaults))if(gl[name]===undefined||gl.getParameter(gl[name])!==value)fail('unsupported ambient pixel-store state '+name);
 const conversion=gl.getParameter(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL);
 if(![gl.NONE,gl.BROWSER_DEFAULT_WEBGL].includes(conversion))fail('unsupported unpack color conversion');
 return {viewport,scissor,scissorTest,conversion,defaults,frame:renderer.info.render.frame};
}

/** Synchronous, outside-render transaction for pinned r187 native image textures.
 * sources: [{texture,source: the pinned scene-spec texture record}]. The parent
 * owns the staging lease; Three cannot infer arbitrary in-progress rendering.
 * GPU copies are queued, not certified here. A real byte/next-render oracle is
 * still required before any parent integration.
 */
export function createModernTextureBanks({THREE:T,renderer,sources,ownership,signal,maxBytes=64*1024**2}={}){
 if(T?.REVISION!=='187'||!renderer?.isWebGLRenderer||!Array.isArray(sources)||!sources.length||sources.length>256||!Number.isSafeInteger(maxBytes)||maxBytes<=0||typeof ownership?.isOutsideRender!=='function'||typeof ownership?.isCurrent!=='function')fail('pinned Three r187, sources and explicit staging owner required');
 const gl=renderer.getContext();
 if(typeof gl.texStorage3D!=='function'||typeof renderer.initTexture!=='function'||typeof renderer.copyTextureToTexture!=='function'||typeof renderer.resetState!=='function')fail('WebGL2 public copy/storage APIs required');
 const owner=()=>{abort(signal);if(ownership.isOutsideRender(renderer)!==true||ownership.isCurrent(renderer)!==true)fail('uncertain renderer staging ownership');if(gl.isContextLost())fail('WebGL context lost');};
 owner();if(transactions.has(renderer))fail('renderer staging transaction already active');
 const plans=sources.map(entry=>sourcePlan(T,renderer,gl,entry));
 if(new Set(plans.map(p=>p.texture)).size!==plans.length||new Set(plans.map(p=>p.source.id)).size!==plans.length)fail('duplicate source texture/identity');
 const grouped=new Map();for(const plan of plans){if(!grouped.has(plan.key))grouped.set(plan.key,[]);grouped.get(plan.key).push(plan);}
 if(plans.reduce((sum,p)=>sum+p.bytes,0)>maxBytes)fail('array storage budget exceeded');
 const maxLayers=gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS);
 if(!Number.isSafeInteger(maxLayers)||maxLayers<1||[...grouped.values()].some(group=>group.length>maxLayers))fail('array layer count exceeds GPU capability');
 const saved=capture(T,renderer,gl),resources=new Set(),bindings=new Map(),banks=[],listeners=[];let dead=false,mutated=false,ready=false,staging=true,cleanupErrors=[];
 const disposeResource=texture=>{if(!resources.delete(texture))return;try{texture.dispose();}catch(error){cleanupErrors.push(error);}};
 const dispose=()=>{dead=true;signal?.removeEventListener('abort',dispose);for(const {texture,listener}of listeners)texture.removeEventListener('dispose',listener);listeners.length=0;if(!staging)for(const texture of [...resources])disposeResource(texture);};
 const check=()=>{owner();if(dead)fail('bank owner disposed during staging');if(renderer.info.render.frame!==saved.frame)fail('render occurred during staging');for(const p of plans)if(!same(fingerprint(p.texture),p.initial))fail('source texture changed during staging');};
 const errorCheck=()=>{if(gl.getError()!==gl.NO_ERROR)fail('GPU texture operation failed');};
 // resetState restores supported pixel stores to defaults. Its default color
 // conversion can be restored to NONE through an allocate-only owned texture,
 // using public APIs and source.dataReady=false; no raw GL writes are needed.
 function restore(){
  const errors=[],attempt=fn=>{try{fn();}catch(error){errors.push(error);}};
  attempt(()=>renderer.resetState());
  if(saved.conversion===gl.NONE)attempt(()=>{
   const probe=new T.DataTexture(null,1,1);resources.add(probe);probe.source.dataReady=false;probe.colorSpace=T.NoColorSpace;probe.generateMipmaps=false;probe.mipmapsAutoUpdate=false;probe.flipY=false;probe.premultiplyAlpha=false;probe.unpackAlignment=4;probe.needsUpdate=true;
   try{renderer.initTexture(probe);}finally{disposeResource(probe);}
  });
  attempt(()=>renderer.setRenderTarget(null,0,0));attempt(()=>renderer.setViewport(saved.viewport));attempt(()=>renderer.setScissor(saved.scissor));attempt(()=>renderer.setScissorTest(saved.scissorTest));
  attempt(()=>{const after=capture(T,renderer,gl);if(!same(after.viewport.toArray(),saved.viewport.toArray())||!same(after.scissor.toArray(),saved.scissor.toArray())||after.scissorTest!==saved.scissorTest||after.conversion!==saved.conversion||after.frame!==saved.frame)fail('public renderer state restoration failed');errorCheck();});
  if(errors.length)throw new AggregateError(errors,'Modern texture bank renderer restoration failed');
 }
 let failure;
 transactions.add(renderer);
 try{
  check();errorCheck();
  for(const p of plans){const listener=()=>dispose();p.texture.addEventListener('dispose',listener);listeners.push({texture:p.texture,listener});}
  signal?.addEventListener('abort',dispose,{once:true});
  // Copying nonzero mips uses blitFramebuffer, which obeys the scissor test.
  mutated=true;renderer.setScissorTest(false);
  for(const group of grouped.values()){
   check();const p=group[0],texture=new T.DataArrayTexture(null,p.width,p.height,group.length);resources.add(texture);
   Object.assign(texture,p.sampler,{flipY:false,premultiplyAlpha:false,unpackAlignment:4,mipmapsAutoUpdate:false});texture.source.dataReady=false;texture.needsUpdate=true;
   check();renderer.initTexture(texture);errorCheck();
   const bank={texture,width:p.width,height:p.height,depth:group.length,levels:p.levels,sourceIds:Object.freeze(group.map(row=>row.source.id))};banks.push(bank);
   for(let layer=0;layer<group.length;layer++){
    const source=group[layer];check();renderer.initTexture(source.texture);errorCheck();
    for(let level=0;level<source.levels;level++){
     check();renderer.copyTextureToTexture(source.texture,texture,null,new T.Vector3(0,0,layer),level,level);errorCheck();
    }
    bindings.set(source.texture,Object.freeze({bank:banks.length-1,layer}));
   }
  }
  check();
 }catch(error){failure=error;}
 finally{
  if(mutated)try{restore();}catch(error){failure=failure?new AggregateError([failure,error],'Texture bank staging and restoration failed'):error;}
  if(!failure)try{check();}catch(error){failure=error;}
  transactions.delete(renderer);
  staging=false;
 }
 if(failure){dispose();if(cleanupErrors.length)throw new AggregateError([failure,...cleanupErrors],'Texture bank staging and cleanup failed');throw failure;}
 ready=true;const bankFingerprints=banks.map(bank=>fingerprint(bank.texture));for(const bank of banks)Object.freeze(bank);
 const assertCurrent=()=>{
  try{abort(signal);if(dead||!ready)fail('texture banks disposed');for(const p of plans)if(!same(fingerprint(p.texture),p.initial))fail('source quality, sampler or texture version changed');for(let i=0;i<banks.length;i++)if(!same(fingerprint(banks[i].texture),bankFingerprints[i]))fail('owned array texture changed');return true;}catch(error){dispose();throw error;}
 };
 return {banks:Object.freeze(banks),bindingFor(texture){assertCurrent();return bindings.get(texture)||null;},assertCurrent,dispose,diagnostics:()=>({disposed:dead,banks:banks.length,sources:plans.length,bytes:plans.reduce((sum,p)=>sum+p.bytes,0),cleanupErrors:cleanupErrors.map(error=>String(error.message)),gpuByteEqualityVerified:false,nextCanonicalRenderVerified:false})};
}
