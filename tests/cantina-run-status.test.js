import test from 'node:test';import assert from 'node:assert/strict';import {cantinaRunView} from '../cantina-run-status.js';
test('concurrent accounts retain independent phase and stage progress',()=>{const v=cantinaRunView({busy:true,multiRun:{running:true,accounts:[{allyCode:'111222333',current:'Quest-first completion',stage:{completed:2,total:8}},{allyCode:'444555666',current:'Farming'},{allyCode:'777888999',current:'Finished'}]},operationProgress:{current:'Other account task',percent:93}});assert.ok(Math.abs(v.percent-100/3)<1e-9);assert.equal(v.accounts.get('111222333').percent,25);assert.equal(v.accounts.get('444555666').percent,null);assert.equal(v.accounts.get('444555666').text,'Farming');assert.equal(v.accounts.get('777888999').state,'complete');});
test('unknown totals remain indeterminate and idle collapses',()=>{assert.equal(cantinaRunView({busy:true}).percent,null);assert.equal(cantinaRunView({busy:false}).visible,false);assert.equal(cantinaRunView({busy:true,profile:{allyCode:'111222333'},operationProgress:{current:'Quests'}}).accounts.get('111222333').text,'Quests');});
test('attention and complete states use confirmed runner outcomes',()=>{const attention=cantinaRunView({multiRun:{accounts:[{allyCode:'111222333',current:'Stopped',error:'Unconfirmed result'}]}});assert.equal(attention.state,'attention');assert.match(attention.accounts.get('111222333').text,/Unconfirmed/);const done=cantinaRunView({multiRun:{accounts:[{allyCode:'111222333',current:'Finished · 150 crystals used'}]}});assert.equal(done.state,'complete');assert.equal(done.percent,100);});


test('a single account receives only its own confirmed stage denominator',()=>{
 const view=cantinaRunView({busy:true,profile:{allyCode:'111222333'},operationProgress:{current:'Quest-first completion',stage:{completed:3,total:12}}});
 assert.equal(view.accounts.size,1);assert.equal(view.accounts.get('111222333').percent,25);assert.equal(view.percent,25);
 assert.equal(cantinaRunView({busy:true,profile:{allyCode:'111222333'},operationProgress:{stage:{completed:0,total:0}}}).accounts.get('111222333').percent,null);
});


test('a confirmed completed run fills the overall bar when optional planned stages were skipped',()=>{
 const view=cantinaRunView({busy:false,profile:{allyCode:'111222333'},operationProgress:{percent:100,stage:{completed:8,total:10}}});
 assert.equal(view.state,'complete');assert.equal(view.percent,100);
});

test('queued free Coliseum shows waiting rather than attention or a misleading 100 percent',()=>{
 const key='111222333',held={waitingForFreeAttempts:true,current:'Waiting for free Coliseum attempts · automatic retry 19:00 UTC',ok:false};
 const status={busy:false,profile:{allyCode:key,dailies:[{id:'daily_coliseum_battle_28',current:0,target:1,claimed:false}]},accountRuns:{[key]:{accounts:[held]}},operationProgress:{error:'Daily objectives remain',percent:100,stage:{completed:10,total:10}}};
 const view=cantinaRunView(status);assert.equal(view.state,'waiting');assert.equal(view.percent,null);assert.equal(view.accounts.get(key).text,held.current);assert.equal(view.accounts.get(key).percent,null);
 const batch=cantinaRunView({multiRun:{running:false,accounts:[{allyCode:key,...held}]},operationProgress:{percent:100}});assert.equal(batch.state,'waiting');assert.equal(batch.accounts.get(key).state,'waiting');
});
