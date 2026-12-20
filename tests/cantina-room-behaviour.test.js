import test from 'node:test';import assert from 'node:assert/strict';import * as T from 'three';
import {selectCohort} from '../cantina-custom-interactions/cohort.js';
import {limitCantinaCohort} from '../cantina-population-limit.js';
import {createFacingConversation} from '../cantina-conversation-facing.js';
import {rosterRoomInput} from '../roster-room-feed.js';

test('duplicate recent unlocks fall back to each accounts next recorded unlock and stay unique across extra seats',()=>{
 const definitions=['VADER','REY','HANSOLO','MACEWINDU','OLDBENKENOBI','LUKESKYWALKER'],characters=Object.fromEntries(definitions.map(d=>[d,{type:1}])),accounts=['111111111','222222222','333333333'];
 const frames=accounts.map((allyCode,i)=>({source:'confirmed-snapshot',confirmed:true,profile:{allyCode,snapshotRevision:'r1',syncedAt:1,rosterCount:6,roster:definitions.map((definition,j)=>({definition,instanceId:allyCode+'-'+j})),cantinaUnlockHistory:{source:'confirmed-owned-additions',baselineEstablished:true,events:[{definition:'VADER',sequence:3,observedAt:1,revision:'r1'},{definition:definitions[i+1],sequence:2,observedAt:1,revision:'r1'}]}}})),input={ready:true,scope:{accounts},frames};
 const rows=selectCohort(input,characters,{seed:'stable',uniqueDefinitions:true});
 assert.equal(rows[0].definition,'VADER');assert.equal(rows[1].definition,'HANSOLO');assert.equal(rows[2].definition,'MACEWINDU');assert.equal(rows.length,6);assert.equal(new Set(rows.map(r=>r.definition)).size,6);
 assert.deepEqual(selectCohort(input,characters,{seed:'stable',uniqueDefinitions:true,previous:rows}),rows);
 assert.equal(new Set(limitCantinaCohort(rows,5).map(r=>r.definition)).size,5);
});

test('confirmed unlock ordering survives projection without using a portrait or inventing baseline history',()=>{
 const history={source:'confirmed-owned-additions',baselineEstablished:true,events:[{definition:'VADER',sequence:1,observedAt:2,revision:'r'}]},row={allyCode:'111111111',snapshotRevision:'r',syncedAt:2,rosterCount:1,roster:[{definition:'VADER',instanceId:'one'}],cantinaUnlockHistory:history};
 assert.deepEqual(rosterRoomInput({all:true,status:{savedAccounts:[{allyCode:row.allyCode}],profile:row}}).frames[0].profile.cantinaUnlockHistory,history);
});

test('first speaker turns before speech; listener starts turning only after speech begins, then cleanup releases both',()=>{
 const make=(id,definition,x)=>({id,definition,root:new T.Group()});const a=make('a','VADER'),b=make('b','REY');a.root.position.x=-1;b.root.position.x=1;a.root.rotation.y=b.root.rotation.y=0;
 const speaking=new Map();let held=0;const lease=createFacingConversation({actors:[a,b],exchange:{turns:[{speaker:'VADER'}]},isCurrent:()=>true,claim:rows=>held+=rows.length,release:rows=>held-=rows.length,setYaw:(h,yaw)=>{h.root.rotation.y=yaw;},setSpeaking:(h,value)=>speaking.set(h.id,value)});
 let now=0;while(!lease.ready()&&now<3){lease.update(now);now+=.05;assert.equal(b.root.rotation.y,0,'listener must not pre-turn');}
 assert(lease.ready());lease.onTurn({speaker:a});lease.update(now+.05);assert.notEqual(b.root.rotation.y,0);assert.equal(speaking.get('a'),true);assert.equal(speaking.get('b'),false);
 lease.onTurn({speaker:b});assert.equal(speaking.get('b'),true);assert.equal(speaking.get('a'),false);lease.restore();lease.release();lease.release();assert.equal(held,0);assert([...speaking.values()].every(v=>v===false));
});
