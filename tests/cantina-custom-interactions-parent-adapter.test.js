import test from 'node:test';import assert from 'node:assert/strict';import {createParentAdapter} from '../cantina-custom-interactions/parent-adapter.js';
test('parent adapter suppresses hidden clicks and disposes injected view without owning audio resources',async()=>{
 let plays=0,disposed=0,stops=0;const adapter=createParentAdapter({database:{},characters:{},seed:'test',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[],requestConversation:()=>null,viewFactory:()=>({show(){},hide(){},update(){},dispose(){disposed++;}}),voicebox:{stop(){stops++;},playCharacter(){plays++;return null;}}});
 adapter.setActors([],'revision');assert.equal(adapter.frame(0),null);await adapter.clickCharacter({},'roster');assert.equal(plays,1);adapter.setPolicy({privacy:true});await adapter.clickCharacter({},'cantina');assert.equal(plays,1);assert.deepEqual(adapter.recommendCohort({}),[]);adapter.dispose();adapter.dispose();assert.equal(disposed,1);assert(stops>0);assert.equal(adapter.frame(1),null);
});
import {createClassicVoicebox} from '../cantina-custom-interactions/audio/voicebox.js';
import {createHash,webcrypto} from 'node:crypto';
test('adapter passes roster and cantina options to the real voicebox and forwards view privacy',async()=>{
 const bytes=new Uint8Array([1,2,3]),sha=createHash('sha256').update(bytes).digest('hex'),id='b'.repeat(64);let now=0,expected='roster',started=0,lastPolicy;const seen=[];
 const isCurrent=(handle,scope)=>{seen.push(scope);return scope===expected;};
 const context={state:'running',createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),decodeAudioData:async()=>({duration:1}),createBufferSource:()=>({connect(){},disconnect(){},start(){started++;},stop(){}})};
 const voicebox=createClassicVoicebox({context,destination:{},clips:[{id,file:id+'.mp3',sha256:sha,status:'cached',mappingReviewed:true,definitions:['VADER']}],characters:{VADER:{type:1}},baseURL:'https://private.invalid/',isOwned:()=>true,isCurrent,now:()=>now,crypto:webcrypto,fetcher:async()=>new Response(bytes)});
 const adapter=createParentAdapter({database:{},characters:{},seed:'test',isOwned:()=>true,isCurrent,safePairs:()=>[],requestConversation:()=>null,voicebox,viewFactory:()=>({show(){},hide(){},update(policy){lastPolicy=policy;},dispose(){}})});
 const handle={id:'account:instance',accountKey:'account',instanceId:'instance',definition:'VADER'};
 for(const scope of ['roster','cantina']){expected=scope;now++;seen.length=0;assert(await adapter.clickCharacter(handle,scope));assert(seen.length>=3);assert(seen.every(s=>s===scope));}
 assert.equal(started,2);adapter.setPolicy({privacy:true,visible:false});adapter.frame(2);assert.equal(lastPolicy.privacy,true);assert.equal(lastPolicy.visible,false);adapter.dispose();voicebox.dispose();
});
