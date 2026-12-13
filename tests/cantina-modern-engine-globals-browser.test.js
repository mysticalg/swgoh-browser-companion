import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {resolve,sep,extname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {evaluateNativePixelAssembly} from '../tools/cantina_modern_runtime_shader_check.mjs';
import {fogFactor} from '../assets/cantina-modern-engine-globals/inputs.mjs';

test('original native globals -> b904 GPU float pixels and fixed-camera corroboration',async()=>{
 const root=resolve(fileURLToPath(new URL('../',import.meta.url))),work=resolve(root,'work/cantina-modern-engine-globals');
 const catalogue=JSON.parse(await readFile(resolve(root,'assets/cantina-modern-engine-globals/catalogue.json')));
 const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules';
 const {chromium}=await import(pathToFileURL(resolve(lib,'@playwright/test/index.mjs')).href);
 const server=createServer(async(req,res)=>{
  let path=decodeURIComponent(new URL(req.url,'http://localhost').pathname),base;
  if(path.startsWith('/starwars/'))path=path.slice(9);
  if(path.startsWith('/fixture/vendor/')){base=resolve(lib,'three/build');path=path.slice('/fixture/vendor'.length);}
  else if(['/assets/cantina-modern/','/assets/cantina-modern-runtime/','/assets/cantina-modern-engine-globals/'].some(p=>path.startsWith(p)))base=root;
  else{res.writeHead(404).end();return;}
  const file=resolve(base,'.'+path);if(!file.startsWith(base+sep)){res.writeHead(403).end();return;}
  try{res.writeHead(200,{'Content-Type':({'.mjs':'text/javascript','.js':'text/javascript','.html':'text/html','.json':'application/json','.png':'image/png'})[extname(file)]||'application/octet-stream'});res.end(await readFile(file));}
  catch{res.writeHead(404).end();}
 });
 await mkdir(work,{recursive:true});await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const origin=`http://127.0.0.1:${server.address().port}`;let context,profile;
 try{
  profile=await mkdtemp(resolve(work,'.browser-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,executablePath:process.env.CANTINA_MODERN_BROWSER||'C:/Program Files/Google/Chrome/Application/chrome.exe',viewport:{width:1461,height:822},args:['--renderer-process-limit=1']});
  const page=await context.newPage(),errors=[],requests=[],blocked=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{const url=route.request().url();requests.push(url);if(!url.startsWith(origin+'/')){blocked.push(url);await route.abort();}else await route.continue();});
  await page.goto(origin+'/starwars/assets/cantina-modern-runtime/preview.html');
  await page.waitForFunction(()=>window.fixture,{timeout:60000});
  assert.equal(await page.evaluate(()=>window.fixture.ready),true,await page.evaluate(()=>window.fixture.error));
  // Hide the immutable fixture's old caption; captured pixels describe this check.
  await page.evaluate(()=>{document.getElementById('note').hidden=true;});
  await page.locator('canvas').screenshot({path:resolve(work,'review-before-decode1-fog-off.png')});
  const before=await page.evaluate(()=>({render:{...window.fixture.renderer.info.render},memory:{...window.fixture.renderer.info.memory}}));
  const after=await page.evaluate(async()=>{
   const f=window.fixture,{loadEngineInputCatalogue,createModernEngineInputs,RUNTIME_COMMIT}=await import('../cantina-modern-engine-globals/inputs.mjs');
   const cat=await loadEngineInputCatalogue({resolveAsset:f.resolveAsset});
   const inputs=createModernEngineInputs(cat,{runtimeCommit:RUNTIME_COMMIT,fogProfile:'scene-authored'});
   f.scene.remove(f.room.root);f.room.dispose();
   const room=await f.createModernCantinaRoom({THREE:f.THREE,resolveAsset:f.resolveAsset,nativeGlobals:inputs.nativeGlobals});
   f.room=room;f.scene.add(room.root);f.camera=room.getCameras().find(c=>c.id==='review-arc10').camera;
   f.camera.aspect=innerWidth/innerHeight;f.camera.updateProjectionMatrix();
   f.render=time=>{room.update(time);f.renderer.render(f.scene,f.camera);};f.render(0);
   return {inputs,render:{...f.renderer.info.render},memory:{...f.renderer.info.memory},diagnostics:room.getDiagnostics()};
  });
  await page.locator('canvas').screenshot({path:resolve(work,'review-after-decode5-scene-authored-fog.png')});
  const inputs={main:[.2,.4,.6,.8],mask:[.35,.5,.2,1],cap:[.3,.4,.5,.7],lightmap:[.4,.5,.6,.5],tint:[1.2,.7,.8,1],emission:[.1,.2,.3,0],brightness:1.25,maskGreen:.6};
  const cases=[];
  for(const pid of [796,808])for(const record of Object.values(catalogue.nativeNumericalChecks.fog))for(const depth of [1,30,80]){
   const coord=Math.max((depth-.1)*5000/(5000-.1),0),factor=fogFactor(record.input,coord);
   const original=await readFile(resolve(root,`work/cantina-modern-runtime/shader-evidence/${pid}-21.d3dasm.txt`),'utf8');
   // The immutable interpreter handles straight-line arithmetic. Supply the
   // vertex fog scalar from native packing; convert MOV/MOV_SAT to identity ADD.
   const assembly=original.replace('mov o0.w, r0.w','add o0.w, r0.w, l(0.0)').replace(/mov_sat r0\.w, v2\.[xz]/,`add r0.w, l(${factor}), l(0.0)`);
   const textures=pid===796?{t0:inputs.mask,t1:inputs.cap,t2:inputs.main,t3:inputs.lightmap}:{t0:inputs.mask,t1:inputs.main,t2:inputs.lightmap};
   const expected=evaluateNativePixelAssembly(assembly,{textures,constantBuffers:{'cb0[0]':[5,1,0,1],'cb0[3]':inputs.emission,'cb0[4]':inputs.tint,'cb0[5]':[inputs.brightness,inputs.maskGreen,0,0],'cb1[0]':[...record.input.color,1]}});
   cases.push({pid,depth,fog:record.input,factor,expected:expected.rgba});
  }
  const pixels=await page.evaluate(async({inputs,cases})=>{
   const f=window.fixture,T=f.THREE,{createRoomMaterial}=await import('./materials.mjs');
   const spec=await(await fetch(f.resolveAsset('assets/cantina-modern/scene-spec.json'))).json();
   const tex=rgba=>{const t=new T.DataTexture(new Float32Array(rgba),1,1,T.RGBAFormat,T.FloatType);t.minFilter=t.magFilter=T.NearestFilter;t.needsUpdate=true;return t;};
   const maps={main:tex(inputs.main),mask:tex(inputs.mask),cap:tex(inputs.cap),lightmap:tex(inputs.lightmap)};
   const target=new T.WebGLRenderTarget(1,1,{type:T.FloatType,format:T.RGBAFormat});target.texture.colorSpace=T.LinearSRGBColorSpace;
   const camera=new T.PerspectiveCamera(40,1,.1,5000),scene=new T.Scene(),geometry=new T.PlaneGeometry(1000,1000);geometry.setAttribute('uv1',geometry.attributes.uv);
   const mesh=new T.Mesh(geometry);scene.add(mesh);const results=[];
   const color=v=>Object.fromEntries('rgba'.split('').map((k,i)=>[k,v[i]]));
   try{
    for(const c of cases){
     const native={id:'isolated-source-equation-input',native:{m_SavedProperties:{m_Floats:[['_Brightness',inputs.brightness],['_MaskAmountGreen',inputs.maskGreen]],m_Colors:[['_Tint',color(inputs.tint)],['_EmisTint',color(inputs.emission)]]}},textures:[['_MainTex','main'],['_MaskTex','mask'],['_MatCap','cap']].map(([property,texture])=>({property,texture,native:{m_Scale:{x:1,y:1},m_Offset:{x:0,y:0}}}))};
     const mat=createRoomMaterial({THREE:T,native,shader:spec.shaders.find(s=>s.id==='resources.assets:'+c.pid),renderer:{native:{m_LightmapIndex:0,m_LightmapTilingOffset:{x:1,y:1,z:0,w:0}}},texture:k=>maps[k],lightmap:maps.lightmap,nativeGlobals:{lightmapDecodeMultiplier:5},fog:c.fog,diagnostics:{fallbackShaders:new Map()}});
     mesh.material=mat;camera.position.z=c.depth;camera.updateMatrixWorld();f.renderer.setRenderTarget(target);f.renderer.render(scene,camera);
     const pixel=new Float32Array(4);f.renderer.readRenderTargetPixels(target,0,0,1,1,pixel);results.push([...pixel]);mat.dispose();
    }
   }finally{target.dispose();geometry.dispose();for(const t of Object.values(maps))t.dispose();f.renderer.setRenderTarget(null);f.render(0);}
   return results;
  },{inputs,cases});
  let maxError=0;
  for(let i=0;i<cases.length;i++)for(let c=0;c<4;c++)maxError=Math.max(maxError,Math.abs(cases[i].expected[c]-pixels[i][c]));
  assert.ok(maxError<2e-5,'native/GPU max error '+maxError);
  assert.equal(after.inputs.nativeGlobals.lightmapDecodeMultiplier,5);assert.equal(before.render.triangles,after.render.triangles);
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);assert.ok(!requests.some(u=>/\/api\/|\/helper\//.test(u)));
  const disposed=await page.evaluate(()=>{const f=window.fixture;f.scene.remove(f.room.root);f.room.dispose();f.renderer.dispose();return f.room.getDiagnostics().resources;});
  await writeFile(resolve(work,'browser-check.json'),JSON.stringify({before,after,cases:cases.map((c,i)=>({...c,gpu:pixels[i]})),maxError,requests:requests.map(u=>u.replace(origin,'loopback')),errors,blocked,disposed,
   presentation:'b904 review-arc10 camera; same SRGB review output before/after; chosen scene-authored fog is not asserted current; screenshots corroborate only'},null,2)+'\n');
 }finally{await context?.close();await new Promise(r=>server.close(r));if(profile)await rm(profile,{recursive:true,force:true});}
});
