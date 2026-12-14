// Browser plugin not available. Installed Playwright/Edge + an isolated Vite
// configFile:false server, synthetic status only, real assets, silent destination.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {createServer} from 'vite';
import {chromium} from '@playwright/test';

const root = process.cwd(), work = path.join(root, 'work/smart-run-rewards-browser');
await fs.mkdir(work, {recursive: true});
const sourcePaths = ['smart-run-rewards.js', 'smart-run-rewards-audio.js', 'smart-run-rewards-package.js',
  'smart-run-native-presentation.js', 'smart-run-rewards-state.js', 'smart-run-rewards.css',
  'native-ui-fonts.css', 'assets/smart-run-native-rewards/manifest.json', 'assets/smart-run-native-rewards/audio/graph.json'];
async function pins() {
  return Object.fromEntries(await Promise.all(sourcePaths.map(async file => {
    const data = await fs.readFile(path.join(root, file));
    return [file, {bytes: data.byteLength, sha256: createHash('sha256').update(data).digest('hex')}];
  })));
}
const beforePins = await pins();
const html = `<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Native Smart run rewards QA</title><link rel="icon" href="data:,">
<style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#111b26;color:#e9efff}
main{padding:20px;font:16px sans-serif}button{font:inherit;padding:8px 12px}</style>
<main><h1>Isolated native mission rewards check</h1><p>Synthetic confirmed status. Native assets. Silent audio destination.</p>
<button id="unlock">Enable silent shared audio</button></main>
<script type="module">
import '/native-ui-fonts.css';
import '/smart-run-rewards.css';
import {mountSmartRunRewards} from '/smart-run-rewards.js';
import {loadSmartRunRewardsPackage} from '/smart-run-rewards-package.js';
import {nativeMusicDucker} from '/native-music-duck.js';

const stats={contexts:0,decodes:[],starts:[],stops:[],ends:[],gains:[],automation:[],ducks:[],diagnostics:[],frames:[],gainSamples:[],reports:[],settings:[],trustedUnlocks:[]};
const NativeContext=window.AudioContext, decodedMedia=new WeakMap(), gainRecords=new WeakMap(), mediaByHash=new Map();
let context=null, mounted, assets, master=true, effects=.6, serial=0, running=true, lastFrame='', lastSample=0;
localStorage.clear();localStorage.setItem('swgoh-cantina-music-volume','.5');
function makeContext(){
 const ctx=new NativeContext();stats.contexts++;const sink=ctx.createGain();sink.gain.value=0;sink.connect(ctx.destination);
 Object.defineProperty(ctx,'destination',{value:sink});
 const decode=ctx.decodeAudioData.bind(ctx);
 ctx.decodeAudioData=async bytes=>{
  const digest=await crypto.subtle.digest('SHA-256',bytes);
  const hash=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  const buffer=await decode(bytes),source=mediaByHash.get(hash);let peak=0;
  for(const value of buffer.getChannelData(0))peak=Math.max(peak,Math.abs(value));
  const row={mediaId:source?.mediaId,hash,duration:buffer.duration,frames:buffer.length,channels:buffer.numberOfChannels,peak};
  stats.decodes.push(row);decodedMedia.set(buffer,row);return buffer;
 };
 const createGain=ctx.createGain.bind(ctx);
 ctx.createGain=()=>{const node=createGain(),id=stats.gains.length;const row={id};stats.gains.push(row);gainRecords.set(node,row);
  for(const method of ['setValueAtTime','linearRampToValueAtTime','exponentialRampToValueAtTime','setValueCurveAtTime','cancelScheduledValues','cancelAndHoldAtTime']){
   const original=node.gain[method]?.bind(node.gain);if(!original)continue;
   node.gain[method]=(...args)=>{stats.automation.push({gainId:id,method,at:performance.now(),contextTime:ctx.currentTime,args:args.map(v=>ArrayBuffer.isView(v)?Array.from(v):v)});return original(...args);};
  }return node;};
 const createSource=ctx.createBufferSource.bind(ctx);
 ctx.createBufferSource=()=>{const source=createSource(),id=serial++;let gain;
  const connect=source.connect.bind(source);source.connect=(destination,...args)=>{gain=destination;return connect(destination,...args);};
  const start=source.start.bind(source);source.start=(...args)=>{const media=decodedMedia.get(source.buffer),row={id,at:performance.now(),contextTime:ctx.currentTime,args,
    mediaId:media?.mediaId,hash:media?.hash,bufferDuration:source.buffer?.duration,rate:source.playbackRate.value,gain:gain?.gain?.value,gainId:gainRecords.get(gain)?.id};
   stats.starts.push(row);row._gain=gain;return start(...args);};
  const stop=source.stop.bind(source);source.stop=(...args)=>{stats.stops.push({id,at:performance.now(),args});return stop(...args);};
  source.addEventListener('ended',()=>stats.ends.push({id,at:performance.now(),contextTime:ctx.currentTime}));return source;};
 return ctx;
}
window.AudioContext=class {constructor(){return makeContext();}};
const removeDuck=nativeMusicDucker.add({setDucked(value){stats.ducks.push({active:value,at:performance.now(),contextTime:context?.currentTime??null});}});
async function unlock(event){stats.trustedUnlocks.push(Boolean(event?.isTrusted));if(!context)context=new AudioContext();await context.resume();}
document.querySelector('#unlock').onclick=unlock;
const profiles=[{allyCode:'111111111',name:'Fixture One'},{allyCode:'222222222',name:'Fixture Two'}];
const currency=(quantity,bonus=0)=>({category:'Currencies',id:'1',name:'Credits',quantity,bonus});
const receipt=rewards=>({rewards,rewardReceipts:rewards.length?1:0,unparsedRewardFields:[]});
const terminal=rewards=>({running:false,error:null,...receipt(rewards),stages:[{rewards:[currency(900000)]}],nested:{rewards:[currency(800000)]}});
let sequence=0, run;
const operation=(running)=>({id:run.id,title:run.group?'Multi-account activity':'Smart complete supported account activities',startedAt:run.at,
 sampledAt:run.at+(running?1:2),running,error:null});
function send(status){window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status}}));}
function status(running,rows){return run.group?{busy:running,profile:profiles[0],operationProgress:operation(running),
 multiRun:{path:'/api/action/smart.run',running,error:null,accounts:rows,parallelLimit:2,rewards:[currency(700000)]}}:
 {busy:running,profile:profiles[0],operationProgress:operation(running),actionResults:{'smart.run':rows}};}
function begin({group=true,many=true}={}){
 run={id:'fixture-'+(++sequence),at:Date.now()/1000+sequence*5,group,many};
 send(status(true,group?profiles.map(p=>({...p})):{running:true,...receipt([currency(4)])}));
 return {...run};
}
function complete({failure=false}={}){
 const extras=run.many?Array.from({length:29},(_,i)=>({category:'Equipment',id:'fixture-item-'+i,name:'Confirmed item '+(i+1),quantity:i+1,bonus:i===0?2:0})):[];
 const first=terminal([currency(100,20),{category:'Consumables',id:'fixture-ticket',name:'Sim tickets',icon:'icon_grind_ticket',quantity:3,bonus:1},...extras]);
 const second=terminal([currency(40,5)]);
 if(failure)first.error='Fixture task rejected';
 const rows=run.group?[{...profiles[0],ok:!failure,result:first,progress:receipt([currency(600000)])},{...profiles[1],ok:true,result:second}]:first;
 const value=status(false,rows);if(failure&&run.group)value.multiRun.error='Fixture task rejected';
 run.final=value;send(value);return {...run};
}
function partial(){send(status(true,[{...profiles[0],ok:true,result:terminal([currency(100,20)])},{...profiles[1],progress:receipt([currency(7)])}]));}
function replay(){send(run.final);}
function snapshot(){const state=mounted?.snapshot();const dialog=document.querySelector('dialog');return {...state,contexts:stats.contexts,ducked:nativeMusicDucker.active,
 contextState:context?.state,diagnostics:stats.diagnostics.map(d=>({...d})),starts:stats.starts.map(({_gain,...row})=>row),
 quantities:[...document.querySelectorAll('.smart-native-reward-cell')].map(n=>({id:n.dataset.rewardId,text:n.querySelector('.smart-native-reward-quantity')?.textContent,label:n.getAttribute('aria-label')})),
 activeClass:document.activeElement?.className,dialogText:dialog?.textContent};}
assets=await loadSmartRunRewardsPackage();
for(const program of [...assets.programs.values(),assets.successMusic].filter(Boolean))for(const track of program.tracks)if(track.source?.wavSha256)mediaByHash.set(track.source.wavSha256,track.source);
const storageData=new Map(),storage={getItem:k=>storageData.get(k)??null,setItem:(k,v)=>storageData.set(k,v)};
function mount(){mounted=mountSmartRunRewards({storage,getContext:()=>context,enabled:()=>master,effectsVolume:()=>effects,unlock,
 loadAssets:async()=>assets,reportError:message=>stats.reports.push(message),onDiagnostic:d=>stats.diagnostics.push({...d,at:performance.now()}),
 icon:item=>{const sprite=assets.presentation.sprite(item.icon);if(!sprite)return null;const image=document.createElement('img');image.src=new URL(sprite.path,assets.baseURL).href;return image;}});return mounted;}
mount();await mounted.prepare();
function frames(now){if(!running)return;const state=mounted?.snapshot(),key=JSON.stringify([state?.stage,state?.open,state?.runKey]);
 if(key!==lastFrame){lastFrame=key;stats.frames.push({at:now,...state});}
 if(now-lastSample>40){lastSample=now;for(const source of stats.starts)if(source.mediaId===992408796&&!stats.ends.some(e=>e.id===source.id))stats.gainSamples.push({id:source.id,contextTime:context?.currentTime,value:source._gain?.gain.value});}
 requestAnimationFrame(frames);}
requestAnimationFrame(frames);
await document.fonts.load('700 24px SWGoHNativeUI');await document.fonts.load('700 48px SWGoHNativeHeading');await document.fonts.ready;
window.fixture={ready:true,stats,assets,begin,partial,complete,replay,snapshot,
 baseline(){run={id:'old-baseline',at:Date.now()/1000-1000,group:false,many:false};send(status(false,terminal([currency(50)])));},
 settings(values){if(values.master!==undefined)master=values.master;if(values.effects!==undefined)effects=values.effects;
  if(values.music!==undefined)localStorage.setItem('swgoh-cantina-music-volume',String(values.music));stats.settings.push({at:performance.now(),master,effects,music:localStorage.getItem('swgoh-cantina-music-volume')});window.dispatchEvent(new Event('swgoh:sound-settings'));},
 remount(){mounted.destroy();mount();},
 export(){return JSON.parse(JSON.stringify({...stats,starts:stats.starts.map(({_gain,...row})=>row),package:{continueEventId:assets.continueEventId,
  emptyVictory:assets.programs.get(3083728376),successMusic:assets.successMusic,successMusicDiagnostic:assets.successMusicDiagnostic,
  programs:[...assets.programs].map(([id,p])=>({id,status:p.status,mediaIds:p.tracks.map(t=>t.source?.mediaId)}))}}));},
 async destroy(){running=false;mounted.destroy();removeDuck();await context?.close();}};
</script></html>`;

const report = {passed: false, browser: 'Installed Playwright / Microsoft Edge',
  browserPathReason: 'Browser plugin not available',
  flow: 'Synthetic confirmed group terminal -> native 3s Victory -> Rewards -> keyboard Continue/Escape; failure/mobile/reduced motion/mute/replay checks.',
  qualification: 'Real source files, native WAV decode and scheduling on one real AudioContext connected to a zero-gain sink. No game API, account data, non-GET/external request, build or helper use. Physical speaker audibility and full Wwise mixer/FX parity are not tested.',
  beforePins, checks: [], screenshots: [], errors: [], warnings: [], failedRequests: [], blockedRequests: [], requests: [], nativeMedia: []};
let server, browser, page;
async function check(name, action) {
  const began = Date.now();
  try { const detail = await action(); report.checks.push({name, passed: true, milliseconds: Date.now() - began, detail}); }
  catch (error) { report.checks.push({name, passed: false, milliseconds: Date.now() - began, error: String(error.stack || error)}); throw error; }
}
async function shot(name) {
  const file = path.join(work, name + '.png'); await page.screenshot({path: file, fullPage: false});
  report.screenshots.push({name, path: file, viewport: page.viewportSize()});
}
async function snapshot() { return page.evaluate(() => fixture.snapshot()); }
async function untilStage(stage) { await page.waitForFunction(value => fixture.snapshot().stage === value, stage, {timeout: 12000}); }
async function closed() { await page.waitForFunction(() => !fixture.snapshot().open, null, {timeout: 5000}); }
async function geometry() {
  return page.evaluate(() => {
    const dialog=document.querySelector('dialog'),panel=document.querySelector('.smart-native-reward-screen>.smart-native-widget'),button=document.querySelector('.smart-native-button'),viewport=document.querySelector('.smart-native-reward-viewport');
    const rect=node=>{const r=node.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};};
    return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,documentHeight:document.documentElement.scrollHeight,
      dialog:rect(dialog),panel:rect(panel),button:rect(button),scroll:{height:viewport.clientHeight,content:viewport.scrollHeight,top:viewport.scrollTop},
      font:getComputedStyle(dialog).fontFamily,headingFont:getComputedStyle(document.querySelector('[role=heading]')).fontFamily,
      fonts:[...document.fonts].map(f=>({family:f.family,status:f.status})),overlay:document.querySelector('vite-error-overlay')!==null};
  });
}
function assertGeometry(result) {
  assert.ok(result.documentWidth <= result.width + 1); assert.ok(result.documentHeight <= result.height + 1);
  for (const row of [result.panel, result.button]) {
    assert.ok(row.x >= -1 && row.y >= -1 && row.right <= result.width + 1 && row.bottom <= result.height + 1, JSON.stringify(result));
  }
  assert.equal(result.overlay, false); assert.match(result.font, /SWGoHNativeUI/); assert.match(result.headingFont, /SWGoHNativeHeading/);
  assert.ok(result.fonts.some(f=>f.family==='SWGoHNativeUI'&&f.status==='loaded'));
  assert.ok(result.fonts.some(f=>f.family==='SWGoHNativeHeading'&&f.status==='loaded'));
}
try {
  server = await createServer({configFile: false, root, appType: 'custom', logLevel: 'error',
    cacheDir: path.join(work, 'vite-cache'), optimizeDeps: {noDiscovery: true, include: []},
    server: {host: '127.0.0.1', port: 0, watch: null, hmr: false},
    plugins: [{name: 'smart-rewards-proof', configureServer(vite) {
      vite.middlewares.use(async (req, res, next) => {
        if (req.url !== '/') return next(); res.setHeader('Content-Type', 'text/html');
        res.end(await vite.transformIndexHtml('/', html));
      });
    }}]});
  await server.listen(); const origin = 'http://127.0.0.1:' + server.httpServer.address().port;
  report.url = origin + '/';
  browser = await chromium.launch({channel: 'msedge', headless: true});
  page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'no-preference'});
  page.on('pageerror', e => report.errors.push(String(e)));
  page.on('console', m => { if (m.type() === 'error') report.errors.push(m.text()); else if (m.type() === 'warning') report.warnings.push(m.text()); });
  page.on('requestfailed', r => report.failedRequests.push({url: r.url(), error: r.failure()?.errorText}));
  page.on('response', r => {const u=new URL(r.url());if(u.pathname.includes('/smart-run-native-rewards/')||u.pathname.endsWith('.ttf'))report.requests.push({path:u.pathname,status:r.status()});
    if (/\/audio\/\d+\.wav$/.test(u.pathname)) report.nativeMedia.push({path:u.pathname,status:r.status()});});
  await page.route('**/*', async route => {
    const request = route.request(), url = new URL(request.url());
    if (request.method() !== 'GET' || url.origin !== origin || /\/api(?:\/|$)/.test(url.pathname)) {
      report.blockedRequests.push({url: request.url(), method: request.method()}); return route.abort();
    }
    return route.continue();
  });
  await page.goto(origin + '/'); await page.waitForFunction(() => window.fixture?.ready, null, {timeout: 30000});
  await check('identity, meaningful page, native fonts, silent baseline and one trusted shared context', async () => {
    assert.equal(await page.title(), 'Native Smart run rewards QA');
    assert.equal(await page.locator('main h1').textContent(), 'Isolated native mission rewards check');
    assert.equal(await page.locator('vite-error-overlay').count(), 0);
    await page.evaluate(() => fixture.baseline());
    assert.equal((await snapshot()).open, false); assert.equal((await snapshot()).contexts, 0);
    await page.click('#unlock'); await page.waitForFunction(() => fixture.snapshot().contextState === 'running');
    assert.equal((await snapshot()).contexts, 1);
    return page.evaluate(() => ({trustedUnlocks:fixture.stats.trustedUnlocks,fonts:[...document.fonts].map(f=>({family:f.family,status:f.status}))}));
  });
  let firstRun;
  await check('group partial stays silent; whole terminal uses three-second native celebration', async () => {
    firstRun = await page.evaluate(() => {const run=fixture.begin();fixture.partial();return run;});
    assert.equal((await snapshot()).open, false);
    await page.evaluate(() => fixture.complete()); await untilStage('victory');
    await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.smart-native-celebration')).opacity) > .5);
    await shot('desktop-victory');
    await page.waitForFunction(() => fixture.stats.starts.some(s => s.mediaId === 992408796));
    assert.equal((await snapshot()).ducked, true);
    await untilStage('rewards');
    const timing = await page.evaluate(() => {
      const rows=fixture.stats.frames.filter(r=>r.runKey?.includes('fixture-1'));
      return {victory:rows.find(r=>r.stage==='victory')?.at,rewards:rows.find(r=>r.stage==='rewards')?.at};
    });
    // State trace is sampled on the real presentation rAF, not a mocked clock.
    assert.ok(timing.rewards - timing.victory >= 2900 && timing.rewards - timing.victory <= 3400, JSON.stringify(timing));
    return {...timing,duration:timing.rewards-timing.victory};
  });
  await check('confirmed cumulative root totals + bonus once, native desktop layout and internal keyboard scrolling', async () => {
    await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.smart-native-reward-screen')).opacity) > .99);
    const before = await snapshot(); assert.equal(before.quantities.length, 31);
    assert.equal(before.quantities.find(q=>q.id==='1').text, '165');
    assert.equal(before.quantities.find(q=>q.id==='fixture-ticket').text, '4');
    assert.equal(before.quantities.find(q=>q.id==='fixture-item-0').text, '3');
    assert.match(before.dialogText, /2 accounts/);
    const shown = before.diagnostics.filter(d=>d.status==='shown').length;
    await page.evaluate(() => {for(let i=0;i<8;i++)fixture.replay();});
    const after = await snapshot(); assert.equal(after.diagnostics.filter(d=>d.status==='shown').length, shown); assert.equal(after.queued, 0);
    assert.equal(after.activeClass, 'smart-native-button');
    const result = await geometry(); assertGeometry(result); assert.ok(result.scroll.content > result.scroll.height);
    await shot('desktop-rewards');
    await page.locator('.smart-native-reward-viewport').focus(); await page.keyboard.press('End');
    await page.waitForFunction(() => document.querySelector('.smart-native-reward-viewport').scrollTop > 0);
    await shot('desktop-rewards-scrolled');
    return {geometry:result,scrolled:await geometry(),quantities:after.quantities,shown};
  });
  await check('real music duration, explicit offset/duration, source gain automation and natural duck release', async () => {
    await page.waitForFunction(() => {
      const s=fixture.stats.starts.find(s=>s.mediaId===992408796);return fixture.stats.ends.some(e=>e.id===s?.id);
    }, null, {timeout: 15000});
    const data = await page.evaluate(() => fixture.export()), start = data.starts.find(s=>s.mediaId===992408796), end=data.ends.find(e=>e.id===start.id);
    assert.equal(start.args[1], 0); assert.ok(Math.abs(start.args[2] - 10.678049886621315) < 1e-5, JSON.stringify(start));
    assert.equal(start.rate, 1); assert.ok(Math.abs(start.bufferDuration - 10.678049886621315) < 1e-5);
    const automation=data.automation.filter(a=>a.gainId===start.gainId), sampled=data.gainSamples.filter(s=>s.id===start.id);
    assert.ok(automation.some(a=>a.method==='setValueCurveAtTime'||/RampToValueAtTime$/.test(a.method)), JSON.stringify(automation));
    const middle=sampled.filter(s=>s.contextTime > start.args[0] + 10.1 && s.contextTime < start.args[0] + 10.6);
    assert.ok(middle.length > 1); assert.ok(middle.at(-1).value < middle[0].value, JSON.stringify(middle));
    assert.equal((await snapshot()).ducked, false); assert.equal((await snapshot()).contexts, 1);
    const native = data.package.successMusic.tracks[0];
    assert.equal(native.source.mediaId, 992408796);assert.equal(data.package.emptyVictory.tracks.length,0);
    return {start,end,elapsedContextSeconds:end.contextTime-start.args[0],automation,samples:middle,nativeAutomation:native.automation,
      qualification:'Scheduling, duration and an applied decreasing envelope are observed. Exact Wwise interpolation semantics require independent original formula evidence; sourceInterp labels alone do not prove that formula.'};
  });
  await check('trusted keyboard Continue closes after native fade and plays the exact override media', async () => {
    await page.locator('.smart-native-button').focus(); await page.keyboard.press('Enter'); await closed();
    await page.waitForFunction(() => fixture.stats.starts.some(s=>s.mediaId===551239909));
    const data=await snapshot();assert.equal(data.open,false);assert.equal(data.contexts,1);
    return {continueStarts:data.starts.filter(s=>s.mediaId===551239909)};
  });
  await check('single failure skips Victory/music and Escape dismisses; terminal replay stays silent after remount', async () => {
    const musicBefore=(await snapshot()).starts.filter(s=>s.mediaId===992408796).length;
    const run=await page.evaluate(()=>{const run=fixture.begin({group:false,many:false});fixture.complete({failure:true});return run;});
    await untilStage('rewards');assert.match((await snapshot()).dialogText,/issues|needs attention/);
    assert.equal((await snapshot()).starts.filter(s=>s.mediaId===992408796).length,musicBefore);
    await shot('failed-run-rewards');await page.keyboard.press('Escape');await closed();
    const shown=(await snapshot()).diagnostics.filter(d=>d.status==='shown').length;
    await page.evaluate(()=>{fixture.remount();fixture.replay();});
    assert.equal((await snapshot()).open,false);assert.equal((await snapshot()).diagnostics.filter(d=>d.status==='shown').length,shown);
    return {operationId:run.id,shown};
  });
  await check('390px mobile native panel, master mute cancels music/duck and restore does not replay', async () => {
    await page.setViewportSize({width:390,height:844});
    const before=(await snapshot()).starts.length;
    await page.evaluate(()=>{fixture.begin();fixture.complete();});await untilStage('victory');
    await page.waitForFunction(n=>fixture.stats.starts.length>n&&fixture.snapshot().ducked,before);
    await page.evaluate(()=>fixture.settings({master:false}));
    assert.equal((await snapshot()).audio.voices,0);assert.equal((await snapshot()).ducked,false);
    const afterMute=(await snapshot()).starts.length;
    await page.evaluate(()=>{fixture.settings({master:true});for(let i=0;i<4;i++)fixture.replay();});
    assert.equal((await snapshot()).starts.length,afterMute);
    await untilStage('rewards');await page.waitForFunction(()=>Number(getComputedStyle(document.querySelector('.smart-native-reward-screen')).opacity)>.99);
    const result=await geometry();assertGeometry(result);assert.ok(result.scroll.content>result.scroll.height);
    await shot('mobile-rewards');await page.locator('.smart-native-button').click();await closed();
    return {geometry:result,startsBefore:before,startsAfterMute:afterMute};
  });
  await check('reduced motion shows final rewards promptly, zero-volume cues and restore have no replay', async () => {
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.evaluate(()=>fixture.settings({effects:0,music:0}));
    const count=(await snapshot()).starts.length,began=Date.now();
    await page.evaluate(()=>{fixture.begin({many:false});fixture.complete();});await untilStage('rewards');
    assert.ok(Date.now()-began<600);assert.equal((await snapshot()).starts.length,count);
    assert.equal((await snapshot()).ducked,false);const result=await geometry();assertGeometry(result);
    await shot('mobile-reduced-motion');
    await page.evaluate(()=>fixture.settings({effects:.6,music:.5}));
    assert.equal((await snapshot()).starts.length,count);
    await page.keyboard.press('Escape');await closed();
    return {milliseconds:Date.now()-began,geometry:result,startsBefore:count};
  });
  await check('actual native media decoded/played, no extra context, no error, API, non-GET or external request', async () => {
    const data=await page.evaluate(()=>fixture.export());report.runtime=data;
    assert.equal(data.contexts,1);assert.ok(data.decodes.length>=3);assert.ok(data.decodes.every(d=>d.mediaId&&d.peak>0));
    for(const id of [992408796,6782557,551239909])assert.ok(data.starts.some(s=>s.mediaId===id),String(id));
    assert.deepEqual(report.errors,[]);assert.deepEqual(report.failedRequests,[]);assert.deepEqual(report.blockedRequests,[]);
    assert.ok(report.nativeMedia.length>=3&&report.nativeMedia.every(r=>r.status===200));
    assert.ok(report.requests.some(r=>r.path.endsWith('TradeGothicLTCom-BdCn20.ttf')));
    assert.ok(report.requests.some(r=>r.path.endsWith('FuturaCom-Bold.ttf')));
    report.afterPins=await pins();assert.deepEqual(report.afterPins,report.beforePins,'Parent source changed during QA; rerun against a stable source snapshot');
    return {contexts:data.contexts,starts:data.starts.length,decodes:data.decodes.length,nativeMedia:report.nativeMedia.length};
  });
  report.passed=true;
} catch(error) {
  report.error=String(error.stack||error);
  if(page) {
    try {report.runtime=await page.evaluate(()=>window.fixture?.export());await shot('failure-diagnostic');} catch {}
  }
  process.exitCode=1;
} finally {
  if(page)try{await page.evaluate(()=>window.fixture?.destroy());}catch{}
  await browser?.close();await server?.close();
  report.afterPins??=await pins();
  await fs.writeFile(path.join(work,'report.json'),JSON.stringify(report,null,2));
  const rows=report.checks.map(c=>'- '+(c.passed?'PASS':'FAIL')+' '+c.name+(c.error?'\n  '+c.error.split('\n')[0]:''));
  await fs.writeFile(path.join(work,'report.md'),['# Native Smart rewards browser check','',report.passed?'PASS':'FAIL',report.qualification,'',...rows,'',
    'Screenshots:',...report.screenshots.map(s=>'- '+s.path),'',report.error||''].join('\n'));
  console.log(JSON.stringify({passed:report.passed,checks:report.checks.map(c=>({name:c.name,passed:c.passed})),
    report:path.join(work,'report.json'),screenshots:report.screenshots,error:report.error,errors:report.errors,failed:report.failedRequests,blocked:report.blockedRequests}));
}
