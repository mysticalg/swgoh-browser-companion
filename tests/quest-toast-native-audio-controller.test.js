import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {createQuestToastNativeAudio} from '../quest-toast-native-audio-controller.js';
const manifest=JSON.parse(await fs.readFile(new URL('../assets/quest-toast-native/audio/manifest.json',import.meta.url),'utf8'));
const ids={intro:3785449956,outro:712340649,start:774923230,end:210683367,complete:3075011753};
const event=name=>manifest.events.find(e=>e.id===ids[name]);
const urls=Object.fromEntries(manifest.media.map(m=>[m.id,String(m.id)]));
function cue(name,key='toast:1',account='111222333',extra={}){return {id:ids[name],name:event(name).name,eventKey:key,accountCode:account,source:'native-serialized-timeline',scheduledAt:1000,...extra};}
function deferred(){let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};}
class FakeContext{
 constructor(){this.currentTime=10;this.state='running';this.destination={};this.sources=[];this.gains=[];this.resumeCalls=0;}
 createGain(){const gain={gain:{value:1,setValueAtTime(v,t){this.value=v;this.at=t;}},connections:[],connect(target){this.connections.push(target);},disconnect(){this.disconnected=true;}};this.gains.push(gain);return gain;}
 createBufferSource(){const source={playbackRate:{value:1},starts:[],stops:[],connections:[],connect(target){this.connections.push(target);},disconnect(){this.disconnected=true;},start(...args){this.starts.push(args);},stop(...args){this.stops.push(args);},finish(){this.onended?.();}};this.sources.push(source);return source;}
 decodeAudioData(bytes){const id=new DataView(bytes).getUint32(0),media=manifest.media.find(m=>m.id===id);return Promise.resolve({duration:media.wav.duration,id});}
 resume(){this.resumeCalls++;throw Error('The player must never resume its context');}
}
function harness(extra={}){
 const ctx=new FakeContext(),fetches=[];let on=true,level=.45,current=ctx,time=1000;
 const controller=createQuestToastNativeAudio({manifest,mediaUrls:urls,getContext:()=>current,enabled:()=>on,volume:()=>level,now:()=>time,fetchBuffer:async url=>{fetches.push(url);const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,Number(url));return bytes;},...extra});
 return {ctx,controller,fetches,setEnabled(v){on=v;},setVolume(v){level=v;},setContext(v){current=v;},setTime(v){time=v;}};
}
test('native intro/outro share exact media with distinct graph gains and retain natural tails',async()=>{
 const h=harness();assert.equal(await h.controller.handleCue(cue('intro')),true);assert.equal(await h.controller.handleCue(cue('outro')),true);
 assert.deepEqual(h.fetches,['29994940']);assert.equal(h.ctx.sources.length,2);assert.equal(h.ctx.sources[0].buffer,h.ctx.sources[1].buffer);
 assert.deepEqual(h.ctx.sources.map(s=>s.connections[0].gain.value),[10**(-34/20),10**(-43/20)]);
 assert.ok(h.ctx.sources.every(s=>s.playbackRate.value===1&&s.starts[0].length===1&&s.stops.length===0&&!s.loop));assert.equal(h.ctx.resumeCalls,0);h.controller.destroy();
});
test('completion starts three prepared layers atomically with exact gains/pitch and releases natural voices',async()=>{
 const h=harness();assert.equal(await h.controller.handleCue(cue('complete')),true);assert.equal(h.ctx.sources.length,3);
 assert.deepEqual(h.ctx.sources.map(s=>s.starts[0][0]),[10.05,10.05,10.05]);
 assert.deepEqual(h.ctx.sources.map(s=>s.playbackRate.value),event('complete').layers.map(l=>2**(l.pitchCents/1200)));
 assert.deepEqual(h.ctx.sources.map(s=>s.connections[0].gain.value),event('complete').layers.map(l=>l.staticHierarchyLinearGain));
 assert.ok(h.ctx.sources.every(s=>s.stops.length===0));for(const source of h.ctx.sources)source.finish();assert.equal(h.controller.snapshot().voices,0);assert.equal(h.controller.snapshot().reserved,0);h.controller.destroy();
});
test('progress has50 finite full-source passes; end stops only target plus matching account/emitter',async()=>{
 const h=harness();await h.controller.handleCue(cue('start','one'));await h.controller.handleCue(cue('start','two'));await h.controller.handleCue(cue('start','one','444555666'));
 const [first,otherEmitter,otherAccount]=h.ctx.sources;assert.equal(first.loop,true);assert.equal(first.loopStart,0);assert.equal(first.loopEnd,first.buffer.duration);
 assert.equal(first.stops[0][0],10.05+first.buffer.duration*50/(2**(300/1200)));
 const count=h.fetches.length;assert.equal(await h.controller.handleCue(cue('end','one')),true);assert.equal(h.fetches.length,count);assert.equal(first.stops.at(-1)[0],10);assert.equal(first.disconnected,true);
 assert.equal(otherEmitter.stops.length,1);assert.equal(otherAccount.stops.length,1);assert.equal(h.controller.snapshot().voices,2);h.controller.destroy();
});
test('native Stop_E_O cancels progress loading before decode without starting a late voice',async()=>{
 const pending=deferred(),h=harness({fetchBuffer:()=>pending.promise});const start=h.controller.handleCue(cue('start'));await Promise.resolve();
 assert.equal(await h.controller.handleCue(cue('end')),true);const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,1021069278);pending.resolve(bytes);
 assert.equal(await start,false);assert.equal(h.ctx.sources.length,0);assert.equal(h.controller.snapshot().groups,0);h.controller.destroy();
});
test('mute sync cancels pending/active voices and consumes cues so re-enable does not replay',async()=>{
 const wait=deferred(),h=harness({fetchBuffer:()=>wait.promise});const pending=h.controller.handleCue(cue('intro'));await Promise.resolve();h.setEnabled(false);h.controller.sync();h.setEnabled(true);h.controller.sync();
 const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,29994940);wait.resolve(bytes);assert.equal(await pending,false);assert.equal(await h.controller.handleCue(cue('intro')),false);assert.equal(h.ctx.sources.length,0);h.controller.destroy();
});
test('live volume updates only the Effects master; zero volume and destroy stop all voices',async()=>{
 const h=harness();await h.controller.handleCue(cue('complete'));h.setVolume(.2);h.controller.sync();assert.equal(h.ctx.gains[0].gain.value,.2);assert.deepEqual(h.ctx.sources.map(s=>s.connections[0].gain.value),event('complete').layers.map(l=>l.staticHierarchyLinearGain));
 h.setVolume(0);h.controller.sync();assert.ok(h.ctx.sources.every(s=>s.stops.length===1&&s.disconnected));h.controller.destroy();h.controller.destroy();assert.equal(await h.controller.handleCue(cue('intro','new')),false);assert.equal(h.controller.snapshot().cached,0);
});
test('missing/suspended context performs no fetch/unlock and context swaps invalidate pending starts',async()=>{
 const h=harness();h.setContext(null);assert.equal(await h.controller.handleCue(cue('intro')),false);assert.equal(h.fetches.length,0);h.setContext(h.ctx);h.ctx.state='suspended';assert.equal(await h.controller.handleCue(cue('intro','suspended')),false);assert.equal(h.ctx.resumeCalls,0);h.controller.destroy();
 const wait=deferred(),other=harness({fetchBuffer:()=>wait.promise});const pending=other.controller.handleCue(cue('intro'));other.setContext(new FakeContext());const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,29994940);wait.resolve(bytes);assert.equal(await pending,false);assert.equal(other.ctx.sources.length,0);other.controller.destroy();
});
test('capacity is reserved during decode and failed completion layers never play a partial group',async()=>{
 const wait=deferred(),h=harness({maxVoices:3,fetchBuffer:()=>wait.promise});const pending=h.controller.handleCue(cue('complete'));assert.equal(h.controller.snapshot().reserved,3);assert.equal(await h.controller.handleCue(cue('intro')),false);wait.reject(Error('unavailable'));assert.equal(await pending,false);assert.equal(h.ctx.sources.length,0);assert.equal(h.controller.snapshot().groups,0);h.controller.destroy();
 const fail=harness();let calls=0;fail.ctx.decodeAudioData=()=>++calls===3?Promise.reject(Error('bad third layer')):Promise.resolve({duration:1});assert.equal(await fail.controller.handleCue(cue('complete')),false);assert.equal(fail.ctx.sources.length,0);fail.controller.destroy();
});
test('deduplication is account scoped and bounded; malformed/stale cue never gets an audible retry',async()=>{
 const h=harness({maxSeen:16});assert.equal(await h.controller.handleCue(cue('intro')),true);assert.equal(await h.controller.handleCue(cue('intro')),false);assert.equal(await h.controller.handleCue(cue('intro','toast:1','444555666')),true);
 assert.equal(await h.controller.handleCue(cue('intro','bad','111222333',{name:'wrong'})),false);assert.equal(await h.controller.handleCue(cue('intro','stale','111222333',{scheduledAt:-10000})),false);
 for(const source of h.ctx.sources)source.finish();for(let i=0;i<24;i++){await h.controller.handleCue(cue('intro',`event:${i}`));h.ctx.sources.at(-1).finish();}assert.equal(h.controller.snapshot().seen,16);assert.equal(h.controller.snapshot().cached,1);assert.equal(h.controller.snapshot().voices,0);h.controller.destroy();
});
test('fetch/decode failures skip whole event without fallback; a future distinct event may load again',async()=>{
 let first=true;const h=harness({fetchBuffer:async url=>{if(first){first=false;throw Error('offline');}const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,Number(url));return bytes;}});
 assert.equal(await h.controller.handleCue(cue('intro')),false);assert.equal(await h.controller.handleCue(cue('intro')),false);assert.equal(h.ctx.sources.length,0);assert.equal(await h.controller.handleCue(cue('intro','new')),true);h.controller.destroy();
});
test('destroy invalidates a pending decode; failed layer scheduling never opens the atomic group gate',async()=>{
 const wait=deferred(),h=harness({fetchBuffer:()=>wait.promise});const pending=h.controller.handleCue(cue('intro'));h.controller.destroy();const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,29994940);wait.resolve(bytes);assert.equal(await pending,false);assert.equal(h.ctx.sources.length,0);
 const fail=harness(),create=fail.ctx.createBufferSource.bind(fail.ctx);let count=0;fail.ctx.createBufferSource=()=>{const source=create();if(++count===2)source.start=()=>{throw Error('schedule failed');};return source;};
 assert.equal(await fail.controller.handleCue(cue('complete')),false);assert.equal(fail.controller.snapshot().voices,0);assert.equal(fail.ctx.gains[1].gain.value,0);assert.ok(fail.ctx.sources.every(s=>s.disconnected));fail.controller.destroy();
});
test('bounded raw preparation works before context unlock and survives the first context without fetching on cue',async()=>{
 const h=harness();h.setContext(null);h.setEnabled(false);assert.equal(await h.controller.prepare(),false);assert.equal(h.fetches.length,0);h.setEnabled(true);assert.equal(await h.controller.prepare(),true);assert.equal(h.fetches.length,5);assert.equal(h.ctx.sources.length,0);assert.equal(h.ctx.gains.length,0);assert.equal(h.ctx.resumeCalls,0);assert.equal(h.controller.snapshot().prepared,5);
 h.setTime(5000);h.setContext(h.ctx);assert.equal(await h.controller.handleCue(cue('complete','fresh','111222333',{scheduledAt:5000})),true);assert.equal(h.fetches.length,5);assert.equal(h.ctx.sources.length,3);assert.equal(h.controller.snapshot().cached,3);assert.equal(await h.controller.prepare(),true);assert.equal(h.fetches.length,5);h.controller.destroy();assert.equal(h.controller.snapshot().prepared,0);
});
test('diagnostics identify cold media age rejection while preserving the no-stale-replay guard',async()=>{
 const pending=deferred(),diagnostics=[],h=harness({fetchBuffer:()=>pending.promise,onDiagnostic:d=>diagnostics.push(d)});const play=h.controller.handleCue(cue('intro'));h.setTime(2501);const bytes=new ArrayBuffer(4);new DataView(bytes).setUint32(0,29994940);pending.resolve(bytes);assert.equal(await play,false);assert.equal(h.ctx.sources.length,0);assert.equal(diagnostics.at(-1).reason,'media-load-stale');assert.equal(diagnostics.at(-1).ageMs,1501);assert.equal(await h.controller.handleCue(cue('intro')),false);assert.equal(diagnostics.at(-1).reason,'duplicate');h.controller.destroy();
});
test('busy-renderer scheduling drift keeps the whole native group gated until the50ms commit time',async()=>{
 const diagnostics=[],h=harness({onDiagnostic:d=>diagnostics.push(d)}),create=h.ctx.createBufferSource.bind(h.ctx);
 h.ctx.createBufferSource=()=>{const source=create(),start=source.start.bind(source);source.start=(...args)=>{h.ctx.currentTime+=.008;start(...args);};return source;};
 assert.equal(await h.controller.handleCue(cue('complete')),true);assert.equal(h.ctx.gains[1].gain.value,1);assert.equal(diagnostics.at(-1).status,'playing');assert.deepEqual(h.ctx.sources.map(s=>s.starts[0][0]),[10.05,10.05,10.05]);h.controller.destroy();
});
