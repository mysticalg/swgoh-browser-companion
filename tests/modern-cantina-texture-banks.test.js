import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as T from 'three';
import {createModernTextureBanks} from '../modern-cantina-static-batching/texture-banks.js';

const defaults={PACK_ALIGNMENT:4,PACK_ROW_LENGTH:0,PACK_SKIP_PIXELS:0,PACK_SKIP_ROWS:0,UNPACK_ALIGNMENT:4,UNPACK_FLIP_Y_WEBGL:false,UNPACK_PREMULTIPLY_ALPHA_WEBGL:false,UNPACK_ROW_LENGTH:0,UNPACK_IMAGE_HEIGHT:0,UNPACK_SKIP_PIXELS:0,UNPACK_SKIP_ROWS:0,UNPACK_SKIP_IMAGES:0};
function source(id,{size=4,mips=false,anisotropy=1,wrap=T.RepeatWrapping}={}){
 const texture=new T.Texture({width:size,height:size});Object.assign(texture,{format:T.RGBAFormat,type:T.UnsignedByteType,colorSpace:T.NoColorSpace,flipY:false,premultiplyAlpha:false,unpackAlignment:4,generateMipmaps:mips,mipmapsAutoUpdate:true,magFilter:T.LinearFilter,minFilter:mips?T.LinearMipmapLinearFilter:T.LinearFilter,wrapS:wrap,wrapT:wrap,anisotropy});texture.userData.nativeTextureId=id;texture.needsUpdate=true;
 return {texture,source:{id,pngSha256:'1'.repeat(64),size:[size,size],metadata:{m_Width:size,m_Height:size,m_MipCount:1,m_MipsStripped:0,m_TextureSettings:{m_MipBias:0,m_WrapW:wrap===T.ClampToEdgeWrapping?1:0}}}};
}
// A deliberately bounded model of the pinned PUBLIC API transaction. This
// verifies scheduling, declared levels, restoration and ownership, not GPU
// driver bytes, shader sampling, framebuffer completeness or next-render pixels.
function fixture({conversion=37444,ratio=2,maxLayers=256}={}){
 const state=new Map(Object.entries(defaults)),logs=[],gpu=new Map(),errors=[],hooks={},canvas={width:256,height:192};
 const names=[...Object.keys(defaults),'UNPACK_COLORSPACE_CONVERSION_WEBGL','READ_FRAMEBUFFER_BINDING','DRAW_FRAMEBUFFER_BINDING','VIEWPORT','SCISSOR_BOX','SCISSOR_TEST','MAX_TEXTURE_SIZE','MAX_ARRAY_TEXTURE_LAYERS'];
 const gl=Object.fromEntries(names.map(name=>[name,name]));Object.assign(gl,{NONE:0,BROWSER_DEFAULT_WEBGL:37444,NO_ERROR:0,texStorage3D(){},isContextLost:()=>false,getParameter:key=>state.get(key),getError:()=>errors.shift()??0});
 state.set(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,conversion);state.set(gl.READ_FRAMEBUFFER_BINDING,null);state.set(gl.DRAW_FRAMEBUFFER_BINDING,null);state.set(gl.MAX_TEXTURE_SIZE,4096);state.set(gl.MAX_ARRAY_TEXTURE_LAYERS,maxLayers);
 let viewport=new T.Vector4(2,3,64,48),scissor=new T.Vector4(5,7,31,19),scissorTest=true,target=null,face=0,mip=0,current=viewport.clone().multiplyScalar(ratio).round();
 state.set(gl.VIEWPORT,current.toArray());state.set(gl.SCISSOR_BOX,scissor.clone().multiplyScalar(ratio).round().toArray());state.set(gl.SCISSOR_TEST,scissorTest);
 const renderer={isWebGLRenderer:true,xr:{isPresenting:false},info:{render:{frame:7}},capabilities:{getMaxAnisotropy:()=>8},getContext:()=>gl,getPixelRatio:()=>ratio,getRenderTarget:()=>target,getActiveCubeFace:()=>face,getActiveMipmapLevel:()=>mip,getViewport:v=>v.copy(viewport),getCurrentViewport:v=>v.copy(current),getScissor:v=>v.copy(scissor),getScissorTest:()=>scissorTest,
  setRenderTarget(value,f=0,m=0){logs.push(['target',value,f,m]);target=value;face=f;mip=m;state.set(gl.READ_FRAMEBUFFER_BINDING,value);state.set(gl.DRAW_FRAMEBUFFER_BINDING,value);current.copy(viewport).multiplyScalar(ratio).round();state.set(gl.VIEWPORT,current.toArray());},
  setViewport(value){logs.push(['viewport']);viewport.copy(value);current.copy(viewport).multiplyScalar(ratio).round();state.set(gl.VIEWPORT,current.toArray());},
  setScissor(value){logs.push(['scissor']);scissor.copy(value);state.set(gl.SCISSOR_BOX,scissor.clone().multiplyScalar(ratio).round().toArray());},
  setScissorTest(value){logs.push(['scissorTest',value]);scissorTest=value;state.set(gl.SCISSOR_TEST,value);},
  resetState(){logs.push(['reset']);hooks.reset?.();for(const [key,value]of Object.entries(defaults))state.set(key,value);state.set(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.BROWSER_DEFAULT_WEBGL);state.set(gl.READ_FRAMEBUFFER_BINDING,null);state.set(gl.DRAW_FRAMEBUFFER_BINDING,null);state.set(gl.VIEWPORT,[0,0,canvas.width,canvas.height]);state.set(gl.SCISSOR_BOX,[0,0,canvas.width,canvas.height]);state.set(gl.SCISSOR_TEST,false);current.set(0,0,canvas.width,canvas.height);target=null;face=mip=0;},
  initTexture(texture){
   logs.push(['init',texture]);hooks.init?.(texture);state.set(gl.UNPACK_FLIP_Y_WEBGL,texture.flipY);state.set(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,texture.premultiplyAlpha);state.set(gl.UNPACK_ALIGNMENT,texture.unpackAlignment);state.set(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE);
   if(gpu.has(texture))return;
   const levels=texture.generateMipmaps?Math.floor(Math.log2(Math.max(texture.image.width,texture.image.height)))+1:1,rows=[];
   for(let level=0;level<levels;level++){const length=Math.max(1,texture.image.width>>level)*Math.max(1,texture.image.height>>level)*4,depth=texture.isDataArrayTexture?texture.image.depth:1;rows.push(texture.source.dataReady===false?new Uint8Array(length*depth):Uint8Array.from({length},(_,i)=>(texture.id*19+level*31+i)%256));}
   gpu.set(texture,rows);const release=()=>{gpu.delete(texture);texture.removeEventListener('dispose',release);};texture.addEventListener('dispose',release);
  },
  copyTextureToTexture(src,dst,region,position,srcLevel,dstLevel){
   assert.equal(state.get(gl.SCISSOR_TEST),false,'mip blits must not be clipped');assert.equal(region,null);assert.equal(srcLevel,dstLevel);assert.equal(dst.source.dataReady,false);assert.equal(dst.mipmapsAutoUpdate,false);
   logs.push(['copy',src,dst,position.z,srcLevel,dstLevel]);state.set(gl.READ_FRAMEBUFFER_BINDING,src);state.set(gl.DRAW_FRAMEBUFFER_BINDING,dst);hooks.copy?.(src,dst,srcLevel);
   const data=gpu.get(src)[srcLevel],out=gpu.get(dst)[dstLevel];out.set(data,position.z*data.length);state.set(gl.READ_FRAMEBUFFER_BINDING,null);state.set(gl.DRAW_FRAMEBUFFER_BINDING,null);
  }};
 const ownership={isOutsideRender:r=>r===renderer,isCurrent:r=>r===renderer};
 const snapshot=()=>({state:[...state].map(([k,v])=>[k,Array.isArray(v)?v.slice():v]),target,face,mip,viewport:viewport.toArray(),current:current.toArray(),scissor:scissor.toArray(),scissorTest});
 return {renderer,gl,state,logs,gpu,errors,hooks,ownership,snapshot};
}
const create=(f,sources,options={})=>createModernTextureBanks({THREE:T,renderer:f.renderer,sources,ownership:f.ownership,...options});

test('current source dimensions/samplers form exact banks; all current generated levels copy once and public state restores',()=>{
 for(const conversion of [0,37444]){
  const f=fixture({conversion}),sources=[source('a',{size:128,mips:true,anisotropy:4}),source('b',{size:128,mips:true,anisotropy:4}),source('c',{size:128,wrap:T.ClampToEdgeWrapping}),source('d',{size:16,mips:true})],before=f.snapshot(),original=sources.map(({texture})=>({image:texture.image,version:texture.version,generateMipmaps:texture.generateMipmaps,minFilter:texture.minFilter}));let disposed=0;for(const row of sources)row.texture.addEventListener('dispose',()=>disposed++);
  const api=create(f,sources);assert.deepEqual(f.snapshot(),before);assert.equal(api.banks.length,3);assert.deepEqual(api.banks.map(bank=>[bank.width,bank.height,bank.depth,bank.levels]),[[128,128,2,8],[128,128,1,1],[16,16,1,5]]);
  for(let i=0;i<sources.length;i++){
   const {texture}=sources[i],binding=api.bindingFor(texture),bank=api.banks[binding.bank];
   for(let level=0;level<bank.levels;level++){const expected=f.gpu.get(texture)[level],actual=f.gpu.get(bank.texture)[level].subarray(binding.layer*expected.length,(binding.layer+1)*expected.length);assert.deepEqual(actual,expected);}
   assert.equal(texture.image,original[i].image);assert.equal(texture.version,original[i].version);assert.equal(texture.generateMipmaps,original[i].generateMipmaps);assert.equal(texture.minFilter,original[i].minFilter);
  }
  assert.equal(f.logs.filter(row=>row[0]==='copy').length,22);assert.equal(api.diagnostics().gpuByteEqualityVerified,false);assert.equal(api.diagnostics().nextCanonicalRenderVerified,false);
  const banks=api.banks.map(bank=>bank.texture);api.dispose();api.dispose();assert.equal(disposed,0);for(const texture of banks)assert(!f.gpu.has(texture));for(const row of sources)assert(f.gpu.has(row.texture));assert.throws(()=>api.bindingFor(sources[0].texture),/disposed/);
 }
});

test('actual pinned eligible texture records admit without resize and use live High mip/sampler policy',async()=>{
 const spec=JSON.parse(await fs.readFile('assets/cantina-modern/scene-spec.json')),materials=new Map(spec.materials.map(m=>[m.id,m])),ids=new Set();
 for(const r of spec.renderers.filter(r=>r.staticBatched))for(const id of r.materials){const material=materials.get(id);if(!['resources.assets:796','resources.assets:808'].includes(material?.shader))continue;for(const slot of material.textures)if(['_MainTex','_MaskTex',...(material.shader==='resources.assets:796'?['_MatCap']:[])].includes(slot.property)&&slot.texture)ids.add(slot.texture);}
 const sources=spec.textures.filter(row=>ids.has(row.id)).map(row=>{
  const {m_TextureSettings:settings,m_MipCount:mips}=row.metadata,texture=new T.Texture({width:row.size[0],height:row.size[1]}),wrap=[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping];
  Object.assign(texture,{format:T.RGBAFormat,type:T.UnsignedByteType,colorSpace:T.NoColorSpace,flipY:false,unpackAlignment:4,generateMipmaps:mips>1,magFilter:settings.m_FilterMode===0?T.NearestFilter:T.LinearFilter,minFilter:mips>1?T.LinearMipmapNearestFilter:T.LinearFilter,wrapS:wrap[settings.m_WrapU],wrapT:wrap[settings.m_WrapV],anisotropy:4});
  if(row.size[0]>=128&&row.size[1]>=128&&texture.minFilter===T.LinearFilter){texture.generateMipmaps=true;texture.minFilter=T.LinearMipmapLinearFilter;}
  texture.userData.nativeTextureId=row.id;texture.needsUpdate=true;return {texture,source:row};
 });
 assert.equal(sources.length,81);const f=fixture(),api=create(f,sources);
 try{assert.equal(api.banks.length,7);assert.deepEqual(api.banks.map(b=>[b.width,b.depth,b.levels]).sort((a,b)=>a[0]-b[0]||a[1]-b[1]),[[16,1,5],[32,4,1],[64,3,1],[128,4,8],[128,27,8],[256,41,9],[512,1,10]]);assert(api.banks.every(b=>b.texture.anisotropy===4));}finally{api.dispose();}
});

test('rejects unsupported admission and capabilities before any public GPU mutation',()=>{
 const cases=[
  (f,s,o)=>{f.renderer.xr.isPresenting=true;},(f,s,o)=>{f.renderer.getRenderTarget=()=>({});},(f,s,o)=>{f.state.set(f.gl.READ_FRAMEBUFFER_BINDING,{});},(f,s,o)=>{f.state.set(f.gl.VIEWPORT,[0,0,1,1]);},(f,s,o)=>{f.state.set(f.gl.SCISSOR_BOX,[0,0,1,1]);},(f,s,o)=>{f.state.set(f.gl.UNPACK_ALIGNMENT,8);},(f,s,o)=>{o.ownership={isOutsideRender:()=>false,isCurrent:()=>true};},(f,s,o)=>{o.ownership=null;},(f,s,o)=>{f.state.set(f.gl.MAX_TEXTURE_SIZE,2);},(f,s,o)=>{f.state.set(f.gl.MAX_ARRAY_TEXTURE_LAYERS,0);},(f,s,o)=>{s.push(s[0]);},(f,s,o)=>{s[0].source.size[0]=8;},(f,s,o)=>{s[0].texture.colorSpace=T.SRGBColorSpace;},(f,s,o)=>{s[0].texture.flipY=true;},(f,s,o)=>{s[0].texture.internalFormat='RGBA16F';},(f,s,o)=>{s[0].texture.onUpdate=()=>{};},(f,s,o)=>{s[0].texture.mipmaps.push({});},(f,s,o)=>{o.maxBytes=1;},(f,s,o)=>{s[0].texture.generateMipmaps=false;s[0].texture.minFilter=T.LinearMipmapLinearFilter;},(f,s,o)=>{s[0].texture.anisotropy=16;}
 ];
 for(const change of cases){const f=fixture(),sources=[source('a')],options={};change(f,sources,options);const before=f.snapshot();assert.throws(()=>create(f,sources,options));assert.equal(f.logs.length,0);assert.deepEqual(f.snapshot(),before);}
 const f=fixture(),controller=new AbortController();controller.abort();assert.throws(()=>create(f,[source('a')],{signal:controller.signal}),{name:'AbortError'});assert.equal(f.logs.length,0);
});

test('copy/init errors, abort, lost ownership, reentry, and source mutation release only owned arrays and restore state',()=>{
 for(const mode of ['init','copy','gpu','abort','abortInit','abortRestore','owner','mutate','reentry']){
  const f=fixture({conversion:0}),sources=[source('a',{size:16,mips:true}),source('b',{size:16,mips:true})],controller=new AbortController(),before=f.snapshot();let disposed=0,triggered=false;for(const row of sources)row.texture.addEventListener('dispose',()=>disposed++);
  f.hooks[['init','abortInit','abortRestore'].includes(mode)?'init':'copy']=(texture)=>{
   if(mode==='abortRestore'&&!texture.isDataTexture)return;
   if(triggered)return;triggered=true;
   if(mode==='init'||mode==='copy')throw Error('injected '+mode);
   if(mode==='gpu')f.errors.push(1280);
   if(['abort','abortInit','abortRestore'].includes(mode))controller.abort();
   if(mode==='owner')f.ownership.isCurrent=()=>false;
   if(mode==='mutate')sources[0].texture.anisotropy=2;
   if(mode==='reentry')create(f,[source('nested')]);
  };
  assert.throws(()=>create(f,sources,{signal:controller.signal}));assert(triggered);assert.equal(disposed,0);assert.deepEqual(f.snapshot(),before);assert([...f.gpu.keys()].every(texture=>sources.some(row=>row.texture===texture)),'no owned array/probe survives failure');
 }
});

test('source or bank lifetime/quality changes invalidate banks; later source disposal and signal abort are idempotent',()=>{
 for(const mode of ['sourceVersion','sourceSampler','bankVersion','sourceDispose','abort']){
  const f=fixture(),sources=[source('a')],controller=new AbortController(),api=create(f,sources,{signal:controller.signal}),bank=api.banks[0].texture;
  if(mode==='sourceVersion')sources[0].texture.needsUpdate=true;
  if(mode==='sourceSampler')sources[0].texture.minFilter=T.NearestFilter;
  if(mode==='bankVersion')bank.needsUpdate=true;
  if(mode==='sourceDispose')sources[0].texture.dispose();
  if(mode==='abort')controller.abort();
  assert.throws(()=>api.assertCurrent());assert.equal(api.diagnostics().disposed,true);assert(!f.gpu.has(bank));api.dispose();
 }
});

test('restoration failure is surfaced and all owned resources still release',()=>{
 const f=fixture(),sources=[source('a')];f.hooks.reset=()=>{throw Error('reset failed');};
 assert.throws(()=>create(f,sources),/restoration failed/);assert([...f.gpu.keys()].every(texture=>texture===sources[0].texture));assert(f.logs.some(row=>row[0]==='viewport'));assert(f.logs.some(row=>row[0]==='scissor'));assert(f.logs.some(row=>row[0]==='scissorTest'&&row[1]===true));
});

/* Optional REAL browser oracle plan, performed by the parent only:
 * 1. Own a fresh pinned-r187 renderer outside render, default FB, matching public
 *    viewport/scissor, admitted pixel stores and an explicit staging lease.
 * 2. Initialize canonical native textures AFTER High texture filtering. Record
 *    original GPU bytes at EVERY actual mip, all supported public state, source
 *    versions/samplers and a canonical reference render (including offscreen RT
 *    reads only outside this helper transaction).
 * 3. Invoke this helper; GPU-read each bank layer/mip through a separate scoped
 *    framebuffer oracle. Require byte equality with the recorded source levels.
 * 4. Compare every supported restored state field and the next canonical render
 *    at the SAME camera/poses/time. Require zero changed RGBA channels and no GL
 *    errors. Repeat from NONE/browser-default unpack conversion and with injected
 *    interruption; check array disposal preserves all original textures.
 * These offline mocks do NOT certify those GPU or next-render conditions.
 */
