import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'vite';
import {fileURLToPath} from 'node:url';
import {chromium} from './browser-test-support.js';

test('real-account controls dispatch exact account actions and only display verified server outcomes',async()=>{
 const server=await createServer({root:fileURLToPath(new URL('..',import.meta.url)),server:{host:'127.0.0.1',port:0,watch:null},optimizeDeps:{noDiscovery:true,include:[]},logLevel:'error'});await server.listen();let browser;
 try{
  browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1300,height:1000}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(server.resolvedUrls.local[0]+'tests/fixtures/real-account-battles.html');await page.waitForFunction(()=>window.renderData);
  assert.equal(await page.locator('#campaignsim').isDisabled(),true);assert.equal(await page.locator('#campaignclear').isDisabled(),false);
  await page.locator('#campaignclear').click();let request=await page.evaluate(()=>window.requests.at(-1));assert.equal(request[0],'/api/accounts/action');assert.equal(request[1].allyCode,'111222333');assert.equal(request[1].path,'/api/action/campaigns.run');assert.deepEqual(request[1].payload,{nodeId:'C01SP:M01:SHP01:4:Mi01',maxBattles:1,crystalLimit:0});
  await page.locator('#realcombatrun').click();request=await page.evaluate(()=>window.requests.at(-1));assert.equal(request[1].path,'/api/action/quests.combat');assert.deepEqual(request[1].payload,{questId:'quest-1',maxBattles:1,crystalLimit:0});
  await page.evaluate(()=>{const d=structuredClone(window.fixture);d.actionResults['campaigns.run']={results:[{activity:'C01SP:M01:SHP01:4:Mi01',status:'unverified',stars:3}]};d.actionResults['quests.combat']={results:[{questId:'quest-1',status:'no quest progress',reason:'Saved counter did not advance',before:0,current:0,battleAttempted:true}]};window.renderData(d);});
  assert.doesNotMatch(await page.locator('#campaignclearstatus').innerText(),/server confirmed/i);assert.match(await page.locator('#realcombatresult').innerText(),/did not advance/);
  assert.equal(await page.locator('#campaignclear').isDisabled(),true);assert.equal(await page.locator('#realcombatrun').isDisabled(),true);
  await page.evaluate(()=>{const d=structuredClone(window.fixture);d.actionResults['campaigns.run']={results:[{activity:'C01SP:M01:SHP01:4:Mi01',status:'three stars',stars:3,serverProgressAfter:7}]};d.actionResults['quests.combat']={results:[{questId:'quest-1',status:'progress verified',before:0,current:2}]};d.profile.questCombat[0].current=2;window.renderData(d);});
  assert.equal(await page.locator('#campaignclear').isDisabled(),true);assert.match(await page.locator('#campaignclearstatus').innerText(),/server confirmed 3\/3/);assert.equal(await page.locator('#realcombatrun').isDisabled(),true);assert.match(await page.locator('#realcombatresult').innerText(),/confirmed quest progress: 0 → 2/);
  await page.evaluate(()=>window.renderData({...window.fixture,allAccounts:true}));assert.equal(await page.locator('#campaignclear').isDisabled(),true);assert.equal(await page.locator('#realcombatrun').isDisabled(),true);
  assert.deepEqual(errors,[]);
 }finally{await browser?.close();await server.close();}
});
