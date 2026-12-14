import test from 'node:test';import assert from 'node:assert/strict';import {webcrypto,createHash} from 'node:crypto';
import {createVoiceboxSelector,createClassicVoicebox} from '../cantina-custom-interactions/audio/voicebox.js';
const characters={VADER:{type:1},OLDBENKENOBI:{type:1},GENERALKENOBI:{type:1},WICKET:{type:1},PAPLOO:{type:1}},bytes=new Uint8Array([1,2,3]),sha=createHash('sha256').update(bytes).digest('hex');
const clips=[1,2,3].map(i=>({id:String(i).repeat(64),file:String(i).repeat(64)+'.mp3',sha256:sha,status:'cached',mappingReviewed:true,definitions:['VADER']}));
const actor={id:'account:owned-instance',definition:'VADER'};
test('deterministic random matching samples, no immediate repeat, cooldown and exact variant boundaries',()=>{
 const a=createVoiceboxSelector({characters,clips,seed:'f'}),b=createVoiceboxSelector({characters,clips,seed:'f'});let prior=null;
 for(let n=0;n<40;n++){const x=a.choose(actor,n),y=b.choose(actor,n);assert.equal(x.id,y.id);assert.notEqual(x.id,prior);prior=x.id;assert.equal(a.choose(actor,n+.1),null);}
 assert.equal(a.choose({definition:'GENERALKENOBI'},100),null);
 const species=createVoiceboxSelector({characters,clips:[{...clips[0],definitions:['WICKET','PAPLOO'],identityScope:'species-ewok'}]});assert.equal(species.choose({definition:'WICKET'},0).identityScope,'species-ewok');
});
function fixture({fetcher=async()=>new Response(bytes)}={}){let owned=true,current=true,clock=0;const sources=[];const context={state:'running',createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),decodeAudioData:async()=>({duration:2}),createBufferSource(){const s={connect(){},disconnect(){},start(){s.started=true;},stop(){s.stopped=true;}};sources.push(s);return s;}};const player=createClassicVoicebox({context,destination:{},clips,characters,baseURL:'https://private.invalid/classic/',isOwned:()=>owned,isCurrent:()=>current,now:()=>clock,fetcher,crypto:webcrypto});return {player,context,sources,advance(){clock++;},revoke(){owned=false;},scopeChange(){current=false;}};}
test('roster and Cantina clicks share one voice, stop on privacy/mute/scope, reject nonowned and locked audio',async()=>{
 const f=fixture();assert(await f.player.playCharacter(actor,{scope:'roster'}));f.advance();assert(await f.player.playCharacter(actor,{scope:'cantina'}));assert(f.sources[0].stopped);f.player.update({privacy:true});assert(f.sources[1].stopped);
 f.advance();f.player.setMuted(true);assert.equal(await f.player.playCharacter(actor),null);f.player.setMuted(false);assert(await f.player.playCharacter(actor));f.scopeChange();f.player.update();assert(f.sources[2].stopped);
 f.revoke();f.advance();assert.equal(await f.player.playCharacter(actor),null);f.player.dispose();
 const g=fixture();g.context.state='suspended';assert.equal(await g.player.playCharacter(actor),null);assert.equal(g.sources.length,0);
});
test('cancel while loading never produces delayed voice after privacy/scope changes; changed bytes rejected',async()=>{
 let resolve;const f=fixture({fetcher:()=>new Promise(r=>resolve=r)});const pending=f.player.playCharacter(actor);f.player.update({privacy:true});resolve(new Response(bytes));assert.equal(await pending,null);assert.equal(f.sources.length,0);f.player.dispose();
 const g=fixture({fetcher:async()=>new Response(new Uint8Array([7,8,9]))});assert.equal(await g.player.playCharacter(actor),null);assert.equal(g.sources.length,0);g.player.dispose();
});

test('click diagnostics distinguish absent recordings, mute and recording failures without exposing errors',async()=>{
 const f=fixture();assert.equal(await f.player.playCharacter({...actor,definition:'GENERALKENOBI'}),null);assert.deepEqual(f.player.inspect().lastClick,{definition:'GENERALKENOBI',status:'suppressed',reason:'no-matching-clip'});
 f.player.setMuted(true);assert.equal(await f.player.playCharacter(actor),null);assert.equal(f.player.inspect().lastClick.reason,'muted');f.player.setMuted(false);
 assert(await f.player.playCharacter(actor));assert.equal(f.player.inspect().lastClick.status,'playing');f.player.dispose();
 const missing=fixture({fetcher:async()=>new Response('Unavailable',{status:404})});assert.equal(await missing.player.playCharacter(actor),null);assert.equal(missing.player.inspect().lastClick.reason,'fetch');missing.player.dispose();
 const changed=fixture({fetcher:async()=>new Response(new Uint8Array([9]))});assert.equal(await changed.player.playCharacter(actor),null);assert.equal(changed.player.inspect().lastClick.reason,'fingerprint');changed.player.dispose();
 const decode=fixture();decode.context.decodeAudioData=async()=>{throw Error('Private decoder details');};assert.equal(await decode.player.playCharacter(actor),null);assert.deepEqual(decode.player.inspect().lastClick,{definition:'VADER',status:'failed',reason:'decode'});decode.player.dispose();
});

test('an old cancelled load cannot overwrite the newer click diagnostic',async()=>{
 let resolve,requests=0;const f=fixture({fetcher:()=>++requests===1?new Promise(r=>resolve=r):Promise.resolve(new Response(bytes))});const old=f.player.playCharacter(actor);f.advance();assert(await f.player.playCharacter(actor));resolve(new Response(bytes));assert.equal(await old,null);assert.equal(f.player.inspect().lastClick.status,'playing');assert.equal(f.sources.length,1);f.player.dispose();
});
