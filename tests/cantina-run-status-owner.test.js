import test from 'node:test';
import assert from 'node:assert/strict';
import {cantinaRunView} from '../cantina-run-status.js';

const MOL='111222333',SHAH='444555666',OTHER='777888999';
const contract='Complete 100 Bounty Hunter Contracts';
const owned=(allyCode,current,stage)=>({running:true,path:'/api/action/quests.combat',
  accounts:[{allyCode,current,...(stage?{progress:{stage}}:{})}]});
const frame={running:true,current:contract,percent:99,stage:{completed:99,total:100}};

test('selected-account progress belongs to Shahnit rather than the foreground Mol profile',()=>{
  const status={busy:true,profile:{allyCode:MOL,name:'Mol Eliza'},operationProgress:frame,
    accountRuns:{[SHAH]:owned(SHAH,contract,{completed:1,total:4})}};
  const before=structuredClone(status),view=cantinaRunView(status);
  assert.equal(view.accounts.has(MOL),false);
  assert.equal(view.accounts.get(SHAH).text,contract);
  assert.equal(view.accounts.get(SHAH).state,'running');
  assert.equal(view.accounts.get(SHAH).percent,25);
  assert.equal(view.accounts.get(SHAH).source,'account-run');
  assert.deepEqual(status,before);
});

test('an active owned job overrides its stale completed batch row without borrowing a global denominator',()=>{
  const view=cantinaRunView({busy:true,profile:{allyCode:MOL},operationProgress:frame,
    multiRun:{running:false,accounts:[{allyCode:SHAH,current:'Finished',ok:true},
      {allyCode:OTHER,current:'Finished',ok:true}]},
    accountRuns:{[SHAH]:owned(SHAH,contract)}});
  assert.equal(view.accounts.get(SHAH).text,contract);
  assert.equal(view.accounts.get(SHAH).state,'running');
  assert.equal(view.accounts.get(SHAH).percent,null);
  assert.equal(view.accounts.get(OTHER).state,'complete');
  assert.equal(view.accounts.has(MOL),false);
});

test('two independent account owners keep their own task and stage while foreground status remains unassigned',()=>{
  const view=cantinaRunView({busy:true,profile:{allyCode:MOL},operationProgress:frame,
    accountRuns:{[SHAH]:owned(SHAH,contract,{completed:1,total:4}),
      [OTHER]:owned(OTHER,'Farm Cantina modules',{completed:3,total:4})}});
  assert.equal(view.accounts.size,2);
  assert.equal(view.accounts.get(SHAH).text,contract);
  assert.equal(view.accounts.get(SHAH).percent,25);
  assert.equal(view.accounts.get(OTHER).text,'Farm Cantina modules');
  assert.equal(view.accounts.get(OTHER).percent,75);
  assert.equal(view.accounts.has(MOL),false);
});

test('malformed or mismatched active account ownership never transfers global work to the foreground account',()=>{
  for(const accountRuns of [
    {'bad-owner':owned(SHAH,contract)},
    {[SHAH]:owned(OTHER,contract)},
  ]){
    const view=cantinaRunView({busy:true,profile:{allyCode:MOL},operationProgress:frame,accountRuns});
    assert.equal(view.accounts.has(MOL),false);
    assert.equal([...view.accounts.values()].some(row=>row.text===contract),false);
  }
});

test('inactive selected-account history preserves current batch outcomes and legacy foreground progress',()=>{
  const stale=owned(SHAH,'Old selected-account task');stale.running=false;
  const batch=cantinaRunView({busy:false,profile:{allyCode:MOL},
    multiRun:{running:false,accounts:[{allyCode:SHAH,current:'Finished · no crystals used',ok:true}]},
    accountRuns:{[SHAH]:stale}});
  assert.equal(batch.accounts.get(SHAH).state,'complete');
  assert.equal(batch.accounts.get(SHAH).text,'Finished · no crystals used');
  const legacy=cantinaRunView({busy:true,profile:{allyCode:MOL},operationProgress:{current:'Quests',
    stage:{completed:2,total:8}},accountRuns:{[SHAH]:stale}});
  assert.equal(legacy.accounts.get(MOL).text,'Quests');
  assert.equal(legacy.accounts.get(MOL).percent,25);
});
