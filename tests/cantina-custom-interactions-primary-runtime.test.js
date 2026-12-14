import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {webcrypto} from 'node:crypto';import {createPrimaryRuntime} from '../cantina-custom-interactions/primary-runtime.js';
const base=new URL('../assets/cantina-custom-interactions/',import.meta.url);
test('runtime owns full confirmed roster, stable four recommendations and shared lazy audio lifecycle',async()=>{
 let context=null,enabled=true,volume=.4,starts=0,closed=0;const calls=[];
 const fake={state:'running',destination:{},createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),createBufferSource:()=>({connect(){},disconnect(){},start(){starts++;},stop(){}}),decodeAudioData:async()=>({duration:1}),close(){closed++;}};
 const fetcher=async url=>{calls.push(url.href);if(url.pathname.endsWith('.json'))return new Response(fs.readFileSync(new URL(url.pathname.replace('/cci/',''),base)));return new Response(new Uint8Array([0]));};
 const runtime=await createPrimaryRuntime({assetBase:'https://private.invalid/cci/',fetcher,nativeEffectsContext:()=>context,nativeEffectsEnabled:()=>enabled,nativeEffectsVolume:()=>volume,isCurrent:()=>true,seed:'runtime',host:{hidden:false},projectHead:()=>null,safePairs:()=>[],requestConversation:()=>null,viewFactory:()=>({show(){},hide(){},update(){},dispose(){}}),crypto:webcrypto});
 const defs=['VADER','OLDBENKENOBI','HANSOLO','LUKESKYWALKER','WICKET','CHEWBACCALEGENDARY'];const projection={ready:true,scope:{accounts:['111111111']},frames:[{source:'confirmed-snapshot',confirmed:true,profile:{allyCode:'111111111',snapshotRevision:'a',syncedAt:1,rosterCount:6,roster:defs.map((definition,i)=>({definition,instanceId:String(i+1),type:1}))}}]};
 const cohort=runtime.confirmedProjection(projection);assert.equal(cohort.length,4);assert.equal(runtime.inspect().ownedInstances,6);assert.deepEqual(runtime.confirmedProjection(projection),cohort);runtime.frame(1);assert.equal(runtime.inspect().audioContextReady,false);
 context=fake;runtime.frame(2);assert(runtime.inspect().audioContextReady);assert.equal(runtime.inspect().readyDialogue,4);runtime.setScenePolicy('roster');
 const unselected=projection.frames[0].profile.roster.find(u=>!cohort.some(c=>c.instanceId===u.instanceId));await runtime.clickCharacter({...unselected,accountKey:'111111111',id:'111111111:'+unselected.instanceId},{scope:'roster'});assert(runtime.inspect().voicebox.coverage[unselected.definition]>0);
 runtime.confirmedProjection({ready:false});assert.equal(runtime.inspect().ownedInstances,0);enabled=false;runtime.frame(3);assert.equal(runtime.inspect().voicebox.muted,true);runtime.dispose();runtime.dispose();assert.equal(closed,0);assert.equal(starts,0);assert.equal(calls.filter(u=>u.endsWith('.json')).length,5);
});
test('versioned metadata paths require exact publication admission IDs and bounded preloading',async()=>{
 const original=JSON.parse(fs.readFileSync(new URL('audio/dialogue-audio-manifest.json',base)));const extra={...original.entries[0],id:'f'.repeat(64),file:'classic/'+ 'f'.repeat(64)+'.mp3'};const expanded={...original,entries:[...original.entries,extra]};const fetched=[];
 const options={assetBase:'https://private.invalid/cci/',metadataPaths:{'audio/dialogue-audio-manifest.json':'metadata/release-002/dialogue.json'},fetcher:async url=>{fetched.push(url.pathname);return new Response(url.pathname.endsWith('/dialogue.json')?JSON.stringify(expanded):fs.readFileSync(new URL(url.pathname.replace('/cci/',''),base)));},nativeEffectsContext:()=>null,isCurrent:()=>true,seed:'release',safePairs:()=>[],requestConversation:()=>null,viewFactory:()=>({show(){},hide(){},update(){},dispose(){}})};
 await assert.rejects(createPrimaryRuntime(options),/unreviewed dialogue expansion/);
 await assert.rejects(createPrimaryRuntime({...options,approvedDialogueIds:original.entries.map(r=>r.id)}),/admission IDs mismatch/);
 const runtime=await createPrimaryRuntime({...options,approvedDialogueIds:expanded.entries.map(r=>r.id),preloadDialogueLimit:5});assert.equal(runtime.inspect().readyDialogue,5);assert(fetched.includes('/cci/metadata/release-002/dialogue.json'));runtime.dispose();
 await assert.rejects(createPrimaryRuntime({...options,metadataPaths:{'database.json':'https://elsewhere.invalid/db.json'}}),/same-origin/);
});

async function privateClickFixture(){
 const bytes=new Uint8Array([4,2,1]),sha=[...new Uint8Array(await webcrypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join(''),id='d'.repeat(64);
 let starts=0,shown=0,conversations=0,resolveClip,current=true,enabled=true;const host={hidden:false};
 const context={state:'running',destination:{},createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),createBufferSource:()=>({connect(){},disconnect(){},start(){starts++;},stop(){}}),decodeAudioData:async()=>({duration:1})};
 const fetcher=async url=>{
  if(url.pathname.endsWith('/audio/dialogue-audio-manifest.json'))return Response.json({entries:[]});
  if(url.pathname.endsWith('/audio/classic-manifest.json'))return Response.json({clips:[{id,file:id+'.mp3',sha256:sha,status:'cached',mappingReviewed:true,definitions:['VADER']}]});
  if(url.pathname.endsWith('.json'))return new Response(fs.readFileSync(new URL(url.pathname.replace('/cci/',''),base)));
  return new Promise(resolve=>{resolveClip=()=>resolve(new Response(bytes));});
 };
 const runtime=await createPrimaryRuntime({assetBase:'https://private.invalid/cci/',fetcher,nativeEffectsContext:()=>context,nativeEffectsEnabled:()=>enabled,isCurrent:()=>current,characterClicksWhilePrivate:true,seed:'private-click',host,projectHead:()=>null,safePairs:actors=>[{a:actors[0],b:actors[1],slot:'safe'}],requestConversation:()=>{conversations++;return {valid:()=>true,ready:()=>true,restore(){},release(){}};},viewFactory:()=>({show(){shown++;},hide(){},update(){},dispose(){}}),crypto:webcrypto});
 const handles=['VADER','OLDBENKENOBI'].map((definition,i)=>({id:'111111111:'+(i+1),accountKey:'111111111',instanceId:String(i+1),definition}));
 runtime.confirmedProjection({ready:true,scope:{accounts:['111111111']},frames:[{source:'confirmed-snapshot',confirmed:true,profile:{allyCode:'111111111',snapshotRevision:'private',syncedAt:1,rosterCount:2,roster:handles}}]});
 runtime.setActors(handles,'private');runtime.setScenePolicy('cantina',true,true);runtime.frame(0);
 return {runtime,handle:handles[0],host,resolve:()=>resolveClip(),starts:()=>starts,shown:()=>shown,conversations:()=>conversations,setCurrent:value=>{current=value;},setEnabled:value=>{enabled=value;}};
}

test('explicit private Cantina click survives pending and playing frames without enabling conversations or captions',async()=>{
 const fixture=await privateClickFixture(),{runtime}=fixture;
 try{
  const pending=runtime.clickCharacter(fixture.handle,{scope:'cantina'});assert.equal(runtime.inspect().voicebox.pending,1);
  for(const now of [.1,.2,.3])runtime.frame(now);assert.equal(runtime.inspect().voicebox.pending,1);fixture.resolve();assert(await pending);assert.equal(fixture.starts(),1);
  runtime.frame(.4);runtime.frame(.5);assert(runtime.inspect().voicebox.active);assert(fixture.host.hidden);assert.equal(fixture.shown(),0);assert.equal(fixture.conversations(),0);
  runtime.setScenePolicy('roster',true,true);assert.equal(runtime.inspect().voicebox.active,null);assert.equal(await runtime.clickCharacter(fixture.handle,{scope:'roster'}),null);
 }finally{runtime.dispose();}
});

test('private pending Cantina clips still cancel on scope, modal, mute, ownership and current-actor changes',async()=>{
 for(const transition of [f=>f.runtime.setScenePolicy('roster',true,true),f=>f.runtime.setScenePolicy('cantina',true,true,true),f=>f.setEnabled(false),f=>f.runtime.confirmedProjection({ready:false}),f=>f.setCurrent(false)]){
  const fixture=await privateClickFixture(),{runtime}=fixture;
  try{const pending=runtime.clickCharacter(fixture.handle,{scope:'cantina'});runtime.frame(.1);transition(fixture);runtime.frame(.2);fixture.resolve();assert.equal(await pending,null);assert.equal(fixture.starts(),0);assert.equal(runtime.inspect().voicebox.active,null);assert.equal(fixture.shown(),0);assert.equal(fixture.conversations(),0);}finally{runtime.dispose();}
 }
});
