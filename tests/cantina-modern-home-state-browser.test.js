import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {resolve,sep,extname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {evaluateNativePixelAssembly} from '../tools/cantina_modern_runtime_shader_check.mjs';
import {expectedPresentedRGBA8} from '../assets/cantina-modern-home-state/output-policy.mjs';

test('conditional source camera/fog and actual presented RGBA8 output boundaries',async()=>{
 const root=resolve(fileURLToPath(new URL('../',import.meta.url))),work=resolve(root,'work/cantina-modern-home-state');
 const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules';
 const {chromium}=await import(pathToFileURL(resolve(lib,'@playwright/test/index.mjs')).href);
 const server=createServer(async(req,res)=>{
  let path=decodeURIComponent(new URL(req.url,'http://localhost').pathname),base;
  if(!path.startsWith('/starwars/')){res.writeHead(404).end();return;}path=path.slice(9);
  if(path.startsWith('/fixture/vendor/')){base=resolve(lib,'three/build');path=path.slice('/fixture/vendor'.length);}
  else if(['/assets/cantina-modern/','/assets/cantina-modern-runtime/','/assets/cantina-modern-engine-globals/','/assets/cantina-modern-home-state/'].some(p=>path.startsWith(p)))base=root;
  else{res.writeHead(404).end();return;}
  const file=resolve(base,'.'+path);if(!file.startsWith(base+sep)){res.writeHead(403).end();return;}
  try{res.writeHead(200,{'Content-Type':({'.mjs':'text/javascript','.js':'text/javascript','.html':'text/html','.json':'application/json','.png':'image/png'})[extname(file)]||'application/octet-stream'});res.end(await readFile(file));}catch{res.writeHead(404).end();}
 });
 await mkdir(work,{recursive:true});await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const origin=`http://127.0.0.1:${server.address().port}`;let context,profile;
 try{
  profile=await mkdtemp(resolve(work,'.browser-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,executablePath:process.env.CANTINA_MODERN_BROWSER||'C:/Program Files/Google/Chrome/Application/chrome.exe',viewport:{width:1461,height:822},args:['--renderer-process-limit=1']});
  const page=await context.newPage(),errors=[],requests=[],blocked=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{const url=route.request().url();requests.push(url);if(!url.startsWith(origin+'/starwars/')){blocked.push(url);await route.abort();}else await route.continue();});
  await page.goto(origin+'/starwars/assets/cantina-modern-home-state/preview.html');await page.waitForFunction(()=>window.fixture,{timeout:60000});
  assert.equal(await page.evaluate(()=>window.fixture.ready),true,await page.evaluate(()=>window.fixture.error));
  const desktop=await page.evaluate(()=>{
   const f=window.fixture,source=f.room.getCameras().find(c=>c.id==='authored').camera;source.updateMatrixWorld();f.camera.updateMatrixWorld();
   const error=Math.max(...source.matrixWorld.elements.map((v,i)=>Math.abs(v-f.camera.matrixWorld.elements[i]))),fog=[];
   f.room.root.traverse(o=>{for(const m of Array.isArray(o.material)?o.material:[o.material])if(m?.uniforms?.uLMDecode)fog.push([m.uniforms.uLMDecode.value,m.uniforms.uFogStart.value,m.uniforms.uFogEnd.value]);});
   return {state:f.state,cameraErrorVsImmutableAuthored:error,fogUniforms:[...new Set(fog.map(JSON.stringify))],render:{...f.renderer.info.render},memory:{...f.renderer.info.memory}};
  });
  assert.ok(desktop.cameraErrorVsImmutableAuthored<2e-6);assert.equal(desktop.state.camera.sourceName,'VCam_ArcMain');assert.equal(desktop.state.camera.targetYaw,0);assert.ok(desktop.render.triangles>10000);assert.deepEqual(desktop.fogUniforms,['[5,6,60]']);
  await page.locator('canvas').screenshot({path:resolve(work,'source-default-desktop-review-srgb.png')});
  await page.evaluate(()=>{const f=window.fixture;f.renderer.outputColorSpace=f.THREE.LinearSRGBColorSpace;f.render();});
  await page.locator('canvas').screenshot({path:resolve(work,'source-default-desktop-identity-diagnostic.png')});
  await page.setViewportSize({width:390,height:844});
  const mobile=await page.evaluate(()=>{const f=window.fixture;f.camera.aspect=innerWidth/innerHeight;f.camera.updateProjectionMatrix();f.renderer.setSize(innerWidth,innerHeight);f.renderer.outputColorSpace=f.THREE.SRGBColorSpace;f.render();f.camera.updateMatrixWorld();return {matrix:f.camera.matrixWorld.toArray(),aspect:f.camera.aspect,render:{...f.renderer.info.render}};});
  assert.ok(Math.max(...mobile.matrix.map((v,i)=>Math.abs(v-desktop.state.camera.roomLocalMatrix[i])))<1e-12);assert.equal(mobile.aspect,390/844);
  await page.locator('canvas').screenshot({path:resolve(work,'source-default-mobile-review-srgb.png')});
  const inputs={main:[.2,.4,.6,1],mask:[0,0,0,1],cap:[.3,.4,.5,1],lm:[.4,.5,.6,.5]};
  const assembly=await readFile(resolve(root,'work/cantina-modern-runtime/shader-evidence/796-20.d3dasm.txt'),'utf8');
  const original=evaluateNativePixelAssembly(assembly,{textures:{t0:inputs.mask,t1:inputs.cap,t2:inputs.main,t3:inputs.lm},constantBuffers:{'cb0[0]':[5,1,0,1],'cb0[3]':[0,0,0,0],'cb0[4]':[1,1,1,1],'cb0[5]':[1,1,0,0]}});
  const presented=await page.evaluate(async inputs=>{
   const f=window.fixture,T=f.THREE,{createRoomMaterial}=await import('../cantina-modern-runtime/materials.mjs');
   const spec=await(await fetch(f.resolveAsset('assets/cantina-modern/scene-spec.json'))).json();
   const tex=rgba=>{const t=new T.DataTexture(new Float32Array(rgba),1,1,T.RGBAFormat,T.FloatType);t.minFilter=t.magFilter=T.NearestFilter;t.needsUpdate=true;return t;},textures=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,tex(v)]));
   const mat=createRoomMaterial({THREE:T,native:{id:'diagnostic-only',native:{m_SavedProperties:{m_Floats:[],m_Colors:[]}},textures:[['_MainTex','main'],['_MaskTex','mask'],['_MatCap','cap']].map(([property,texture])=>({property,texture}))},shader:spec.shaders.find(s=>s.id==='resources.assets:796'),renderer:{native:{m_LightmapIndex:0,m_LightmapTilingOffset:{x:1,y:1,z:0,w:0}}},texture:k=>textures[k],lightmap:textures.lm,nativeGlobals:{lightmapDecodeMultiplier:5},fog:null,diagnostics:{fallbackShaders:new Map()}});
   const scene=new T.Scene(),g=new T.PlaneGeometry(2,2),camera=new T.OrthographicCamera(-1,1,1,-1,.1,10);g.setAttribute('uv1',g.attributes.uv);scene.add(new T.Mesh(g,mat));camera.position.z=1;
   const result=[];const gl=f.renderer.getContext();
   try{f.renderer.setSize(16,16);
    for(const [transfer,space] of [['identity',T.LinearSRGBColorSpace],['linear-to-srgb',T.SRGBColorSpace]]){
     f.renderer.outputColorSpace=space;f.renderer.render(scene,camera);const raw=new Uint8Array(4);gl.readPixels(8,8,1,1,gl.RGBA,gl.UNSIGNED_BYTE,raw);
     const c=document.createElement('canvas');c.width=c.height=16;const ctx=c.getContext('2d',{colorSpace:'srgb'});ctx.drawImage(f.renderer.domElement,0,0);const canvas=[...ctx.getImageData(8,8,1,1).data];
     result.push({transfer,defaultFramebufferRGBA8:[...raw],canvas2dSRGBA8:canvas,drawingBufferColorSpace:gl.drawingBufferColorSpace??null,rendererOutputColorSpace:space});
    }
   }finally{g.dispose();mat.dispose();Object.values(textures).forEach(t=>t.dispose());f.renderer.outputColorSpace=T.SRGBColorSpace;f.renderer.setSize(innerWidth,innerHeight);f.render();}
   return result;
  },inputs);
  let maxByteError=0;for(const r of presented){r.expected=expectedPresentedRGBA8(original.rgba,{transfer:r.transfer});for(const channel of ['defaultFramebufferRGBA8','canvas2dSRGBA8'])for(let i=0;i<4;i++)maxByteError=Math.max(maxByteError,Math.abs(r[channel][i]-r.expected[i]));}assert.ok(maxByteError<=1,JSON.stringify(presented));
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);assert.ok(!requests.some(u=>/\/api\/|\/helper\//.test(u)));
  const disposed=await page.evaluate(()=>{const f=window.fixture;f.room.dispose();f.renderer.dispose();return f.room.getDiagnostics().resources;});assert.ok(Object.values(disposed.live).every(x=>x===0));
  await writeFile(resolve(work,'browser-check.json'),JSON.stringify({desktop,mobile,originalPixelProgram:original,presented,maxByteError,errors,blocked,requests:requests.map(u=>u.replace(origin,'loopback')),disposed,presentation:'Conditional constructor-default source camera, cold scroll .5/yaw0. No fitted wide view. SRGB and identity images are explicitly alternative diagnostic output policies, not proof of active native presentation.'},null,2)+'\n');
 }finally{await context?.close();await new Promise(r=>server.close(r));if(profile)await rm(profile,{recursive:true,force:true});}
});
