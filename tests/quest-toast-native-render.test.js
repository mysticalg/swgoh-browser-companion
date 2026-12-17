import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve,extname,sep} from 'node:path';

test('isolated native asset preview loads original font and montage with no external requests',async()=>{
 const {chromium}=await import(process.env.QUEST_TOAST_PLAYWRIGHT_ROOT
  ?pathToFileURL(resolve(process.env.QUEST_TOAST_PLAYWRIGHT_ROOT,'index.mjs')).href:'./browser-test-support.js');
 const root=fileURLToPath(new URL('../assets/quest-toast-native/',import.meta.url));
 const work=fileURLToPath(new URL('../work/quest-toast-native/',import.meta.url));
 const types={'.html':'text/html','.png':'image/png','.ttf':'font/ttf','.json':'application/json'};
 const server=createServer(async(req,res)=>{
  const path=resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
  if(!path.startsWith(root.endsWith(sep)?root:root+sep)){res.writeHead(403).end();return;}
  try{res.writeHead(200,{'Content-Type':types[extname(path)]||'application/octet-stream'});res.end(await readFile(path));}
  catch{res.writeHead(404).end();}
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const base=`http://127.0.0.1:${server.address().port}`; let context,profile;
 try{
  await mkdir(work,{recursive:true});profile=await mkdtemp(resolve(work,'.render-profile-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,
   ...(process.env.QUEST_TOAST_BROWSER?{executablePath:process.env.QUEST_TOAST_BROWSER}:{}),
   viewport:{width:1080,height:1160},deviceScaleFactor:1});
  const page=await context.newPage();
  const failures=[],errors=[],external=[];
  await page.route('**/*',async route=>{
   if(!route.request().url().startsWith(base+'/')){external.push(route.request().url());await route.abort();}
   else await route.continue();
  });
  page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>failures.push(r.url()));
  await page.goto(base+'/preview.html');await page.evaluate(()=>document.fonts.ready);
  const state=await page.evaluate(()=>({fontLoaded:[...document.fonts].every(f=>f.status==='loaded'),
   images:[...document.images].map(i=>({complete:i.complete,width:i.naturalWidth,height:i.naturalHeight})),
   scrollWidth:document.documentElement.scrollWidth,innerWidth}));
  assert.equal(state.fontLoaded,true);assert.deepEqual(state.images,[{complete:true,width:980,height:900}]);
  assert.equal(state.scrollWidth,state.innerWidth);assert.deepEqual(errors,[]);assert.deepEqual(failures,[]);assert.deepEqual(external,[]);
  await mkdir(work,{recursive:true});await page.screenshot({path:resolve(work,'isolated-preview.png'),fullPage:true});
  await writeFile(resolve(work,'render-check.json'),JSON.stringify({passed:true,...state,errors,failures,external,scope:'Loopback static asset preview only; no game/account or application integration'},null,2)+'\n');
 }finally{
  await context?.close();await new Promise(resolve=>server.close(resolve));
  if(profile&&profile.startsWith(resolve(work)+sep))await rm(profile,{recursive:true,force:true,maxRetries:3});
 }
});
