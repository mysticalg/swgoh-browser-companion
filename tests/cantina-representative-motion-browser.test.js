import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';
import {fileURLToPath} from 'node:url';

test('isolated offscreen GLTF/mixer fixture renders three representative bindings, blocks RPC and releases actions',async()=>{
 const output=new URL('../output/representative-motion/',import.meta.url);await fs.mkdir(output,{recursive:true});
 const root=fileURLToPath(new URL('../',import.meta.url)),outDir='work/representative-motion/browser-build';
 await build({configFile:false,root,base:'./',logLevel:'error',build:{outDir,emptyOutDir:true,rollupOptions:{input:fileURLToPath(new URL('./fixtures/representative-motion/index.html',import.meta.url))}}});
 const server=await preview({configFile:false,root,build:{outDir},preview:{host:'127.0.0.1',port:0},logLevel:'error'});
 let browser;
 try{
  const origin=server.resolvedUrls.local[0].replace(/\/$/,''),errors=[],blocked=[];
  browser=await chromium.launch({channel:process.env.REPRESENTATIVE_BROWSER_CHANNEL||'chrome',headless:true,args:['--use-angle=swiftshader','--renderer-process-limit=1','--disable-dev-shm-usage']});
  const page=await browser.newPage({viewport:{width:1440,height:940}});
  page.on('pageerror',e=>errors.push(String(e)));page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
  await page.route('**/*',route=>{const r=route.request();if(r.method()!=='GET'||!r.url().startsWith(origin+'/')||/\/api\//.test(r.url())){blocked.push(r.url());return route.abort();}return route.continue();});
  await page.goto(origin+'/tests/fixtures/representative-motion/');await page.waitForFunction(()=>window.poseFixture?.ready,{},{timeout:60000});
  const idle=await page.evaluate(()=>poseFixture.measurements());
  assert.ok(idle.every(r=>Math.abs(r.minY)<.015&&r.meshes>0));
  await page.screenshot({path:fileURLToPath(new URL('idle.png',output))});
  const samples=[];
  for(const kind of ['walk','lookleft','shoulder']){
   const rows=await page.evaluate(kind=>poseFixture.pose(kind,.5),kind);samples.push({kind,rows});
   assert.equal(rows.length,1);assert.ok(rows.every(r=>r.finite&&r.meshes>0&&Math.abs(r.minY)<.0001&&r.maxBlendSoleError<.0001&&r.maxY>1.2),JSON.stringify({kind,rows}));
   await page.screenshot({path:fileURLToPath(new URL(kind+'.png',output))});
   const exits=await page.evaluate(()=>poseFixture.verifyExit());samples.at(-1).exits=exits;assert.ok(exits.every(r=>!r.active&&r.rootUnchanged&&r.maxExitSoleError<.0001),JSON.stringify(exits));
  }
  const cleanup=await page.evaluate(()=>poseFixture.cleanup());assert.ok(cleanup.actors.every(r=>r.actions===0&&r.bindings===0));assert.deepEqual(cleanup.memory,{geometries:0,textures:0});
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
  await fs.writeFile(new URL('browser-report.json',output),JSON.stringify({idle,samples,cleanup,errors,blocked},null,2));
 }finally{await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve=>server.httpServer.close(resolve));}
});
