import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {resolve,sep,extname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';

test('both exact NPCs: native skin numerics, visible fixed-camera pixels and parent ownership',async()=>{
 const root=resolve(fileURLToPath(new URL('../',import.meta.url))),work=resolve(root,'work/cantina-modern-npc-playback');
 const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules';
 const {chromium}=await import(pathToFileURL(resolve(lib,'@playwright/test/index.mjs')).href);
 const allowed=['/assets/cantina-modern/','/assets/cantina-modern-runtime/','/assets/cantina-modern-engine-globals/','/assets/cantina-modern-npc-playback/'];
 const server=createServer(async(req,res)=>{
  let path=decodeURIComponent(new URL(req.url,'http://localhost').pathname),base;
  if(path.startsWith('/starwars/'))path=path.slice(9);
  if(path.startsWith('/fixture/vendor/')){base=resolve(lib,'three/build');path=path.slice('/fixture/vendor'.length);}
  else if(allowed.some(p=>path.startsWith(p)))base=root;
  else{res.writeHead(404).end();return;}
  const file=resolve(base,'.'+path);if(!file.startsWith(base+sep)){res.writeHead(403).end();return;}
  try{const raw=await readFile(file);res.writeHead(200,{'Content-Type':({'.mjs':'text/javascript','.js':'text/javascript','.html':'text/html','.json':'application/json','.png':'image/png'})[extname(file)]||'application/octet-stream'});res.end(raw);}catch{res.writeHead(404).end();}
 });
 await mkdir(work,{recursive:true});await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const origin=`http://127.0.0.1:${server.address().port}`;let context,profile,result;
 try{
  profile=await mkdtemp(resolve(work,'.browser-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,executablePath:process.env.CANTINA_MODERN_BROWSER||'C:/Program Files/Google/Chrome/Application/chrome.exe',viewport:{width:1461,height:822},args:['--renderer-process-limit=1']});
  const page=await context.newPage(),errors=[],external=[],requests=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{const url=route.request().url();requests.push(url);if(!url.startsWith(origin+'/')){external.push(url);await route.abort();}else await route.continue();});
  await page.goto(origin+'/starwars/assets/cantina-modern-npc-playback/preview.html');await page.waitForFunction(()=>window.fixture,{timeout:60000});
  assert.equal(await page.evaluate(()=>window.fixture.ready),true,await page.evaluate(()=>window.fixture.error));
  await page.locator('canvas').screenshot({path:resolve(work,'room-t0.png')});
  const skinGoldens=JSON.parse(await readFile(resolve(work,'skin-goldens.json'))),manifest=JSON.parse(await readFile(resolve(root,'assets/cantina-modern-npc-playback/manifest.json')));
  const numerical=await page.evaluate(({gold,manifest})=>{
   const f=window.fixture,T=f.THREE,meshes=new Map();f.room.root.traverse(n=>{if(n.isSkinnedMesh)meshes.set(n.userData.nativeRendererId,n);});let maxError=0,outsideWrites=0;
   const owned=new Set(manifest.ownedNodeIds),snapshot=()=>{const rows=[];f.room.root.traverse(n=>{if(n.userData.nativeTransformId&&!owned.has(n.userData.nativeNodeId))rows.push([n,...n.position,...n.quaternion,...n.scale]);});return rows;};
   const results=[];
   for(const actor of ['1680','880'])for(const row of gold.actors[actor].slice(0,4)){
    f.room.update(row.time);const before=snapshot();f.playback.update(row.time);
    for(const [n,...v] of before){const a=[...n.position,...n.quaternion,...n.scale];for(let k=0;k<a.length;k++)outsideWrites=Math.max(outsideWrites,Math.abs(a[k]-v[k]));}
    const mesh=meshes.get(actor==='1680'?'4479':'4478');let error=0;
    for(let i=0;i<row.indices.length;i++){const actual=mesh.getVertexPosition(row.indices[i],new T.Vector3()).applyMatrix4(mesh.matrixWorld),e=row.verticesNative[i];error=Math.max(error,Math.hypot(actual.x-e[0],actual.y-e[1],actual.z+e[2]));}
    results.push({actor,time:row.time,maxVertexError:error});maxError=Math.max(maxError,error);
   }
   f.render(.75);return {maxError,outsideWrites,results,render:{...f.renderer.info.render},memory:{...f.renderer.info.memory},diagnostics:f.playback.getDiagnostics()};
  },{gold:skinGoldens,manifest});
  assert.ok(numerical.maxError<1e-5,'Native independent skin discrepancy '+numerical.maxError);assert.equal(numerical.outsideWrites,0);
  await page.locator('canvas').screenshot({path:resolve(work,'room-t0.75.png')});
  const motions=[];
  for(const [actor,label] of [['1680','b7n5'],['880','gonk']]){
   await page.setViewportSize({width:512,height:640});
   const motion=await page.evaluate(({actor,gold})=>{
    const f=window.fixture,T=f.THREE;const saves=[];let target;
    f.room.root.traverse(n=>{if(n.isMesh){saves.push([n,n.layers.mask]);n.layers.mask=0;if(n.userData.nativeRendererId===(actor==='1680'?'4479':'4478'))target=n;}});
    target.layers.set(30);const bounds=gold.actors[actor][0].boundsNative,center=new T.Vector3((bounds.min[0]+bounds.max[0])/2,(bounds.min[1]+bounds.max[1])/2,-(bounds.min[2]+bounds.max[2])/2);
    const camera=new T.PerspectiveCamera(35,512/640,.05,100);camera.position.copy(center).add(new T.Vector3(0,.12,3.3));camera.lookAt(center);camera.layers.set(30);camera.updateMatrixWorld();
    f.renderer.setSize(512,640);f.render(0,camera);const gl=f.renderer.getContext(),first=new Uint8Array(512*640*4);gl.readPixels(0,0,512,640,gl.RGBA,gl.UNSIGNED_BYTE,first);
    const vertices=()=>Array.from({length:target.geometry.attributes.position.count},(_,i)=>target.getVertexPosition(i,new T.Vector3()).applyMatrix4(target.matrixWorld).toArray());
    const before=vertices();window.npcReview={camera,saves,target,gl,first,before,actor};
    return {cameraPosition:camera.position.toArray(),cameraTarget:center.toArray(),vertexCount:before.length,time:0};
   },{actor,gold:skinGoldens});
   await page.locator('canvas').screenshot({path:resolve(work,`npc-${label}-t0.png`)});
   const quarter=skinGoldens.actors[actor][1].time;
   const delta=await page.evaluate(t=>{
    const f=window.fixture,r=window.npcReview,T=f.THREE;f.render(t,r.camera);const after=new Uint8Array(r.first.length);r.gl.readPixels(0,0,512,640,r.gl.RGBA,r.gl.UNSIGNED_BYTE,after);let changedPixels=0,visiblePixels=0,maxVertexDisplacement=0;
    for(let i=0;i<after.length;i+=4){if(Math.max(...[0,1,2].map(k=>Math.abs(after[i+k]-r.first[i+k])))>3)changedPixels++;if(after[i]!==23||after[i+1]!==21||after[i+2]!==28)visiblePixels++;}
    for(let i=0;i<r.before.length;i++)maxVertexDisplacement=Math.max(maxVertexDisplacement,new T.Vector3(...r.before[i]).distanceTo(r.target.getVertexPosition(i,new T.Vector3()).applyMatrix4(r.target.matrixWorld)));
    return {changedPixels,visiblePixels,maxVertexDisplacement,render:{...f.renderer.info.render},contextUnchanged:f.renderer.getContext()===r.gl,time:t};
   },quarter);
   assert.ok(delta.changedPixels>100,label+' needs visible raster movement');assert.ok(delta.maxVertexDisplacement>.001,label+' needs real weighted skin movement');assert.equal(delta.contextUnchanged,true);
   await page.locator('canvas').screenshot({path:resolve(work,`npc-${label}-quarter.png`)});
   motions.push({actor,label,...motion,...delta,presentation:'Local fixed diagnostic camera on unchanged source skin; other draws layer-masked only for attribution'});
   await page.evaluate(()=>{for(const [n,mask] of window.npcReview.saves)n.layers.mask=mask;delete window.npcReview;});
  }
  const lifecycle=await page.evaluate(async()=>{
   const f=window.fixture,resources=[];f.room.root.traverse(n=>{if(n.isMesh){resources.push(n.geometry);for(const m of Array.isArray(n.material)?n.material:[n.material])resources.push(m);}});
   let parentDisposals=0;for(const r of new Set(resources))r.addEventListener('dispose',()=>parentDisposals++);
   const ctx=f.renderer.getContext();f.playback.dispose();const first=f.playback.getDiagnostics();
   const next=await f.attachModernNativeNpcPlayback({room:f.room,THREE:{Quaternion:f.THREE.Quaternion},resolveAsset:f.resolveAsset});next.update(.25);next.dispose();
   const beforeParentDisposal=parentDisposals;f.room.dispose();f.renderer.dispose();
   return {first,contextUnchanged:ctx===f.renderer.getContext(),parentDisposalsBeforeRoomDispose:beforeParentDisposal,parentDisposalsAfterRoomDispose:parentDisposals,resources:f.room.getDiagnostics().resources};
  });
  assert.equal(lifecycle.parentDisposalsBeforeRoomDispose,0);assert.ok(lifecycle.parentDisposalsAfterRoomDispose>0);assert.equal(lifecycle.contextUnchanged,true);
  assert.ok(Object.values(lifecycle.resources.live).every(x=>x===0));assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.ok(!requests.some(u=>/\/api\/|\/helper\//.test(u)));
  result={numerical,motions,lifecycle,errors,external,requests:requests.map(u=>u.replace(origin,'loopback')),presentation:'Full room: original authored embedded camera, existing SRGB review pipeline, f712 multiplier5 and explicit fog:null. No claim final native display transfer or live fog.'};
 }finally{await context?.close();await new Promise(r=>server.close(r));if(profile)await rm(profile,{recursive:true,force:true});}
 result.cleanup={serverListening:server.listening,remainingPages:0};
 await writeFile(resolve(work,'browser-check.json'),JSON.stringify(result,null,2)+'\n');
});
