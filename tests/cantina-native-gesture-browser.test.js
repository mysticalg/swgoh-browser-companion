import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from '@playwright/test';

test('isolated exact-Han player renders the complete gesture, clearance/pause/conflict lifecycle and shared-resource safety',async()=>{
 const root=fileURLToPath(new URL('../',import.meta.url)),asset=new URL('../assets/cantina/gesture-playback/',import.meta.url),evidence=new URL('evidence/',asset),outDir='work/cantina-native-gesture/browser-build';await fs.mkdir(evidence,{recursive:true});
 await build({configFile:false,root,base:'./',logLevel:'error',build:{outDir,emptyOutDir:true,rollupOptions:{input:fileURLToPath(new URL('fixture.html',asset))}}});
 const server=await preview({configFile:false,root,build:{outDir},preview:{host:'127.0.0.1',port:0},logLevel:'error'});let browser;
 try{
  const origin=server.resolvedUrls.local[0].replace(/\/$/,''),errors=[],blocked=[],requests=[];
  browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-angle=swiftshader','--renderer-process-limit=1','--disable-dev-shm-usage']});const page=await browser.newPage({viewport:{width:1440,height:1020}});
  page.on('pageerror',e=>errors.push(String(e)));page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
  await page.route('**/*',route=>{const r=route.request();requests.push({method:r.method(),url:r.url()});if(r.method()!=='GET'||!r.url().startsWith(origin+'/')||r.url().includes('/api/')){blocked.push(r.url());return route.abort();}return route.continue();});
  await page.goto(origin+'/assets/cantina/gesture-playback/fixture.html');await page.waitForFunction(()=>window.hanGestureFixture?.ready,{},{timeout:30000});
  const rejected=[];
  for(const mode of ['table','prop','actor']){const result=await page.evaluate(mode=>{hanGestureFixture.setObstacle(mode);return hanGestureFixture.begin();},mode);assert.equal(result.started,false);rejected.push({mode,...result});}
  await page.screenshot({path:fileURLToPath(new URL('clearance-rejected.png',evidence))});
  await page.evaluate(()=>hanGestureFixture.setObstacle('free'));assert.equal((await page.evaluate(()=>hanGestureFixture.begin())).started,true);
  const frames=[];let elapsed=0;
  for(const target of [0,.125,.25,1.24,2.48,3.1,3.72,4.96,5.67,6.2,6.38,6.9]){
   const frame=await page.evaluate(delta=>hanGestureFixture.advance(delta),target-elapsed);elapsed=target;frames.push({target,...frame});assert.ok(frame.geometry.rootUnchanged);assert.ok(frame.geometry.maxOutside<1e-6);assert.ok(frame.geometry.sole>-.012&&frame.geometry.sole<.012,JSON.stringify(frame));
   await page.screenshot({path:fileURLToPath(new URL(`han-${String(target).replace('.','_')}.png`,evidence))});
  }
  assert.equal(frames.at(-1).state.phase,'idle');assert.equal(frames.at(-1).state.completed,1);assert.equal(frames.at(-1).state.highestNativeTime,6.200000762939453);
  assert.equal((await page.evaluate(()=>hanGestureFixture.begin())).started,true);await page.evaluate(()=>hanGestureFixture.advance(1));const pause=await page.evaluate(()=>hanGestureFixture.pauseResume());assert.deepEqual(pause,{frozen:true,resumed:true});assert.equal(await page.evaluate(()=>hanGestureFixture.modalFreeze()),true);
  const conflict=await page.evaluate(()=>hanGestureFixture.walkConflict());assert.equal(conflict.state.active,false);assert.equal(conflict.held,false);assert.equal(conflict.idleWeight,0);
  const repeated=await page.evaluate(()=>hanGestureFixture.repeatAndDispose());assert.deepEqual(repeated.before,repeated.after);assert.deepEqual(repeated.before,repeated.afterReplacement);assert.equal(repeated.actions,1);assert.equal(repeated.granted,repeated.released);assert.equal(repeated.sharedGeometry,true);
  const proof=await page.evaluate(()=>hanGestureFixture.proof);assert.ok(proof.sourceSoles>=6);assert.ok(proof.rootUnchanged);assert.ok(proof.minSole>-.012&&proof.maxSole<.012);assert.ok(proof.maxOutside<1e-6);
  const cleanup=await page.evaluate(()=>hanGestureFixture.cleanup());assert.equal(cleanup.actions,0);assert.equal(cleanup.bindings,0);assert.equal(cleanup.held,false);assert.equal(cleanup.memory.geometries,0);assert.equal(cleanup.memory.textures,0);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);assert.ok(requests.every(r=>r.method==='GET'&&!r.url.includes('/api/')));
  await fs.writeFile(new URL('browser-report.json',evidence),JSON.stringify({frames,rejected,pause,conflict,repeated,proof,cleanup,errors,blocked,staticGets:requests.length},null,2)+'\n');
 }finally{await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve=>server.httpServer.close(resolve));}
});
