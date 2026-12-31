import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {chromium} from './browser-test-support.js';

const OUTPUT=process.platform==='win32'
 ?'E:/codex/2026-12-26/had-some-failures-today-with-smart/work/guild-live-controls'
 :path.join(os.tmpdir(),'swgoh-guild-live-controls');

test('rendered guild queue keeps cached details read only, cancellation usable, and each account result owned',{timeout:60000},async()=>{
 await mkdir(OUTPUT,{recursive:true});const work=await mkdtemp(path.join(OUTPUT,'browser-'));
 const names=['guild-management-ui.js','account-social-client.js','companion-endpoint.js','guild-management.css'];
 const files=new Map(await Promise.all(names.map(async name=>['/'+name,(await readFile(new URL('../'+name,import.meta.url),'utf8')).replace(/^import .*\.css';\r?$/gm,'')])));
 const html=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Offline queued guild management fixture</title><link rel="stylesheet" href="/guild-management.css"><style>body{font:16px sans-serif;background:#102331;color:#d5efff;margin:20px}button,input,select,textarea{font:inherit}main{max-width:1000px}input,textarea{box-sizing:border-box;max-width:100%}</style><body><label>Selected account<select id="selected"><option value="111222333">Fixture Alpha</option><option value="444555666">Fixture Beta</option></select></label><main id="guild"></main><script type="module">
 import {createGuildManagement} from '/guild-management-ui.js';import {createAccountSocialClient} from '/account-social-client.js';
 const A='111222333',B='444555666',profiles={[A]:{allyCode:A,name:'Fixture Alpha',level:85,guildId:'guild-alpha'},[B]:{allyCode:B,name:'Fixture Beta',level:85,guildId:'guild-beta'}},calls=[],commands=[],waiters=[];
 const smart={[A]:{path:'/api/action/smart.run',running:true,accounts:[{allyCode:A,current:'Campaign clears',result:{management:{name:'Wrong Smart management result'}}}]}},originalSmart=JSON.stringify(smart);
 let selected=profiles[A],sequence=0,socialUpdates=0;
 function management(code,{cached=false,reconcile=false,name}={}){const alpha=code===A;return {id:alpha?'guild-alpha':'guild-beta',name:name||(alpha?'Alpha Guild':'Beta Guild'),description:'Fixture guild description',levelRequirement:25,enrollmentStatus:1,memberRole:'Leader',canEdit:true,inGuild:true,memberCount:2,memberMax:50,readOnlyCached:cached,checkedAt:1800000000,commandReconciliationRequired:reconcile,members:[{playerId:code,name:alpha?'Alpha Leader':'Beta Leader',level:85,role:'Leader',isSelf:true,memberLevel:4},{playerId:code+'-member',name:alpha?'Alpha Officer':'Beta Officer',level:70,role:'Officer',memberLevel:3}],applications:[],invitations:[],raidConfigs:[],raids:[]};}
 const client=createAccountSocialClient({apiBase:'',sleep:()=>new Promise(resolve=>waiters.push(resolve)),fetcher:async(url,options={})=>{
  calls.push({url,method:options.method||'GET',body:options.body&&JSON.parse(options.body)});
  if(url==='/api/status')return Response.json({busy:true,nonce:'offline-fixture',savedAccounts:Object.values(profiles),accountRuns:smart,liveControls:{guildCommands:true,commands}});
  if(url==='/api/live-controls'){
   const body=JSON.parse(options.body);const row={id:'fixture-command-'+(++sequence),allyCode:body.allyCodes[0],kind:body.kind,status:'queued'};commands.push(row);return Response.json({commands:[row]},{status:202});
  }
  if(url.startsWith('/api/guild-management/cache?')){const code=new URL(url,'http://fixture').searchParams.get('allyCode');return Response.json({management:management(code,{cached:true})});}
  if(url==='/api/live-controls/cancel'){
   const body=JSON.parse(options.body),row=commands.find(row=>row.id===body.commandId&&row.allyCode===body.allyCode);if(!row||row.status!=='queued')return Response.json({error:'Only this queued command can be cancelled'},{status:409});row.status='cancelled';return Response.json({command:row});
  }
  throw Error('Unexpected fixture account mutation '+url);
 }});
 const ui=createGuildManagement({client}),host=document.querySelector('#guild');
 function render(){window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{busy:true},all:false,accountCode:selected.allyCode,selectedProfile:selected}}));ui.render(selected,host);}
 document.querySelector('#selected').onchange=event=>{selected=profiles[event.target.value];render();};
 window.addEventListener('swgoh:social-updated',()=>socialUpdates++);
 window.fixture={calls,commands,smart,originalSmart,updates:()=>socialUpdates,waiters:()=>waiters.length,async flush(){for(let i=0;i<20&&!waiters.length;i++)await new Promise(resolve=>setTimeout(resolve,0));waiters.splice(0).forEach(resolve=>resolve());},finish(id,options={}){const row=commands.find(row=>row.id===id);row.status=options.failed?'failed':'finished';row.error=options.failed?'Native guild reconciliation required':undefined;row.result={management:management(row.allyCode,options)};return this.flush();}};render();window.ready=true;
 </script></body></html>`;
 const unexpected=[],errors=[];const server=createServer((req,res)=>{
  const url=new URL(req.url,'http://fixture');
  if(req.method==='GET'&&url.pathname==='/'){res.setHeader('Content-Type','text/html');return res.end(html);}
  if(req.method==='GET'&&files.has(url.pathname)){res.setHeader('Content-Type',url.pathname.endsWith('.css')?'text/css':'text/javascript');return res.end(files.get(url.pathname));}
  if(url.pathname==='/favicon.ico'){res.writeHead(204);return res.end();}
  unexpected.push(req.method+' '+url.pathname);res.writeHead(404);res.end();
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin='http://127.0.0.1:'+server.address().port;let browser,page;
 try{
  browser=await chromium.launch({channel:'msedge',headless:true,args:['--disable-gpu']});page=await browser.newPage({viewport:{width:1280,height:900}});
  page.on('pageerror',error=>errors.push(String(error)));page.on('console',entry=>{if(entry.type()==='error')errors.push(entry.text());});
  await page.route('**/*',route=>route.request().method()==='GET'&&route.request().url().startsWith(origin+'/')?route.continue():route.abort());
  await page.goto(origin);await page.waitForFunction(()=>window.ready);assert.equal(await page.title(),'Offline queued guild management fixture');
  const load=()=>page.getByRole('button',{name:/^(Load|Refresh) guild management$/}),cancel=()=>page.getByRole('button',{name:'Cancel queued guild command',exact:true});
  await load().click();await page.locator('.guildcachednotice').waitFor();await page.getByText('Alpha Officer · Officer · Level 70',{exact:true}).waitFor();
  assert.equal(await cancel().isEnabled(),true,'Queued cancellation must remain enabled while the read is pending');
  assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).count(),0);
  assert.equal(await page.getByRole('button',{name:'Join open Territory War',exact:true}).isDisabled(),true);
  await page.screenshot({path:path.join(work,'alpha-cached-queued.png')});
  await cancel().click();await page.waitForFunction(()=>fixture.commands[0].status==='cancelled');await page.evaluate(()=>fixture.flush());await page.getByText(/Queued guild command cancelled/).waitFor();await page.waitForFunction(()=>!document.querySelector('.guildmanagement>button').disabled);
  const cancelled=await page.evaluate(()=>fixture.calls.find(call=>call.url==='/api/live-controls/cancel'));
  assert.deepEqual(cancelled.body,{allyCode:'111222333',commandId:'fixture-command-1'});
  await load().click();await page.waitForFunction(()=>fixture.commands.length===2);await page.locator('.guildcachednotice').waitFor();
  await page.getByRole('combobox',{name:'Selected account'}).selectOption('444555666');await load().click();
  await page.waitForFunction(()=>fixture.commands.length===3);await page.getByText('Beta Officer · Officer · Level 70',{exact:true}).waitFor();
  assert.doesNotMatch(await page.locator('.guildmanagement').textContent(),/Alpha Officer/);
  await page.evaluate(()=>fixture.finish('fixture-command-2',{name:'Fresh Alpha Guild'}));
  await page.waitForTimeout(30);assert.doesNotMatch(await page.locator('.guildmanagement').textContent(),/Fresh Alpha Guild/);
  await page.evaluate(()=>fixture.finish('fixture-command-3',{name:'Fresh Beta Guild',reconcile:true}));
  await page.getByText('Guild changes remain blocked until the earlier result is confirmed.',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).count(),0);
  await page.getByRole('combobox',{name:'Selected account'}).selectOption('111222333');
  await page.getByText('Fresh Alpha Guild · Leader · 2 / 50 members',{exact:true}).waitFor();
  await page.locator('input[name="name"]').fill('Preserved Alpha draft');
  await page.getByRole('button',{name:'Save guild settings',exact:true}).click();await page.waitForFunction(()=>fixture.commands.length===4);
  assert.equal(await cancel().isEnabled(),true);assert.equal(await page.locator('input[name="name"]').inputValue(),'Preserved Alpha draft');
  assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).isDisabled(),true);
  const mutation=await page.evaluate(()=>fixture.calls.filter(call=>call.url==='/api/live-controls').at(-1).body);
  assert.deepEqual(mutation.allyCodes,['111222333']);assert.equal(mutation.kind,'guild.manage');
  assert.deepEqual(mutation.payload,{action:'settings',guildId:'guild-alpha',actorCode:'111222333',settings:{name:'Preserved Alpha draft',description:'Fixture guild description',levelRequirement:25,enrollmentStatus:1}});
  await cancel().click();await page.waitForFunction(()=>fixture.commands[3].status==='cancelled');await page.evaluate(()=>fixture.flush());await page.getByText(/Queued guild command cancelled.*draft is preserved/).waitFor();
  assert.equal(await page.locator('input[name="name"]').inputValue(),'Preserved Alpha draft');assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).isEnabled(),true);
  await page.getByRole('button',{name:'Save guild settings',exact:true}).click();await page.waitForFunction(()=>fixture.commands.length===5);
  await page.evaluate(()=>fixture.finish('fixture-command-5',{failed:true}));await page.getByText(/Native guild reconciliation required/).waitFor();
  assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).isDisabled(),true);
  await load().click();await page.waitForFunction(()=>fixture.commands.length===6);await page.locator('.guildcachednotice').waitFor();
  assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).count(),0);
  await page.evaluate(()=>fixture.finish('fixture-command-6',{name:'Fresh Alpha Guild',reconcile:true}));
  await page.getByText('Guild changes remain blocked until the earlier result is confirmed.',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Save guild settings',exact:true}).count(),0);
  await page.screenshot({path:path.join(work,'alpha-reconciliation-blocked.png')});
  await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.join(work,'alpha-reconciliation-mobile.png')});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  const summary=await page.evaluate(()=>({calls:fixture.calls,smart:fixture.smart,originalSmart:fixture.originalSmart,updates:fixture.updates()}));
  assert.equal(JSON.stringify(summary.smart),summary.originalSmart);assert.equal(summary.updates,0);
  assert.equal(summary.calls.some(call=>call.url==='/api/accounts/action'),false);
  assert.equal(summary.calls.filter(call=>call.url==='/api/live-controls/cancel').length,2);
  assert.deepEqual(unexpected,[]);assert.deepEqual(errors,[]);
  await writeFile(path.join(work,'report.json'),JSON.stringify({origin,calls:summary.calls,smartUnchanged:true,errors,unexpected},null,2));
 }catch(error){await page?.screenshot({path:path.join(work,'failure.png')}).catch(()=>{});await writeFile(path.join(work,'failure.json'),JSON.stringify(await page?.evaluate(()=>({calls:fixture.calls,commands:fixture.commands,waiters:fixture.waiters(),body:document.body.textContent})).catch(()=>({})),null,2));console.error('Guild live fixture artifacts:',work);throw error;}
 finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
});
