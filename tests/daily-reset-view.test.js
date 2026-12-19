import test from 'node:test';import assert from 'node:assert/strict';import {dailyResetView} from '../daily-reset-view.js';
const row=(hours)=>({dailyResetAt:1800000000+hours*3600+22*60,dailyResetVerified:true,dailyResetSource:'native-daily-challenge-expiry',serverTime:1800000000,syncedAt:1800000000});
test('different account daily windows stay independent and use the observed server clock',()=>{
 assert.equal(dailyResetView(row(19),1800000000).text,'Daily reset in 19h 22m 00s');
 assert.equal(dailyResetView(row(2),1800000060).text,'Daily reset in 2h 21m 00s');
 assert.equal(dailyResetView(row(19),1800000060).remaining,19*3600+21*60);
});
test('explicit native account reset remains visible after daily quest records are gone',()=>{
 const native={...row(19),dailyResetSource:'native-challenge-reset-time',dailyResetQuestIds:[]};
 assert.equal(dailyResetView(native,1800000000).text,'Daily reset in 19h 22m 00s');
});
test('old guesses, event expiries and missing source never become a universal reset',()=>{
 for(const value of [{dailyResetAt:1800000000+1000}, {...row(19),dailyResetVerified:false},{...row(19),dailyResetSource:'episode-expiry'},{...row(19),dailyResetAt:1800000000+59*86400}])assert.equal(dailyResetView(value,1800000000).kind,'unknown');
 assert.equal(dailyResetView(row(1),1800000000+2*3600).kind,'due');
 const ms=Object.fromEntries(Object.entries(row(19)).map(([key,value])=>[key,['dailyResetAt','serverTime','syncedAt'].includes(key)?value*1000:value]));assert.equal(dailyResetView(ms,1800000000).text,'Daily reset in 19h 22m 00s');
});
