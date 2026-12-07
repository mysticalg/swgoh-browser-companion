import test from 'node:test';import assert from 'node:assert/strict';
import {duration,progressView,readableMessage} from '../operation-progress.js';
test('elapsed duration covers long runs and clamps clock corrections',()=>{
 assert.equal(duration(0),'0s');assert.equal(duration(-1),'0s');assert.equal(duration(75),'1m 15s');assert.equal(duration(3700),'1h 01m 40s');assert.equal(duration(Infinity),'—');
 const v=progressView({running:true,percent:25,elapsedSeconds:20,sampledAt:100,etaSeconds:60,requests:4,path:['Quests','Pass 1']},true,0,105);
 assert.equal(v.elapsed,'25s');assert.equal(v.progress,'Run 25%');assert.equal(v.eta,'≈ 1m 00s (rough)');assert.equal(v.requests,'4 requests');
});
test('failed and unknown progress never become successful quest completion',()=>{
 assert.equal(progressView({running:false,error:'Failed',percent:20,elapsedSeconds:10},false).progress,'Run stopped');
 assert.equal(progressView({running:true,percent:null,elapsedSeconds:10},true).percent,null);
 const old=progressView({running:false,percent:100},true,25);assert.equal(old.percent,null);assert.equal(old.elapsedLabel,'Observed');assert.equal(old.elapsed,'25s');
});
test('legacy transport rows explain the actual account snapshot without changing other messages',()=>{
 assert.match(readableMessage('PlayerRpc.GetInitialData: requesting'),/quest\/reward state, roster, inventory/);
 assert.equal(readableMessage('BattleRpc.BattleStart: requesting'),'BattleRpc.BattleStart: requesting');
});
test('old Thermal Detonator logs point to the verified official battle',()=>{
 const reason='Automatic combat execution for this effect is not implemented; this objective was previously skipped';
 assert.match(readableMessage(`Attempt to inflict Thermal Detonators 100 times: blocked — ${reason}`),/Official battle required.*Dark Side Normal 1-A/);
 assert.match(readableMessage(`Quest run: Attempt to inflict 100 Thermal Detonators · blocked · ${reason}`),/^Quest run: .*Official battle required/);
 const shardLock='Attempt to inflict Thermal Detonators 100 times: blocked — Requires shards';
 assert.equal(readableMessage(shardLock),shardLock);
 assert.match(readableMessage(`Attempt to inflict Defense Down 100 times: blocked — ${reason}`),/Official battle required.*Light Side Normal 4-L/);
 assert.match(readableMessage('Gain Offense Up 100 times: blocked — Automatic buff-gain combat objectives are not implemented; no battle progress has been verified for this objective'),/Official battle required.*Light Side Normal 1-A/);
 const targetLock=`Attempt to inflict Target Lock 100 times: blocked — ${reason}`;
 assert.equal(readableMessage(targetLock),targetLock);
});
