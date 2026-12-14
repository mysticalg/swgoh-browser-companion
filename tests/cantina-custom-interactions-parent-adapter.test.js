import test from 'node:test';import assert from 'node:assert/strict';import {createParentAdapter} from '../cantina-custom-interactions/parent-adapter.js';
test('unchanged scene/audio policy does not rescan caption layout or stop voices',()=>{
 let updates=0,stops=0;const adapter=createParentAdapter({database:{},characters:{},seed:'policy',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[],requestConversation:()=>null,voicebox:{stop(){stops++;}},viewFactory:()=>({show(){},hide(){},update(){updates++;},dispose(){}})});
 adapter.setPolicy({muted:true});const before={updates,stops};for(let i=0;i<120;i++)adapter.setPolicy({visible:true,privacy:false,modal:false,muted:true,sceneScope:'cantina'});assert.deepEqual({updates,stops},before);
 adapter.setPolicy({modal:true});assert(updates>before.updates);assert(stops>before.stops);adapter.dispose();
});
test('parent adapter suppresses hidden clicks and disposes injected view without owning audio resources',async()=>{
 let plays=0,disposed=0,stops=0;const adapter=createParentAdapter({database:{},characters:{},seed:'test',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[],requestConversation:()=>null,viewFactory:()=>({show(){},hide(){},update(){},dispose(){disposed++;}}),voicebox:{stop(){stops++;},playCharacter(){plays++;return null;}}});
 adapter.setActors([],'revision');assert.equal(adapter.frame(0),null);adapter.setPolicy({sceneScope:'roster'});await adapter.clickCharacter({},'roster');assert.equal(plays,1);adapter.setPolicy({privacy:true});await adapter.clickCharacter({},'cantina');assert.equal(plays,1);assert.deepEqual(adapter.recommendCohort({}),[]);adapter.dispose();adapter.dispose();assert.equal(disposed,1);assert(stops>0);assert.equal(adapter.frame(1),null);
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
 for(const scope of ['roster','cantina']){expected=scope;adapter.setPolicy({sceneScope:scope});now++;seen.length=0;assert(await adapter.clickCharacter(handle,scope));assert(seen.length>=3);assert(seen.every(s=>s===scope));}
 assert.equal(started,2);adapter.setPolicy({privacy:true,visible:false});adapter.frame(2);assert.equal(lastPolicy.privacy,true);assert.equal(lastPolicy.visible,false);adapter.dispose();voicebox.dispose();
});
test('Cantina to roster hides dedicated controls host, stops dialogue and permits only current scene clicks',async()=>{
 let plays=0,stops=0,hidden=0,viewPolicy;const host={hidden:false};
 const adapter=createParentAdapter({database:{},characters:{},seed:'scope',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[],requestConversation:()=>null,host,dialogueAudio:{stop(){stops++;}},voicebox:{stop(){},playCharacter(){plays++;return {ended:()=>false};}},viewFactory:()=>({show(){},hide(){hidden++;},update(p){viewPolicy=p;},dispose(){}})});
 await adapter.clickCharacter({},'cantina');assert.equal(plays,1);adapter.setPolicy({sceneScope:'roster'});assert(host.hidden);assert.equal(viewPolicy.visible,false);assert(stops>0);assert(hidden>0);
 await adapter.clickCharacter({},'cantina');assert.equal(plays,1);await adapter.clickCharacter({},'roster');assert.equal(plays,2);
 adapter.frame(1);assert.equal(viewPolicy.visible,false);adapter.setPolicy({sceneScope:'hidden'});await adapter.clickCharacter({},'roster');assert.equal(plays,2);
 adapter.setPolicy({sceneScope:'cantina'});assert.equal(host.hidden,false);adapter.setPolicy({muted:true});await adapter.clickCharacter({},'cantina');assert.equal(plays,2);adapter.dispose();assert.equal(host.hidden,false);
});
import fs from 'node:fs';import {createDialogueDatabase} from '../cantina-custom-interactions/database.js';
test('muting stops voices while captions and controls progress; unmuting never replays current lines',()=>{
 const database=createDialogueDatabase(JSON.parse(fs.readFileSync(new URL('../assets/cantina-custom-interactions/database.json',import.meta.url))));
 const actors=['LUKESKYWALKER','OLDBENKENOBI'].map((definition,i)=>({id:'111111111:'+i,accountKey:'111111111',instanceId:String(i),definition}));
 let plays=0,stops=0,shown=[],current=null,releases=0;const host={hidden:false};
 const adapter=createParentAdapter({database,characters:database.ownershipDefinitions,seed:'mute',host,isOwned:()=>true,isCurrent:()=>true,safePairs:rows=>[{a:rows[0],b:rows[1],slot:'safe'}],requestConversation:()=>({valid:()=>true,ready:()=>true,restore(){},release(){releases++;}}),dialogueAudio:{play(){plays++;current={done:false};const sound=current;return {duration:1,ended:()=>sound.done,stop(){sound.done=true;}};},stop(){stops++;if(current)current.done=true;}},voicebox:{stop(){}},viewFactory:()=>({show(t){shown.push(t);},hide(){},update(){},dispose(){}})});
 adapter.setActors(actors,'a');adapter.frame(0);assert.equal(shown.length,1);assert.equal(plays,1);
 adapter.setPolicy({muted:true});assert.equal(host.hidden,false);assert.equal(releases,0);assert(stops>0);assert(current.done);
 for(let t=.1;t<10;t+=.1)adapter.frame(t);assert(shown.length>=2);assert.equal(plays,1);const count=shown.length;
 adapter.setPolicy({muted:false});assert.equal(plays,1);adapter.frame(10);assert.equal(shown.length,count);assert.equal(plays,1);
 adapter.setPolicy({privacy:true});assert(host.hidden);adapter.dispose();
});
test('late cancelled voice load cannot release the newer click audio claim',async()=>{
 const bytes=new Uint8Array([3,1,4]),sha=createHash('sha256').update(bytes).digest('hex'),id='c'.repeat(64);let now=0,owner=null,resolveOld,started=0,requests=0;
 const context={state:'running',createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),decodeAudioData:async()=>({duration:1}),createBufferSource:()=>({connect(){},disconnect(){},start(){started++;},stop(){}})};
 const voicebox=createClassicVoicebox({context,destination:{},clips:[{id,file:id+'.mp3',sha256:sha,status:'cached',mappingReviewed:true,definitions:['VADER']}],characters:{VADER:{type:1}},baseURL:'https://private.invalid/',isOwned:()=>true,isCurrent:()=>true,now:()=>now,crypto:webcrypto,fetcher:()=>++requests===1?new Promise(resolve=>{resolveOld=resolve;}):Promise.resolve(new Response(bytes))});
 const adapter=createParentAdapter({database:{},characters:{},seed:'race',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[],requestConversation:()=>null,voicebox,arbiter:{claim(channel){if(owner&&owner!==channel)return false;owner=channel;return true;},release(channel){if(owner===channel)owner=null;}},viewFactory:()=>({show(){},hide(){},update(){},dispose(){}})});
 const handle={definition:'VADER',id:'account:instance'};const old=adapter.clickCharacter(handle,'cantina');now=1;assert(await adapter.clickCharacter(handle,'cantina'));assert.equal(started,1);assert.equal(owner,'character-click');resolveOld(new Response(bytes));assert.equal(await old,null);assert.equal(owner,'character-click');adapter.dispose();voicebox.dispose();assert.equal(owner,null);
});

test('private Cantina clicks require explicit opt-in while identity UI and all other click gates stay private',async()=>{
 let plays=0,shown=0;const host={hidden:false};let owned=true,current=true;
 const options={database:{},characters:{},seed:'private-click',host,isOwned:()=>owned,isCurrent:()=>current,safePairs:()=>[],requestConversation:()=>null,voicebox:{stop(){},playCharacter(){plays++;return {ended:()=>false};}},viewFactory:()=>({show(){shown++;},hide(){},update(){},dispose(){}})};
 const standard=createParentAdapter(options);standard.setPolicy({privacy:true});assert.equal(await standard.clickCharacter({},'cantina'),null);standard.dispose();
 const adapter=createParentAdapter({...options,characterClicksWhilePrivate:true});adapter.setPolicy({privacy:true});assert(await adapter.clickCharacter({},'cantina'));assert.equal(plays,1);assert(host.hidden);adapter.frame(1);assert.equal(shown,0);
 adapter.setPolicy({sceneScope:'roster'});assert.equal(await adapter.clickCharacter({},'roster'),null);adapter.setPolicy({sceneScope:'cantina'});
 for(const policy of [{modal:true},{visible:false},{muted:true}]){adapter.setPolicy(policy);assert.equal(await adapter.clickCharacter({},'cantina'),null);adapter.setPolicy({modal:false,visible:true,muted:false});}
 owned=false;assert.equal(await adapter.clickCharacter({},'cantina'),null);owned=true;current=false;assert.equal(await adapter.clickCharacter({},'cantina'),null);assert.equal(plays,1);adapter.dispose();
});
