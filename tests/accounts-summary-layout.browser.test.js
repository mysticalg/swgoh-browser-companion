import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';

const SOURCE=fileURLToPath(new URL('../',import.meta.url));
const OUTPUT=process.env.SWGOH_SUMMARY_LAYOUT_OUTPUT||(process.platform==='win32'
  ?'E:/codex/2026-12-26/had-some-failures-today-with-smart/work/alts-summary-layout'
  :path.join(os.tmpdir(),'swgoh-alts-summary-layout'));
const KEY='swgoh:accounts-summary-layout:v1';
const LOG_HEIGHT_KEY='swgoh:accounts-summary-log-height:v1';
const code=index=>String(100000000+index);
const currencyTypes=[1,2,4,10,11,12,14,15,16,17,19,32,33,34,38,39,40,42,43,44,45,48,49,50,51];

function profile(index){
  const now=1800000000;
  return {
    name:`Fixture Player ${String(index).padStart(2,'0')}${index%7===0?' with a deliberately long native account name':''}`,
    allyCode:code(index),level:85,highestGalacticPower:1234567+index,serverTime:now,syncedAt:now,
    roster:[{definition:'BOBAFETT',level:85,stars:7,gear:7,relic:0,skills:[],mods:[]}],rosterCount:1,
    currencies:currencyTypes.map((type,at)=>({type,quantity:at===0?1234567890+index:10000+index*at})),
    energy:[1,3,5,6,7].map(type=>({type,current:120+index,maximum:144})),
    inbox:[],freeClaims:[],dailies:[],objectives:[],questCombat:[],legendGoals:[],legendUpgrades:{},
    inventoryItems:[],relicFarming:[],guild:'',connection:'native-client-session',sessionSaved:true,
    dailyReset:{nextResetAt:now+86400,checkedAt:now,secondsUntilReset:86400},
    unlocks:{units:[],count:0,costs:[]},bronzium:{cards:0,balance:0,remainder:0,available:false},
    smartOrderVersion:1,smartNativeBurstVersion:1,
  };
}

function status(count){
  const rows=Array.from({length:count},(_,at)=>profile(at+1));
  return {nonce:'offline-layout-fixture',busy:false,connected:true,accountScopedActions:true,
    profile:rows[0],savedAccounts:rows.map(row=>({allyCode:row.allyCode,name:row.name,
      alias:`fixture-${row.allyCode}@example.test`})),
    accountBalances:{accounts:rows,running:false,completed:count,total:count},
    multiRun:{running:false,accounts:rows.map((row,at)=>({allyCode:row.allyCode,name:row.name,ok:at%9!==0,
      current:at%9===0?'Daily objectives remain while a free attempt resets':'Finished',
      ...(at%9===0?{error:'A deliberately long saved task warning must wrap completely within the card and remain readable without a separate scrollbar.'}:{}),crystalsSpent:0}))},
    operationLog:[],shipmentWatcher:{enabled:false,intervalSeconds:86400},
    liveControls:{supported:false,commands:[]},actionResults:{},
  };
}

test('summary settings normalize invalid storage without accepting unbounded column counts',async()=>{
  const {normalizeSummaryLayout,SUMMARY_LAYOUT_STORAGE_KEY}=await import('../accounts-dashboard.js');
  assert.equal(SUMMARY_LAYOUT_STORAGE_KEY,KEY);
  const defaults={layout:'grid',columns:'auto',density:'compact',resources:'essentials',log:'bottom'};
  assert.deepEqual(normalizeSummaryLayout(null),defaults);
  assert.deepEqual(normalizeSummaryLayout({layout:'tiles',columns:'400',density:'tiny',resources:'hidden',log:'float'}),defaults);
  assert.deepEqual(normalizeSummaryLayout({layout:'list',columns:'6',density:'comfortable',resources:'all',log:'side',extra:true}),
    {layout:'list',columns:'6',density:'comfortable',resources:'all',log:'side'});
  for(const columns of ['2','3','4','5','6','auto'])assert.equal(normalizeSummaryLayout({columns}).columns,columns);
});

test('saved live-output height accepts bounded numeric pixels and rejects malformed storage',async()=>{
  const {normalizeDashboardLogHeight,DASHBOARD_LOG_HEIGHT_STORAGE_KEY}=await import('../accounts-dashboard.js');
  assert.equal(DASHBOARD_LOG_HEIGHT_STORAGE_KEY,LOG_HEIGHT_KEY);
  for(const value of [null,undefined,false,true,0,-1,'320',{},[],NaN,Infinity])
    assert.equal(normalizeDashboardLogHeight(value),null,JSON.stringify(value));
  assert.equal(normalizeDashboardLogHeight(50),100);
  assert.equal(normalizeDashboardLogHeight(320.4),320);
  assert.equal(normalizeDashboardLogHeight(9000),1200);
});

test('real summary renderer supports 20–40 alts, saved layout controls and one summary scroll surface',
  {timeout:180000},async()=>{
  await fs.mkdir(OUTPUT,{recursive:true});
  const work=await fs.mkdtemp(path.join(OUTPUT,'browser-'));
  const input=path.join(work,'index.html'),outDir=path.join(work,'build');
  const html=(await fs.readFile(path.join(SOURCE,'index.html'),'utf8'))
    .replace('id="runallaccounts" type="checkbox"','id="runallaccounts" type="checkbox" checked')
    .replace('<script type="module" src="./main.js"></script>','<script type="module" src="/entry.js"></script>');
  assert.ok(html.includes('src="/entry.js"'),'Fixture must replace the native scene entry point');
  await fs.writeFile(input,html);
  await fs.writeFile(path.join(work,'entry.js'),`
    import '/companion/multi-account.css';import '/companion/style.css';import '/companion/roster.css';
    import '/companion/statistics.css';import '/companion/inbox.css';import '/companion/cantina-menu-layout.css';
    import '/companion/portrait-reward-gains.css';import '/companion/account-roster.js';
    import '/companion/accounts-dashboard.css';import '/companion/native-ui-fonts.css';import '/companion/companion-brand.css';
    import {mountAccountsDashboard} from '/companion/accounts-dashboard.js';
    window.remountDashboard=()=>{window.dashboard?.destroy();window.dashboard=mountAccountsDashboard({dialog:document.querySelector('#accountdialog')});};
    remountDashboard();document.querySelector('#accountdialog').showModal();
    window.fixtureReady=true;
  `);
  await build({configFile:false,root:work,publicDir:false,base:'/',logLevel:'error',
    plugins:[{name:'summary-fixture-source',resolveId(id){
      if(id.startsWith('/companion/'))return path.join(SOURCE,id.slice('/companion/'.length)).replaceAll('\\','/');
    }}],build:{outDir,emptyOutDir:false,rollupOptions:{input}}});
  const server=await preview({configFile:false,root:work,logLevel:'error',build:{outDir},
    preview:{host:'127.0.0.1',port:0}});
  const origin='http://127.0.0.1:'+server.httpServer.address().port;
  const built=await fs.readFile(path.join(outDir,'index.html'),'utf8');
  let cached=status(20),browser,page;
  const errors=[],writes=[],unexpected=[],apiReads=[],geometry=[],logResize=[];
  try{
    browser=await chromium.launch({channel:process.env.DASHBOARD_BROWSER_CHANNEL||'msedge',headless:true,
      args:['--renderer-process-limit=1','--disable-dev-shm-usage']});
    page=await browser.newPage({viewport:{width:1280,height:800},reducedMotion:'reduce'});
    page.on('pageerror',error=>errors.push(String(error)));
    page.on('console',entry=>{if(entry.type()==='error')errors.push(entry.text());});
    await page.route('**/*',async route=>{
      const request=route.request(),url=new URL(request.url());
      if(url.origin!=='http://127.0.0.1:5185'&&url.origin!==origin){unexpected.push(url.href);return route.abort();}
      if(url.pathname.startsWith('/api/')){
        if(request.method()!=='GET'){
          writes.push({path:url.pathname,payload:request.postDataJSON()});
          if(url.pathname==='/api/accounts/selected')return route.fulfill({status:202,json:{running:true}});
          unexpected.push(request.method()+' '+url.pathname);return route.abort();
        }
        apiReads.push(url.pathname);
        if(url.pathname==='/api/status')return route.fulfill({json:cached});
        if(url.pathname==='/api/accounts/inspect'){
          const row=cached.accountBalances.accounts.find(row=>row.allyCode===url.searchParams.get('allyCode'));
          return route.fulfill({json:{profile:{...row,inspectionCached:false}}});
        }
        unexpected.push(url.pathname);return route.fulfill({status:404,json:{error:'Unmocked fixture endpoint'}});
      }
      if(request.method()!=='GET'){unexpected.push(request.method()+' '+url.pathname);return route.abort();}
      if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:built});
      if(url.pathname==='/favicon.ico')return route.fulfill({status:204,body:''});
      // Build-emitted JS/CSS/media are served from the isolated build. Native
      // root-relative portrait/icon images retain their real local asset files.
      const asset=path.resolve(SOURCE,'.'+url.pathname);
      if(url.pathname.startsWith('/assets/')&&asset.startsWith(path.resolve(SOURCE)+path.sep)){
        try{
          const body=await fs.readFile(asset),ext=path.extname(asset).toLowerCase();
          const contentType={'.webp':'image/webp','.png':'image/png','.jpg':'image/jpeg','.svg':'image/svg+xml',
            '.woff2':'font/woff2','.json':'application/json'}[ext];
          return route.fulfill({body,...(contentType?{contentType}:{})});
        }catch(error){if(error.code!=='ENOENT')throw error;}
      }
      return route.fulfill({response:await route.fetch({url:origin+url.pathname+url.search})});
    });
    await page.goto('http://127.0.0.1:5185/',{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.fixtureReady&&document.querySelectorAll('.altbalancecard').length===20);
    await page.waitForSelector('#accountdialog.simplified');
    await page.evaluate(()=>document.fonts.ready);
    const settings=page.locator('.accounts-summary-settings');
    for(const width of [1280,1920]){
      await page.setViewportSize({width,height:width===1920?1080:800});
      await page.waitForTimeout(80);
      assert.equal(await page.locator('#accountdialog').getAttribute('data-summary-log'),'bottom');
      await page.screenshot({path:path.join(work,`default-compact-key-bottom-${width}.png`)});
    }
    await page.setViewportSize({width:1280,height:800});
    await settings.locator('summary').click();
    await page.screenshot({path:path.join(work,'default-expanded-settings-1280.png')});
    const layout=page.getByLabel('Summary layout',{exact:true});
    const columns=page.getByLabel('Summary columns',{exact:true});
    const density=page.getByLabel('Summary density',{exact:true});
    const balances=page.getByLabel('Summary balances',{exact:true});
    const log=page.getByLabel('Summary log position',{exact:true});
    assert.equal(await layout.inputValue(),'grid');assert.equal(await columns.inputValue(),'auto');
    assert.equal(await density.inputValue(),'compact');assert.equal(await balances.inputValue(),'essentials');
    assert.equal(await log.inputValue(),'bottom');
    assert.equal(await page.locator('.altbalancecard').count(),20);
    assert.ok((await page.locator('.altbalancename').first().textContent()).includes('@example.test'));
    assert.equal(await page.locator('#accountviewpicker').locator('option').evaluateAll(nodes=>nodes.some(n=>n.textContent.includes('@example.test'))),false);
    assert.equal(await page.locator('.altbalanceextra>span').first().isVisible(),false);
    assert.equal(await page.locator('.altbalanceextra .energybalancebutton').count(),100);
    assert.equal(await page.locator('.altbalanceextra .energybalancebutton').first().isVisible(),true);
    await columns.selectOption('6');await density.selectOption('comfortable');await balances.selectOption('all');
    await log.selectOption('side');
    await page.waitForFunction(()=>document.querySelector('#accountdialog').dataset.summaryDensity==='comfortable');
    await settings.locator('summary').click();
    for(const viewport of [{width:980,height:620},{width:1280,height:720},{width:1920,height:1080},
                          {width:760,height:700},{width:390,height:844}]){
      await page.setViewportSize(viewport);await page.waitForTimeout(100);
      const report=await page.evaluate(()=>{
        const dialog=document.querySelector('#accountdialog'),profile=document.querySelector('#accountprofile');
        const rows=document.querySelector('#altbalancerows'),rect=node=>{const r=node.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
        const scroll=node=>({overflow:getComputedStyle(node).overflowY,client:node.clientHeight,scroll:node.scrollHeight});
        return {viewport:{width:innerWidth,height:innerHeight},dialog:{...rect(dialog),...scroll(dialog)},
          document:{width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth},
          profile:{...rect(profile),...scroll(profile)},rows:{...rect(rows),...scroll(rows)},
          requested:dialog.dataset.summaryColumns,effective:Number(dialog.dataset.summaryEffectiveColumns),
          cards:[...rows.querySelectorAll('.altbalancecard')].map(card=>({code:card.dataset.allyCode,...rect(card),
            own:scroll(card),body:scroll(card.querySelector('.altbalancecardbody')),
            footerCount:card.querySelectorAll('.altbalancecardfooter').length,
            inspectCount:card.querySelectorAll('.altinspect').length,
            values:card.querySelectorAll('.altbalancemoney .balancevalue').length})),
          toolbar:[...dialog.querySelectorAll('.accounts-dashboard-header-actions button,.accounts-dashboard-tabs button')]
            .filter(node=>node.checkVisibility()).map(node=>({...rect(node),label:node.textContent})),
        };
      });
      geometry.push(report);
      const diagnostic=JSON.stringify({...report,cards:report.cards.slice(0,2)});
      assert.equal(report.document.width,report.document.scroll,diagnostic);
      assert.ok(report.dialog.scroll<=report.dialog.client+1,diagnostic);
      assert.equal(report.profile.overflow,'auto',diagnostic);
      assert.ok(report.profile.scroll>report.profile.client,diagnostic);
      assert.equal(report.rows.overflow,'visible',diagnostic);
      assert.equal(report.requested,'6');assert.ok(report.effective>=1&&report.effective<=6,diagnostic);
      if(viewport.width<=650)assert.equal(report.effective,1,diagnostic);
      for(const card of report.cards){
        assert.equal(card.own.overflow,'visible',JSON.stringify(card));
        assert.equal(card.body.overflow,'visible',JSON.stringify(card));
        assert.ok(card.body.scroll<=card.body.client+1,JSON.stringify(card));
        assert.equal(card.footerCount,1);assert.equal(card.inspectCount,1);assert.equal(card.values,3);
        assert.ok(card.right<=report.profile.right+1&&card.x>=report.profile.x-1,JSON.stringify(card));
      }
      for(const button of report.toolbar)assert.ok(button.x>=report.dialog.x-1&&button.right<=report.dialog.right+1,
        JSON.stringify({viewport,button,dialog:report.dialog}));
      await page.screenshot({path:path.join(work,`grid-${viewport.width}x${viewport.height}.png`)});
    }
    // The inspected/foreground profile is independent of the account that owns
    // a current individual job. Older batch history must not mask that owner.
    cached.busy=true;
    cached.profile.name='Mol Eliza';cached.savedAccounts[0].name='Mol Eliza';
    cached.savedAccounts[1].name='Shahnit Sleemo';cached.accountBalances.accounts[1].name='Shahnit Sleemo';
    cached.operationProgress={running:true,current:'Complete 100 Bounty Hunter Contracts',percent:99,
      stage:{completed:99,total:100}};
    cached.accountRuns={[code(2)]:{running:true,path:'/api/action/quests.combat',accounts:[{
      allyCode:code(2),name:'Shahnit Sleemo',current:'Complete 100 Bounty Hunter Contracts',
      progress:{stage:{completed:1,total:4}}}]}};
    await page.evaluate(()=>document.querySelector('#account').onclick());
    const shahState=page.locator(`.altbalancecard[data-ally-code="${code(2)}"] .altaccountstate`);
    const molState=page.locator(`.altbalancecard[data-ally-code="${code(1)}"] .altaccountstate`);
    await page.waitForFunction(value=>document.querySelector(`.altbalancecard[data-ally-code="${value}"] .altaccountstate`)?.textContent.includes('Complete 100 Bounty Hunter Contracts'),code(2));
    assert.equal(await shahState.evaluate(node=>node.classList.contains('running')),true);
    assert.ok((await shahState.textContent()).includes('25%'));
    assert.ok(!(await molState.textContent()).includes('Bounty Hunter Contracts'));
    cached.accountRuns[code(3)]={running:true,path:'/api/action/smart.run',accounts:[{
      allyCode:code(3),current:'Farm Cantina modules',progress:{stage:{completed:3,total:4}}}]};
    await page.evaluate(()=>document.querySelector('#account').onclick());
    const otherState=page.locator(`.altbalancecard[data-ally-code="${code(3)}"] .altaccountstate`);
    await page.waitForFunction(value=>document.querySelector(`.altbalancecard[data-ally-code="${value}"] .altaccountstate`)?.textContent.includes('Farm Cantina modules'),code(3));
    assert.ok((await otherState.textContent()).includes('75%'));
    assert.ok((await shahState.textContent()).includes('25%'));
    assert.ok(!(await molState.textContent()).includes('Farm Cantina modules'));
    cached.accountRuns={[code(2)]:{running:true,accounts:[{allyCode:code(3),current:'Complete 100 Bounty Hunter Contracts'}]}};
    cached.multiRun={running:false,accounts:[]};
    await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForFunction(()=>[...document.querySelectorAll('.altbalancecard .altaccountstate')]
      .every(node=>!node.textContent.includes('Bounty Hunter Contracts')));
    assert.equal(await molState.count(),0);
    cached=status(20);await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForFunction(()=>document.querySelector('#accountlink')?.disabled===false);
    await page.setViewportSize({width:1280,height:800});
    await settings.locator('summary').click();
    await layout.selectOption('list');assert.equal(await columns.isDisabled(),true);
    await page.waitForFunction(()=>document.querySelector('#accountdialog').dataset.summaryEffectiveColumns==='1');
    await density.selectOption('compact');
    const stored=await page.evaluate(key=>JSON.parse(localStorage.getItem(key)),KEY);
    assert.deepEqual(stored,{layout:'list',columns:'6',density:'compact',resources:'all',log:'side'});
    assert.equal(writes.length,0,'Layout controls must never submit an account operation');
    await settings.locator('summary').click();
    await page.screenshot({path:path.join(work,'list-compact-all-1280.png')});
    const nativeControls=await page.evaluate(()=>{
      const ids=['accountlink','accountrefresh','altbalancesrefresh','accountclose'];
      const controls=Object.fromEntries(ids.map(id=>[id,document.getElementById(id)]));
      remountDashboard();
      return ids.map(id=>({id,same:document.getElementById(id)===controls[id],
        connected:controls[id]?.isConnected,handler:typeof controls[id]?.onclick}));
    });
    assert.ok(nativeControls.every(control=>control.same&&control.connected&&control.handler==='function'),
      JSON.stringify(nativeControls));
    assert.equal(await page.getByLabel('Summary layout',{exact:true}).inputValue(),'list');
    assert.equal(await page.locator('.accounts-summary-settings').count(),1);
    await page.reload({waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>document.querySelectorAll('.altbalancecard').length===20);
    assert.equal(await page.getByLabel('Summary layout',{exact:true}).inputValue(),'list');
    assert.equal(await page.getByLabel('Summary columns',{exact:true}).inputValue(),'6');
    assert.equal(await page.getByLabel('Summary density',{exact:true}).inputValue(),'compact');
    assert.equal(await page.getByLabel('Summary balances',{exact:true}).inputValue(),'all');
    assert.equal(await page.getByLabel('Summary log position',{exact:true}).inputValue(),'side');
    cached=status(40);await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForFunction(()=>document.querySelectorAll('.altbalancecard').length===40);
    assert.equal(await page.locator('.altbalancecard').evaluateAll(nodes=>new Set(nodes.map(node=>node.dataset.allyCode)).size),40);
    assert.equal(await page.locator('.accounts-summary-settings').count(),1);
    const last=page.locator(`.altbalancecard[data-ally-code="${code(40)}"]`);
    await last.locator('.altinspect').click();
    await page.waitForFunction(value=>document.querySelector('#accountviewpicker')?.value===value,code(40));
    assert.equal(await page.locator('#accountdialog').evaluate(node=>node.classList.contains('allaccounts')),false);
    assert.ok((await page.locator('#accountname').textContent()).includes('Fixture Player 40'));
    assert.ok(!(await page.locator('#accountname').textContent()).includes('@example.test'));
    await page.getByRole('button',{name:'All alts summary',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('#accountdialog').classList.contains('allaccounts'));
    await page.locator('.accounts-dashboard-primary').getByRole('button',{name:'Smart complete',exact:true}).click();
    const mode=page.getByLabel('Smart Complete accounts',{exact:true});
    await mode.selectOption('selected');
    await page.locator(`#smartaltselection input[value="${code(2)}"]`).check();
    await page.locator(`#smartaltselection input[value="${code(40)}"]`).check();
    await page.getByRole('button',{name:'Overview',exact:true}).click();
    await page.locator('.accounts-summary-settings summary').click();
    await page.getByLabel('Summary layout',{exact:true}).selectOption('grid');
    await page.getByLabel('Summary columns',{exact:true}).selectOption('2');
    await page.locator('.accounts-dashboard-primary').getByRole('button',{name:'Smart complete',exact:true}).click();
    assert.equal(await mode.inputValue(),'selected');
    assert.deepEqual(await page.locator('#smartaltselection input:checked').evaluateAll(nodes=>nodes.map(node=>node.value)),[code(2),code(40)]);
    await page.locator('#smartrun').click();
    await page.waitForFunction(()=>document.querySelector('#smartrun')!==null);
    assert.equal(writes.length,1,JSON.stringify(writes));
    assert.equal(writes[0].path,'/api/accounts/selected');
    assert.deepEqual(writes[0].payload.allyCodes,[code(2),code(40)]);
    assert.equal(writes[0].payload.path,'/api/action/smart.run');
    cached=status(23);await page.getByRole('button',{name:'Overview',exact:true}).click();
    await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForFunction(()=>document.querySelectorAll('.altbalancecard').length===23);
    assert.equal(await page.locator(`.altbalancecard[data-ally-code="${code(40)}"]`).count(),0);
    assert.equal(await page.locator('.accounts-summary-settings').count(),1);
    // The log uses its own grid divider, rather than the native fixed-dock
    // viewport math. None of these preferences may dispatch an account job.
    cached.operationLog=Array.from({length:120},(_,at)=>({id:1000+at,time:Date.now()/1000,
      accountCode:code(2),accountName:'Fixture Player 02',category:'Rewards',level:'success',
      message:`Offline layout reward line ${at+1}`}));
    await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForFunction(()=>document.querySelectorAll('#operationentries .operationline').length>=30);
    const settingsNow=page.locator('.accounts-summary-settings');
    const showSettings=async()=>{if(!(await settingsNow.evaluate(node=>node.open)))await settingsNow.locator('summary').click();};
    const hideSettings=async()=>{if(await settingsNow.evaluate(node=>node.open))await settingsNow.locator('summary').click();};
    const writeCount=writes.length;
    await page.setViewportSize({width:1280,height:800});
    await showSettings();await page.getByLabel('Summary log position',{exact:true}).selectOption('bottom');
    const pixels=page.getByLabel('Log height pixels',{exact:true});
    const separator=page.locator('.accounts-dashboard-log-resize');
    assert.equal(await separator.getAttribute('role'),'separator');
    assert.equal(await separator.getAttribute('aria-label'),'Resize live output log');
    assert.equal(await separator.getAttribute('aria-orientation'),'horizontal');
    assert.equal(await separator.count(),1);assert.equal(await separator.isVisible(),true);
    await pixels.fill('320');
    // Keep a real edit focused across a changed native status sample and the
    // one-second log/progress timer. Calling the existing opener does not move
    // keyboard focus, unlike clicking another control and committing early.
    cached.accountBalances.accounts[4].logDraftRevision=1;
    cached.accountBalances.accounts[4].currencies[0].quantity+=123;
    cached.profile.serverTime+=2;
    cached.operationProgress={running:false,current:'Saved layout fixture refresh',requests:17};
    await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForFunction(value=>document.querySelector(`.altbalancecard[data-ally-code="${value}"]`)
      ?.dataset.renderKey?.includes('"logDraftRevision":1'),code(5));
    await page.waitForTimeout(1150);
    assert.equal(await pixels.evaluate(node=>node===document.activeElement),true);
    assert.equal(await pixels.inputValue(),'320','A background status/timer refresh must preserve the focused draft');
    assert.equal(await page.evaluate(key=>localStorage.getItem(key),LOG_HEIGHT_KEY),null,
      'Typing a draft must not save an uncommitted height');
    logResize.push({label:'focused-draft-after-native-status-and-timer',draft:await pixels.inputValue(),focused:true});
    await pixels.press('Tab');await hideSettings();
    const readLogSize=async label=>{
      const value=await page.evaluate(()=>{
        const box=node=>{const r=node.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,height:r.height};};
        const dialog=document.querySelector('#accountdialog'),profile=document.querySelector('#accountprofile'),
          footer=document.querySelector('.accounts-dashboard-footer'),handle=document.querySelector('.accounts-dashboard-log-resize'),
          entries=document.querySelector('#operationentries');
        return {viewport:{width:innerWidth,height:innerHeight},dialog:{...box(dialog),client:dialog.clientHeight,scroll:dialog.scrollHeight},
          profile:{...box(profile),overflow:getComputedStyle(profile).overflowY},footer:box(footer),
          min:Number(handle.getAttribute('aria-valuemin')),max:Number(handle.getAttribute('aria-valuemax')),
          now:Number(handle.getAttribute('aria-valuenow')),
          entries:{overflow:getComputedStyle(entries).overflowY,client:entries.clientHeight,scroll:entries.scrollHeight},
          document:{client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth},
          nested:[...document.querySelectorAll('.altbalancecardbody')].some(node=>getComputedStyle(node).overflowY!=='visible')};
      });
      logResize.push({label,...value});return value;
    };
    await page.waitForFunction(()=>JSON.parse(localStorage.getItem('swgoh:accounts-summary-log-height:v1'))===320);
    const initialLog=await readLogSize('number-320');
    assert.ok(Math.abs(initialLog.footer.height-320)<=2,JSON.stringify(initialLog));
    const handleBox=await separator.boundingBox();
    await page.mouse.move(handleBox.x+handleBox.width/2,handleBox.y+handleBox.height/2);
    await page.mouse.down();await page.mouse.move(handleBox.x+handleBox.width/2,handleBox.y+handleBox.height/2-60,{steps:6});await page.mouse.up();
    const dragged=await readLogSize('pointer-grow');
    assert.ok(dragged.footer.height>=initialLog.footer.height+40,JSON.stringify({initialLog,dragged}));
    const draggedStored=await page.evaluate(key=>JSON.parse(localStorage.getItem(key)),LOG_HEIGHT_KEY);
    assert.ok(Math.abs(dragged.footer.height-draggedStored)<=2,JSON.stringify({dragged,draggedStored}));
    await separator.focus();await separator.press('ArrowDown');
    const down=await readLogSize('keyboard-down');
    assert.ok(Math.abs(down.footer.height-(dragged.footer.height-24))<=2,JSON.stringify({down,dragged}));
    await separator.press('ArrowUp');
    const up=await readLogSize('keyboard-up');
    assert.ok(Math.abs(up.footer.height-dragged.footer.height)<=2,JSON.stringify({up,dragged}));
    await separator.press('Home');const minimum=await readLogSize('keyboard-minimum');
    assert.equal(minimum.now,minimum.min);assert.ok(Math.abs(minimum.footer.height-minimum.min)<=2,JSON.stringify(minimum));
    await separator.press('End');const maximum=await readLogSize('keyboard-maximum');
    assert.equal(maximum.now,maximum.max);assert.ok(maximum.profile.height>=175,JSON.stringify(maximum));
    await showSettings();await pixels.fill('9000');
    await page.evaluate(()=>dashboard.refresh());
    assert.equal(await pixels.inputValue(),'9000','Out-of-bounds text remains an editable draft until commit');
    await pixels.press('Tab');const highCommit=await readLogSize('out-of-bounds-high-commit');
    assert.equal(highCommit.now,highCommit.max);assert.equal(Number(await pixels.inputValue()),highCommit.max);
    await pixels.fill('-10');await pixels.press('Tab');
    const lowCommit=await readLogSize('invalid-negative-commit');
    assert.equal(lowCommit.now,lowCommit.min);assert.equal(Number(await pixels.inputValue()),lowCommit.min);
    await pixels.fill('');await page.evaluate(()=>dashboard.refresh());
    assert.equal(await pixels.inputValue(),'','An empty draft must remain empty until commit');
    await pixels.press('Tab');
    assert.equal(await page.evaluate(key=>localStorage.getItem(key),LOG_HEIGHT_KEY),null);
    assert.ok(Number(await pixels.inputValue())>=lowCommit.min,'An empty committed height restores Auto');
    await pixels.fill('300');await pixels.press('Enter');
    await page.waitForFunction(()=>JSON.parse(localStorage.getItem('swgoh:accounts-summary-log-height:v1'))===300,
      null,{timeout:2000});
    assert.equal(await pixels.evaluate(node=>node===document.activeElement),true);
    const enterCommit=await readLogSize('enter-commit-300');
    assert.ok(Math.abs(enterCommit.footer.height-300)<=2,JSON.stringify(enterCommit));
    await showSettings();await pixels.fill('320');await pixels.press('Tab');await hideSettings();
    const chosen=await readLogSize('chosen-before-collapse');
    await page.locator('#operationtoggle').click();
    await page.waitForFunction(()=>document.querySelector('#operationdock').classList.contains('collapsed'));
    assert.equal(await separator.isVisible(),false);
    const collapsed=await readLogSize('collapsed');assert.ok(collapsed.footer.height<=44,JSON.stringify(collapsed));
    assert.equal(await page.evaluate(key=>JSON.parse(localStorage.getItem(key)),LOG_HEIGHT_KEY),320);
    await page.locator('#operationtoggle').click();
    await page.waitForFunction(()=>!document.querySelector('#operationdock').classList.contains('collapsed'));
    const expanded=await readLogSize('expanded');
    assert.ok(Math.abs(expanded.footer.height-chosen.footer.height)<=2,JSON.stringify({expanded,chosen}));
    for(const viewport of [{width:1920,height:1080},{width:390,height:560},{width:980,height:620}]){
      await page.setViewportSize(viewport);await page.waitForTimeout(100);
      const fitted=await readLogSize(`fitted-${viewport.width}x${viewport.height}`);
      assert.ok(fitted.now>=fitted.min&&fitted.now<=fitted.max,JSON.stringify(fitted));
      assert.ok(fitted.profile.height>=(viewport.width<=650?135:175),JSON.stringify(fitted));
      assert.ok(fitted.footer.bottom<=fitted.dialog.bottom+1,JSON.stringify(fitted));
      assert.ok(fitted.dialog.scroll<=fitted.dialog.client+1,JSON.stringify(fitted));
      assert.equal(fitted.profile.overflow,'auto');assert.equal(fitted.entries.overflow,'auto');
      assert.ok(fitted.entries.scroll>fitted.entries.client);assert.equal(fitted.nested,false);
      assert.equal(fitted.document.client,fitted.document.scroll);
      assert.equal(await page.evaluate(key=>JSON.parse(localStorage.getItem(key)),LOG_HEIGHT_KEY),320,
        'A small viewport may clamp display height without replacing the requested height');
      await page.screenshot({path:path.join(work,`resized-log-${viewport.width}x${viewport.height}.png`)});
    }
    await page.setViewportSize({width:1280,height:800});await page.reload({waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>document.querySelectorAll('.altbalancecard').length===23);
    const restored=await readLogSize('reload-restored');
    assert.ok(Math.abs(restored.footer.height-320)<=2,JSON.stringify(restored));
    assert.equal(await page.evaluate(key=>JSON.parse(localStorage.getItem(key)),LOG_HEIGHT_KEY),320);
    assert.equal(await page.evaluate(()=>localStorage.getItem('swgohOperationDockHeight')),null,
      'Dashboard resizing must not run the old fixed-position dock handler');
    await showSettings();await page.getByRole('button',{name:'Auto height',exact:true}).click();
    assert.equal(await page.evaluate(key=>localStorage.getItem(key),LOG_HEIGHT_KEY),null);
    await pixels.fill('320');await pixels.press('Tab');await hideSettings();
    await separator.dblclick();
    assert.equal(await page.evaluate(key=>localStorage.getItem(key),LOG_HEIGHT_KEY),null);
    assert.equal(writes.length,writeCount,'Log resizing and reset are local preferences, not account actions');
    assert.deepEqual(unexpected,[]);assert.deepEqual(errors,[]);
    await fs.writeFile(path.join(work,'report.json'),JSON.stringify({geometry,logResize,apiReads,writes,errors,unexpected},null,2));
  }catch(error){
    await page?.screenshot({path:path.join(work,'failure.png')}).catch(()=>{});
    const overflow=await page?.evaluate(()=>[...document.querySelectorAll('body *')].filter(node=>{
      const box=node.getBoundingClientRect();return box.width>0&&(box.x<0||box.right>innerWidth+1);
    }).slice(0,30).map(node=>({id:node.id,class:node.className,text:node.textContent.slice(0,100),
      right:node.getBoundingClientRect().right,width:node.getBoundingClientRect().width,
      display:getComputedStyle(node).display,visibility:getComputedStyle(node).visibility}))).catch(()=>[]);
    await fs.writeFile(path.join(work,'failure.json'),JSON.stringify({message:String(error),errors,unexpected,apiReads,writes,geometry,logResize,overflow},null,2));
    console.error('Summary layout fixture artifacts:',work);throw error;
  }finally{
    await browser?.close();server.httpServer.closeAllConnections();await server.close();
  }
});
