import test from 'node:test';
import assert from 'node:assert/strict';
import {accountRenderKeys} from '../account-render-state.js';
const fixture=()=>({busy:true,profile:{allyCode:'123',snapshotRevision:'epoch:1',roster:[{definition:'A',level:5}],currencies:[{type:2,quantity:300}],energy:[{type:1,current:100}],syncedAt:10},actionResults:{'smart.complete':{running:true}}});
test('confirmed resource changes update wallet without rebuilding roster or quest panels',()=>{
 const data=fixture(),before=accountRenderKeys(data);data.profile.currencies[0].quantity=287;data.profile.balanceRevision='epoch:2';data.profile.balanceSyncedAt=12;
 const after=accountRenderKeys(data);assert.notEqual(after.balances,before.balances);assert.equal(after.roster,before.roster);assert.equal(after.panels,before.panels);
});
test('logs and elapsed time do not rebuild panels, but new results and snapshots do',()=>{
 const data=fixture(),before=accountRenderKeys(data);data.operationProgress={elapsedSeconds:20};data.operationLog=[{message:'Working'}];
 assert.deepEqual(accountRenderKeys(data),before);data.actionResults['smart.complete'].current='Crafting';assert.notEqual(accountRenderKeys(data).panels,before.panels);
 data.actionResults=fixture().actionResults;data.profile.snapshotRevision='epoch:2';assert.notEqual(accountRenderKeys(data).panels,before.panels);
});
test('older helpers and same-second roster changes remain supported',()=>{
 const data=fixture();delete data.profile.snapshotRevision;data.profile.objectives=[{current:0}];const before=accountRenderKeys(data);
 data.profile.objectives[0].current=1;assert.notEqual(accountRenderKeys(data).panels,before.panels);
 data.profile.roster[0].level=6;assert.notEqual(accountRenderKeys(data).roster,before.roster);
});
