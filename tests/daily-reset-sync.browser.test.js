import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';

const SOURCE=fileURLToPath(new URL('../',import.meta.url));
const OUTPUT=process.env.SWGOH_RESET_TEST_OUTPUT||(process.platform==='win32'?'E:/codex/2026-12-26/had-some-failures-today-with-smart/work/daily-reset-sync':path.join(os.tmpdir(),'swgoh-reset-sync'));

test('shared UTC reset preview, changed-only apply and future-account policy stay explicit',{timeout:120000},async()=>{
 await fs.mkdir(OUTPUT,{recursive:true});const work=await fs.mkdtemp(path.join(OUTPUT,'browser-')),outDir=path.join(work,'build');
 await fs.writeFile(path.join(work,'index.html'),'<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><body><dialog id="accountdialog" open><nav id="accountviewcontrols"></nav></dialog><script type="module" src="/entry.js"></script></body></html>');
 await fs.writeFile(path.join(work,'entry.js'),`import '/companion/native-ui-fonts.css';import {mountDailyResetSync} from '/companion/daily-reset-sync-ui.js';import {setPrivacyMode} from '/companion/privacy-mode.js';window.fixture={view:mountDailyResetSync({sleep:()=>new Promise(r=>setTimeout(r,5))}),privacy:setPrivacyMode};window.fixtureReady=true;`);
 await build({configFile:false,root:work,publicDir:false,base:'/',logLevel:'error',plugins:[{name:'reset-fixture-source',resolveId(id){if(id.startsWith('/companion/'))return path.join(SOURCE,id.slice(11)).replaceAll('\\','/');}}],build:{outDir,emptyOutDir:false}});
 const server=await preview({configFile:false,root:work,logLevel:'error',build:{outDir},preview:{host:'127.0.0.1',port:0}}),origin='http://127.0.0.1:'+server.httpServer.address().port;
 const built=await fs.readFile(path.join(outDir,'index.html'),'utf8'),calls=[],errors=[],unexpected=[];
 const accounts=[{allyCode:'111222333',name:'Fixture Alpha'},{allyCode:'444555666',name:'Fixture Bravo'},{allyCode:'777888999',name:'Fixture Charlie'}];
 const state={settings:{enabled:false,targetTime:null,applyToNewAccounts:true},job:null,busy:false,accounts,pendingAccounts:[],phase:'normal'};let browser,page;
 try{
  browser=await chromium.launch({channel:process.env.DASHBOARD_BROWSER_CHANNEL||'msedge',headless:true,args:['--renderer-process-limit=1']});page=await browser.newPage({viewport:{width:1280,height:900}});
  page.on('pageerror',error=>errors.push(String(error)));
  await page.route('**/*',async route=>{
   const req=route.request(),url=new URL(req.url()),json=value=>route.fulfill({contentType:'application/json',body:JSON.stringify(value)});
   if(url.origin!=='http://127.0.0.1:5185'){unexpected.push(req.method()+' '+url.href);return route.abort();}
   if(url.pathname==='/api/status')return json({busy:state.busy,nonce:'fixture-nonce',savedAccounts:accounts});
   if(url.pathname==='/api/daily-reset/settings'){
    if(req.method()==='POST'){const body=req.postDataJSON();calls.push({path:url.pathname,body});state.settings={...body};}
    return json(state);
   }
   if(url.pathname==='/api/accounts/run'){
    const body=req.postDataJSON();calls.push({path:url.pathname,body});
    assert.equal(state.busy,false);const applying=body.path.endsWith('.sync'),targetTime=body.payload.targetTime;
    if(applying)assert.deepEqual(state.settings,{enabled:true,targetTime:state.phase==='normal'?'20:00':'21:00',applyToNewAccounts:state.phase==='normal'});
    if(state.phase==='normal')state.job={path:body.path,running:false,error:null,accounts:accounts.map((a,i)=>({...a,result:{currentTime:i===0?'20:00':i===1?'00:00':'21:00',targetTime,changesRemaining:i===2?0:2,status:i===0?'already-correct':i===2?'blocked':applying?'changed':'change-ready',reason:i===2?'No native time changes remain':null}}))};
    else if(state.phase==='awaiting-relink'){
     const result=applying?{currentTime:'00:00',targetTime,status:'awaiting-relink',reason:'The game server accepted the time change and expired this session. Relink to verify it.',restartGameRequired:true,reconciliationNeeded:true,changed:false}:{currentTime:'00:00',targetTime,status:'change-ready',changesRemaining:2};
     state.job={path:body.path,running:false,error:null,accounts:accounts.map(a=>({...a,result:{...result}}))};
     if(applying)state.pendingAccounts=state.job.accounts.map(a=>({...a,result:{...a.result}}));
    }else if(state.phase==='relinked-preview'){
     assert.equal(applying,false,'A relinked preview must not apply another change');state.pendingAccounts=[];
     state.job={path:body.path,running:false,error:null,accounts:accounts.map(a=>({...a,result:{currentTime:targetTime,targetTime,status:'already-correct',changesRemaining:1,reconciliationNeeded:false,changed:false,readOnly:true}}))};
    }else throw Error('Unknown fixture phase');
    return json({running:true});
   }
   if(req.method()!=='GET'){unexpected.push(req.method()+' '+url.href);return route.abort();}
   if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:built});
   if(url.pathname==='/favicon.ico')return route.fulfill({status:204,body:''});
   return route.fulfill({response:await route.fetch({url:origin+url.pathname+url.search})});
  });
  await page.goto('http://127.0.0.1:5185/',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.fixtureReady);
  await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('No automatic daily reset default is enabled.',{exact:true}).waitFor();
  const time=page.getByLabel('Daily reset time (UTC)',{exact:true}),apply=page.getByRole('button',{name:'Apply to differing accounts',exact:true});
  assert.equal(await apply.isEnabled(),false);assert.equal(calls.length,0);
  await time.fill('20:00');await page.getByRole('button',{name:'Preview accounts',exact:true}).click();
  await page.getByText('Checked 3 accounts · 1 already match · 1 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.equal(await page.locator('.daily-reset-table-wrap tbody tr').count(),3);
  assert.deepEqual(calls.map(c=>c.body.path),['/api/action/dailyReset.preview']);
  assert.ok((await page.locator('.daily-reset-table-wrap tbody tr').first().textContent()).includes('Already correct · skipped'));
  await page.getByRole('button',{name:'Apply to differing accounts (1)',exact:true}).click();
  await page.getByText('1 confirmed · 1 already matched and were skipped · 1 blocked.',{exact:true}).waitFor();
  assert.deepEqual(calls.map(c=>c.path),['/api/accounts/run','/api/daily-reset/settings','/api/accounts/run']);
  assert.deepEqual(calls[2].body,{path:'/api/action/dailyReset.sync',payload:{targetTime:'20:00'}});
  assert.equal(await apply.isEnabled(),false);
  await page.evaluate(()=>{fixture.privacy(true);});
  assert.ok(!(await page.locator('.daily-reset-table-wrap').textContent()).includes('Fixture Alpha'));
  assert.ok(!(await page.locator('.daily-reset-table-wrap').textContent()).includes('111222333'));
  await page.evaluate(()=>{fixture.privacy(false);window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{busy:true}}}));});state.busy=true;
  assert.equal(await page.getByRole('button',{name:'Preview accounts',exact:true}).isEnabled(),false);
  assert.equal(await page.getByRole('button',{name:'Save default',exact:true}).isEnabled(),true);
  await page.getByLabel('Automatically sync future linked accounts',{exact:true}).uncheck();await page.getByRole('button',{name:'Save default',exact:true}).click();
  await page.getByText('Default saved. Existing accounts have not been changed; use Preview and Apply to update them.',{exact:true}).waitFor();
  assert.deepEqual(state.settings,{enabled:true,targetTime:'20:00',applyToNewAccounts:false});

  // Each server-acknowledged change expired its account session. None of the
  // sixteen may be counted as confirmed or blocked, and no retry is automatic.
  state.busy=false;state.phase='awaiting-relink';accounts.splice(0,accounts.length,...Array.from({length:16},(_,i)=>({allyCode:String(100000000+i),name:'Fixture Relink '+(i+1)})));
  await page.evaluate(()=>window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{busy:false}}})));
  await time.fill('21:00');await page.getByRole('button',{name:'Preview accounts',exact:true}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 0 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Apply to differing accounts (16)',exact:true}).click();
  await page.getByText('0 confirmed · 0 already matched and were skipped · 16 need relinking · 0 blocked.',{exact:true}).waitFor();
  assert.equal(await page.locator('tr[data-state="awaiting-relink"]').count(),16);assert.equal(await apply.isEnabled(),false);
  await page.getByText('Reopen each affected account in the official game, then use Link running game. Preview accounts verifies the saved change without using another time change.',{exact:true}).waitFor();
  assert.equal((await page.locator('.daily-reset-table-wrap tbody tr').first().textContent()).includes('accepted the time change'),true);
  assert.equal(await page.getByLabel('Automatically sync future linked accounts',{exact:true}).isChecked(),false);
  assert.deepEqual(state.settings,{enabled:true,targetTime:'21:00',applyToNewAccounts:false});
  const afterApplyCalls=calls.length;
  for(const viewport of [{width:1280,height:900},{width:390,height:844}]){
   await page.setViewportSize(viewport);await page.screenshot({path:path.join(work,`awaiting-relink-${viewport.width}.png`)});
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth===document.documentElement.clientWidth),true);
  }
  await page.setViewportSize({width:1280,height:900});
  // Reopening with no current job still displays the durable pending records.
  state.job=null;await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('0 confirmed · 0 already matched and were skipped · 16 need relinking · 0 blocked.',{exact:true}).waitFor();
  assert.equal(await page.locator('tr[data-state="awaiting-relink"]').count(),16);assert.equal(calls.length,afterApplyCalls);
  await time.fill('22:00');assert.equal(await page.locator('tr[data-state="awaiting-relink"]').count(),16);assert.equal(await apply.isEnabled(),false);assert.equal(calls.length,afterApplyCalls);await time.fill('21:00');
  // Generic durable uncertainty does not prove a server acknowledgement.
  state.pendingAccounts=accounts.map(a=>({...a,result:{targetTime:'21:00',status:'verification-required',reason:'A previous request has not been verified. Preview its saved outcome.',reconciliationNeeded:true,restartGameRequired:true}}));
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('0 confirmed · 0 already matched and were skipped · 16 need verification · 0 blocked.',{exact:true}).waitFor();
  assert.equal(await page.locator('tr[data-state="verification-required"]').count(),16);assert.doesNotMatch(await page.locator('.daily-reset-table-wrap').textContent(),/accepted the time change/);
  await page.screenshot({path:path.join(work,'verification-required-1280.png')});
  assert.equal(calls.length,afterApplyCalls);
  // A legacy pending record is generic; the current job's auth failure is
  // more specific and must remain a relink result after the fallback merge.
  state.job={path:'/api/action/dailyReset.preview',running:false,accounts:accounts.map(a=>({...a,result:{targetTime:'21:00',status:'awaiting-relink',reason:'The latest saved session is inactive. Relink before verifying the saved request.',reconciliationNeeded:true}}))};
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 16 need relinking · 0 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.equal(await page.locator('tr[data-state="awaiting-relink"]').count(),16);assert.match(await page.locator('.daily-reset-table-wrap').textContent(),/latest saved session is inactive/);
  assert.doesNotMatch(await page.locator('.daily-reset-table-wrap').textContent(),/previous request has not been verified/);
  await page.screenshot({path:path.join(work,'legacy-pending-current-relink-1280.png')});
  // A fresh exact-proof mismatch must keep its diagnostic instead of being
  // relabelled as generic pending verification, including a non-null error.
  state.job={path:'/api/action/dailyReset.preview',running:false,accounts:accounts.map((a,i)=>({...a,result:{targetTime:'21:00',status:'blocked',reconciliationNeeded:true,...(i===0?{error:'Fresh quota count did not match the saved request.'}:{reason:'Fresh native offset did not match the saved request.'})}}))};
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 16 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.equal(await page.locator('tr[data-state="blocked"]').count(),16);assert.match(await page.locator('.daily-reset-table-wrap').textContent(),/Fresh quota count did not match/);assert.match(await page.locator('.daily-reset-table-wrap').textContent(),/Fresh native offset did not match/);
  await page.screenshot({path:path.join(work,'pending-fresh-proof-mismatch-1280.png')});
  // A durable acknowledgement/auth marker promotes a generic current result.
  state.pendingAccounts=accounts.map(a=>({...a,result:{targetTime:'21:00',status:'awaiting-relink',reason:'Durable acknowledgement: relink this expired session.',reconciliationNeeded:true,error:null}}));
  state.job={path:'/api/action/dailyReset.preview',running:false,accounts:accounts.map(a=>({...a,result:{targetTime:'21:00',status:'verification-required',reason:'Generic pending verification.',reconciliationNeeded:true}}))};
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 16 need relinking · 0 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.match(await page.locator('.daily-reset-table-wrap').textContent(),/Durable acknowledgement/);assert.doesNotMatch(await page.locator('.daily-reset-table-wrap').textContent(),/Generic pending verification/);
  // Pending uncertainty overrides all stale ready/success states, but never
  // replaces a current outer error with the fallback's explicit null error.
  state.pendingAccounts=accounts.map(a=>({...a,result:{targetTime:'21:00',status:'verification-required',reason:'A previous request has not been verified.',reconciliationNeeded:true,error:null}}));
  state.job={path:'/api/action/dailyReset.preview',running:false,accounts:accounts.map((a,i)=>({...a,result:{targetTime:'21:00',status:['change-ready','changed','already-correct'][i%3],reason:'Stale success from another snapshot.'}}))};
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 16 need verification · 0 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.equal(await page.locator('tr[data-state="verification-required"]').count(),16);assert.equal(await apply.isEnabled(),false);assert.doesNotMatch(await page.locator('.daily-reset-table-wrap').textContent(),/Stale success/);
  state.job={path:'/api/action/dailyReset.preview',running:false,accounts:accounts.map(a=>({...a,error:'The current account read failed before verification.',result:{targetTime:'21:00',status:'verification-required'}}))};
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 16 need verification · 0 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.match(await page.locator('.daily-reset-table-wrap').textContent(),/current account read failed before verification/);assert.equal(calls.length,afterApplyCalls);
  // Ordinary prehandler errors remain visible rather than disappearing.
  state.pendingAccounts=[];state.job={path:'/api/action/dailyReset.preview',running:false,accounts:accounts.map(a=>({...a,error:'The saved game session is inactive.',result:{targetTime:'21:00'}}))};
  await page.getByRole('button',{name:'Close',exact:true}).click();await page.getByRole('button',{name:'Set a shared daily reset time'}).click();
  await page.getByText('Checked 16 accounts · 0 already match · 16 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.equal(await page.locator('.daily-reset-table-wrap tbody tr').count(),16);assert.match(await page.locator('.daily-reset-table-wrap').textContent(),/session is inactive/);
  // Fresh relinked previews settle proof with read-only account work only.
  state.phase='relinked-preview';await page.getByRole('button',{name:'Preview accounts',exact:true}).click();
  await page.getByText('Checked 16 accounts · 16 already match · 0 blocked. Only ready accounts will change.',{exact:true}).waitFor();
  assert.deepEqual(calls.slice(afterApplyCalls).map(row=>row.body.path),['/api/action/dailyReset.preview']);
  assert.equal(state.pendingAccounts.length,0);assert.equal(await apply.isEnabled(),false);
  assert.deepEqual(state.settings,{enabled:true,targetTime:'21:00',applyToNewAccounts:false});
  for(const viewport of [{width:1280,height:900},{width:390,height:844}]){
   await page.setViewportSize(viewport);const bounds=await page.locator('.daily-reset-dialog').evaluate(d=>({client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,width:d.getBoundingClientRect().width}));
   assert.equal(bounds.client,bounds.scroll,JSON.stringify(bounds));assert.ok(bounds.width<=viewport.width);
   await page.screenshot({path:path.join(work,`reset-${viewport.width}.png`)});
  }
  assert.deepEqual(errors,[]);assert.deepEqual(unexpected,[]);
  await fs.writeFile(path.join(work,'report.json'),JSON.stringify({calls,errors,unexpected},null,2));
 }catch(error){await page?.screenshot({path:path.join(work,'failure.png')}).catch(()=>{});console.error('Daily reset fixture artifacts:',work);throw error;}
 finally{await browser?.close();server.httpServer.closeAllConnections();await server.close();}
});
