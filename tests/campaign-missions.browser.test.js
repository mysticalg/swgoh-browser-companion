import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'vite';
import {chromium} from './browser-test-support.js';
import {fileURLToPath} from 'node:url';

// This fixture has no hot reload or dependency discovery. Avoid walking the
// complete installed asset tree before serving the first campaign page.
const fixtureServer=()=>createServer({
 root:fileURLToPath(new URL('..',import.meta.url)),
 server:{host:'127.0.0.1',port:0,watch:null},
 optimizeDeps:{noDiscovery:true,include:[]},
 logLevel:'error'
});

test('campaign controls keep explicit account ownership, current receipts, filters and bounded SIM counts',async()=>{
 const server=await fixtureServer();await server.listen();
 let browser;
 try{
  const url=server.resolvedUrls.local[0];browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));await page.goto(url+'tests/fixtures/mission-browser.html?account=1');await page.waitForFunction(()=>window.updateCampaigns);
  assert.equal(await page.locator('#campaignmission option').count(),5);
  await page.locator('#campaignmode').selectOption('C01SP');assert.equal(await page.locator('#campaignmission option').count(),1);
  await page.locator('#campaignsims').fill('21');assert.equal(await page.locator('#campaignsim').isDisabled(),true);
  await page.locator('#campaignsims').fill('2');await page.locator('#campaignsim').click();
  assert.deepEqual(await page.evaluate(()=>window.requests.at(-1)),['/api/accounts/action',{allyCode:'123456789',path:'/api/action/campaigns.sim',payload:{nodeId:'C01SP:M01:N01:4:Mi01',maxSims:2}},false]);
  await page.evaluate(()=>{const d=structuredClone(window.testData);d.actionResults['campaigns.sim']={accountId:'123456789',checkedAt:2,sims:2,spent:0,missions:d.actionResults['campaigns.scan'].missions.map(r=>({...r,simReady:false,reason:'Not enough stored energy'}))};window.updateCampaigns(d);});
  assert.equal(await page.locator('#campaignsim').isDisabled(),true);assert.match(await page.locator('#campaigndetail').innerText(),/Not enough stored energy/);
  await page.evaluate(()=>window.updateCampaigns(structuredClone(window.testData)));assert.equal(await page.locator('#campaignsim').isDisabled(),true,'older scan must not revive spent energy');
  await page.evaluate(()=>window.updateCampaigns({...window.testData,viewAccountCode:'987654321',profile:{allyCode:'987654321'}}));assert.equal(await page.locator('#campaignmission option').count(),0);assert.equal(await page.locator('#campaignsim').isDisabled(),true);
  await page.evaluate(()=>window.updateCampaigns({...window.testData,allAccounts:true}));assert.equal(await page.locator('#campaignscan').isDisabled(),true);
  await page.evaluate(()=>window.updateCampaigns({...window.testData,busy:true}));assert.equal(await page.locator('#campaignscan').isDisabled(),true);
  await page.evaluate(()=>window.updateCampaigns({...window.testData,actionResults:{'campaigns.scan':{...window.testData.actionResults['campaigns.scan'],checkedAt:3}}}));assert.equal(await page.locator('#campaignsim').isDisabled(),false);
  assert.deepEqual(errors,[]);
 }finally{await browser?.close();await server.close();}
});

test('real manual battle UI reaches next mission, retries and returns through the extended campaign',async()=>{
 const server=await fixtureServer();await server.listen();let browser;
 try{
  browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});const page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(server.resolvedUrls.local[0]+'tests/fixtures/mission-browser.html?mission=10');await page.waitForFunction(()=>window.practice);
  await page.getByRole('button',{name:'Start practice',exact:true}).click();
  await page.getByText('Camera and display controls',{exact:true}).click();await page.getByRole('button',{name:'Use DOM only',exact:true}).click();
  const outcome=await page.evaluate(()=>{
   const root=document.querySelector('#practice').shadowRoot;
   for(let i=0;i<500;i++){
    const state=window.practice.snapshot();if(state.phase==='result')return state;
    const buttons=[...root.querySelectorAll('button')];
    if(state.phase==='enemy')buttons.find(b=>b.textContent==='Resolve enemy turn').click();
    else{const enemy=state.enemies.filter(u=>u.hp>0).sort((a,b)=>a.hp-b.hp)[0];buttons.find(b=>b.textContent.startsWith('#'+enemy.id+' ')).click();const now=[...root.querySelectorAll('button')];now.find(b=>state.actor.cooldown===0?b.textContent.startsWith('Special attack'):b.textContent==='Basic attack').click();}
   }
  });
  assert.equal(outcome.result,'victory');assert.equal(outcome.wave,3);
  await page.getByRole('button',{name:'Next practice mission',exact:true}).click();assert.equal(await page.evaluate(()=>window.practice.snapshot().mission),11);
  await page.getByRole('button',{name:'Retreat practice',exact:true}).click();await page.getByRole('button',{name:'Retry practice mission',exact:true}).click();assert.equal(await page.evaluate(()=>window.practice.snapshot().wave),1);
  await page.getByRole('button',{name:'Retreat practice',exact:true}).click();await page.getByRole('button',{name:'Return to missions',exact:true}).click();assert.equal(await page.locator('#practice select option').count(),12);
  assert.deepEqual(errors,[]);
 }finally{await browser?.close();await server.close();}
});
