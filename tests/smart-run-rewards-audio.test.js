import test from 'node:test';import assert from 'node:assert/strict';
import {createSmartRunRewardsAudio} from '../smart-run-rewards-audio.js';
function fixture(){
 const sources=[],gains=[],ducks=[],diagnostics=[];let on=true,context=null,level={music:.25,effects:.45},fetches=0,decodes=0;
 const ctx={state:'running',currentTime:10,destination:{},decodeAudioData:async()=>{decodes++;return {duration:2};},
  createGain(){const gain={gain:{value:0},connect(){},disconnect(){}};gains.push(gain);return gain;},
  createBufferSource(){const source={playbackRate:{value:1},starts:[],stops:0,connect(){},disconnect(){},start(t){this.starts.push(t);},stop(){this.stops++;}};sources.push(source);return source;}};
 const audio=createSmartRunRewardsAudio({getContext:()=>context,enabled:()=>on,volume:bus=>level[bus],fetchBuffer:async()=>{fetches++;return new ArrayBuffer(4);},onMusic:v=>ducks.push(v),onDiagnostic:d=>diagnostics.push(d)});
 return {audio,ctx,sources,gains,ducks,diagnostics,unlock(){context=ctx;},on(v){on=v;audio.sync();},volume(bus,v){level[bus]=v;audio.sync();},get fetches(){return fetches;},get decodes(){return decodes;}};
}
const program={tracks:[{url:'native-victory.wav',bus:'music',start:0,gain:.8,rate:1},{url:'native-reveal.wav',bus:'effects',start:.3,gain:.5,rate:1.1}]};
test('uses only injected unlocked context, recovered timing/gains and finite natural tails',async()=>{
 const f=fixture();assert.equal(await f.audio.play(program,'cold'),false);assert.equal(f.fetches,0);
 assert.equal(await f.audio.prepare(program),true);assert.equal(f.fetches,2);assert.equal(f.decodes,0);
 f.unlock();assert.equal(await f.audio.play(program,'fresh'),true);assert.equal(f.fetches,2);assert.equal(f.decodes,2);
 assert(f.sources.every(s=>s.starts.length===1));assert(Math.abs(f.sources[0].starts[0]-10.025)<1e-9);assert(Math.abs(f.sources[1].starts[0]-10.325)<1e-9);assert.deepEqual(f.gains.map(g=>g.gain.value),[.2,.225]);
 assert.equal(f.sources[1].playbackRate.value,1.1);assert.deepEqual(f.ducks,[true]);
 f.sources[0].onended();assert.deepEqual(f.ducks,[true,false]);assert.equal(f.sources[0].stops,0);
 f.sources[1].onended();assert.equal(f.audio.snapshot().voices,0);f.audio.destroy();
});
test('master mute cancels playback; restoring sound never replays an old completion',async()=>{
 const f=fixture();f.unlock();await f.audio.play(program,'one');f.on(false);assert.equal(f.audio.snapshot().voices,0);assert.deepEqual(f.ducks,[true,false]);
 assert.equal(await f.audio.play(program,'muted'),false);f.on(true);assert.equal(await f.audio.play(program,'muted'),false);
 assert.equal(await f.audio.play(program,'two'),true);f.volume('music',.6);assert.equal(f.gains.at(-2).gain.value,.48);f.audio.destroy();
});
test('all-zero volume, invalid programs and duplicate keys cannot create voices',async()=>{
 const f=fixture();f.unlock();f.volume('music',0);f.volume('effects',0);assert.equal(await f.audio.play(program,'zero'),false);assert.equal(f.fetches,0);
 f.volume('music',.25);assert.equal(await f.audio.play({tracks:[{...program.tracks[0],start:NaN}]},'invalid'),false);
 assert.equal(await f.audio.play(program,'fresh'),true);assert.equal(await f.audio.play(program,'fresh'),false);assert.equal(f.sources.length,2);f.audio.destroy();
});
test('a missing required layer skips the whole group without ducking or partial playback',async()=>{
 let attempts=0;const f=fixture();f.unlock();const audio=createSmartRunRewardsAudio({getContext:()=>f.ctx,enabled:()=>true,volume:()=>.4,fetchBuffer:async()=>{if(++attempts===2)throw Error('missing');return new ArrayBuffer(1);},onMusic:v=>f.ducks.push(v)});
 assert.equal(await audio.play(program,'missing'),false);assert.equal(f.sources.length,0);assert.deepEqual(f.ducks,[]);audio.destroy();
});
test('closing during decode cancels the pending program and never starts it later',async()=>{
 let resolve;const f=fixture();f.unlock();f.ctx.decodeAudioData=()=>new Promise(r=>{resolve=r;});
 const pending=f.audio.play({tracks:[program.tracks[0]]},'pending');await new Promise(r=>setTimeout(r,0));f.audio.stop();resolve({duration:2});
 assert.equal(await pending,false);assert.equal(f.sources.length,0);assert.deepEqual(f.ducks,[]);f.audio.destroy();
});
test('finite source trims and gain automation are retained independently of the live volume slider',async()=>{
 const f=fixture();f.unlock();const values=[];
 const original=f.ctx.createGain;f.ctx.createGain=()=>{const g=original();Object.assign(g.gain,{setValueAtTime:(v,t)=>values.push(['set',v,t]),linearRampToValueAtTime:(v,t)=>values.push(['linear',v,t]),setValueCurveAtTime:(v,t,d)=>values.push(['curve',[...v],t,d])});return g;};
 f.ctx.createBufferSource=()=>{const s={playbackRate:{value:1},connect(){},disconnect(){},start(...a){this.args=a;},stop(){}};f.sources.push(s);return s;};
 const track={url:'source.wav',bus:'music',start:.2,gain:.8,rate:1,offset:0,duration:2,automation:[{type:'gain',timeBasis:'source-seconds',points:[{time:0,value:1,sourceInterp:9},{time:1,value:1,sourceInterp:7},{time:2,value:0,sourceInterp:9}]}]};
 assert.equal(await f.audio.play({tracks:[track]},'automation'),true);
 assert.deepEqual(f.sources[0].args,[10.225,0,2]);assert.equal(values[2][0],'curve');assert.equal(values[2][1].length,129);assert.equal(values[2][3],1);
 const before=JSON.stringify(values);f.volume('music',.7);assert.equal(f.gains[0].gain.value,.8*.7);assert.equal(JSON.stringify(values),before);f.audio.destroy();
});
