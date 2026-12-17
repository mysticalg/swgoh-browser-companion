import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';

test('native popup caps66/5 to5/5, queues only one completion, keeps reload baselines silent and emits each account claim once',{timeout:120000},async()=>{
 const root=fileURLToPath(new URL('../',import.meta.url)),outDir='work/quest-toast-completed-build',work=new URL('../work/quest-toast-completed/',import.meta.url);
 await fs.mkdir(work,{recursive:true});await build({configFile:false,root,base:'/',logLevel:'error',build:{outDir,emptyOutDir:true,rollupOptions:{input:fileURLToPath(new URL('./fixtures/quest-toast-presentation/index.html',import.meta.url))}}});
 const server=await preview({configFile:false,root,build:{outDir},preview:{host:'127.0.0.1',port:0},logLevel:'error'}),origin=server.resolvedUrls.local[0].replace(/\/$/,'');let browser;const errors=[],blocked=[];
 try{
  browser=await chromium.launch({channel:process.env.QUEST_TOAST_PRESENTATION_BROWSER||'msedge',headless:true,args:['--renderer-process-limit=1']});
  const page=await browser.newPage({viewport:{width:1280,height:900},reducedMotion:'reduce'});page.on('pageerror',e=>errors.push(String(e)));page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
  await page.route('**/*',route=>{const r=route.request();if(r.method()!=='GET'||!r.url().startsWith(origin+'/')||r.url().includes('/api/')){blocked.push(r.url());return route.abort();}return route.continue();});
  await page.goto(origin+'/tests/fixtures/quest-toast-presentation/');await page.waitForFunction(()=>window.toastFixture?.ready);
  await page.evaluate(()=>{
   const q=(current,extra={})=>({id:'episode-vader',category:'episode',name:'Episode Quest',description:'Win 5 battles with Darth Vader on your squad',current,target:5,ready:current>=5,claimed:false,expiresAt:900,...extra});
   window.completedFixture={q,send(revision,current,extra={},account='111222333'){toastFixture.send(toastFixture.status(revision,[q(current,extra)],account));},state(){return {queued:Number(document.querySelector('#cantinaquesttoasts').dataset.queued),active:[...document.querySelectorAll('.questtoast')].map(node=>({state:node.dataset.state,account:node.dataset.account,count:node.querySelector('.questtoastcount').textContent,aria:node.querySelector('[role=progressbar]').getAttribute('aria-valuenow')}))};}};
   toastFixture.mount();completedFixture.send(1,4);completedFixture.send(2,5);toastFixture.at(200);
  });
  let state=await page.evaluate(()=>completedFixture.state());assert.deepEqual(state,{queued:0,active:[{state:'complete',account:'111222333',count:'5/5',aria:'5'}]});
  await page.evaluate(()=>{completedFixture.send(3,52);completedFixture.send(4,53);completedFixture.send(5,66);completedFixture.send(6,67);toastFixture.at(200);});
  assert.deepEqual(await page.evaluate(()=>completedFixture.state()),state);assert.equal(await page.locator('.questtoastcount').isVisible(),true);await page.screenshot({path:fileURLToPath(new URL('completed-5-of-5.png',work))});
  await page.evaluate(()=>{toastFixture.tick(10000);completedFixture.send(7,68);});assert.deepEqual(await page.evaluate(()=>completedFixture.state()),{queued:0,active:[]});
  await page.evaluate(()=>{completedFixture.send(8,68,{claimed:true});toastFixture.tick(550);});state=await page.evaluate(()=>completedFixture.state());assert.deepEqual(state,{queued:0,active:[{state:'claimed',account:'111222333',count:'5/5',aria:'5'}]});
  await page.evaluate(()=>{completedFixture.send(8,68,{claimed:true});completedFixture.send(9,69,{claimed:true});});assert.deepEqual(await page.evaluate(()=>completedFixture.state()),state);
  await page.evaluate(()=>{toastFixture.mount();completedFixture.send(1,66);completedFixture.send(2,67);toastFixture.at(550);});assert.deepEqual(await page.evaluate(()=>completedFixture.state()),{queued:0,active:[]});
  await page.evaluate(()=>{toastFixture.mount();completedFixture.send(1,52);completedFixture.send(2,53);toastFixture.at(550);});assert.deepEqual(await page.evaluate(()=>completedFixture.state()),{queued:0,active:[]});
  await page.evaluate(()=>{toastFixture.mount();completedFixture.send(1,4);completedFixture.send(1,66,{},'444555666');completedFixture.send(2,5);completedFixture.send(2,67,{},'444555666');completedFixture.send(3,66);completedFixture.send(3,68,{claimed:true},'444555666');toastFixture.tick(550);});
  state=await page.evaluate(()=>completedFixture.state());assert.equal(state.queued,0);assert.deepEqual(state.active.map(row=>[row.account,row.state,row.count]),[['111222333','complete','5/5'],['444555666','claimed','5/5']]);
  await page.evaluate(()=>{completedFixture.send(4,69,{claimed:true},'444555666');completedFixture.send(4,67);});assert.deepEqual(await page.evaluate(()=>completedFixture.state()),state);
  // These DOM assertions exercise the actual native presentation and queue,
  // rather than a reducer-only rendering surrogate.
  // Earner is completion-only at the queue boundary: suppressed increments
  // create neither a visible native node nor a sound-cue dispatch.
  await page.evaluate(()=>{
   toastFixture.mount();
   window.earnerSend=(revision,current,claimed=false)=>toastFixture.send(toastFixture.status(revision,[{id:'earn-credits2',category:'achievements',name:'Earner',description:'Earn 100000000 total credits',current,target:100000000,ready:current>=100000000&&!claimed,claimed}]));
   earnerSend(1,90000000);
   for(let n=2;n<=10;n++)earnerSend(n,90000000+n*1000);
   toastFixture.at(550);
  });
  assert.deepEqual(await page.evaluate(()=>({active:document.querySelectorAll('.questtoast').length,queued:Number(document.querySelector('#cantinaquesttoasts').dataset.queued),cues:toastFixture.cues.length})),{active:0,queued:0,cues:0});
  await page.evaluate(()=>{earnerSend(11,100000000);toastFixture.tick(550);});
  assert.deepEqual(await page.locator('.questtoast').evaluateAll(nodes=>nodes.map(n=>({state:n.dataset.state,count:n.querySelector('.questtoastcount').textContent}))),[{state:'complete',count:'100,000,000/100,000,000'}]);
  const earnerCueCount=await page.evaluate(()=>toastFixture.cues.length);assert.ok(earnerCueCount>0);
  await page.evaluate(()=>{earnerSend(12,101000000);earnerSend(13,102000000,true);earnerSend(14,103000000,true);});
  assert.equal(await page.evaluate(()=>toastFixture.cues.length),earnerCueCount);
  await page.evaluate(()=>{toastFixture.tick(10000);earnerSend(15,104000000,true);});assert.equal(await page.locator('.questtoast').count(),0);assert.equal(await page.evaluate(()=>Number(document.querySelector('#cantinaquesttoasts').dataset.queued)),0);
  await page.evaluate(()=>{toastFixture.mount();earnerSend(1,150000000);earnerSend(2,151000000,true);toastFixture.at(550);});assert.equal(await page.locator('.questtoast').count(),0);assert.equal(await page.evaluate(()=>toastFixture.cues.length),0);
  await page.evaluate(()=>toastFixture.destroy());assert.equal(await page.locator('#cantinaquesttoasts').count(),0);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
  await fs.writeFile(new URL('browser-report.json',work),JSON.stringify({passed:true,visibleCount:'5/5',rawSamples:[4,5,52,53,66,67,68,69],singleCompletion:true,silentCompletedBaselines:true,accountIsolation:state,errors,blocked},null,2));
 }finally{await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve=>server.httpServer.close(resolve));}
});
