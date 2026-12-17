import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { OwnedPracticeSession } from '../manual-battle/owned-practice.js';
import { nativeCooldown, nativeCooldownDefinition, nativeTargetValid } from '../manual-battle/native-rules.js';

function unit(overrides={}) { return {instanceId:'exact-instance',baseId:'ANAKINKNIGHT',owned:true,alignment:'light',nativeKnown:true,combatType:1,name:'Anakin',modelKind:'anakin',
  stats:{maxHealth:5000,protection:100,speed:200,physicalDamage:1000,source:'Explicit synthetic owner fixture'},...overrides}; }
function start(units=[unit()],alignment='light') {const s=new OwnedPracticeSession();s.start({accountId:'fixture-A',rosterRevision:1,alignment,units});return s;}
test('ported restricted native leaves match read-only Python evidence across edge cases',()=>{
  const cases=[[-2147483648,32767,true],[-1,3,false],[0,3,true],[3,3,true],[2147483647,1000,true],[9,3,false]];
  const native=spawnSync('python',['-B','-c',"import sys,json;sys.path.insert(0,'helper');import journey_turns;from journey_targeting import valid;from types import SimpleNamespace;cases=json.loads(sys.argv[1]);print(json.dumps([journey_turns.cooldown(v,m,decrement=d) for v,m,d in cases]))",JSON.stringify(cases)],{encoding:'utf8'});
  assert.equal(native.status,0,native.stderr);assert.deepEqual(cases.map(c=>nativeCooldown(...c)),JSON.parse(native.stdout));
  assert.equal(nativeTargetValid({health:1,fled:false}),true);assert.equal(nativeTargetValid({health:0,fled:false}),false);assert.equal(nativeTargetValid({health:1,fled:true}),false);
  assert.throws(()=>nativeTargetValid({health:1}));
  assert.deepEqual(nativeCooldownDefinition({cooldown:4,cooldownType:1,tier:[{cooldownMaxOverride:2}]},0),{maximum:2,type:1,timing:'turn-based'});
  assert.equal(nativeCooldownDefinition({cooldown:100,cooldownType:2,tier:[]},-1).maximum,1000);
  assert.throws(()=>nativeCooldownDefinition({cooldownType:2,tier:[{cooldownMaxOverride:2}]},0));
});
test('owned exact identities and supplied values drive labelled deterministic local victories on both sides',()=>{
  for(const alignment of ['light','dark']){
    const runs=[0,1].map(()=>{
      const s=start([unit({alignment,baseId:alignment==='light'?'ANAKINKNIGHT':'ASAJVENTRESS',instanceId:`owned-${alignment}`})],alignment);
      for(let i=0;i<100 && s.snapshot().phase!=='result';i++){
        const state=s.snapshot();if(state.phase==='enemy')s.enemyStep();else s.act('basic');
      }
      const result=s.snapshot();assert.equal(result.result,'victory');assert.equal(result.nativePlayable,false);assert.equal(result.allies[0].instanceId,`owned-${alignment}`);
      assert.equal(result.allies[0].power,1000);assert.equal(result.allies[0].statsNotice,'Supplied original stats used as local practice inputs.');return result;
    });assert.deepEqual(runs[0],runs[1]);
  }
});
test('manual action/target validation and native clamp do not bypass local counters',()=>{
  const s=start([unit({instanceId:'a'}),unit({instanceId:'b',baseId:'AHSOKATANO',modelKind:'ahsoka'})]);
  const before=s.snapshot();assert.throws(()=>s.selectTarget('wrong'));assert.throws(()=>s.act('power'));assert.deepEqual(s.snapshot(),before);
  s.selectAction('recover');const row=s.snapshot();assert.equal(row.targetSide,'ally');
  s.selectTarget('owned:b');s.act('recover');assert.equal(s.snapshot().action.target,'owned:b');
  assert.equal(s.snapshot().allies.find(u=>u.id==='owned:a').cooldowns.recover,3);
  assert.equal(s.snapshot().action.hits[0].healed,0);
  s.act('basic');for(let i=0;i<12 && s.snapshot().actor?.id!=='owned:a';i++){
    if(s.snapshot().phase==='enemy')s.enemyStep();else s.act('basic');
  }
  assert.throws(()=>s.selectAction('recover'));
});
test('missing values stay labelled practice baselines; zero supplied power stays zero; text models are honest',()=>{
  const s=start([unit({modelKind:null,stats:{maxHealth:100,speed:200,physicalDamage:0,source:'Explicit zero power'}})]);
  const first=s.snapshot();assert.equal(first.allies[0].kind,null);assert.equal(first.allies[0].power,0);assert.deepEqual(first.allies[0].practiceFallbacks,['protection']);
  s.act('basic');assert.equal(s.snapshot().action.hits[0].damage,0);
  const detached=s.snapshot();detached.allies[0].original.baseId='wrong';assert.equal(s.snapshot().allies[0].baseId,'ANAKINKNIGHT');
  const mismatch=start([unit({baseId:'MACEWINDU',modelKind:'anakin'})]);assert.equal(mismatch.snapshot().allies[0].kind,null);
});
test('legal enemy steps produce explicit local defeat, retreat and teardown',()=>{
  const s=start([unit({stats:{maxHealth:1,speed:1,physicalDamage:1,source:'Synthetic defeat'}})]);
  while(s.snapshot().phase==='enemy')s.enemyStep();assert.equal(s.snapshot().result,'defeat');assert.equal(s.snapshot().actor,null);
  s.returnToSelection();assert.equal(s.snapshot().allies.length,0);
  s.start({accountId:'A',rosterRevision:2,alignment:'light',units:[unit()]});s.retreat();assert.equal(s.snapshot().result,'retreat');
  s.close();assert.equal(s.snapshot().phase,'closed');assert.throws(()=>s.act());
});
test('native mission aliases, unowned/mixed-side and duplicate squads cannot start',()=>{
  const options={accountId:'A',rosterRevision:1,alignment:'light',units:[unit()]};
  for(const extra of [{missionId:'C01L:M01:N01:4:Mi01'},{units:[unit({owned:false})]},{units:[unit({alignment:'dark'})]},
    {units:[unit(),unit()]},{units:[]}]) assert.throws(()=>new OwnedPracticeSession().start({...options,...extra}));
});
