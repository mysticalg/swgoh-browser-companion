import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve,sep,extname} from 'node:path';

test('browser decodes all original quest media at their source formats without audible playback',async()=>{
 const {chromium}=await import(process.env.QUEST_TOAST_PLAYWRIGHT_ROOT
  ?pathToFileURL(resolve(process.env.QUEST_TOAST_PLAYWRIGHT_ROOT,'index.mjs')).href:'./browser-test-support.js');
 const root=fileURLToPath(new URL('../assets/quest-toast-native/audio/',import.meta.url));
 const work=fileURLToPath(new URL('../work/quest-toast-native/audio/',import.meta.url));
 const manifest=JSON.parse(await readFile(resolve(root,'manifest.json'),'utf8'));
 const server=createServer(async(req,res)=>{
  const path=resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
  if(!path.startsWith(resolve(root)+sep)){res.writeHead(403).end();return;}
  try{const data=await readFile(path);res.writeHead(200,{'Content-Type':extname(path)==='.wav'?'audio/wav':extname(path)==='.html'?'text/html':'application/json'});res.end(data);}
  catch{res.writeHead(404).end();}
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const base=`http://127.0.0.1:${server.address().port}`;let profile,context;
 try{
  await mkdir(work,{recursive:true});profile=await mkdtemp(resolve(work,'.browser-profile-'));
  context=await chromium.launchPersistentContext(profile,{headless:true,
   ...(process.env.QUEST_TOAST_BROWSER?{executablePath:process.env.QUEST_TOAST_BROWSER}:{}),viewport:{width:1000,height:720}});
  const page=await context.newPage();const errors=[],external=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   if(!route.request().url().startsWith(base+'/')){external.push(route.request().url());await route.abort();}
   else await route.continue();
  });
  await page.goto(base+'/preview.html');
  const decoded=await page.evaluate(async media=>{
   const results=[];
   for(const m of media){
    const bytes=await (await fetch(m.pcmPath)).arrayBuffer();
    const ctx=new OfflineAudioContext(m.wav.channels,m.wav.frames,m.wav.sampleRate);
    const buffer=await ctx.decodeAudioData(bytes);let peak=0,sum=0;
    for(let c=0;c<buffer.numberOfChannels;c++)for(const v of buffer.getChannelData(c)){peak=Math.max(peak,Math.abs(v));sum+=v*v;}
    const source=ctx.createBufferSource();source.buffer=buffer;source.connect(ctx.destination);source.start(0);
    const rendered=await ctx.startRendering();
    results.push({id:m.id,sampleRate:buffer.sampleRate,channels:buffer.numberOfChannels,frames:buffer.length,
     duration:buffer.duration,peak,rms:Math.sqrt(sum/(buffer.length*buffer.numberOfChannels)),renderedFrames:rendered.length});
   }
   return results;
  },manifest.media);
  for(const actual of decoded){
   const expected=manifest.media.find(m=>m.id===actual.id).wav;
   assert.deepEqual([actual.sampleRate,actual.channels,actual.frames],[expected.sampleRate,expected.channels,expected.frames]);
   assert.ok(Math.abs(actual.duration-expected.duration)<1e-9);
   assert.ok(Math.abs(actual.peak-expected.peak)<1e-6);
   assert.ok(Math.abs(actual.rms-expected.rms)<1e-6);
   assert.equal(actual.renderedFrames,expected.frames);
  }
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  await writeFile(resolve(work,'browser-decode-check.json'),JSON.stringify({passed:true,decoded,errors,external,
   audiblePlayback:false,scope:'Loopback source-format decode and OfflineAudioContext render only; no game/account calls or system-volume changes'},null,2)+'\n');
 }finally{
  await context?.close();await new Promise(resolve=>server.close(resolve));
  if(profile&&profile.startsWith(resolve(work)+sep))await rm(profile,{recursive:true,force:true,maxRetries:3});
 }
});
