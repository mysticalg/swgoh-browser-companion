import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {resolve,sep,extname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {evaluateNativePixelAssembly} from '../tools/cantina_modern_runtime_shader_check.mjs';

test('Modern runtime: source skin, visible motion, private subpath, cancellation and teardown',async()=>{
 const root=resolve(fileURLToPath(new URL('../',import.meta.url))),work=resolve(root,'work/cantina-modern-runtime');
 const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules';
 const {chromium}=await import(pathToFileURL(resolve(lib,'@playwright/test/index.mjs')).href);
 const requests=[];
 const server=createServer(async(req,res)=>{
  let path=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
  if(path.startsWith('/starwars/'))path=path.slice(9);
  let base;
  if(path.startsWith('/fixture/vendor/')){base=resolve(lib,'three/build');path=path.slice('/fixture/vendor'.length);}
  else if(path.startsWith('/assets/cantina-modern-runtime/')||path.startsWith('/assets/cantina-modern/'))base=root;
  else{res.writeHead(404).end();return;}
  const file=resolve(base,'.'+path);if(!file.startsWith(base+sep)){res.writeHead(403).end();return;}
  try{const raw=await readFile(file);res.writeHead(200,{'Content-Type':({'.mjs':'text/javascript','.js':'text/javascript','.html':'text/html','.json':'application/json','.png':'image/png'})[extname(file)]||'application/octet-stream'});res.end(raw);}
  catch{res.writeHead(404).end();}
 });
 await mkdir(work,{recursive:true});await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const origin=`http://127.0.0.1:${server.address().port}`;let context,profile,evidence;
 try{
  profile=await mkdtemp(resolve(work,'.browser-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,executablePath:process.env.CANTINA_MODERN_BROWSER||'C:/Program Files/Google/Chrome/Application/chrome.exe',viewport:{width:1461,height:822},args:['--renderer-process-limit=1']});
  const page=await context.newPage(),errors=[],external=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',msg=>{if(msg.type()==='error'&&!msg.text().includes('404'))errors.push(msg.text());});
  await page.route('**/*',async route=>{const url=route.request().url();requests.push(url);if(!url.startsWith(origin+'/')){external.push(url);await route.abort();}else await route.continue();});
  await page.goto(origin+'/starwars/assets/cantina-modern-runtime/preview.html');
  await page.waitForFunction(()=>window.fixture,{timeout:60000});
  assert.equal(await page.evaluate(()=>window.fixture.ready),true,await page.evaluate(()=>window.fixture.error));
  assert.deepEqual(errors,[]);
  const shaderInputs={main:[.2,.4,.6,.8],mask:[.35,.5,.2,1],cap:[.3,.4,.5,.7],lightmap:[.4,.5,.6,.5],tint:[1.2,.7,.8,1],emission:[.1,.2,.3,0],brightness:1.25,maskGreen:.6,decode:2};
  const shaderExpected=[];
  for(const pid of [796,808])for(const missingMask of [false,true]){
   const mask=missingMask?[0,0,0,1]:shaderInputs.mask;
   const assembly=await readFile(resolve(work,`shader-evidence/${pid}-20.d3dasm.txt`),'utf8');
   const textures=pid===796?{t0:mask,t1:shaderInputs.cap,t2:shaderInputs.main,t3:shaderInputs.lightmap}:{t0:mask,t1:shaderInputs.main,t2:shaderInputs.lightmap};
   shaderExpected.push({pid,missingMask,...evaluateNativePixelAssembly(assembly,{textures,constantBuffers:{'cb0[0]':[shaderInputs.decode,0,0,0],'cb0[3]':shaderInputs.emission,'cb0[4]':shaderInputs.tint,'cb0[5]':[shaderInputs.brightness,shaderInputs.maskGreen,0,0]}})});
  }
  const shaderGPU=await page.evaluate(async({inputs,cases})=>{
   const f=window.fixture,T=f.THREE,{createRoomMaterial}=await import('./materials.mjs');
   const spec=await (await fetch(f.resolveAsset('assets/cantina-modern/scene-spec.json'))).json(),results=[];
   const makeTexture=rgba=>{const t=new T.DataTexture(new Float32Array(rgba),1,1,T.RGBAFormat,T.FloatType);t.minFilter=t.magFilter=T.NearestFilter;t.needsUpdate=true;return t;};
   const textures={main:makeTexture(inputs.main),mask:makeTexture(inputs.mask),cap:makeTexture(inputs.cap),lightmap:makeTexture(inputs.lightmap)};
   const target=new T.WebGLRenderTarget(1,1,{type:T.FloatType,format:T.RGBAFormat});target.texture.colorSpace=T.LinearSRGBColorSpace;
   const camera=new T.OrthographicCamera(-1,1,1,-1,.1,10);camera.position.z=1;
   const scene=new T.Scene(),geometry=new T.PlaneGeometry(2,2);geometry.setAttribute('uv1',geometry.attributes.uv);
   const mesh=new T.Mesh(geometry);scene.add(mesh);
   const color=v=>Object.fromEntries('rgba'.split('').map((key,i)=>[key,v[i]]));
   try{
    for(const {pid,missingMask} of cases){
     const shader=spec.shaders.find(s=>s.id==='resources.assets:'+pid);
     const mat={id:'test-only-inputs',native:{m_SavedProperties:{m_Floats:[['_Brightness',inputs.brightness],['_MaskAmountGreen',inputs.maskGreen]],m_Colors:[['_Tint',color(inputs.tint)],['_EmisTint',color(inputs.emission)]]}},
      textures:[['_MainTex','main'],['_MaskTex',missingMask?null:'mask'],['_MatCap','cap']].map(([property,texture])=>({property,texture,native:{m_Scale:{x:1,y:1},m_Offset:{x:0,y:0}}}))};
     const material=createRoomMaterial({THREE:T,native:mat,shader,renderer:{native:{m_LightmapIndex:0,m_LightmapTilingOffset:{x:1,y:1,z:0,w:0}}},texture:id=>textures[id],lightmap:textures.lightmap,nativeGlobals:{lightmapDecodeMultiplier:inputs.decode},fog:null,diagnostics:{fallbackShaders:new Map()}});
     mesh.material=material;f.renderer.setRenderTarget(target);f.renderer.render(scene,camera);
     const pixel=new Float32Array(4);f.renderer.readRenderTargetPixels(target,0,0,1,1,pixel);
     results.push({pid,missingMask,rgba:[...pixel]});material.dispose();
    }
   }finally{f.renderer.setRenderTarget(null);target.dispose();geometry.dispose();for(const t of Object.values(textures))t.dispose();f.render(0);}
   return results;
  },{inputs:shaderInputs,cases:shaderExpected});
  for(let i=0;i<shaderExpected.length;i++)for(let channel=0;channel<4;channel++)assert.ok(Math.abs(shaderExpected[i].rgba[channel]-shaderGPU[i].rgba[channel])<1e-5,JSON.stringify({expected:shaderExpected[i],gpu:shaderGPU[i]}));
  const sourceCheck=await page.evaluate(async()=>{
   const f=window.fixture,T=f.THREE;
   const s=await (await fetch(f.resolveAsset('assets/cantina-modern/scene-spec.json'))).json();
   const ns=new Map();f.room.root.traverse(o=>{if(o.userData.nativeTransformId)ns.set(o.userData.nativeNodeId,o);});
   for(const n of s.nodes){const o=ns.get(n.id),t=n.transform;o.position.set(...'xyz'.split('').map(k=>t.m_LocalPosition[k]));o.quaternion.set(...'xyzw'.split('').map(k=>t.m_LocalRotation[k]));o.scale.set(...'xyz'.split('').map(k=>t.m_LocalScale[k]));}
   f.room.root.updateMatrixWorld(true);const C=new T.Matrix4().makeScale(1,1,-1);let matrixError=0,skinBoundsError=0;
   for(const n of s.nodes){const expected=C.clone().multiply(new T.Matrix4().fromArray(n.worldMatrix));matrixError=Math.max(matrixError,...expected.elements.map((x,i)=>Math.abs(x-ns.get(n.id).matrixWorld.elements[i])));}
   const measurements=f.room.getMarkers().bodyMeasurements;
   for(const b of measurements){let mesh;f.room.root.traverse(o=>{if(o.userData.nativeRendererId===b.rendererId)mesh=o;});const bounds=new T.Box3();
    for(let i=0;i<mesh.geometry.attributes.position.count;i++){const p=mesh.getVertexPosition(i,new T.Vector3()).applyMatrix4(mesh.matrixWorld);p.z=-p.z;bounds.expandByPoint(p);}
    const expected=b.boundsNativeAuthoredSkinned;for(let i=0;i<3;i++){skinBoundsError=Math.max(skinBoundsError,Math.abs(bounds.min.getComponent(i)-expected.min[i]),Math.abs(bounds.max.getComponent(i)-expected.max[i]));}
   }
   let staticMatrixError=0;f.room.root.traverse(o=>{if(o.userData.staticBatched){const r=s.renderers.find(r=>r.id===o.userData.nativeRendererId),expected=C.clone().multiply(new T.Matrix4().fromArray(r.geometryWorldMatrix));staticMatrixError=Math.max(staticMatrixError,...expected.elements.map((x,i)=>Math.abs(x-o.matrixWorld.elements[i])));}});
   f.render(0);return {matrixError,staticMatrixError,skinBoundsError,bodies:measurements.map(b=>({actor:b.actorNodeId,height:b.heightNative,headBones:b.headBones.length}))};
  });
  assert.ok(sourceCheck.matrixError<1e-5,JSON.stringify(sourceCheck));assert.ok(sourceCheck.staticMatrixError<1e-5);assert.ok(sourceCheck.skinBoundsError<1e-4,JSON.stringify(sourceCheck));
  await page.screenshot({path:resolve(work,'desktop-t0.png')});
  const motion=await page.evaluate(()=>{
   const f=window.fixture,T=f.THREE,gl=f.renderer.getContext(),width=gl.drawingBufferWidth,height=gl.drawingBufferHeight;
   let mesh;f.room.root.traverse(o=>{if(o.userData.nativeRendererId==='4484')mesh=o;});
   const measure=f.room.getMarkers().bodyMeasurements.find(b=>b.actorNodeId==='753'),b=measure.boundsNativeAuthoredSkinned;
   const corners=[];for(const x of [b.min[0],b.max[0]])for(const y of [b.min[1],b.max[1]])for(const z of [b.min[2],b.max[2]])corners.push(new T.Vector3(x,y,-z).project(f.camera));
   const roi={x0:Math.max(0,Math.floor((Math.min(...corners.map(p=>p.x))+1)*width/2)-8),x1:Math.min(width,Math.ceil((Math.max(...corners.map(p=>p.x))+1)*width/2)+8),y0:Math.max(0,Math.floor((Math.min(...corners.map(p=>p.y))+1)*height/2)-8),y1:Math.min(height,Math.ceil((Math.max(...corners.map(p=>p.y))+1)*height/2)+8)};
   f.render(0);gl.finish();const initial=new Uint8Array(width*height*4);gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,initial);
   const baseline=[];for(let i=0;i<mesh.geometry.attributes.position.count;i+=13)baseline.push(mesh.getVertexPosition(i,new T.Vector3()).applyMatrix4(mesh.matrixWorld).toArray());
   f.render(1.5);gl.finish();const frame=new Uint8Array(initial.length);gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,frame);
   let changed=0,totalChanged=0,maxVertexDisplacement=0,nonBackground=0;
   for(let y=0;y<height;y++)for(let x=0;x<width;x++){
    const i=(y*width+x)*4,delta=Math.abs(initial[i]-frame[i])+Math.abs(initial[i+1]-frame[i+1])+Math.abs(initial[i+2]-frame[i+2]);
    if(initial[i]!==23||initial[i+1]!==21||initial[i+2]!==28)nonBackground++;
    if(delta>8){totalChanged++;if(x>=roi.x0&&x<roi.x1&&y>=roi.y0&&y<roi.y1)changed++;}
   }
   let k=0;for(let i=0;i<mesh.geometry.attributes.position.count;i+=13){const p=mesh.getVertexPosition(i,new T.Vector3()).applyMatrix4(mesh.matrixWorld);maxVertexDisplacement=Math.max(maxVertexDisplacement,p.distanceTo(new T.Vector3().fromArray(baseline[k++])));}
   return {roi,changedPixelsInFeyzaraROI:changed,totalChangedPixels:totalChanged,maxVertexDisplacement,nonBackground,calls:f.renderer.info.render.calls,triangles:f.renderer.info.render.triangles,memory:{...f.renderer.info.memory},diagnostics:f.room.getDiagnostics()};
  });
  assert.ok(motion.calls>200);assert.ok(motion.triangles>100000);assert.ok(motion.nonBackground>100000);
  assert.ok(motion.maxVertexDisplacement>.005,JSON.stringify({...motion,diagnostics:undefined}));
  assert.ok(motion.changedPixelsInFeyzaraROI>32,JSON.stringify({...motion,diagnostics:undefined}));
  await page.screenshot({path:resolve(work,'desktop-t1.5.png')});
  await page.evaluate(()=>window.fixture.render(3));await page.screenshot({path:resolve(work,'desktop-t3.png')});
  const npcMotion=[];
  for(const actorId of ['753','1456','624']){
   await page.evaluate(id=>{
    const f=window.fixture,T=f.THREE,b=f.room.getMarkers().bodyMeasurements.find(b=>b.actorNodeId===id),bounds=b.boundsNativeAuthoredSkinned;
    const saved=[];let body;f.room.root.traverse(o=>{if(o.isMesh){saved.push([o,o.visible]);if(o.userData.nativeRendererId===b.rendererId)body=o;else o.visible=false;}});
    const center=new T.Vector3((bounds.min[0]+bounds.max[0])/2,(bounds.min[1]+bounds.max[1])/2,-(bounds.min[2]+bounds.max[2])/2);
    const camera=f.camera.clone();camera.position.copy(center).add(new T.Vector3(3,.6,0));camera.lookAt(center);camera.updateMatrixWorld(true);
    f.probe={actorId:id,body,camera,saved};
    f.room.update(0);for(const [o] of saved)o.visible=o===body;
    f.renderer.render(f.scene,camera);const gl=f.renderer.getContext();gl.finish();
    const pixels=new Uint8Array(gl.drawingBufferWidth*gl.drawingBufferHeight*4);gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    f.probe.pixels=pixels;f.probe.vertices=[];
    for(let i=0;i<body.geometry.attributes.position.count;i+=11)f.probe.vertices.push(body.getVertexPosition(i,new T.Vector3()).applyMatrix4(body.matrixWorld).toArray());
    document.getElementById('note').textContent='Native NPC '+id+' diagnostic: original position, skeleton, body mesh and source default clip. Local fixed review camera; other room draws masked for motion proof.';
   },actorId);
   await page.screenshot({path:resolve(work,`npc-${actorId}-t0.png`)});
   const measured=await page.evaluate(()=>{
    const f=window.fixture,p=f.probe,T=f.THREE;f.room.update(1.5);for(const [o] of p.saved)o.visible=o===p.body;
    f.renderer.render(f.scene,p.camera);const gl=f.renderer.getContext();gl.finish();const frame=new Uint8Array(p.pixels.length);gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,frame);
    let changed=0,maxVertexDisplacement=0,k=0,drawnPixels=0;
    for(let i=0;i<frame.length;i+=4){if(Math.abs(frame[i]-p.pixels[i])+Math.abs(frame[i+1]-p.pixels[i+1])+Math.abs(frame[i+2]-p.pixels[i+2])>8)changed++;if(frame[i]!==23||frame[i+1]!==21||frame[i+2]!==28)drawnPixels++;}
    for(let i=0;i<p.body.geometry.attributes.position.count;i+=11)maxVertexDisplacement=Math.max(maxVertexDisplacement,p.body.getVertexPosition(i,new T.Vector3()).applyMatrix4(p.body.matrixWorld).distanceTo(new T.Vector3().fromArray(p.vertices[k++])));
    return {actorId:p.actorId,changedPixels:changed,drawnPixels,maxVertexDisplacement,sourceRendererId:p.body.userData.nativeRendererId,cameraKind:'Local fixed actor review; original FOV/lens; other draw objects masked',calls:f.renderer.info.render.calls,triangles:f.renderer.info.render.triangles};
   });
   assert.ok(measured.drawnPixels>1000);assert.ok(measured.changedPixels>16,JSON.stringify(measured));assert.ok(measured.maxVertexDisplacement>.0001,JSON.stringify(measured));
   npcMotion.push(measured);await page.screenshot({path:resolve(work,`npc-${actorId}-t1.5.png`)});
   await page.evaluate(()=>{const f=window.fixture;for(const [o,visible] of f.probe.saved)o.visible=visible;delete f.probe;f.render(0);});
  }
  const legacy=await page.evaluate(()=>{
   const f=window.fixture;let door;f.room.root.traverse(o=>{if(o.userData.nativeTransformId&&o.userData.nativeNodeId==='1423')door=o;});
   f.render(0);const initial=door.position.y;f.render(10.333333015441895);const open=door.position.y;
   f.render(16.233333587646484);const closed=door.position.y;f.render(0);return {initial,open,closed};
  });
  assert.ok(Math.abs(legacy.open-2.5)<1e-5);assert.ok(Math.abs(legacy.closed)<1e-5);
  const lifecycle=await page.evaluate(async()=>{
   const f=window.fixture,T=f.THREE;let made=[],disposed=[];
   class CountTexture extends T.Texture{constructor(...args){super(...args);made.push(this);}dispose(){disposed.push(this.uuid);super.dispose();}}
   const injected={...T,Texture:CountTexture};
   const early=new AbortController();early.abort();let earlyCalls=0,earlyError;
   try{await f.createModernCantinaRoom({THREE:injected,resolveAsset:f.resolveAsset,signal:early.signal,fetcher:()=>{earlyCalls++;throw Error('unexpected fetch');}});}catch(e){earlyError=e.name;}
   const during=new AbortController();let release,blocked;const gate=new Promise(r=>release=r),waiting=new Promise(r=>blocked=r);let count=0;
   const promise=f.createModernCantinaRoom({THREE:injected,resolveAsset:f.resolveAsset,signal:during.signal,fetcher:async(url,opts)=>{if(++count===6){blocked();await gate;}return fetch(url,opts);}});
   await waiting;during.abort();release();let midError;try{await promise;}catch(e){midError=e.name;}
   const mid={created:made.length,disposed:disposed.length,uniqueDisposed:new Set(disposed).size,closedImages:made.filter(t=>t.image.width===0).length,error:midError};
   made=[];disposed=[];let corruptCount=0,corruptError;
   try{await f.createModernCantinaRoom({THREE:injected,resolveAsset:f.resolveAsset,fetcher:async(url,opts)=>{const response=await fetch(url,opts);if(++corruptCount!==5)return response;const raw=new Uint8Array(await response.arrayBuffer());raw[0]^=1;return new Response(raw,{status:200});}});}catch(e){corruptError=e.message;}
   const corrupt={created:made.length,disposed:disposed.length,closedImages:made.filter(t=>t.image.width===0).length,error:corruptError};
   const originalDecode=window.createImageBitmap;let lateImage,decodeRelease,decodeBlocked;
   const decodeGate=new Promise(r=>decodeRelease=r),decodeWaiting=new Promise(r=>decodeBlocked=r),late=new AbortController();
   window.createImageBitmap=async(...args)=>{lateImage=await originalDecode(...args);decodeBlocked();await decodeGate;return lateImage;};
   let lateError;try{const pending=f.createModernCantinaRoom({THREE:T,resolveAsset:f.resolveAsset,signal:late.signal});await decodeWaiting;late.abort();decodeRelease();try{await pending;}catch(e){lateError=e.name;}}finally{window.createImageBitmap=originalDecode;}
   const marker=f.room.getMarkers(),foreign=new T.Mesh(new T.BoxGeometry(),new T.MeshBasicMaterial());let foreignDisposes=0;
   foreign.geometry.addEventListener('dispose',()=>foreignDisposes++);foreign.material.addEventListener('dispose',()=>foreignDisposes++);f.room.root.add(foreign);
   f.room.dispose();f.room.dispose();const after=f.room.getDiagnostics();f.renderer.render(f.scene,f.camera);const emptyMemory={...f.renderer.info.memory};
   foreign.geometry.dispose();foreign.material.dispose();
   const reentryAbort=new AbortController(),reentered=await f.createModernCantinaRoom({THREE:T,resolveAsset:f.resolveAsset,signal:reentryAbort.signal});f.scene.add(reentered.root);reentered.update(1.5);f.renderer.render(f.scene,reentered.getCameras()[0].camera);
   const reentryMemory={...f.renderer.info.memory};reentryAbort.abort();f.renderer.render(f.scene,f.camera);
   return {earlyCalls,earlyError,mid,corrupt,lateError,lateImageClosed:lateImage.width===0,foreignDisposesBeforeOwnerCleanup:foreignDisposes-2,
    after,emptyMemory,reentryMemory,resolvedAbortDisposed:reentered.getDiagnostics().disposed,finalMemory:{...f.renderer.info.memory},updateAfterDispose:f.room.update(1),markerEntry:marker.entry};
  });
  assert.equal(lifecycle.earlyCalls,0);assert.equal(lifecycle.earlyError,'AbortError');
  assert.equal(lifecycle.mid.error,'AbortError');assert.ok(lifecycle.mid.created>0);assert.equal(lifecycle.mid.created,lifecycle.mid.disposed);assert.equal(lifecycle.mid.created,lifecycle.mid.uniqueDisposed);assert.equal(lifecycle.mid.closedImages,lifecycle.mid.created);
  assert.match(lifecycle.corrupt.error,/SHA-256/);assert.equal(lifecycle.corrupt.created,1);assert.equal(lifecycle.corrupt.disposed,1);assert.equal(lifecycle.corrupt.closedImages,1);
  assert.equal(lifecycle.lateError,'AbortError');assert.equal(lifecycle.lateImageClosed,true);assert.equal(lifecycle.foreignDisposesBeforeOwnerCleanup,0);
  assert.equal(lifecycle.updateAfterDispose,false);assert.deepEqual(lifecycle.after.disposalErrors,[]);
  assert.equal(lifecycle.resolvedAbortDisposed,true);
  for(const [kind,n] of Object.entries(lifecycle.after.resources.created)){assert.equal(lifecycle.after.resources.released[kind],n);assert.equal(lifecycle.after.resources.live[kind],0);}
  assert.equal(lifecycle.emptyMemory.geometries,0);assert.equal(lifecycle.emptyMemory.textures,0);assert.equal(lifecycle.finalMemory.geometries,0);assert.equal(lifecycle.finalMemory.textures,0);
  // A fresh page exercises the same factory at root hosting and a narrow viewport.
  await page.setViewportSize({width:390,height:844});await page.goto(origin+'/assets/cantina-modern-runtime/preview.html');
  await page.waitForFunction(()=>window.fixture,{timeout:60000});assert.equal(await page.evaluate(()=>window.fixture.ready),true);
  await page.screenshot({path:resolve(work,'mobile.png')});
  const mobile=await page.evaluate(()=>{const f=window.fixture;const info={calls:f.renderer.info.render.calls,triangles:f.renderer.info.render.triangles,memory:{...f.renderer.info.memory},base:f.resolveAsset('assets/cantina-modern/scene-spec.json').pathname};f.room.dispose();f.renderer.dispose();return info;});
  assert.ok(mobile.calls>100);assert.ok(mobile.triangles>10000);assert.equal(mobile.base,'/assets/cantina-modern/scene-spec.json');
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  assert.ok(!requests.some(url=>/\/api\/|helper|localhost:5185|reference\.png/.test(url)));
  evidence={shaderCheck:{expectedFromOriginalD3DAssembly:shaderExpected,gpuFloatPixels:shaderGPU},sourceCheck,motion,npcMotion,legacy,lifecycle,mobile,errors,external,requestCount:requests.length,
   scope:'Original scene, original source generic bone curves and translated main shader equations; explicitly not full native shader/particle/Animator/live-state parity'};
 }finally{
  await context?.close();await new Promise(resolve=>server.close(resolve));
  if(profile?.startsWith(work+sep))await rm(profile,{recursive:true,force:true,maxRetries:3});
 }
 evidence.cleanup={serverListening:server.listening,remainingPages:context.pages().length};
 assert.equal(evidence.cleanup.serverListening,false);assert.equal(evidence.cleanup.remainingPages,0);
 await writeFile(resolve(work,'browser-check.json'),JSON.stringify(evidence,null,2)+'\n');
});
