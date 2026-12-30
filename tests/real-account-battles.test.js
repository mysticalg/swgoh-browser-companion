import {test} from 'node:test';
import assert from 'node:assert/strict';
import {missionOutcomeState,questOutcomeState,realBattleRequest,outcomeReceipt} from '../real-account-battles.js';

const id='C01SP:M01:SHP01:4:Mi01';
const mission={id,stars:0,progress:3};
const entry={id,progress:3,cost:8,energyType:3,reason:null};
function data(){return {profile:{allyCode:'111222333',energy:[{type:3,current:16}],questCombat:[{id:'quest-1',kind:'effect-attempt',current:0,target:2,available:true}]},viewAccountCode:'111222333',actionResults:{}};}

test('first clear sends one exact real-account campaign attempt with no refill budget',()=>{
 const d=data();assert.equal(missionOutcomeState(d,mission,[entry]).ready,true);
 assert.deepEqual(realBattleRequest(d,'mission',id),{path:'/api/accounts/action',payload:{allyCode:'111222333',path:'/api/action/campaigns.run',payload:{nodeId:id,maxBattles:1,crystalLimit:0}}});
});
test('locks, unavailable energy, unknown eligibility and active jobs block the first-clear control',()=>{
 for(const [d,m,rows] of [[{...data(),busy:true},mission,[entry]],[{...data(),allAccounts:true},mission,[entry]],[data(),mission,[]],[data(),mission,[{...entry,reason:'Locked parent'}]],[{...data(),profile:{allyCode:'111222333',energy:[]}},mission,[entry]],[data(),{...mission,stars:3},[entry]]])assert.equal(missionOutcomeState(d,m,rows).ready,false);
});
test('success text requires both actual saved progress seven and a verified three-star receipt',()=>{
 for(const row of [{status:'three stars',stars:3},{status:'unverified',stars:3,serverProgressAfter:7},{status:'three stars',stars:1,serverProgressAfter:5}]){
  const d=data();d.actionResults['campaigns.run']={results:[{activity:id,...row}]};assert.notEqual(missionOutcomeState(d,mission,[entry]).verified,true);
 }
 const d=data();d.actionResults['campaigns.run']={results:[{activity:id,status:'three stars',stars:3,serverProgressAfter:7}]};assert.equal(missionOutcomeState(d,mission,[entry]).verified,true);
 d.actionResults['campaigns.run'].error='Account changed';assert.notEqual(missionOutcomeState(d,mission,[entry]).verified,true);
});
test('selected mapped quests use their own account and stop at one battle',()=>{
 assert.deepEqual(realBattleRequest(data(),'quest','quest-1'),{path:'/api/accounts/action',payload:{allyCode:'111222333',path:'/api/action/quests.combat',payload:{questId:'quest-1',maxBattles:1,crystalLimit:0}}});
 const d=data();d.profile.questCombat[0].available=false;assert.equal(realBattleRequest(d,'quest','quest-1'),null);
 d.profile.questCombat[0].available=true;d.profile.questCombat[0].current=2;assert.equal(realBattleRequest(d,'quest','quest-1'),null);
});
test('invalid identity, all-accounts pages, unknown quests and Grand Arena stay outside this control',()=>{
 for(const d of [{...data(),busy:true},{...data(),allAccounts:true},{...data(),viewAccountCode:''}])assert.equal(realBattleRequest(d,'quest','quest-1'),null);
 const d=data();assert.equal(realBattleRequest(d,'quest','unknown'),null);d.profile.questCombat[0].kind='manual-gac';assert.equal(realBattleRequest(d,'quest','quest-1'),null);
});
test('a receipt for another account cannot establish this account outcome',()=>{
 const d=data();d.actionResults['campaigns.run']={accountId:'999888777',results:[{activity:id,status:'three stars',stars:3,serverProgressAfter:7}]};assert.equal(outcomeReceipt(d,'campaigns.run'),null);assert.notEqual(missionOutcomeState(d,mission,[entry]).verified,true);
});

test('an unconfirmed mission result disables another clear instead of spending more energy',()=>{
 const d=data();d.actionResults['campaigns.run']={results:[{activity:id,status:'unverified',reason:'Saved stars did not advance'}]};
 const state=missionOutcomeState(d,mission,[entry]);assert.equal(state.ready,false);assert.match(state.reason,/did not advance/);
});

test('no-progress and ambiguous quest attempts pause the button until saved progress resolves them',()=>{
 for(const result of [{status:'no quest progress',before:0,current:0,battleAttempted:true},{status:'battle-unconfirmed',before:0,battleAttempted:true},{status:'paused after no progress',before:0,battleAttempted:false}]){
  const d=data();d.actionResults['quests.combat']={results:[{questId:'quest-1',...result}]};
  assert.equal(questOutcomeState(d,'quest-1').ready,false);assert.equal(realBattleRequest(d,'quest','quest-1'),null);
  d.profile.questCombat[0].current=1;assert.equal(questOutcomeState(d,'quest-1').ready,true);
 }
});
