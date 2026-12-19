import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {build} from 'vite';
import {chromium} from './browser-test-support.js';

test('actual loopback SSE updates parent paint/follow while full status is blocked; rewards survive SSE-first dedup',{timeout:60000},async()=>{
 const root=process.cwd(),work=path.join(root,'work','operation-log-stream-browser');
 await fs.mkdir(work,{recursive:true});
 const run=await fs.mkdtemp(path.join(work,'run-')),outDir=path.join(run,'build');
 const relative=file=>path.relative(run,path.join(root,file)).replaceAll('\\','/');
 const html=`<!doctype html><title>Operation log stream fixture</title><style>
 html{font:14px system-ui;background:#152432;color:#eff7ff}body{margin:16px}dialog{position:static;display:block;background:inherit;color:inherit;width:900px;max-width:95%;border:0;margin:0;padding:0}#operationentries{height:180px;overflow:auto;border:1px solid #8ca5bb}.operationline{display:grid;grid-template-columns:70px 150px 90px 1fr;gap:8px;min-height:25px}.operationcategoryicon,.operationavatar{width:16px;height:16px}.operationreward{display:inline-block;padding:0 5px;color:#9fdeb1}.operationreward.spent{color:#ffc992}.operationfiltermenu{display:none}.operationmetrics{display:flex;gap:12px}button,summary{margin:3px}
 </style><dialog id="accountdialog" open></dialog><script type="module">
 import {renderOperationLog} from ${JSON.stringify(relative('operation-log.js'))};
 import {groupRewardRows,createRewardChip} from ${JSON.stringify(relative('reward-chip.js'))};
 import {unloggedRewards} from ${JSON.stringify(relative('operation-log-rewards.js'))};
 import {rewardIcon} from ${JSON.stringify(relative('game-icons.js'))};
 localStorage.setItem('swgoh-sound-enabled','false');
 const state=await (await fetch('/api/status')).json();
 renderOperationLog(state,()=>{throw Error('No command allowed in log fixture')});
 window.fixture={ready:true,state,render(data){renderOperationLog(data,()=>{throw Error('No fixture action')});},
 parity(items){return {grouped:groupRewardRows(items),unlogged:unloggedRewards(items),chips:groupRewardRows(items).map(item=>{const chip=createRewardChip(item,rewardIcon);return {text:chip.textContent,title:chip.title,spent:chip.classList.contains('spent')};})};}};
 </script>`;
 await fs.writeFile(path.join(run,'index.html'),html);
 // Parent endpoint detection deliberately names production's loopback port.
 // This fixture-only adapter targets OUR ephemeral same-origin server; the
 // actual stream client, parent import/render/ingest/paint code remain intact.
 const endpoint=path.join(run,'fixture-endpoint.js');
 await fs.writeFile(endpoint,"export function companionEndpoint(){return {apiBase:'',supported:true,local:true,privateServer:false};}");
 await build({configFile:false,root:run,publicDir:false,base:'/',logLevel:'error',resolve:{alias:[{find:'./companion-endpoint.js',replacement:endpoint},{find:path.join(root,'companion-endpoint.js').replaceAll('\\','/'),replacement:endpoint}]},build:{outDir,emptyOutDir:true}});
 const child=spawn('python',[path.join(root,'tools','operation_log_stream_fixture.py'),'--directory',outDir],{cwd:root,windowsHide:true,stdio:['ignore','pipe','pipe']});
 let stderr='',browser;child.stderr.on('data',chunk=>{stderr+=chunk;});
 const origin=await new Promise((resolve,reject)=>{
  let data='';const timeout=setTimeout(()=>reject(Error('Fixture startup timed out: '+stderr)),5000);
  child.once('exit',code=>{clearTimeout(timeout);reject(Error('Fixture exited '+code+': '+stderr));});
  child.stdout.on('data',chunk=>{data+=chunk;if(data.includes('\n')){clearTimeout(timeout);try{resolve(JSON.parse(data.split('\n')[0]).origin);}catch(error){reject(error);}}});
 });
 const errors=[],failures=[],blocked=[],network=[];
 try{
  browser=await chromium.launch({channel:'msedge',headless:true});
  const page=await browser.newPage({viewport:{width:1100,height:640}});page.setDefaultTimeout(6000);
  page.on('pageerror',error=>errors.push(error.message));page.on('requestfailed',request=>failures.push({url:request.url(),error:request.failure()?.errorText}));
  page.on('console',message=>{if(message.type()==='error')errors.push(message.text());});
  await page.route('**/*',route=>{
   const request=route.request(),url=request.url();network.push({url,method:request.method()});
   if(request.method()!=='GET'||!url.startsWith(origin+'/')){blocked.push(url);return route.abort();}
   if(url.endsWith('/favicon.ico'))return route.fulfill({status:204});
   if(/\.(png|webp|jpg|svg)(\?|$)/.test(url))return route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>'});
   return route.continue();
  });
  await page.goto(origin);await page.waitForFunction(()=>window.fixture?.ready);
  await page.waitForFunction(()=>document.querySelector('#operationdock').dataset.logTransport==='streaming');
  await page.evaluate(()=>{window.blockedDone=false;void fetch('/api/status?blocked=1').then(r=>r.json()).then(()=>{window.blockedDone=true;});});
  await page.waitForFunction(async()=> (await (await fetch('/fixture/state')).json()).statusBlocked);
  const latencies=[];
  for(let i=0;i<5;i++){
   const sample=await page.evaluate(async()=>{
    const emitted=await (await fetch('/fixture/emit')).json();
    return await new Promise(resolve=>{const check=()=>{if([...document.querySelectorAll('.operationmessage')].some(node=>node.textContent===emitted.message))resolve({id:emitted.id,latencyMs:Date.now()-emitted.time*1000,statusStillBlocked:!window.blockedDone});else requestAnimationFrame(check);};check();});
   });latencies.push(sample);
  }
  assert(latencies.every(sample=>sample.statusStillBlocked));assert(latencies.every(sample=>sample.latencyMs<1000));
  await page.evaluate(()=>fetch('/fixture/emit?count=40'));
  await page.waitForFunction(()=>document.querySelectorAll('.operationline').length===45);
  const follow=await page.locator('#operationentries').evaluate(node=>({gap:node.scrollHeight-node.clientHeight-node.scrollTop,scrollTop:node.scrollTop}));assert(follow.gap<3);assert(follow.scrollTop>0);
  await page.locator('#operationentries').evaluate(node=>{node.scrollTop=0;});
  await page.evaluate(()=>fetch('/fixture/emit?count=5'));
  await page.waitForFunction(()=>document.querySelectorAll('.operationline').length===50);
  const paused=await page.locator('#operationentries').evaluate(node=>({scrollTop:node.scrollTop,gap:node.scrollHeight-node.clientHeight-node.scrollTop}));assert.equal(paused.scrollTop,0);assert(paused.gap>35);
  await page.locator('#operationentries').evaluate(node=>{node.scrollTop=node.scrollHeight;});
  const native=await page.evaluate(async()=> (await (await fetch('/fixture/emit?rewards=1')).json()));
  await page.waitForFunction(()=>document.querySelectorAll('.operationreward').length===2);
  const sseChips=await page.locator('.operationreward').evaluateAll(nodes=>nodes.map(n=>({text:n.textContent,title:n.title,spent:n.classList.contains('spent')})));
  const direct=await page.evaluate(items=>fixture.parity(items),native.rewardItems);
  assert.deepEqual(sseChips,direct.chips);assert.deepEqual(sseChips.map(chip=>chip.text),['× 5','−8']);assert.deepEqual(direct.unlogged,[]);
  await page.evaluate(row=>fixture.render({...fixture.state,operationLog:[row]}),native);
  assert.equal(await page.locator('.operationreward').count(),2);assert.equal(await page.locator('.operationline').count(),51);
  const afterStatus=await page.locator('.operationreward').evaluateAll(nodes=>nodes.map(n=>({text:n.textContent,title:n.title,spent:n.classList.contains('spent')})));assert.deepEqual(afterStatus,sseChips);
  const resumed=await page.locator('#operationentries').evaluate(node=>({gap:node.scrollHeight-node.clientHeight-node.scrollTop}));assert(resumed.gap<3);
  await page.screenshot({path:path.join(work,'auto-follow.png')});
  await page.waitForFunction(()=>window.blockedDone);
  const counters=await page.evaluate(async()=> (await (await fetch('/fixture/state')).json()));
  assert.equal(counters.statusReads,2);assert.equal(counters.streamConnections,1);assert.equal(counters.gameCalls,0);assert.deepEqual(counters.otherApi,[]);assert.equal(counters.writes,0);
  assert.deepEqual(errors,[]);assert.deepEqual(failures,[]);assert.deepEqual(blocked,[]);
  const report={passed:true,latencies,follow,paused,resumed,sseChips,counters,errors,failures,blocked,networkRequests:network.length,
   qualification:'Actual ephemeral loopback Python SSE + Edge EventSource + current parent operation-log ingest/paint. Fixture-only endpoint adapter chooses ephemeral port; synthetic rows only and placeholder icons. Full status deliberately blocked 4s; no actual helper, account/game API, build/dist/live installation or speaker test.'};
  await fs.writeFile(path.join(work,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{
  await browser?.close();child.kill();await new Promise(resolve=>{if(child.exitCode!==null)resolve();else child.once('exit',resolve);});
 }
});
