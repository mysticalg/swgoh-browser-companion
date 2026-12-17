// Serial, loopback-only contract verification; no application/helper server.
import assert from 'node:assert/strict';
import { chromium } from '@playwright/test';
import { startServer, routes } from '../manual-battle/test-server.mjs';
import { mkdir } from 'node:fs/promises';
const server=await startServer();let browser;
try {
  browser=await chromium.launch({channel:process.env.MANUAL_BATTLE_BROWSER_CHANNEL || 'msedge'});
  const page=await browser.newPage({viewport:{width:1100,height:900}});
  const origin=`http://127.0.0.1:${server.address().port}`;
  const errors=[],unexpected=[],mutations=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',route=>{
    const request=route.request(),url=new URL(request.url());
    if(request.method()!=='GET')mutations.push(request.method()+' '+url.href);
    if(url.origin!==origin || !routes.has(url.pathname)){unexpected.push(url.href);return route.abort();}
    return route.continue();
  });
  const navigate=(query='')=>page.goto(`${origin}/tests/fixtures/manual-battle-entry.html${query}`);
  const open=()=>page.getByRole('button',{name:'Manual single-player battles',exact:true}).click();
  await navigate();
  await page.getByRole('button',{name:'Existing automatic fixture action'}).click();
  await open();await page.getByRole('combobox',{name:'Real mission',exact:true}).waitFor();
  assert.equal(await page.locator('canvas').count(),0);
  assert.equal(await page.getByRole('combobox',{name:'Real mission',exact:true}).locator('option').count(),27);
  await page.getByRole('combobox',{name:'Campaign filter'}).selectOption('C01H');
  assert.equal(await page.getByRole('combobox',{name:'Real mission',exact:true}).locator('option').count(),7);
  await page.getByRole('combobox',{name:'Real mission',exact:true}).selectOption('C01H:M01:N01:4:Mi04');
  await page.getByText('Native encounter IDs: 1, 2.',{exact:false}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Native campaign combat unavailable'}).isDisabled(),true);
  await page.getByText(/GLREY.*Missing exact model/).waitFor();
  assert.equal(await page.getByText(/ANAKINKNIGHT.*Exact local model identity/).count(),1);
  await mkdir('work/manual-battle-roster/regression/legacy-entry',{recursive:true});
  await page.screenshot({path:'work/manual-battle-roster/regression/legacy-entry/catalogue.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await page.screenshot({path:'work/manual-battle-roster/regression/legacy-entry/mobile.png',fullPage:true});
  await page.setViewportSize({width:1100,height:900});
  await page.getByRole('searchbox',{name:'Search missions'}).fill('not-a-native-mission');
  await page.getByText('No matching missions.',{exact:false}).waitFor();
  assert.equal(await page.getByRole('combobox',{name:'Real mission',exact:true}).count(),0);
  await page.getByRole('searchbox',{name:'Search missions'}).fill('');
  await page.getByRole('combobox',{name:'Campaign filter'}).selectOption('C01L');
  await page.getByRole('combobox',{name:'Difficulty filter'}).selectOption('5');
  assert.equal(await page.getByRole('combobox',{name:'Real mission',exact:true}).locator('option').count(),4);
  await page.getByRole('combobox',{name:'Real mission',exact:true}).selectOption('C01L:M01:N01:5:Mi06');
  await page.getByRole('button',{name:'Start practice',exact:true}).click();
  await page.waitForFunction(()=>window.entry.diagnostics()?.units===4);
  // Same exported owner entry drives real existing practice; selected native
  // node is never relabelled as the played preset.
  assert.equal(await page.evaluate(()=>window.entry.snapshot().mission),0);
  await page.screenshot({path:'work/manual-battle-roster/regression/legacy-entry/play.png',fullPage:true});
  for(let step=0;step<150;step++){
    const s=await page.evaluate(()=>window.entry.snapshot());
    if(s.phase==='result'){assert.equal(s.result,'victory');break;}
    if(s.phase==='enemy')await page.getByRole('button',{name:'Resolve enemy turn',exact:true}).click();
    else await page.getByRole('button',{name:s.actor.cooldown===0?'Special attack (cooldown 0)':'Basic attack',exact:true}).click();
    if(step===149)assert.fail('Practice turn bound exceeded');
  }
  await page.getByRole('button',{name:'Return to missions',exact:true}).click();
  assert.equal(await page.locator('canvas').count(),0);
  assert.equal(await page.evaluate(()=>window.entry.diagnostics().disposed),true);
  assert.equal(await page.getByRole('combobox',{name:'Real mission',exact:true}).inputValue(),'C01L:M01:N01:5:Mi06');
  await page.getByRole('button',{name:'Return to owner',exact:true}).click();
  assert.deepEqual(await page.evaluate(()=>window.ownerState),{mode:'automatic',automaticActions:1,entries:1,returns:1});
  await page.getByRole('button',{name:'Existing automatic fixture action'}).click();
  assert.equal(await page.evaluate(()=>window.ownerState.automaticActions),2);
  await open();await page.getByRole('button',{name:'Start practice',exact:true}).click();
  await page.waitForFunction(()=>window.entry.diagnostics()?.units===4);
  await page.evaluate(()=>{window.entry.close();window.entry.close();});
  assert.equal(await page.locator('canvas').count(),0);
  assert.equal(await page.evaluate(()=>window.ownerState.returns),2);
  await page.evaluate(()=>{window.entry.dispose();window.entry.dispose();});
  assert.equal(await page.locator('#entries').textContent(),'');assert.equal(await page.locator('#battle').textContent(),'');

  // Missing catalogue: visible error, no invented missions, practice usable.
  await page.route('**/assets/manual-battle/campaign-catalogue.json',route=>route.fulfill({status:404,body:'missing'}));
  await navigate('?no-squad');await open();
  await page.getByText(/Campaign data unavailable:.*404/).waitFor();
  assert.equal(await page.getByRole('combobox',{name:'Real mission',exact:true}).count(),0);
  await page.getByText('No confirmed owned squad supplied.',{exact:false}).waitFor();
  await page.screenshot({path:'work/manual-battle-roster/regression/legacy-entry/missing.png',fullPage:true});
  await page.getByRole('button',{name:'Start practice',exact:true}).click();
  await page.getByRole('button',{name:'Retreat practice',exact:true}).click();
  await page.getByRole('button',{name:'Return to owner',exact:true}).click();
  await page.unroute('**/assets/manual-battle/campaign-catalogue.json');

  // Malformed catalogue is also unavailable, rather than trusting partial rows.
  await page.route('**/assets/manual-battle/campaign-catalogue.json',route=>route.fulfill({status:200,contentType:'application/json',body:'{"schema":1,"missions":[]}'}));
  await navigate();await open();await page.getByText(/Campaign data unavailable:/).waitFor();
  await page.getByText(/ANAKINKNIGHT.*Missing exact model/).waitFor();
  await page.getByRole('button',{name:'Return to owner',exact:true}).click();
  await page.unroute('**/assets/manual-battle/campaign-catalogue.json');
  await navigate('?invalid-squad');await open();await page.getByText('Invalid confirmed-owned-squad contract',{exact:true}).waitFor();
  assert.equal(await page.locator('#battle').textContent(),'');
  assert.equal(await page.getByRole('button',{name:'Existing automatic fixture action'}).isVisible(),true);

  // Abort while loading: no late mount, no leftover owner callbacks/listeners.
  let release;const gate=new Promise(resolve=>release=resolve);let requested;
  const started=new Promise(resolve=>requested=resolve);
  await page.route('**/assets/manual-battle/campaign-catalogue.json',async route=>{requested();await gate;try{await route.continue();}catch{}});
  await navigate();await open();await started;
  await page.evaluate(()=>window.entry.dispose());release();
  await page.waitForTimeout(150);
  assert.equal(await page.locator('#battle').textContent(),'');assert.equal(await page.locator('#entries').textContent(),'');
  assert.deepEqual(await page.evaluate(()=>window.ownerState),{mode:'automatic',automaticActions:0,entries:1,returns:1});
  assert.deepEqual(errors,[]);assert.deepEqual(unexpected,[]);assert.deepEqual(mutations,[]);
  console.log(JSON.stringify({browser:browser.version(),catalogueNodes:27,entryPlayReturnCleanup:true,missingAndMalformedData:true,unconfirmedSquadRejected:true,lateLoadAborted:true,unexpectedRequests:0,nonGetRequests:0}));
} finally {await browser?.close();await new Promise(resolve=>server.close(resolve));}
