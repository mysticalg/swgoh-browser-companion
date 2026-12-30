import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {chromium} from './browser-test-support.js';
import {nativeSimBurstSettings,supportsNativeSimBursts} from '../smart-burst-settings.js';

test('unsupported or running helpers never receive the new Smart payload key',()=>{
  for(const data of [null,{}, {profile:{}}, {profile:{smartNativeBurstVersion:0}},
    {profile:{smartNativeBurstVersion:'1'}}, {busy:true,profile:{smartNativeBurstVersion:1}}]){
    assert.deepEqual(nativeSimBurstSettings(data,'3'),{});
  }
  assert.equal(supportsNativeSimBursts({profile:{smartNativeBurstVersion:1}}),true);
});

test('new future runs default cautiously to one and accept only bounded native target choices',()=>{
  const data={busy:false,profile:{smartNativeBurstVersion:1}};
  for(const value of [undefined,null,'',0,4,true,'2.5','bad']){
    assert.deepEqual(nativeSimBurstSettings(data,value),{nativeSimBurstLimit:1});
  }
  for(const value of ['1','2','3',1,2,3]){
    assert.deepEqual(nativeSimBurstSettings(data,value),{nativeSimBurstLimit:Number(value)});
  }
});

test('rendered Smart control persists, gates old backend, preserves budgets and cannot alter active jobs', {timeout:60000}, async()=>{
  // Browser plugin not available; use the repository's existing Playwright/Edge path.
  // Flow: Smart settings -> choose a future burst limit -> compatible payload,
  // saved choice on reload, and no submission while a job is active.
  const files=new Map(await Promise.all(['smart-ui.js','smart-alt-selection.js','battle-practice-ui.js','mods-ui.js','smart-burst-settings.js','energy-refill-ui.js','energy-display-state.js','settings-persistence.js','account-scope.js','credit-budget-ui.js'].map(async name=>[
    '/'+name,await readFile(new URL('../'+name,import.meta.url))
  ])));
  files.set('/game-icons.js',`export function iconForText(name){const icon=document.createElement('span');icon.className='scoped-reward-icon';icon.title=name;return icon;}`);
  const fixture=`<!doctype html><html><head><meta charset="utf-8"><title>Smart burst settings fixture</title>
    <style>body{margin:16px;font:16px/1.4 Arial;color:#edf4ff;background:#101b2d}#activities{max-width:1080px}label{display:block;margin:9px 0}input,select,button{font:inherit;max-width:100%;box-sizing:border-box}select{background:#182b44;color:white;padding:6px}.inboxnote{max-width:850px;color:#bdcce0}details{padding:10px;border:1px solid #52607a}button{margin:5px}fieldset{margin:12px 0}</style>
    </head><body><main id="activities"></main><div id="shopbudgets"><input data-currency="2" value="300"></div>
    <script type="module">
      window.submitted=[];
      // A previous Smart version saved a manual zero without a mode.
      localStorage.setItem('swgoh-ui-setting-v1:smartupgradecredits','0');
      await import('/settings-persistence.js');
      const {renderSmart}=await import('/smart-ui.js');
      const {renderMods}=await import('/mods-ui.js');
      window.fixture={busy:false,allAccounts:false,profile:{allyCode:'101101101',smartOrderVersion:1,smartNativeBurstVersion:0,legendGoals:[],legendUpgrades:{},objectives:[],questCombat:[],relicFarming:[]},shipmentWatcher:{enabled:false,intervalSeconds:86400}};
      window.renderFixture=options=>{window.fixture={...window.fixture,...options,profile:{...window.fixture.profile,...options?.profile}};const send=(path,payload)=>window.submitted.push({path,payload});renderSmart(window.fixture,send);renderMods(window.fixture,send);};
      window.renderFixture({});window.ready=true;
    </script></body></html>`;
  const unexpected=[];const errors=[];
  const server=createServer((req,res)=>{
    const path=new URL(req.url,'http://127.0.0.1').pathname;
    if(req.method==='GET'&&path==='/'){res.writeHead(200,{'content-type':'text/html'});res.end(fixture);return;}
    if(req.method==='GET'&&path==='/favicon.ico'){res.writeHead(204);res.end();return;}
    // Existing refill controls reference this icon. Its original bytes are not
    // needed to verify this setting; an inline fixture SVG avoids asset traffic.
    if(req.method==='GET'&&path==='/assets/icons/crystals.webp'){
      res.writeHead(200,{'content-type':'image/svg+xml'});res.end('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><path fill="cyan" d="M8 0L16 8 8 16 0 8Z"/></svg>');return;
    }
    if(req.method==='GET'&&files.has(path)){res.writeHead(200,{'content-type':'text/javascript'});res.end(files.get(path));return;}
    unexpected.push(req.method+' '+path);res.writeHead(404);res.end();
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const origin=`http://127.0.0.1:${server.address().port}`;
  let browser;
  try{
    browser=await chromium.launch({channel:process.env.SMART_BURST_BROWSER||'msedge',headless:true,args:['--renderer-process-limit=1']});
    const page=await browser.newPage({viewport:{width:980,height:620}});
    page.on('pageerror',error=>errors.push(String(error)));
    page.on('console',message=>{if(message.type()==='error')errors.push(message.text());});
    await page.route('**/*',route=>{
      const request=route.request();
      if(request.method()!=='GET'||!request.url().startsWith(origin+'/')||request.url().includes('/api/')){
        unexpected.push(request.method()+' '+request.url());return route.abort();
      }
      return route.continue();
    });
    await page.goto(origin);await page.waitForFunction(()=>window.ready);
    await page.evaluate(()=>window.renderFixture({profile:{objectives:[{id:'native-quest',name:'Quest reward',description:'Confirmed quest reward',current:1,target:1,ready:true,rewards:[{name:'Crystals',quantity:5}]}]},actionResults:{'smart.run':{rewards:[{name:'Credits',quantity:25}]}}}));
    assert.equal(await page.locator('.quest-reward .scoped-reward-icon').count(),1);
    assert.equal(await page.locator('.reward-log-row .scoped-reward-icon').count(),1);
    assert.equal(await page.evaluate(()=>Object.hasOwn(window,'iconForText')),false);
    assert.equal(await page.title(),'Smart burst settings fixture');assert.equal(page.url(),origin+'/');
    await page.getByText('Activities and spending settings',{exact:true}).click();
    const control=page.locator('#smartnativeburstlimit');
    assert.equal(await control.inputValue(),'1');assert.equal(await control.isDisabled(),true);
    assert.match(await page.locator('#smartnativeburststatus').innerText(),/updated companion/);
    await page.locator('#smartrun').click();
    assert.equal(await page.evaluate(()=>Object.hasOwn(window.submitted.at(-1).payload.payload,'nativeSimBurstLimit')),false);

    await page.evaluate(()=>window.renderFixture({profile:{smartNativeBurstVersion:1}}));
    assert.equal(await control.isDisabled(),false);
    await control.selectOption('3');
    await page.locator('#smartbudget').fill('750');
    await page.evaluate(()=>window.renderFixture({allAccounts:true}));
    await page.locator('#smartrun').click();
    const payload=await page.evaluate(()=>window.submitted.at(-1).payload.payload);
    assert.equal(payload.nativeSimBurstLimit,3);assert.equal(payload.crystalLimit,750);
    assert.ok(payload.steps.includes('ships'));assert.ok(payload.steps.includes('galacticWar'));
    const optional=page.locator('.smartstep[value="arena"]');
    await optional.evaluate(e=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;});
    await optional.uncheck();await page.locator('#smartrun').click();
    const selected=await page.evaluate(()=>window.submitted.at(-1).payload.payload.steps);
    assert.ok(selected.includes('dailies'));assert.ok(!selected.includes('arena'));assert.ok(selected.includes('galacticWar'));assert.ok(selected.includes('raids'));
    await optional.check();
    assert.deepEqual(payload.shopLimits,{'14':'balance','2':300});
    assert.equal(payload.upgradeCreditLimit,0);
    assert.equal(payload.dailyCreditLimit,'balance');
    assert.equal(payload.modOptions.equipBest,true);
    assert.equal(payload.modOptions.sellFiveDot,true);
    assert.equal(payload.modOptions.revealCreditLimit,0);
    assert.equal(await page.locator('#modreview').isDisabled(),true);
    await page.evaluate(()=>window.renderFixture({allAccounts:false,profile:{
      modStorage:{stored:500,capacity:500,mailbox:71,canEquipBest:90,unrevealed:483}
    }}));
    await page.locator('#smartmodpolicy > summary').click();
    assert.match(await page.locator('#smartmodstatus').innerText(),/500\/500 stored.*71 in mail.*90 matching empty slots/);
    await page.locator('#smartautoupgrades').check();
    assert.equal(await page.locator('#smartmodcredits').inputValue(),'1000000');
    await page.locator('#modcontrols details > summary').first().click();
    await page.locator('#modspeed').fill('12');
    await page.locator('#smartrun').click();
    const modSettings=await page.evaluate(()=>window.submitted.at(-1).payload.payload.modOptions);
    assert.equal(modSettings.qualityRules.minSpeed,12);
    assert.equal(modSettings.revealCreditLimit,1_000_000);
    await page.locator('#smartmodcredits').fill('650000');
    await page.locator('#smartmodsell').uncheck();
    await page.locator('#modreview').click();
    const manual=await page.evaluate(()=>window.submitted.at(-1));
    assert.equal(manual.path,'/api/accounts/action');assert.equal(manual.payload.allyCode,'101101101');
    assert.equal(manual.payload.path,'/api/action/mods.preview');
    await page.evaluate(()=>window.renderFixture({actionResults:{'mods.preview':{
     token:'fixture',expiresAt:Date.now()/1000+300,mods:[{id:'fixture',status:'candidate',set:'Speed',slot:'Triangle',dots:5,level:12,tier:1,
      primary:{name:'Health',value:10},secondary:[],speed:0,reasons:['Test'],sellCredits:100}],candidateCount:1,note:'Preview'
    }}}));
    await page.locator('#modselect').click();await page.locator('#modconfirm').check();
    assert.equal(await page.locator('#modsell').isDisabled(),false);
    await page.evaluate(()=>window.renderFixture({actionResults:{},viewAccountCode:'202202202'}));
    assert.equal(await page.locator('#modconfirm').isChecked(),false);
    assert.equal(await page.locator('#modsell').isDisabled(),true);
    assert.equal(await page.locator('#modlist details').count(),0);
    await page.evaluate(()=>window.renderFixture({viewAccountCode:'101101101',allAccounts:true}));
    await page.getByLabel('smartdailycredits spending mode').selectOption('limit');
    await page.locator('#smartdailycredits').fill('0');
    await page.locator('#smartupgradecredits').fill('250');
    await page.locator('#completeallquests').click();
    const questPayload=await page.evaluate(()=>window.submitted.at(-1).payload.payload);
    assert.equal(questPayload.dailyCreditLimit,0);
    assert.equal(questPayload.creditLimit,250);
    await page.evaluate(()=>window.renderFixture({actionResults:{
      'smart.run':{completedWithErrors:true,skippedTasks:['Ships'],warnings:['Ships unavailable'],questSummary:{verified:true,remaining:13,ready:0}},
      'quests.complete':{complete:false,remaining:[{},{}]}
    }}));
    assert.match(await page.locator('#smartstatus').innerText(),/warnings.*13 quests left.*Ships unavailable/);
    assert.match(await page.locator('#questcompletestatus').innerText(),/2 remaining/);
    await page.evaluate(()=>window.renderFixture({actionResults:{
      'smart.run':{dailyIncomplete:true,finalDailyProof:{verified:false},questSummary:{verified:false}},
      'quests.complete':{complete:false,reconciliationNeeded:true}
    }}));
    assert.match(await page.locator('#smartstatus').innerText(),/Daily progress unverified.*Quest progress unverified/);
    assert.match(await page.locator('#questcompletestatus').innerText(),/Stopped for review/);
    assert.equal(await page.evaluate(()=>localStorage.getItem('swgoh-ui-setting-v1:smartnativeburstlimit')),'3');

    await page.evaluate(()=>window.renderFixture({allAccounts:true,actionResults:{},
      multiRun:{path:'/api/action/smart.run',running:false,accounts:[
        {name:'First',ok:true},{name:'Second',ok:false,completedWithErrors:true}
      ]}}));
    assert.match(await page.locator('#smartstatus').innerText(),/1 of 2 accounts need attention.*Second/);
    const before=await page.evaluate(()=>window.submitted.length);
    await page.evaluate(()=>{window.renderFixture({busy:true});document.querySelector('#smartrun').onclick();});
    assert.equal(await control.isDisabled(),true);
    assert.equal(await page.evaluate(()=>window.submitted.length),before);

    await page.reload();await page.waitForFunction(()=>window.ready);
    assert.equal(await page.locator('#smartmodcredits').inputValue(),'650000');
    assert.equal(await page.locator('#smartmodsell').isChecked(),false);
    assert.equal(await page.locator('#modconfirm').isChecked(),false);
    assert.equal(await page.locator('#smartupgradecredits').inputValue(),'250');
    assert.equal(await page.locator('#smartdailycredits').inputValue(),'0');
    assert.equal(await page.getByLabel('smartdailycredits spending mode').inputValue(),'limit');
    await page.getByText('Activities and spending settings',{exact:true}).click();
    assert.equal(await control.inputValue(),'3');assert.equal(await control.isDisabled(),true);
    await page.locator('#smartrun').click();
    assert.equal(await page.evaluate(()=>Object.hasOwn(window.submitted.at(-1).payload.payload,'nativeSimBurstLimit')),false);
    await page.evaluate(()=>window.renderFixture({profile:{smartNativeBurstVersion:1}}));
    await control.scrollIntoViewIfNeeded();
    assert.equal(await page.locator('vite-error-overlay').count(),0);
    for(const [name,width,height] of [['desktop',980,620],['mobile',390,844]]){
      await page.setViewportSize({width,height});await control.scrollIntoViewIfNeeded();
      const bounds=await control.boundingBox();assert.ok(bounds&&bounds.x>=0&&bounds.x+bounds.width<=width);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
      await page.screenshot({path:join(tmpdir(),`swgoh-smart-burst-ui-${name}.png`)});
    }
    assert.deepEqual(errors,[]);assert.deepEqual(unexpected,[]);
  }finally{
    await browser?.close();await new Promise(resolve=>server.close(resolve));
  }
});
