// Real native audio decoding and trusted UI playback, routed to a silent sink.
// Browser plugin not available; use the installed Playwright/Edge harness.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createServer} from 'vite';
import {chromium} from '@playwright/test';

const root=process.cwd(),work=path.join(root,'work/local-native-audio-check');
await fs.mkdir(work,{recursive:true});
const html=`<!doctype html><title>Local native audio check</title><link rel="icon" href="data:,">
<button id="unlock">Enable sound</button><button id="sound">Sound on</button><dialog id="accountdialog"></dialog>
<script type="module">
const Native=window.AudioContext,AudioElement=window.Audio;
const stats={contexts:0,decodes:[],starts:[],diagnostics:[],media:[]};
window.AudioContext=class {constructor(...args){
 const ctx=new Native(...args);stats.contexts++;
 const sink=ctx.createGain();sink.gain.value=0;sink.connect(ctx.destination);Object.defineProperty(ctx,'destination',{value:sink});
 const decode=ctx.decodeAudioData.bind(ctx);ctx.decodeAudioData=async bytes=>{const b=await decode(bytes);let peak=0;for(const v of b.getChannelData(0))peak=Math.max(peak,Math.abs(v));stats.decodes.push({bytes:bytes.byteLength,duration:b.duration,peak});return b;};
 const create=ctx.createBufferSource.bind(ctx);ctx.createBufferSource=()=>{const s=create(),start=s.start.bind(s);s.start=(...a)=>{stats.starts.push({duration:s.buffer?.duration,pitch:s.playbackRate.value});return start(...a);};return s;};return ctx;
}};
window.Audio=class extends AudioElement {constructor(...a){super(...a);this.muted=true;stats.media.push(this);}};
localStorage.setItem('swgoh-sound-enabled','true');localStorage.setItem('swgoh-sfx-volume','.45');
const ui=await import('/ui-sfx.js'),{mountQuestToastAudio}=await import('/quest-toast-audio.js'),{initCantinaAudio}=await import('/cantina-audio.js');
ui.initNativeSounds();const quest=mountQuestToastAudio({getContext:ui.nativeEffectsContext,enabled:ui.nativeEffectsEnabled,volume:ui.nativeEffectsVolume,onDiagnostic:d=>stats.diagnostics.push(d)});
await initCantinaAudio();await quest.prepare();
window.fixture={ready:true,stats,ui,quest,open(){document.querySelector('dialog').showModal();},close(){document.querySelector('dialog').close();},
 state(){return {contexts:stats.contexts,decodes:stats.decodes,starts:stats.starts,diagnostics:stats.diagnostics,context:ui.nativeEffectsContext()?.state,quest:quest.snapshot(),media:stats.media.map(m=>({src:m.src,readyState:m.readyState,paused:m.paused,loop:m.loop,muted:m.muted}))};},
 async complete(key='complete'){return quest.handleCue({source:'native-serialized-timeline',id:3075011753,eventKey:key,accountCode:'111222333',scheduledAt:Date.now()});},
 mute(v){localStorage.setItem('swgoh-sound-enabled',String(!v));ui.updateSoundEnabled();},destroy(){quest.destroy();ui.nativeEffectsContext()?.close();}};
</script>`;
let server,browser;const errors=[],failed=[],blocked=[],nativeRequests=[];
try {
 server=await createServer({configFile:false,root,appType:'custom',logLevel:'error',
  server:{host:'127.0.0.1',port:0,watch:null},plugins:[{name:'local-audio-proof',configureServer(vite){vite.middlewares.use(async(req,res,next)=>{if(req.url!=='/')return next();res.setHeader('Content-Type','text/html');res.end(await vite.transformIndexHtml('/',html));});}}]});
 await server.listen();const origin='http://127.0.0.1:'+server.httpServer.address().port;
 browser=await chromium.launch({channel:'msedge',headless:true});const page=await browser.newPage();
 page.on('pageerror',e=>errors.push(String(e)));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});page.on('requestfailed',r=>failed.push(r.url()));
 await page.route('**/*',async route=>{
  const request=route.request(),url=new URL(request.url());
  if(request.method()!=='GET'||url.origin!==origin||url.pathname.includes('/api/')){blocked.push(request.url());return route.abort();}
  if(url.pathname.startsWith('/local-native-audio/')){
   const response=await fetch('http://127.0.0.1:5185'+url.pathname),body=Buffer.from(await response.arrayBuffer());
   nativeRequests.push({path:url.pathname,status:response.status,bytes:body.length});
   return route.fulfill({status:response.status,body,contentType:response.headers.get('content-type')||'application/octet-stream'});
  }
  return route.continue();
 });
 await page.goto(origin+'/');await page.waitForFunction(()=>window.fixture?.ready);
 assert.equal(await page.title(),'Local native audio check');assert.equal(await page.locator('vite-error-overlay').count(),0);
 assert.equal(await page.evaluate(()=>fixture.stats.contexts),0);
 await page.click('#unlock');await page.waitForFunction(()=>fixture.state().context==='running');
 await page.evaluate(()=>fixture.open());await page.waitForFunction(()=>fixture.stats.starts.some(s=>Math.abs(s.duration-.4092291666667)<.001));
 await page.evaluate(()=>fixture.close());await page.waitForFunction(()=>fixture.stats.starts.some(s=>Math.abs(s.duration-.9046041666667)<.001));
 assert.equal(await page.evaluate(()=>fixture.ui.playEnergyRefillCue()),true);
 assert.equal(await page.evaluate(()=>fixture.complete()),true);
 await page.waitForFunction(()=>fixture.stats.diagnostics.some(d=>d.id===3075011753&&d.status==='playing'&&d.voices===3));
 await page.waitForFunction(()=>fixture.state().media.length===2&&fixture.state().media.every(m=>m.readyState===4&&!m.paused));
 const before=await page.evaluate(()=>fixture.state());assert.equal(before.contexts,1);assert(before.decodes.every(d=>d.peak>0&&Number.isFinite(d.peak)));assert(before.media.every(m=>m.loop&&m.muted));
 await page.evaluate(()=>fixture.mute(true));assert.equal(await page.evaluate(()=>fixture.ui.playEnergyRefillCue()),false);assert.equal(await page.evaluate(()=>fixture.complete('muted')),false);
 await page.evaluate(()=>fixture.mute(false));assert.equal(await page.evaluate(()=>fixture.complete('muted')),false);
 await page.evaluate(()=>fixture.ui.setSfxVolume(0));assert.equal(await page.evaluate(()=>fixture.complete('effects-zero')),false);await page.evaluate(()=>fixture.ui.setSfxVolume(.45));
 const final=await page.evaluate(()=>fixture.state());await page.evaluate(()=>fixture.destroy());
 assert.deepEqual(errors,[]);assert.deepEqual(failed,[]);assert.deepEqual(blocked,[]);assert(nativeRequests.length>=6&&nativeRequests.every(r=>r.status===200));
 await fs.writeFile(path.join(work,'report.json'),JSON.stringify({passed:true,before,final,nativeRequests,errors,failed,blocked,qualification:'Actual served native files; real WAV decode and trusted UI/quest scheduling through one real AudioContext connected to a zero-gain sink. Ogg channels decode/play muted. No account API, game action, spending or physical speaker audibility test.'},null,2));
 console.log(JSON.stringify({passed:true,contexts:before.contexts,decodedNativeSamples:before.decodes.length,scheduledSources:before.starts.length,channels:before.media.map(m=>({readyState:m.readyState,playing:!m.paused})),nativeRequests:nativeRequests.length,errors,failed,blocked}));
} finally {await browser?.close();await server?.close();}
