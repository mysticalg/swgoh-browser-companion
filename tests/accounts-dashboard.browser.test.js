import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';
import {dashboardTaskTarget} from '../accounts-dashboard.js';

test('dashboard navigation maps existing shortcuts without substituting action endpoints',()=>{
  assert.equal(dashboardTaskTarget(' Smart complete '),'smartcontrols');
  assert.equal(dashboardTaskTarget('Quests'),'questscontrols');
  assert.equal(dashboardTaskTarget('Mods'),'inventorypanel');
  assert.equal(dashboardTaskTarget('Missions'),'campaigncontrols');
  assert.equal(dashboardTaskTarget('Unknown action'),null);
});

test('cached seven-account dashboard uses natural card heights and preserves native workflows', {timeout:180000},async t=>{
  const root=fileURLToPath(new URL('../',import.meta.url));
  const output=new URL('../work/dashboard-qa/',import.meta.url);
  // Cache is private local QA input, never an account operation or committed test fixture.
  let cached;
  try{cached=JSON.parse(await fs.readFile(new URL('../work/post-load-cached-status.json',import.meta.url),'utf8'));}
  catch(error){if(error.code==='ENOENT'){t.skip('Private cached status is required for the full real-renderer browser fixture');return;}throw error;}
  await fs.mkdir(output,{recursive:true});
  cached.nonce='fixture-only';cached.busy=false;
  cached.linkStatus={running:false,ok:true,queued:true,name:'HandoCumriseian',allyCode:'214545447',message:'Linked HandoCumriseian; the current run keeps its fixed queue. This account will join the next run.'};
  cached.operationProgress={running:false,percent:65.9,elapsedSeconds:2640,etaSeconds:1364,requests:810,stage:{completed:13,total:20},path:['Daily objectives']};
  const html=(await fs.readFile(new URL('../index.html',import.meta.url),'utf8'))
    .replaceAll('src="./assets/','src="/assets/')
    .replace('id="runallaccounts" type="checkbox"','id="runallaccounts" type="checkbox" checked')
    .replace('<script type="module" src="./main.js"></script>','<script type="module" src="/work/dashboard-entry.js"></script>');
  await fs.writeFile(new URL('../work/dashboard-fixture.html',import.meta.url),html);
  await fs.writeFile(new URL('../work/dashboard-entry.js',import.meta.url),`
    import '../multi-account.css';import '../style.css';import '../roster.css';import '../statistics.css';import '../inbox.css';
    import '../account-roster.js';import '../native-ui-fonts.css';import '../portrait-reward-gains.css';
    window.mountDashboard=async()=>{await import('../accounts-dashboard.css');const {mountAccountsDashboard}=await import('../accounts-dashboard.js');window.dashboard=mountAccountsDashboard({dialog:document.querySelector('#accountdialog')});return true;};
    document.querySelector('#accountdialog').showModal();
  `);
  await build({configFile:false,root,base:'/',logLevel:'error',build:{outDir:'work/dashboard-build',emptyOutDir:true,rollupOptions:{input:fileURLToPath(new URL('../work/dashboard-fixture.html',import.meta.url))}}});
  const builtHtml=await fs.readFile(new URL('../work/dashboard-build/work/dashboard-fixture.html',import.meta.url),'utf8');
  const server=await preview({configFile:false,root,build:{outDir:'work/dashboard-build'},preview:{host:'127.0.0.1',port:0},logLevel:'error'});
  const address=server.httpServer.address(),origin=`http://127.0.0.1:${address.port}`;
  const errors=[],mutations=[],apiReads=[],reports=[];let browser,page;
  try{
    browser=await chromium.launch({channel:process.env.DASHBOARD_BROWSER_CHANNEL||'msedge',headless:true,args:['--renderer-process-limit=1','--disable-dev-shm-usage']});
    page=await browser.newPage({viewport:{width:980,height:620},reducedMotion:'reduce'});
    page.on('pageerror',error=>errors.push(String(error)));page.on('console',entry=>{if(entry.type()==='error'&&!entry.text().includes('favicon'))errors.push(entry.text());});
    page.on('response',response=>{if(response.status()>=400)errors.push(`${response.status()} ${response.url()}`);});
    // Every request to the real helper origin is fulfilled or proxied to this read-only fixture.
    // Non-GET, external requests and unknown API endpoints are blocked before a network call.
    await page.route('**/*',async route=>{
      const request=route.request(),url=new URL(request.url());
      if(request.method()!=='GET'){mutations.push({method:request.method(),path:url.pathname});return route.abort();}
      if(url.origin!=='http://127.0.0.1:5185'&&url.origin!==origin)return route.abort();
      if(url.pathname.startsWith('/api/')){
        apiReads.push(url.pathname);
        if(url.pathname==='/api/status')return route.fulfill({json:cached});
        if(url.pathname==='/api/accounts/inspect'){
          const row=cached.accountBalances.accounts.find(row=>row.allyCode===url.searchParams.get('allyCode'));
          return route.fulfill({json:{profile:{...cached.profile,...row,inspectionCached:true,inspectionPartial:true}}});
        }
        return route.fulfill({status:404,json:{error:'Unmocked fixture endpoint'}});
      }
      if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:builtHtml});
      if(url.pathname==='/favicon.ico')return route.fulfill({status:204,body:''});
      return route.fulfill({response:await route.fetch({url:origin+url.pathname+url.search})});
    });
    await page.goto('http://127.0.0.1:5185/',{waitUntil:'domcontentloaded'});
    await page.waitForSelector('.altbalancecard:nth-child(7)');await page.waitForSelector('#accountdialog.simplified');
    await page.screenshot({path:fileURLToPath(new URL('before-980x620.png',output))});
    const before=await page.evaluate(()=>({dialogClient:accountdialog.clientHeight,dialogScroll:accountdialog.scrollHeight}));
    await page.evaluate(()=>mountDashboard());
    await page.waitForSelector('#accountdialog.accounts-dashboard');
    // This cached compatibility case intentionally displays every currency;
    // the default Key balances mode is covered by the synthetic 20/40-alt test.
    await page.locator('.accounts-summary-settings summary').click();
    await page.getByLabel('Summary balances',{exact:true}).selectOption('all');
    await page.locator('.accounts-summary-settings summary').click();
    await page.evaluate(()=>document.fonts.ready);
    assert.ok(!(await page.locator('#accountstatus').textContent()).includes('Linked HandoCumriseian'));
    assert.equal(await page.locator('.accounts-dashboard-runmetrics #operationpercent').textContent(),'Run 65.9%');
    assert.equal(await page.locator('#operationmetrics').count(),1);
    assert.equal(await page.locator('#operationdock .operationmetrics').count(),0);
    await page.waitForFunction(()=>getComputedStyle(accountstatus).visibility==='hidden',null,{timeout:7000});
    assert.equal(await page.locator('#accountstatus').evaluate(n=>n.getAnimations().length),1);
    await page.evaluate(()=>document.querySelector('#account').onclick());
    await page.waitForTimeout(250);
    assert.equal(await page.locator('#accountstatus').evaluate(n=>getComputedStyle(n).visibility),'hidden');
    for(const viewport of [{width:980,height:620},{width:1280,height:720},{width:1500,height:920},{width:1920,height:1080},{width:390,height:844}]){
      await page.setViewportSize(viewport);await page.waitForTimeout(150);
      const report=await page.evaluate(()=>{
        const d=document.querySelector('#accountdialog'),rect=d.getBoundingClientRect();
        const box=node=>{const r=node.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};};
        return {viewport:{width:innerWidth,height:innerHeight},title:document.title,
          document:{scrollWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,scrollHeight:document.documentElement.scrollHeight,clientHeight:document.documentElement.clientHeight},
          dialog:{...box(d),scrollHeight:d.scrollHeight,clientHeight:d.clientHeight,scrollWidth:d.scrollWidth,clientWidth:d.clientWidth},
          metrics:{...box(document.querySelector('#operationmetrics')),font:getComputedStyle(document.querySelector('#operationmetrics')).fontFamily,bodyFont:getComputedStyle(document.body).fontFamily,progress:getComputedStyle(document.querySelector('#operationprogress')).display},
          cards:[...document.querySelectorAll('.altbalancecard')].map(card=>({...box(card),body:box(card.querySelector('.altbalancecardbody')),bodyOverflow:getComputedStyle(card.querySelector('.altbalancecardbody')).overflowY})),
          resources:[...document.querySelectorAll('.altbalancemoney .balancevalue')].map(node=>({text:node.textContent,...box(node),cell:box(node.parentElement),ellipsis:getComputedStyle(node).textOverflow})),
          columns:getComputedStyle(document.querySelector('.altbalancemoney')).gridTemplateColumns,
          extraCurrenciesVisible:[...document.querySelectorAll('.altbalanceextra>span')].filter(n=>n.checkVisibility()).length,
          buttons:[...document.querySelectorAll('.accounts-dashboard-toolbar button,#accountclose')].filter(n=>n.checkVisibility()).map(n=>{const r=n.getBoundingClientRect(),top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {text:n.textContent,...box(n),uncovered:top===n||n.contains(top)};})};
      });
      assert.equal(report.document.scrollWidth,report.document.clientWidth,JSON.stringify(report));
      assert.equal(report.document.scrollHeight,report.document.clientHeight,JSON.stringify(report));
      assert.ok(report.dialog.scrollHeight<=report.dialog.clientHeight+1,JSON.stringify(report));
      assert.ok(report.dialog.scrollWidth<=report.dialog.clientWidth+1,JSON.stringify(report));
      assert.ok(report.metrics.font.includes('SWGoHNativeUI'),JSON.stringify(report.metrics));
      assert.ok(report.metrics.bodyFont.includes('SWGoHNativeUI'),JSON.stringify(report.metrics));
      assert.ok(report.metrics.x>=report.dialog.x&&report.metrics.right<=report.dialog.right+1&&report.metrics.bottom<=report.dialog.bottom,JSON.stringify(report.metrics));
      assert.equal(report.resources.length,21);assert.equal(report.columns.split(' ').length,3);
      assert.ok(report.extraCurrenciesVisible>0);
      for(const value of report.resources){assert.notEqual(value.ellipsis,'ellipsis');assert.ok(!value.text.includes('…'));assert.ok(value.right<=value.cell.right+1);}
      for(const card of report.cards){assert.equal(card.bodyOverflow,'visible');assert.ok(card.body.height>=70,JSON.stringify(card));}
      for(const button of report.buttons)assert.ok(button.uncovered&&button.right<=report.dialog.right+1&&button.bottom<=report.dialog.bottom,JSON.stringify(button));
      await page.screenshot({path:fileURLToPath(new URL(`after-${viewport.width}x${viewport.height}.png`,output))});reports.push(report);
    }
    await page.setViewportSize({width:980,height:620});
    assert.equal(await page.locator('.accounts-dashboard-resources').count(),0);
    // Existing native shortcut controls update hidden/scoped states, sidecar only chooses their pane.
    await page.locator('.accounts-dashboard-primary').getByRole('button',{name:'Quests',exact:true}).click();
    await page.waitForFunction(()=>accountdialog.dataset.dashboardView==='tasks');
    assert.ok(await page.locator('#questscontrols').isVisible());
    await page.locator('.helpernav').getByRole('button',{name:'Smart complete',exact:true}).click();
    assert.ok(await page.locator('#smartcontrols').isVisible());assert.equal(await page.locator('#questscontrols').isVisible(),false);
    await page.getByRole('button',{name:'Connection',exact:true}).click();assert.ok(await page.locator('.accountactions').isVisible());
    // Keep the same refresh node and its event listener when moving it into the shared toolbar.
    assert.equal(await page.evaluate(()=>typeof accountrefresh.onclick),'function');
    await page.getByRole('button',{name:'Overview',exact:true}).click();
    const firstCode=await page.locator('.altbalancecard').first().getAttribute('data-ally-code');
    await page.locator('.altinspect').first().click();await page.waitForFunction(()=>!accountdialog.classList.contains('allaccounts'));
    assert.equal(await page.locator('#accountviewpicker').inputValue(),firstCode);
    assert.ok(await page.locator('#wallet').isVisible());
    await page.getByRole('button',{name:'All alts summary',exact:true}).click();await page.waitForFunction(()=>accountdialog.classList.contains('allaccounts'));
    assert.equal(await page.locator('.altbalancecard').count(),7);
    // Renderer-replaced bodies retain expansion state and get precisely one new toggle.
    assert.ok(await page.locator('.altbalanceextra>span').first().isVisible());
    // Mount/destroy/mount is reversible and does not replace the controls or their listeners.
    const reversible=await page.evaluate(async()=>{const refresh=accountrefresh,metrics=operationmetrics;dashboard.destroy();const back=refresh.closest('.accountactions')!==null&&metrics.closest('#operationdock')!==null;await mountDashboard();dashboard.refresh();return {back,same:refresh===accountrefresh,handler:typeof accountrefresh.onclick,views:document.querySelectorAll('.accounts-dashboard-tabs').length,metricsSame:metrics===operationmetrics,metricCount:document.querySelectorAll('#operationmetrics').length};});
    assert.deepEqual(reversible,{back:true,same:true,handler:'function',views:1,metricsSame:true,metricCount:1});
    // Concurrent tasks come from the same mocked status feed, not a second dashboard poller.
    cached.busy=true;cached.operationProgress={...cached.operationProgress,running:true,sampledAt:Date.now()/1000,percent:66.1,requests:811};cached.multiRun={running:true,accounts:cached.savedAccounts.map((account,index)=>({...account,current:index%2?'Quest-first completion · confirmed task progress':'Daily activities · current pass',ok:undefined})),completed:0,total:7};
    await page.waitForFunction(()=>document.querySelectorAll('.altaccountstate.running').length===7,{},{timeout:8000});
    const running=await page.evaluate(()=>({states:[...document.querySelectorAll('.altaccountstate')].map(n=>({text:n.textContent,visible:n.checkVisibility()})),overflow:accountdialog.scrollHeight>accountdialog.clientHeight||accountdialog.scrollWidth>accountdialog.clientWidth}));
    assert.ok(running.states.every(row=>row.visible));assert.equal(running.overflow,false);
    assert.equal(await page.locator('.accounts-dashboard-runmetrics #operationpercent').textContent(),'Run 66.1%');
    assert.equal(await page.locator('.accounts-dashboard-runmetrics #operationrequests').textContent(),'811 requests');
    await page.screenshot({path:fileURLToPath(new URL('running-980x620.png',output))});
    const catalogue=JSON.parse(await fs.readFile(new URL('../assets/roster/catalogue.json',import.meta.url),'utf8'));
    const [definition,unit]=Object.entries(catalogue.units).find(([,row])=>row.type===1&&row.portrait);
    const at=Date.now()/1000;
    for(const [index,account] of [cached.savedAccounts[0],cached.savedAccounts[6]].entries())cached.operationLog.push({id:100000+index,time:at,accountCode:account.allyCode,accountName:account.name,category:'Rewards',level:'success',message:'Rewards received',receiptId:`dashboard-layout-${index}`,rewardItems:[{id:`unitshard_${definition}`,name:`${unit.name} shards`,icon:`portrait:${unit.portrait}`,category:'Unit Shards',quantity:5}]});
    await page.waitForSelector('.altportraitreward',{timeout:8000});
    const gains=await page.locator('.altportraitreward').evaluateAll(nodes=>nodes.map(n=>{const a=n.getBoundingClientRect(),card=n.closest('.altbalancecard'),b=card.getBoundingClientRect(),portrait=card.querySelector('.accountavatar').getBoundingClientRect(),name=card.querySelector('.altbalanceidentity').getBoundingClientRect();return {code:card.dataset.allyCode,quantity:n.textContent,inside:a.y>=b.y&&a.bottom<=b.bottom&&a.x>=b.x&&a.right<=b.right,icon:!!n.querySelector('img'),aboveFace:a.bottom<=portrait.top+2,toRight:a.left>=portrait.left+8,nameClear:a.bottom<=name.top||a.right<=name.left||a.left>=name.right};}));
    assert.equal(gains.length,2);assert.ok(gains.every(row=>row.inside&&row.icon&&row.quantity==='+5'&&row.aboveFace&&row.toRight&&row.nameClear),JSON.stringify(gains));
    const chipSpacing=await page.locator('.operationreward:has(.operationrewardicon)').evaluateAll(nodes=>nodes.slice(0,20).map(node=>({gap:parseFloat(getComputedStyle(node).columnGap),margin:parseFloat(getComputedStyle(node.querySelector('.operationrewardicon')).marginRight)})));
    assert.ok(chipSpacing.length>0);assert.ok(chipSpacing.every(row=>row.gap<=2&&row.margin===0),JSON.stringify(chipSpacing));
    await page.screenshot({path:fileURLToPath(new URL('portrait-gains-980x620.png',output))});
    // Reproduce changing live samples, not only a one-time static layout.
    // Keep actual account/resource shapes while omitting unrelated heavy quest/roster payloads.
    cached.profile={...cached.profile,roster:[],objectives:[],inventory:[],legendGoals:[]};
    cached.accountBalances.accounts=cached.accountBalances.accounts.map(row=>({...row,roster:row.roster?.slice(0,2),questToasts:undefined}));
    cached.operationLog=cached.operationLog.slice(-20);
    await page.setViewportSize({width:1500,height:920});
    // Repair the exact legacy corruption too: connected reset copies under each card.
    await page.evaluate(()=>{for(const card of document.querySelectorAll('.altbalancecard')){const reset=card.querySelector('.altdailyreset');for(let n=0;n<5;n++)card.append(reset.cloneNode(true));}});
    const repeated=[];
    for(let tick=1;tick<=48;tick++){
      cached.operationProgress.percent=66.1+tick/10;cached.operationProgress.requests=811+tick;
      for(const [index,row] of cached.accountBalances.accounts.entries()){
        row.dashboardQaTick=tick;row.syncedAt=(row.syncedAt||1)+1;
        if(row.currencies?.[0])row.currencies[0].quantity+=1;
        cached.multiRun.accounts[index].current=`Quest-first completion - pass ${tick}`;
      }
      await page.evaluate(()=>document.querySelector('#account').onclick());
      await page.waitForFunction(tick=>[...document.querySelectorAll('.altbalancecard')].every(card=>card.dataset.renderKey?.includes('"dashboardQaTick":'+tick)),tick);
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
      if(tick%8===0)await page.evaluate(async()=>{dashboard.destroy();accountdialog.close();accountdialog.showModal();await mountDashboard();for(let n=0;n<4;n++)dashboard.refresh();});
      const sample=await page.evaluate(()=>({cards:[...document.querySelectorAll('.altbalancecard')].map(card=>({resets:card.querySelectorAll('.altdailyreset').length,footerCount:card.querySelectorAll(':scope > .altbalancecardfooter').length,footerOwns:card.querySelector('.altdailyreset')?.parentElement===card.querySelector('.altbalancecardfooter'),directResets:card.querySelectorAll(':scope > .altdailyreset').length,bodyHeight:card.querySelector('.altbalancecardbody').clientHeight,money:card.querySelectorAll('.altbalancemoney .balancevalue').length,extra:card.querySelectorAll('.altbalanceextra').length,visibleMoney:[...card.querySelectorAll('.altbalancemoney .balancevalue')].every(n=>n.checkVisibility())})),overflow:accountdialog.scrollHeight>accountdialog.clientHeight||accountdialog.scrollWidth>accountdialog.clientWidth}));
      assert.equal(await page.locator('#operationmetrics').count(),1);
      assert.equal(await page.locator('.accounts-dashboard-runmetrics #operationrequests').textContent(),`${811+tick} requests`);
      assert.equal(sample.cards.length,7);assert.equal(sample.overflow,false);
      for(const card of sample.cards){assert.equal(card.resets,1,JSON.stringify({tick,card}));assert.equal(card.footerCount,1);assert.equal(card.footerOwns,true);assert.equal(card.directResets,0);assert.equal(card.money,3);assert.equal(card.extra,1);assert.ok(card.visibleMoney&&card.bodyHeight>=60,JSON.stringify({tick,card}));}
      repeated.push(sample);
    }
    await page.screenshot({path:fileURLToPath(new URL('repeated-updates-1500x920.png',output))});
    await page.setViewportSize({width:980,height:620});
    assert.deepEqual(mutations,[]);assert.deepEqual(errors,[]);
    await fs.writeFile(new URL('geometry.json',output),JSON.stringify({before,reports,apiReads,mutations,errors,reversible,running,gains,repeated},null,2));
  }catch(error){
    console.error('Dashboard fixture failure',error,errors,apiReads);
    if(page&&!page.isClosed())console.error(await page.evaluate(()=>{const d=accountdialog;return {rows:getComputedStyle(d).gridTemplateRows,children:[...d.children].map(n=>({id:n.id,class:n.className,hidden:n.hidden,display:getComputedStyle(n).display,height:n.getBoundingClientRect().height,top:n.getBoundingClientRect().top})),profile:[...accountprofile.children].map(n=>({id:n.id,class:n.className,hidden:n.hidden,area:n.dataset.dashboardArea,display:getComputedStyle(n).display,height:n.getBoundingClientRect().height}))};}).catch(()=>null));
    if(page&&!page.isClosed())await page.screenshot({path:fileURLToPath(new URL('failure.png',output))}).catch(()=>{});
    throw error;
  }finally{await browser?.close();server.httpServer.closeAllConnections();await server.close();}
});
