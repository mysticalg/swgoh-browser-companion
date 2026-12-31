import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';

const SOURCE=fileURLToPath(new URL('../',import.meta.url));
const OUTPUT=process.env.SWGOH_EVENT_ART_OUTPUT||(process.platform==='win32'
  ?'E:/codex/2026-12-26/had-some-failures-today-with-smart/work/event-art-sizing'
  :path.join(os.tmpdir(),'swgoh-event-art-sizing'));

const events=[
  {id:'fixture-strength',title:'Strength Challenge',image:'tex.challenge_str',location:1,type:1},
  {id:'fixture-training',title:'Training Droids',image:'tex.events_train',location:1,type:1},
  {id:'fixture-tarkin',title:'Capital Ship Upgrades\nGrand Moff Tarkin',image:'tex.events_fleetcommander_tarkin',location:2,type:3},
  {id:'fixture-bokatan',title:'Mandalore Bo-Katan',image:'tex.events_mandalorbokatan',location:2,type:13},
  {id:'fixture-draven',title:'Hope at Any Cost\nSpecial Marquee Event',image:'tex.events_generaldraven',location:2,type:1},
  {id:'fixture-missing-art',title:'Fixture event without artwork',image:'tex.missing_fixture_art',location:2,type:1},
];
const logicalEvents=[
  {id:'fixture-palpatine',title:"Emperor's Demise",image:'tex.events_palpatine'},
  {id:'fixture-falcon',title:'Flight of the Falcon',image:'tex.events_milleniumfalcon'},
  {id:'fixture-yoda',title:"Grand Master's Training",image:'tex.events_yoda'},
  {id:'fixture-jabba',title:'Greetings, Exalted One',image:'tex.events_jabbathehutt'},
  {id:'fixture-kylo',title:'Heir to the Dark Side',image:'tex.events_kylo_Legend'},
  {id:'fixture-rey',title:'Heir to the Light Side',image:'tex.events_rey_Legend'},
].map(event=>({...event,location:2,type:13}));

function dashboardFor(scenario){
  const definitions=scenario==='logical'?logicalEvents:scenario==='two'?events.slice(0,2):scenario==='five'?events.slice(1):
    Array.from({length:24},(_,at)=>({...events[at%events.length],
      id:events[at%events.length].id+'-'+at,title:events[at%events.length].title+` · Fixture ${at+1}`}));
  const accounts=[['111222333','fixture-alpha','Fixture Alpha','BOBAFETT'],
    ['444555666','fixture-beta','Fixture Beta','VADER']].map(([allyCode,playerId,name,fallbackDefinition],index)=>({
      allyCode,playerId,name,alias:`fixture-${index}@example.test`,fallbackDefinition,level:85,
      confirmed:true,syncedAt:1800000000,
      events:definitions.map((event,at)=>({...event,available:true,endsAt:Date.now()/1000+172800,
        complete:index===0,rewardsComplete:index===0&&at%2===0,
        tiers:[{id:'tier1',title:'Tier I',known:true,stars:3,complete:true,used:0,maximum:1},
          {id:'tier2',title:'Tier II',known:true,stars:index===0?3:1,complete:index===0,used:0,maximum:1}],
      })),
    }));
  return {schema:1,accounts,guilds:[{id:'fixture-guild',name:'Fixture Guild',members:[
    {playerId:'fixture-alpha',name:'Fixture Alpha',level:85,role:'Officer'},
    {playerId:'fixture-guild-player',name:'Fixture Guild Pilot',level:60,role:'Member'},
  ]}]};
}

test('native event art stays bounded for two, five and many cards while drill-down and fallbacks remain usable',
  {timeout:180000},async()=>{
  await fs.mkdir(OUTPUT,{recursive:true});
  const work=await fs.mkdtemp(path.join(OUTPUT,'browser-')),input=path.join(work,'index.html'),outDir=path.join(work,'build');
  await fs.writeFile(input,'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Offline native event art fixture</title><body><dialog id="events" class="cantina-event-dialog"></dialog><script type="module" src="/entry.js"></script></body></html>');
  const scenarios=Object.fromEntries(['two','five','many','logical'].map(name=>[name,dashboardFor(name)]));
  await fs.writeFile(path.join(work,'entry.js'),`
    import '/companion/style.css';import '/companion/native-ui-fonts.css';import '/companion/cantina-event-tables.css';
    import {renderCantinaDashboard} from '/companion/cantina-dashboard-view.js';
    import {newCantinaEventStore} from '/companion/cantina-event-data.js';
    import catalogue from '/companion/assets/cantina-event-tables/catalogue.json';
    const scenarios=${JSON.stringify(scenarios)},dialog=document.querySelector('#events'),store=newCantinaEventStore(),calls=[];
    let dashboard=scenarios.two,view={tableId:'10',eventCategory:'challenges',includeGuild:true,playedOnly:false};
    function paint(){renderCantinaDashboard(dialog,{catalogue,view,store,dashboard,status:{busy:false},
      onClose:()=>dialog.close(),onOpen:tableId=>{view={tableId,includeGuild:true,playedOnly:false};paint();},
      onChange:changes=>{Object.assign(view,changes);paint();},onInspect:allyCode=>calls.push({type:'inspect',allyCode}),
      onRefresh:()=>calls.push({type:'refresh'}),renderRecord:()=>document.createElement('article')});}
    window.fixture={calls,show(name){dashboard=scenarios[name];view={tableId:'10',eventCategory:name==='two'?'challenges':'all',includeGuild:true,playedOnly:false};paint();dialog.scrollTop=0;},view:()=>({...view})};
    paint();dialog.showModal();window.fixtureReady=true;
  `);
  await build({configFile:false,root:work,publicDir:false,base:'/',logLevel:'error',
    plugins:[{name:'event-art-fixture-source',resolveId(id){if(id.startsWith('/companion/'))
      return path.join(SOURCE,id.slice('/companion/'.length)).replaceAll('\\','/');}}],
    build:{outDir,emptyOutDir:false,rollupOptions:{input}}});
  const server=await preview({configFile:false,root:work,logLevel:'error',build:{outDir},
    preview:{host:'127.0.0.1',port:0}}),origin='http://127.0.0.1:'+server.httpServer.address().port;
  const built=await fs.readFile(path.join(outDir,'index.html'),'utf8');
  const reports=[],errors=[],unexpected=[],requests=[];let browser,page;
  try{
    browser=await chromium.launch({channel:process.env.DASHBOARD_BROWSER_CHANNEL||'msedge',headless:true,
      args:['--renderer-process-limit=1','--disable-dev-shm-usage']});
    page=await browser.newPage({viewport:{width:2400,height:1069},reducedMotion:'reduce'});
    page.on('pageerror',error=>errors.push(String(error)));
    page.on('console',entry=>{if(entry.type()==='error')errors.push(entry.text());});
    await page.route('**/*',async route=>{
      const request=route.request(),url=new URL(request.url());requests.push(url.pathname);
      if(request.method()!=='GET'||url.pathname.startsWith('/api/')||
          !['http://127.0.0.1:5185',origin].includes(url.origin)){
        unexpected.push(request.method()+' '+url.href);return route.abort();
      }
      if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:built});
      if(url.pathname==='/favicon.ico')return route.fulfill({status:204,body:''});
      if(url.pathname==='/forced-event-image-error.webp')return route.fulfill({contentType:'image/webp',body:'invalid fixture image bytes'});
      return route.fulfill({response:await route.fetch({url:origin+url.pathname+url.search})});
    });
    await page.goto('http://127.0.0.1:5185/',{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.fixtureReady&&document.querySelectorAll('.ce-event').length===2);
    await page.evaluate(()=>document.fonts.ready);
    for(const scenario of ['two','five','many','logical']){
      await page.evaluate(name=>fixture.show(name),scenario);
      const expected=scenario==='two'?2:scenario==='five'?5:scenario==='logical'?6:24;
      await page.waitForFunction(count=>document.querySelectorAll('.ce-event').length===count,expected);
      await page.waitForFunction(()=>[...document.querySelectorAll('.ce-event-media img')]
        .every(image=>image.complete&&image.naturalWidth>0));
      await page.evaluate(async()=>{
        await Promise.all([...document.querySelectorAll('.ce-event-media img')].map(image=>image.decode()));
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      });
      for(const viewport of [{width:2400,height:1069},{width:390,height:844}]){
        await page.setViewportSize(viewport);await page.evaluate(()=>document.querySelector('#events').scrollTop=0);
        await page.waitForTimeout(80);
        const report=await page.evaluate(()=>{
          const box=node=>{const r=node.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
          const dialog=document.querySelector('#events');
          return {viewport:{width:innerWidth,height:innerHeight},dialog:{...box(dialog),clientWidth:dialog.clientWidth,scrollWidth:dialog.scrollWidth},
            document:{client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth},
            cards:[...document.querySelectorAll('.ce-event')].map(card=>({title:card.querySelector('h3').textContent,
              ...box(card),media:box(card.querySelector('.ce-event-media')),heading:box(card.querySelector('h3')),
              action:box(card.querySelector('.ce-event-enter')),
              artwork:[...card.querySelectorAll('.ce-event-media img')].map(image=>({...box(image),
                nativeArtwork:image.classList.contains('ce-event-art'),nativeFrame:image.dataset.nativeFrame,
                src:image.currentSrc.startsWith('data:')?'inline-native-icon':image.currentSrc,
                loading:image.loading,widthAttribute:image.getAttribute('width'),heightAttribute:image.getAttribute('height'),
                naturalWidth:image.naturalWidth,naturalHeight:image.naturalHeight,fit:getComputedStyle(image).objectFit})),
            })),emblems:document.querySelectorAll('.ce-event-emblem').length,
            progressIcons:document.querySelectorAll('.ce-progress-icon').length,
            nativeSprites:document.querySelectorAll('.ce-native-sprite').length,
          };
        });
        reports.push({scenario,...report});
        const diagnostic=JSON.stringify({...report,cards:report.cards.slice(0,2)});
        assert.equal(report.document.client,report.document.scroll,diagnostic);
        assert.ok(report.dialog.scrollWidth<=report.dialog.clientWidth+1,diagnostic);
        assert.equal(report.cards.length,expected);
        for(const card of report.cards){
          assert.ok(card.width<=342&&card.width>=220,JSON.stringify(card));
          assert.ok(card.media.height<=182&&card.media.height>=100,JSON.stringify(card));
          assert.ok(card.x>=report.dialog.x-1&&card.right<=report.dialog.right+1,JSON.stringify(card));
          assert.ok(card.height<=600,JSON.stringify(card));
          assert.ok(card.artwork.length>=1,JSON.stringify(card));
          for(const image of card.artwork){
            assert.ok(image.naturalWidth>0&&image.naturalHeight>0,JSON.stringify(image));
            assert.ok(image.width<=card.media.width+2&&image.height<=card.media.height+2,JSON.stringify({card:card.media,image}));
            const nativeArtwork=image.nativeArtwork;
            if(nativeArtwork){assert.equal(image.widthAttribute,'360');assert.equal(image.heightAttribute,'504');assert.equal(image.nativeFrame,'eventCard');}
            assert.equal(image.fit,nativeArtwork?'fill':'contain',JSON.stringify(image));
            if(nativeArtwork)assert.ok(Math.abs(image.width/image.height-360/504)<.002,
              'The native full-UV event quad must retain its authored 360x504 ratio, independently of texture packing: '+JSON.stringify(image));
          }
          if(scenario==='two'&&viewport.width===2400){
            assert.ok(card.heading.bottom<viewport.height&&card.action.bottom<viewport.height,
              'Two challenge cards must expose their titles and actions above the desktop fold: '+JSON.stringify(card));
          }
        }
        assert.ok(report.emblems>=expected,diagnostic);
        assert.ok(report.progressIcons>=expected,diagnostic);
        await page.screenshot({path:path.join(work,`${scenario}-${viewport.width}x${viewport.height}.png`)});
      }
      await page.setViewportSize({width:2400,height:1069});
    }
    await page.evaluate(()=>fixture.show('five'));
    const tarkin=page.locator('.ce-event').filter({has:page.locator('h3',{hasText:'Grand Moff Tarkin'})});
    const tarkinImage=tarkin.locator('.ce-event-art').first();
    await page.waitForFunction(()=>[...document.querySelectorAll('.ce-event')]
      .find(card=>card.querySelector('h3')?.textContent.includes('Grand Moff Tarkin'))
      ?.querySelector('.ce-event-art')?.naturalWidth>0);
    const source=await tarkinImage.evaluate(image=>({src:image.currentSrc,naturalWidth:image.naturalWidth,
      naturalHeight:image.naturalHeight,loading:image.loading,width:image.getAttribute('width'),height:image.getAttribute('height')}));
    assert.ok(source.src.includes('events_fleetcommander_tarkin'),JSON.stringify(source));
    assert.equal(source.naturalWidth,512);assert.equal(source.naturalHeight,512);
    assert.equal(source.loading,'eager');assert.equal(source.width,'360');assert.equal(source.height,'504');
    const missing=page.locator('.ce-event').filter({has:page.locator('h3',{hasText:'Fixture event without artwork'})});
    assert.equal(await missing.locator('.ce-event-art-fallback').count(),1);
    await tarkinImage.evaluate(image=>{image.src='/forced-event-image-error.webp';});
    await tarkin.locator('.ce-event-art-fallback').waitFor({state:'visible'});
    await page.waitForFunction(()=>[...document.querySelectorAll('.ce-event-art-fallback')]
      .every(node=>node instanceof HTMLImageElement?node.complete&&node.naturalWidth>0:
        [...node.querySelectorAll('img')].some(image=>image.complete&&image.naturalWidth>0)));
    const fallback=await tarkin.locator('.ce-event-art-fallback').evaluate(node=>({text:node.textContent,
      width:node.getBoundingClientRect().width,height:node.getBoundingClientRect().height,
      nativeImages:[...(node instanceof HTMLImageElement?[node]:[]),...node.querySelectorAll('img')]
        .map(image=>({complete:image.complete,width:image.naturalWidth}))}));
    assert.ok(fallback.width>0&&fallback.height>0,JSON.stringify(fallback));
    assert.ok(fallback.nativeImages.some(image=>image.complete&&image.width>0),JSON.stringify(fallback));
    await page.screenshot({path:path.join(work,'tarkin-forced-error-fallback.png')});
    await page.evaluate(()=>fixture.show('two'));
    await page.getByRole('button').filter({has:page.locator('h3',{hasText:'Strength Challenge'})}).click();
    assert.equal(await page.locator('.ce-score-table tbody tr').count(),3);
    assert.ok((await page.locator('.ce-score-table').textContent()).includes('Fixture Guild Pilot'));
    await page.getByRole('checkbox',{name:'Include guild members',exact:true}).uncheck();
    assert.equal(await page.locator('.ce-score-table tbody tr').count(),2);
    assert.ok(!(await page.locator('.ce-score-table').textContent()).includes('@example.test'));
    const alpha=page.locator('.ce-score-table tbody tr').filter({hasText:'Fixture Alpha'});
    assert.ok((await alpha.textContent()).includes('6 stars'));
    await alpha.getByRole('button',{name:'Details',exact:true}).click();
    assert.ok((await page.locator('.ce-detail-heading').textContent()).includes('Fixture Alpha'));
    assert.equal(await page.locator('.ce-event-detail h4').textContent(),'Strength Challenge');
    assert.ok(await page.locator('.ce-tier-list .ce-native-sprite').count()>=6);
    await page.waitForFunction(()=>[...document.querySelectorAll('.ce-tier-list .ce-native-sprite')]
      .every(image=>image.complete&&image.naturalWidth>0&&image.checkVisibility()));
    await page.getByRole('button',{name:'Inspect account',exact:true}).click();
    assert.deepEqual(await page.evaluate(()=>fixture.calls),[{type:'inspect',allyCode:'111222333'}]);
    await page.getByRole('button',{name:'Back to players',exact:true}).click();
    assert.equal(await page.locator('.ce-score-table tbody tr').count(),2);
    await page.getByRole('button',{name:'Back to events',exact:true}).click();
    assert.equal(await page.locator('.ce-event').count(),2);
    assert.equal(await page.getByRole('checkbox',{name:'Include guild members',exact:true}).isChecked(),false);
    assert.deepEqual(unexpected,[]);assert.deepEqual(errors,[]);
    assert.ok(requests.some(value=>value.includes('events_fleetcommander_tarkin')));
    // Capture the former CSS only after all normal screenshots and assertions;
    // a comparison override must never contaminate the validated current UI.
    await page.evaluate(()=>fixture.show('logical'));
    await page.evaluate(async()=>{await Promise.all([...document.querySelectorAll('.ce-event-media img')].map(image=>image.decode()));});
    await page.screenshot({path:path.join(work,'logical-native-frame-before-comparison.png')});
    await page.addStyleTag({content:'.ce-event-media .ce-event-art{width:auto;height:auto;aspect-ratio:auto;object-fit:contain}'});
    await page.screenshot({path:path.join(work,'logical-before-packed-texture-ratios.png')});
    await fs.writeFile(path.join(work,'report.json'),JSON.stringify({reports,tarkin:source,fallback,requests,errors,unexpected},null,2));
  }catch(error){
    await page?.screenshot({path:path.join(work,'failure.png')}).catch(()=>{});
    await fs.writeFile(path.join(work,'failure.json'),JSON.stringify({message:String(error),reports,errors,unexpected,requests},null,2));
    console.error('Event art fixture artifacts:',work);throw error;
  }finally{await browser?.close();server.httpServer.closeAllConnections();await server.close();}
});
