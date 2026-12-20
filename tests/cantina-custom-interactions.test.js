import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {performance} from 'node:perf_hooks';
import {createDialogueDatabase,validateDatabase} from '../cantina-custom-interactions/database.js';
import {selectCohort,hash} from '../cantina-custom-interactions/cohort.js';
import {createInteractionScheduler} from '../cantina-custom-interactions/scheduler.js';
const raw=JSON.parse(fs.readFileSync(new URL('../assets/cantina-custom-interactions/database.json',import.meta.url))),db=createDialogueDatabase(raw);
const ids=Object.keys(raw.characters);
function input(count=8,definitions=ids){const frames=Array.from({length:count},(_,i)=>({source:'confirmed-snapshot',confirmed:true,profile:{allyCode:String(111111111+i),snapshotRevision:'fixture-1',syncedAt:1,roster:definitions.map((definition,j)=>({definition,instanceId:'owned-'+j,type:1})),rosterCount:definitions.length}}));return {ready:true,frames,scope:{accounts:frames.map(f=>f.profile.allyCode)}};}

// Exercise the unchanged canonical ranking path as an output oracle, with
// only this candidate's retained-prefix shortcut removed from the module.
const cohortSource=fs.readFileSync(new URL('../cantina-custom-interactions/cohort.js',import.meta.url),'utf8');
const canonicalSource=cohortSource.replace(/^  if\(kept\.length>=4\)\{result\.push\(\.\.\.kept\.slice\(0,4\)\);continue;\}\r?\n/m,'');
assert.notEqual(canonicalSource,cohortSource,'Canonical oracle must remove exactly the retained-prefix shortcut');
const canonicalSelectCohort=Function('"use strict";\n'+canonicalSource.replaceAll('export function ','function ')+'\nreturn selectCohort;')();
test('all actual UnitDef characters have individual authored profiles; every directed pair resolves coherent targeted turns',()=>{
 const catalogue=JSON.parse(fs.readFileSync(new URL('../assets/roster/catalogue.json',import.meta.url)));
 assert.deepEqual(ids.filter(k=>catalogue.units[k]).sort(),Object.keys(catalogue.units).filter(k=>catalogue.units[k].type===1).sort());assert(ids.includes('BIBFORTUNA'));assert(ids.includes('ASAJVENTRESS_BOUNTYHUNTER'));
 assert.equal(new Set(ids.map(k=>raw.characters[k].question)).size,ids.length);
 assert.equal(new Set(ids.map(k=>raw.characters[k].answer)).size,ids.length);
 for(const a of ids)for(const b of ids)if(a!==b){const e=db.lookup(a,b);assert(e.turns.length>=2);assert(e.turns.every(t=>t.text.length<=300&&!t.text.includes('{topic}')));if(e.contentClass!=='bespoke'){assert(e.turns[0].text.includes(raw.characters[b].topic));assert.equal(e.turns[1].text,raw.characters[b].answer);assert(e.turns[2].text.includes(raw.characters[a].topic));assert.equal(e.turns[3].text,raw.characters[a].answer);}}
 const audit=db.audit();assert.equal(audit.coveredPairs,ids.length*(ids.length-1));assert(audit.bespokeDirectedPairs>=50);assert.equal(audit.missingPairs.length,0);
});
test('exact variants, deliberate cross-era encounters, verified quotes and user overrides remain distinct',()=>{
 assert.match(db.lookup('LUKESKYWALKER','OLDBENKENOBI').turns[0].text,/father/);
 assert.notEqual(db.lookup('JEDIKNIGHTLUKE','OLDBENKENOBI').turns[0].text,db.lookup('LUKESKYWALKER','OLDBENKENOBI').turns[0].text);
 assert.equal(db.lookup('VADER','ANAKINKNIGHT').source,'user');
 assert.equal(db.lookup('LUKESKYWALKER','GRANDMASTERLUKE').relationship,'same-person-crossover');
 assert.equal(db.lookup('PRINCESSLEIA','HANSOLO',{variant:1}).turns[0].kind,'quote');
 assert.equal(db.lookup('PADMEAMIDALA','ANAKINKNIGHT').source,'user');
 assert.equal(db.lookup('WAMPA','R2D2_LEGENDARY').turns[0].voiceMode,'vocalization-subtitle');
 assert.equal(db.lookup('REY','TUSKENCHIEFTAIN').relationship,'unknown');
 assert.equal(db.lookup('SHIPS_ARE_NOT_CHARACTERS','VADER'),null);
 const copy=structuredClone(raw);copy.exchanges[0].turns[0].kind='quote';assert.throws(()=>validateDatabase(copy),/quotation/);
});
test('four TOTAL per account from entire confirmed ownership; stable on polls, deterministic replay, no duplicate fills',()=>{
 const all=input(),first=selectCohort(all,raw.characters,{seed:'run'});assert.equal(first.length,32);
 for(const key of all.scope.accounts){assert.equal(first.filter(x=>x.accountKey===key).length,4);}
 assert.deepEqual(selectCohort(all,raw.characters,{seed:'run'}),first);
 for(const f of all.frames){f.profile.snapshotRevision='wallet-poll';f.profile.roster.reverse();}
 const poll=selectCohort(all,raw.characters,{seed:'run',previous:first});assert.deepEqual(poll.map(x=>x.id),first.map(x=>x.id));
 const small=selectCohort(input(2,['VADER','R2D2_LEGENDARY']),raw.characters,{seed:'run'});assert.equal(small.length,4);assert.equal(new Set(small.map(x=>x.id)).size,4);
 const selected=new Set();for(let i=0;i<2000;i++)for(const row of selectCohort(input(1),raw.characters,{seed:'seed-'+i}))selected.add(row.definition);
 assert.equal(selected.size,ids.length,'Every unit is in the random selection universe');
 all.scope.accounts.pop();assert.equal(selectCohort(all,raw.characters,{seed:'run',previous:first}).length,28);
});
test('partial/opponent/loaned/shard/duplicate proofs and ships never become actors',()=>{
 for(const mutation of [x=>x.ready=false,x=>x.frames[0].confirmed=false,x=>x.frames[0].profile.rosterPartial=true,x=>x.frames.push(x.frames[0]),x=>x.frames[0].profile.rosterCount=999]){const x=input(1,['VADER']);mutation(x);assert.equal(selectCohort(x,raw.characters,{seed:'s'}).length,0);}
 const x=input(1,['VADER','REY','HANSOLO','LUKESKYWALKER']);x.frames[0].profile.roster[0].loaned=true;x.frames[0].profile.roster[1].instanceId='owned-2';x.frames[0].profile.roster[3].type=2;assert.equal(selectCohort(x,raw.characters,{seed:'s'}).length,0);
});

test('retained recommendations use fresh revisions and ownership objects for all eight accounts',()=>{
 const projection=input(8,ids.slice(0,10)),seed='retained-revisions';
 const previous=selectCohort(projection,raw.characters,{seed}).map(row=>Object.freeze({...row,ownership:Object.freeze({source:'old-proof',confirmed:false,type:2})}));
 for(const frame of projection.frames){frame.profile.snapshotRevision='fresh-'+frame.profile.allyCode;frame.profile.syncedAt=2;frame.profile.roster.reverse();}
 projection.frames.reverse();projection.scope.accounts.reverse();
 const before=structuredClone(projection),actual=selectCohort(projection,raw.characters,{seed,previous});
 assert.deepEqual(actual,canonicalSelectCohort(projection,raw.characters,{seed,previous}));
 assert.equal(actual.length,32,'recommendation remains four per account; the visible NPC cap belongs to the parent');
 assert.deepEqual(actual.map(row=>row.id),previous.map(row=>row.id));
 for(const row of actual){const old=previous.find(item=>item.id===row.id);assert.notEqual(row,old);assert.notEqual(row.ownership,old.ownership);assert.equal(row.revision,'fresh-'+row.accountKey);assert.deepEqual(row.ownership,{source:'confirmed-snapshot',confirmed:true,type:1});}
 assert.deepEqual(projection,before);
});

test('excess and duplicate previous rows retain exactly the first four currently valid unique instances',()=>{
 const projection=input(1,ids.slice(0,8)),profile=projection.frames[0].profile,accountKey=profile.allyCode,seed='retained-excess';
 const old=index=>({id:accountKey+':'+profile.roster[index].instanceId,accountKey,instanceId:profile.roster[index].instanceId,definition:profile.roster[index].definition,revision:'old'});
 const previous=[{...old(4),definition:'WRONG_DEFINITION'},old(5),old(5),{...old(0),accountKey:'999999999'},old(2),old(7),old(0),old(1),old(3),old(6)];
 const before=structuredClone(previous),actual=selectCohort(projection,raw.characters,{seed,previous});
 assert.deepEqual(actual,canonicalSelectCohort(projection,raw.characters,{seed,previous}));
 assert.deepEqual(actual.map(row=>row.instanceId),[5,2,7,0].map(index=>'owned-'+index));
 assert.equal(new Set(actual.map(row=>row.id)).size,4);assert.deepEqual(previous,before);
});

test('removed, invalid and changed owned rows are revalidated before any retained prefix is used',()=>{
 const base=input(1,ids.slice(0,12)),seed='retained-invalid',previous=selectCohort(base,raw.characters,{seed});
 const selected=profile=>profile.roster.find(row=>row.instanceId===previous[0].instanceId);
 const mutations=[
  profile=>{profile.roster=profile.roster.filter(row=>row.instanceId!==previous[0].instanceId);profile.rosterCount=profile.roster.length;},
  profile=>{selected(profile).owned=false;},profile=>{selected(profile).isOwned=false;},
  ...['loaned','borrowed','preview','temporary','npc','isNpc'].map(flag=>profile=>{selected(profile)[flag]=true;}),
  profile=>{selected(profile).type=2;},
  profile=>{profile.roster.push({...selected(profile),instanceId:'another-instance'});profile.rosterCount++;},
  profile=>{profile.roster.find(row=>row.instanceId!==previous[0].instanceId).instanceId=previous[0].instanceId;},
  profile=>{selected(profile).definition=ids[12];}
 ];
 for(const mutate of mutations){
  const projection=structuredClone(base);mutate(projection.frames[0].profile);
  const actual=selectCohort(projection,raw.characters,{seed,previous});
  assert.deepEqual(actual,canonicalSelectCohort(projection,raw.characters,{seed,previous}));
  assert.equal(actual.length,4);assert(!actual.some(row=>row.id===previous[0].id&&row.definition===previous[0].definition));
 }
 for(const mutate of [value=>value.ready=false,value=>value.frames[0].confirmed=false,value=>value.frames[0].source='preview',value=>value.frames[0].profile.rosterPartial=true,value=>value.frames[0].profile.rosterCount++,value=>value.frames.push(value.frames[0])]){
  const projection=structuredClone(base);mutate(projection);
  assert.deepEqual(selectCohort(projection,raw.characters,{seed,previous}),[]);
  assert.deepEqual(selectCohort(projection,raw.characters,{seed,previous}),canonicalSelectCohort(projection,raw.characters,{seed,previous}));
 }
});

test('retained rows cannot outlive account scope changes or a replaced account identity',()=>{
 const projection=input(2,ids.slice(0,8)),seed='retained-scope',previous=selectCohort(projection,raw.characters,{seed});
 projection.scope.accounts=[projection.scope.accounts[1]];
 let actual=selectCohort(projection,raw.characters,{seed,previous});
 assert.deepEqual(actual,canonicalSelectCohort(projection,raw.characters,{seed,previous}));assert.equal(actual.length,4);assert(actual.every(row=>row.accountKey===projection.scope.accounts[0]));
 projection.frames[1].profile.allyCode='222222222';projection.frames[1].profile.snapshotRevision='replacement';projection.scope.accounts=['222222222'];
 actual=selectCohort(projection,raw.characters,{seed,previous});
 assert.deepEqual(actual,canonicalSelectCohort(projection,raw.characters,{seed,previous}));assert.equal(actual.length,4);assert(actual.every(row=>row.accountKey==='222222222'&&row.revision==='replacement'));
});
test('full native coverage separates 459 type-1 definitions from collectible personas; real owned unknown event IDs remain selected',()=>{
 const audit=db.audit();assert.equal(audit.meshCataloguePersonas,351);assert.equal(audit.characters,353);assert.equal(audit.nativeDefinitionCounts.nativeCharacterDefinitions,459);assert(audit.nativeIdentityGaps.length>0);assert.equal(audit.nativeRuntimeCoveredPairs,445*444);assert.equal(audit.fullNativeDirectedPairs,459*458);assert.equal(audit.nativeRuntimePairGaps,12642);
 const pending=audit.nativeIdentityGaps[0].definition,cohort=selectCohort(input(1,[pending,'BIBFORTUNA','ASAJVENTRESS_BOUNTYHUNTER','VADER']),db.ownershipDefinitions,{seed:'new-native'});assert.equal(cohort.length,4);assert(cohort.some(x=>x.definition===pending));assert.equal(db.lookup(pending,'VADER'),null);
 const alias=db.lookup('VADER_JKL_EVENT','OLDBENKENOBI');assert(alias);assert.equal(alias.from,'VADER_JKL_EVENT');assert.equal(alias.turns[0].speaker,'VADER_JKL_EVENT');assert.equal(db.lookup('CT210408_GLE_INHERIT','VADER'),null,'fake Echo event trooper is not silently cast as Echo');
});
function fixture(extra={}){
 const actors=selectCohort(input(1,['LUKESKYWALKER','OLDBENKENOBI']),raw.characters,{seed:'f'});actors.sort((a,b)=>a.definition==='LUKESKYWALKER'?-1:1);
 const seen=[],clears=[],leases=[];let revoked=false;
 const scheduler=createInteractionScheduler({database:db,seed:'s',isOwned:()=>!revoked,isCurrent:()=>true,safePairs:()=>[{a:actors[0],b:actors[1],slot:'safe'}],
  requestConversation:request=>{const l={valid:()=>!l.released,ready:()=>true,restore:r=>l.restores.push(r),release:()=>{l.released=true;l.releases++;},restores:[],releases:0,request};leases.push(l);return l;},onTurn:t=>seen.push(t),onClear:()=>clears.push(1),...extra});
 return {actors,seen,clears,leases,scheduler,revoke(){revoked=true;}};
}
test('coherent turn chain, one speaker at a time, completion restores and cooldown blocks rapid repetition',()=>{
 const f=fixture();for(let now=0;now<40;now+=.1)f.scheduler.update({now,actors:f.actors});
 assert.equal(f.seen.length,3);assert.match(f.seen[0].turn.text,/father/);assert.match(f.seen[1].turn.text,/pilot/);assert.equal(f.clears.length,3);assert.equal(f.leases.length,1);assert.equal(f.leases[0].releases,1);assert.deepEqual(f.leases[0].restores,['complete']);assert.equal(f.scheduler.state(),null);
});
test('the same character pair in another account cannot repeat the same dialogue immediately',()=>{
 const actors=selectCohort(input(2,['LUKESKYWALKER','OLDBENKENOBI']),db.ownershipDefinitions,{seed:'duplicates'});let starts=0;
 const scheduler=createInteractionScheduler({database:db,seed:'same-cast',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[{a:actors[0],b:actors[1]},{a:actors[2],b:actors[3]}],requestConversation:()=>{starts++;return {valid:()=>true,ready:()=>true,restore(){},release(){}};}});
 for(let now=0;now<60;now+=.1)scheduler.update({now,actors});assert.equal(starts,1);assert.equal(scheduler.inspect().definitionPairHistorySize,1);scheduler.dispose();
});
test('privacy, hidden, modal, disable, reduced motion, scope/rig replacement and ownership revocation restore all leases',()=>{
 for(const policy of [{privacy:true},{visible:false},{modal:true},{reducedMotion:true},{scopeRevision:'changed'}]){const f=fixture();f.scheduler.update({now:0,actors:f.actors});f.scheduler.update({now:1,actors:f.actors,...policy});assert.equal(f.scheduler.state(),null);assert.equal(f.leases[0].releases,1);assert.equal(f.clears.length,1);f.scheduler.dispose();assert.equal(f.leases[0].releases,1);}
 const f=fixture();f.scheduler.update({now:0,actors:f.actors});f.revoke();f.scheduler.update({now:1,actors:f.actors});assert.equal(f.scheduler.state(),null);
 const g=fixture();g.scheduler.update({now:0,actors:g.actors});g.scheduler.setEnabled(false);assert.equal(g.leases[0].releases,1);
 const h=fixture();h.scheduler.update({now:0,actors:h.actors});h.scheduler.update({now:1,actors:h.actors.map(x=>({...x}))});assert.equal(h.scheduler.state(),null);
});
test('approach timeout and callback failure clean up; source/native-only request is explicit; stalled audio is bounded',()=>{
 let restored=0,released=0;const f=fixture({requestConversation:r=>{assert.equal(r.exclusive,true);assert.equal(r.posePolicy,'verified-native-only');return {valid:()=>true,ready:()=>false,restore(){restored++;},release(){released++;}};}});f.scheduler.update({now:0,actors:f.actors});f.scheduler.update({now:9,actors:f.actors});assert.equal(restored,1);assert.equal(released,1);
 const g=fixture({onTurn(){throw Error('view failed');}});assert.throws(()=>g.scheduler.update({now:0,actors:g.actors}),/view failed/);assert.equal(g.leases[0].releases,1);
 let stopped=0;const h=fixture({audio:{play:()=>({duration:4,ended:()=>false,stop(){stopped++;}})}});h.scheduler.update({now:0,actors:h.actors});h.scheduler.update({now:33,actors:h.actors});assert.equal(stopped,1);
});
test('lease validity exceptions restore admission and active pose reservations',()=>{
 let restored=0,released=0,fail=false;const lease={valid(){if(fail)throw Error('reservation failed');return true;},ready:()=>true,restore(){restored++;},release(){released++;}};
 const f=fixture({requestConversation:()=>lease});f.scheduler.update({now:0,actors:f.actors});fail=true;assert.throws(()=>f.scheduler.update({now:1,actors:f.actors}),/reservation failed/);assert.equal(restored,1);assert.equal(released,1);assert.equal(f.scheduler.state(),null);
 restored=0;released=0;const g=fixture({requestConversation:()=>lease});assert.equal(g.scheduler.update({now:0,actors:g.actors}),null);assert.equal(restored,1);assert.equal(released,1);
});
test('32 actor scheduling stays bounded and deterministic under eight account fixture load',()=>{
 const actors=selectCohort(input(8),raw.characters,{seed:'perf'}),pairs=actors.flatMap((a,i)=>actors.slice(i+1).map(b=>({a,b}))),times=[];
 const scheduler=createInteractionScheduler({database:db,seed:'perf',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>pairs,requestConversation:()=>null});
 for(let i=0;i<100;i++){const t=performance.now();scheduler.update({now:i,actors});times.push(performance.now()-t);}
 times.sort((a,b)=>a-b);console.log(JSON.stringify({actors:actors.length,candidates:pairs.length,schedulerP95ms:times[94]}));assert(times[94]<100);scheduler.dispose();
});
test('both directed exchanges remain reachable regardless of safe-pair/body enumeration; C1 can start automatically',()=>{
 const actors=['VADER','OLDBENKENOBI'].map((definition,i)=>({id:'111111111:'+i,accountKey:'111111111',instanceId:String(i),definition}));
 let seed;for(let i=0;i<20;i++){const candidate='directed-'+i;if(hash(candidate+'|OLDBENKENOBI|VADER|variant')%2===1){seed=candidate;break;}}assert(seed);
 function run(reverse){const requested=[],turns=[];let visit=0;const scheduler=createInteractionScheduler({database:db,seed,isOwned:()=>true,isCurrent:()=>true,safePairs:rows=>{const order=(reverse!==Boolean(visit%2))?[...rows].reverse():rows;return [{a:order[0],b:order[1],slot:{first:order[0].id}}];},requestConversation:r=>{assert.equal(r.actors[0].id,r.slot.first,'native placement actor order remains unchanged');requested.push({from:r.exchange.from,to:r.exchange.to,id:r.exchange.id});return {valid:()=>true,ready:()=>true,restore(){},release(){}};},onTurn:t=>turns.push(t),pairCooldown:1,speakerCooldown:0,conversationGap:0});
  for(visit=0;visit<8;visit++){const now=visit*2;scheduler.update({now,actors});assert(scheduler.state());scheduler.cancel('test-cycle',now);scheduler.update({now:now+.5,actors});assert.equal(scheduler.state(),null,'unordered pair cooldown is still shared across directions');}
  scheduler.dispose();assert.equal(turns[0].speaker.definition,'OLDBENKENOBI');assert.equal(turns[0].turn.text,'You have made a formidable wall of that armor.');assert.equal(turns[0].caption,'Vader, you have made a formidable wall of that armor.');assert.equal(new Set(requested.map(r=>r.id)).size,4);assert.deepEqual(requested.map(r=>r.from),Array.from({length:8},(_,i)=>i%2?'VADER':'OLDBENKENOBI'));return requested;
 }
 assert.deepEqual(run(false),run(true));
});
