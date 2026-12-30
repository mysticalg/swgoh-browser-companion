import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile} from 'node:fs/promises';
import {chromium} from './browser-test-support.js';

test('actual Smart buttons and shared dispatcher bind the selected header account despite stale global All alts state',{timeout:60000},async()=>{
 const roster=await readFile(new URL('../account-roster.js',import.meta.url),'utf8');
 const requestStart=roster.indexOf('async function request(path,payload='),requestEnd=roster.indexOf("\n$('#account').onclick=",requestStart);
 const inspectStart=roster.indexOf('async function inspectAccount(code)'),inspectEnd=roster.indexOf('\nasync function loadInspection',inspectStart);
 assert(requestStart>0&&requestEnd>requestStart&&inspectStart>0&&inspectEnd>inspectStart);
 const actualRequest=roster.slice(requestStart,requestEnd),actualInspect=roster.slice(inspectStart,inspectEnd);
 const files=new Map(await Promise.all(['smart-ui.js','smart-alt-selection.js','battle-practice-ui.js','smart-burst-settings.js','energy-refill-ui.js','energy-display-state.js','account-scope.js','credit-budget-ui.js'].map(async name=>['/'+name,await readFile(new URL('../'+name,import.meta.url))])));
 files.set('/game-icons.js','export const iconForText=()=>null;');
 const html=`<!doctype html><meta charset="utf-8"><title>Selected-account Smart fixture</title>
 <label>Inspect saved account<select id="accountviewpicker"><option value="227215368">Shahnit Sleemo</option><option value="129887768">Brill Adrien</option></select></label>
 <label><input id="runallaccounts" type="checkbox">All alts</label><button id="connectfixture"></button><button id="accountrefresh"></button><button id="inboxclaim"></button><button id="freeclaimall"></button><main id="activities"></main><div id="shopbudgets"><input data-currency="2" value="300"></div>
 <script type="module">
 import {renderSmart} from '/smart-ui.js';
 import {accountCode,scopedAccountData,activityRequest,liveControlRequest} from '/account-scope.js';
 const $=s=>document.querySelector(s),connectButton=$('#connectfixture'),supported=true,dialog={open:true,showModal(){this.open=true;}};
 let requesting=false,timer=null,pollFlight=null,nonce='fixture-only',viewCode='',lastKeys={};const calls=[],messages=[],inspectedProfiles=new Map();
 const profile=(name,allyCode)=>({name,allyCode,roster:[],rosterCount:0,objectives:[],legendGoals:[],legendUpgrades:{},questCombat:[],relicFarming:[],smartOrderVersion:1,smartNativeBurstVersion:1});
 const active=profile('Shahnit Sleemo','227215368'),brill=profile('Brill Adrien','129887768');inspectedProfiles.set(brill.allyCode,brill);
 let lastStatus={busy:false,connected:true,accountScopedActions:true,profile:active,savedAccounts:[{name:active.name,allyCode:active.allyCode},{name:brill.name,allyCode:brill.allyCode,alias:'brill@example.test'}],shipmentWatcher:{enabled:false,intervalSeconds:86400}};
 const logLocal=message=>messages.push(message),setConnectionStatus=message=>messages.push(message),schedulePoll=()=>{};
 const apiFetch=async(path,options={})=>{calls.push({path,method:options.method||'GET',body:options.body?JSON.parse(options.body):null});return new Response(JSON.stringify(options.method==='POST'?{running:true}:lastStatus),{status:options.method==='POST'?202:200});};
 function show(raw){const data=scopedAccountData(raw,{all:$('#runallaccounts').checked,code:viewCode,cached:inspectedProfiles.get(viewCode)});renderSmart(data,request);}
 const loadInspection=async code=>{};
 ${actualRequest}
 ${actualInspect}
 $('#accountviewpicker').onchange=()=>inspectAccount($('#accountviewpicker').value);
 window.fixture={calls,messages,all(){viewCode='';$('#runallaccounts').checked=true;show(lastStatus);},busy(value){lastStatus={...lastStatus,busy:value};show(lastStatus);},missing(){viewCode='';$('#runallaccounts').checked=false;lastStatus={...lastStatus,profile:profile('No selection','')};show(lastStatus);}};
 show(lastStatus);window.ready=true;
 </script>`;
 const unexpected=[],errors=[];const server=createServer((req,res)=>{
  const path=new URL(req.url,'http://fixture').pathname;if(req.method==='GET'&&path==='/'){res.setHeader('Content-Type','text/html');res.end(html);return;}
  if(req.method==='GET'&&files.has(path)){res.setHeader('Content-Type','text/javascript');res.end(files.get(path));return;}
  if(req.method==='GET'&&path==='/assets/icons/crystals.webp'){res.setHeader('Content-Type','image/svg+xml');res.end('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>');return;}
  if(path==='/favicon.ico'){res.writeHead(204);res.end();return;}unexpected.push(req.method+' '+path);res.writeHead(404);res.end();
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin='http://127.0.0.1:'+server.address().port;let browser;
 try{
  browser=await chromium.launch({channel:'msedge',headless:true});const page=await browser.newPage();page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/*',route=>route.request().method()==='GET'&&route.request().url().startsWith(origin+'/')?route.continue():route.abort());
  await page.goto(origin);
  await page.waitForFunction(()=>window.ready,{},{timeout:5000}).catch(error=>{throw new Error(JSON.stringify({errors,unexpected})+' '+error.message);});
  assert.equal(await page.locator('.smartstep[value="events"]').isChecked(),true);
  assert.equal(await page.locator('.smartstep[value="events"]').isDisabled(),true);
  assert.equal(await page.locator('.smartstep[value="raids"]').isChecked(),true);
  assert.equal(await page.locator('.smartstep[value="raids"]').isDisabled(),true);
  await page.getByRole('combobox',{name:'Inspect saved account'}).selectOption('129887768');await page.waitForFunction(()=>document.querySelector('#smartrun').textContent.includes('Brill Adrien'));
  await page.evaluate(()=>document.querySelector('#runallaccounts').checked=true);await page.locator('#smartrun').click();await page.waitForFunction(()=>fixture.calls.length===1);
  let calls=await page.evaluate(()=>fixture.calls);assert.equal(calls[0].path,'/api/accounts/action');assert.equal(calls[0].body.allyCode,'129887768');assert.equal(calls[0].body.path,'/api/action/smart.run');assert.match(await page.locator('#smartactionscope').textContent(),/only for Brill Adrien/);
  await page.locator('#completeallquests').click();await page.waitForFunction(()=>fixture.calls.length===2);calls=await page.evaluate(()=>fixture.calls);assert.equal(calls[1].path,'/api/accounts/action');assert.equal(calls[1].body.allyCode,'129887768');assert.equal(calls[1].body.path,'/api/action/quests.complete');
  await page.evaluate(()=>fixture.all());assert.match(await page.locator('#smartrun').textContent(),/all saved accounts/);await page.evaluate(()=>document.querySelector('#runallaccounts').checked=false);await page.locator('#smartrun').click();await page.waitForFunction(()=>fixture.calls.length===3);calls=await page.evaluate(()=>fixture.calls);assert.equal(calls[2].path,'/api/accounts/run');assert.equal(calls[2].body.path,'/api/action/smart.run');
  await page.getByRole('combobox',{name:'Inspect saved account'}).selectOption('227215368');await page.locator('#smartrun').click();await page.waitForFunction(()=>fixture.calls.length===4);calls=await page.evaluate(()=>fixture.calls);assert.equal(calls[3].path,'/api/accounts/action');assert.equal(calls[3].body.allyCode,'227215368');
  const mode=page.getByRole('combobox',{name:'Smart Complete accounts'});
  await mode.selectOption('selected');assert.equal(await page.locator('#smartrun').isDisabled(),true);
  const choices=page.locator('.smartaltchoices input');await choices.nth(0).check();await choices.nth(1).check();
  assert.match(await page.locator('.smartaltchoices').textContent(),/Brill Adrien · brill@example.test/);
  await page.evaluate(()=>{for(let i=0;i<20;i++)fixture.busy(false);});assert.equal(await choices.nth(0).isChecked(),true);assert.equal(await choices.nth(1).isChecked(),true);
  await page.locator('#smartrun').click();await page.waitForFunction(()=>fixture.calls.length===5);
  calls=await page.evaluate(()=>fixture.calls);assert.equal(calls[4].path,'/api/accounts/selected');assert.deepEqual(calls[4].body.allyCodes,['227215368','129887768']);assert.equal(calls[4].body.path,'/api/action/smart.run');
  await choices.nth(0).uncheck();await choices.nth(1).uncheck();await page.evaluate(()=>document.querySelector('#smartrun').onclick());assert.equal(await page.evaluate(()=>fixture.calls.length),5);
  await choices.nth(1).check();await page.locator('#smartrun').click();await page.waitForFunction(()=>fixture.calls.length===6);calls=await page.evaluate(()=>fixture.calls);assert.deepEqual(calls[5].body.allyCodes,['129887768']);
  await mode.selectOption('page');
  await page.evaluate(()=>{fixture.busy(true);document.querySelector('#smartrun').onclick();document.querySelector('#completeallquests').onclick();});assert.equal(await page.evaluate(()=>fixture.calls.length),6);assert.equal(await page.locator('#smartrun').isDisabled(),true);
  await page.evaluate(()=>{fixture.busy(false);fixture.missing();document.querySelector('#smartrun').onclick();document.querySelector('#completeallquests').onclick();});assert.equal(await page.evaluate(()=>fixture.calls.length),6);assert.equal(await page.locator('#completeallquests').isDisabled(),true);
  for(const call of calls.filter(c=>c.body?.path==='/api/action/smart.run')){
   assert.equal(call.body.payload.eventsRoutine,true);assert(call.body.payload.steps.includes('events'));
   assert.equal(call.body.payload.raidRoutine,true);assert(call.body.payload.steps.includes('raids'));
  }
  assert.deepEqual(unexpected,[]);assert.deepEqual(errors,[]);assert(!calls.some(call=>call.path==='/api/accounts/switch'));
  const report={passed:true,checks:13,gameRequests:0,helperRequests:0,errors,qualification:'Actual Smart UI, inspection handler, account scope helpers and shared request dispatcher; injected API responses only.'};if(process.env.SWGOH_SCOPE_REPORT)await writeFile(process.env.SWGOH_SCOPE_REPORT,JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
});
