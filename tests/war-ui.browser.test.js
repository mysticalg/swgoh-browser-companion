import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {chromium} from './browser-test-support.js';

test('non-SIM Galactic War can advance the exact inspected lower-level account',{timeout:45000},async()=>{
 const files=new Map(await Promise.all(['war-ui.js','battle-practice-ui.js','account-scope.js'].map(async name=>['/'+name,await readFile(new URL('../'+name,import.meta.url))])));
 const html=`<!doctype html><title>Galactic War account scope</title><input type="checkbox" id="runallaccounts" checked><main id="warlist"></main><script type="module">
 import {renderWars} from '/war-ui.js';
 const calls=[],w={id:'ship.NORMAL_DIFF',known:true,invalid:false,complete:false,simAvailable:false,simUnlocked:false,nextBattle:1,battlesCompleted:0,battlesTotal:12,chestsClaimed:0,chestsTotal:12,claimableChests:[],warsCompleted:1};
 let data={accountScopedActions:true,busy:false,viewAccountCode:'214545447',profile:{name:'HandoCumriseian',allyCode:'214545447',level:64,inspectionCached:true,wars:[w]}};
 const request=(path,payload,allowMulti)=>calls.push({path,payload,allowMulti});
 window.fixture={calls,show(changes){data={...data,...changes};renderWars(data,request);}};renderWars(data,request);
 </script>`;
 const errors=[],unexpected=[];const server=createServer((req,res)=>{
  const pathname=new URL(req.url,'http://fixture').pathname;
  if(req.method==='GET'&&pathname==='/'){res.setHeader('Content-Type','text/html');res.end(html);return;}
  if(req.method==='GET'&&files.has(pathname)){res.setHeader('Content-Type','text/javascript');res.end(files.get(pathname));return;}
  if(pathname==='/favicon.ico'){res.writeHead(204);res.end();return;}
  unexpected.push(req.method+' '+pathname);res.writeHead(404);res.end();
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));let browser;
 try{
  browser=await chromium.launch({channel:'msedge',headless:true});const page=await browser.newPage();
  page.on('pageerror',error=>errors.push(error.message));const origin='http://127.0.0.1:'+server.address().port;
  await page.route('**/*',route=>route.request().method()==='GET'&&route.request().url().startsWith(origin+'/')?route.continue():route.abort());
  await page.goto(origin);const run=page.getByRole('button',{name:'Advance Galactic War',exact:true});
  assert.equal(await run.isEnabled(),true);assert.match(await page.locator('.warstatus').textContent(),/advance battles while SIM remains locked/);
  await run.click();let calls=await page.evaluate(()=>fixture.calls);
  assert.deepEqual(calls[0],{path:'/api/accounts/action',payload:{allyCode:'214545447',path:'/api/action/war.run',payload:{warId:'ship.NORMAL_DIFF'}},allowMulti:false});
  await page.evaluate(()=>fixture.show({viewAccountCode:'412432289',profile:{allyCode:'412432289',level:64,inspectionCached:true,wars:[{id:'ship.NORMAL_DIFF',known:true,invalid:false,complete:false,simAvailable:false,simUnlocked:false,nextBattle:1,battlesCompleted:0,battlesTotal:12,chestsClaimed:0,chestsTotal:12,claimableChests:[],warsCompleted:0}]}}));
  await run.click();calls=await page.evaluate(()=>fixture.calls);assert.equal(calls[1].payload.allyCode,'412432289');
  await page.evaluate(()=>fixture.show({busy:true}));assert.equal(await run.isDisabled(),true);
  await page.evaluate(()=>document.querySelector('[data-war-action="run"]').click());assert.equal(await page.evaluate(()=>fixture.calls.length),2);
  await page.evaluate(()=>fixture.show({busy:false,viewAccountCode:'',profile:{allyCode:'',level:39,wars:[]}}));
  assert.equal(await run.count(),0);assert.match(await page.locator('#warlist').textContent(),/opens at level 40/);
  assert.deepEqual(errors,[]);assert.deepEqual(unexpected,[]);
 }finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
});
