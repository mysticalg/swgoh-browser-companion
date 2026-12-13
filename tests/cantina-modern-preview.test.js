import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve,sep,extname} from 'node:path';

test('one isolated browser renders original Modern scene with no game/helper requests',async()=>{
 const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules';
 const {chromium}=await import(pathToFileURL(resolve(lib,'@playwright/test/index.mjs')).href);
 const root=fileURLToPath(new URL('../assets/cantina-modern/',import.meta.url));
 const work=fileURLToPath(new URL('../work/cantina-modern/',import.meta.url));
 const server=createServer(async(req,res)=>{
  const url=new URL(req.url,'http://localhost');const vendor=url.pathname.startsWith('/vendor/');
  const allowed=vendor?resolve(lib,'three/build'):resolve(root);
  const file=resolve(allowed,'.'+decodeURIComponent(vendor?url.pathname.slice(7):url.pathname));
  if(!file.startsWith(allowed+sep)){res.writeHead(403).end();return;}
  try{const raw=await readFile(file);res.writeHead(200,{'Content-Type':({'.js':'text/javascript','.html':'text/html','.json':'application/json','.png':'image/png'})[extname(file)]||'application/octet-stream'});res.end(raw);}
  catch{res.writeHead(404).end();}
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const base=`http://127.0.0.1:${server.address().port}`;
 let context,profile,evidence;
 try{
  await mkdir(work,{recursive:true});profile=await mkdtemp(resolve(work,'.preview-profile-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,executablePath:process.env.CANTINA_MODERN_BROWSER||'C:/Program Files/Google/Chrome/Application/chrome.exe',viewport:{width:1461,height:822},args:['--renderer-process-limit=1']});
  const page=await context.newPage();const errors=[],external=[],failed=[];
  page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>failed.push(r.url()));
  await page.route('**/*',async route=>{if(!route.request().url().startsWith(base+'/')){external.push(route.request().url());await route.abort();}else await route.continue();});
  await page.goto(base+'/preview.html');await page.waitForFunction(()=>window.modernReview,{timeout:60000});
  const result=await page.evaluate(()=>({ready:window.modernReview.ready,error:window.modernReview.error,stats:window.modernReview.stats}));
  assert.equal(result.ready,true,result.error);assert.equal(result.stats.root,'env_home_pre');assert.ok(result.stats.visible>150);
  assert.equal(result.stats.arcYawOffset,10);
  const coverage=await page.evaluate(async()=>{
   const {Vector3}=await import('three');const v=window.modernReview;
   const markers=['244','1606','167'].map(id=>{
    const m=v.loaded.markers.find(m=>m.nodeId===id),b=m.boundsNative;
    const p=new Vector3((b.min[0]+b.max[0])/2,(b.min[1]+b.max[1])/2,-(b.min[2]+b.max[2])/2).project(v.camera);
    const descendants=new Set([id]);let pending=[id];while(pending.length){const parent=pending.pop();for(const n of v.loaded.spec.nodes)if(n.parentId===parent){descendants.add(n.id);pending.push(n.id);}}
    return {id,name:m.name,projected:p.toArray(),rendered:v.loaded.draws.some(d=>d.visible&&descendants.has(d.userData.nativeNodeId))};
   });
   return {calls:v.renderer.info.render.calls,triangles:v.renderer.info.render.triangles,markers};
  });
  assert.ok(coverage.calls>200);assert.ok(coverage.triangles>10000);
  for(const m of coverage.markers){assert.ok(m.rendered,m.name);assert.ok(Math.abs(m.projected[0])<1.1,m.name);assert.ok(Math.abs(m.projected[1])<1.1,m.name);assert.ok(m.projected[2]>-1&&m.projected[2]<1,m.name);}
  await page.screenshot({path:resolve(work,'native-arc-preview.png')});
  await page.goto(base+'/preview.html?view=authored');await page.waitForFunction(()=>window.modernReview?.ready,{timeout:60000});
  await page.screenshot({path:resolve(work,'native-camera-preview.png')});
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(failed,[]);
  evidence={...result,coverage,errors,external,failed,scope:'Original static scene only. Native shader/animation and runtime-content parity not asserted.'};
 }finally{
  await context?.close();await new Promise(resolve=>server.close(resolve));
  if(profile?.startsWith(resolve(work)+sep))await rm(profile,{recursive:true,force:true,maxRetries:3});
 }
 evidence.cleanup={serverListening:server.listening,remainingContextPages:context.pages().length};
 assert.equal(evidence.cleanup.serverListening,false);assert.equal(evidence.cleanup.remainingContextPages,0);
 await writeFile(resolve(work,'preview-check.json'),JSON.stringify(evidence,null,2)+'\n');
});
