import test from 'node:test';
import assert from 'node:assert/strict';
import {practiceRows} from '../battle-practice-ui.js';

const gw={step:'galacticWar',label:'Battle 1',nextBattle:1};
const ships={step:'ships',label:'Training'};
const current={wars:[{nextBattle:1}],battleSimulations:[gw,ships]};

test('practice is scoped to the inspected account and current opponent',()=>{
 assert.deepEqual(practiceRows({profile:current},'ships'),[ships]);
 assert.deepEqual(practiceRows({profile:current},'galacticWar'),[gw]);
 for(const changed of [{nextBattle:2},{nextBattle:1,simUnlocked:true},{nextBattle:1,invalid:true},{complete:true}]){
  assert.deepEqual(practiceRows({profile:{...current,wars:[changed]}}),[ships]);
 }
 const stale={actionResults:{'smart.run':{battleSimulations:[gw]}}};
 assert.deepEqual(practiceRows({...stale,profile:{battleSimulations:[]}}),[]);
 assert.deepEqual(practiceRows({...stale,profile:{...current,pendingReconciliation:true}}),[]);
 assert.deepEqual(practiceRows({profile:{...current,inspectionPartial:true}}),[]);
});

test('the group view shows each Smart result only under the account it belongs to',()=>{
 const all={allAccounts:true,profile:current};
 const accounts=[{name:'A',result:{battleSimulations:[ships]}},{name:'B',result:{battleSimulations:[gw]}},{name:'C'}];
 assert.deepEqual(practiceRows(all),[]);
 assert.deepEqual(practiceRows({...all,multiRun:{accounts,path:'/api/action/war.run'}}),[]);
 const batch={...all,multiRun:{accounts,path:'/api/action/smart.run'}};
 assert.deepEqual(practiceRows(batch),[{...ships,account:'A'},{...gw,account:'B'}]);
 assert.deepEqual(practiceRows(batch,'ships'),[]);
 assert.equal(gw.account,undefined);
});
