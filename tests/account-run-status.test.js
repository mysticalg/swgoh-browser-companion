import test from 'node:test';
import assert from 'node:assert/strict';
import {isDailyResetPause,isDailyResumeWait} from '../account-run-status.js';
test('a reset pause remains incomplete without appearing as a failed account',()=>{
 assert.equal(isDailyResetPause({ok:false,pausedForDailyReset:true,completedWithErrors:false}),true);
 assert.equal(isDailyResetPause({ok:false}),false);
 for(const blocker of [{error:'failed'},{completedWithErrors:true},{spendingUncertain:true},{reconciliationNeeded:true},{accountUnavailable:true},{stageFailures:[{}]},{warnings:['failed']}]){
  assert.equal(isDailyResetPause({pausedForDailyReset:true,...blocker}),false);
 }
});
test('queued daily energy or free attempts are waiting, with real failures still visible',()=>{
 assert.equal(isDailyResumeWait({ok:false,waitingForDailyResume:true,completedWithErrors:false}),true);
 for(const blocker of [{error:'failed'},{completedWithErrors:true},{spendingUncertain:true},{reconciliationNeeded:true},{stageFailures:[{}]}])assert.equal(isDailyResumeWait({waitingForDailyResume:true,...blocker}),false);
 assert.equal(isDailyResumeWait({ok:false}),false);
});
