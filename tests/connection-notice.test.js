import test from 'node:test';
import assert from 'node:assert/strict';
import {createConnectionNotice} from '../connection-notice.js';

const a='111222333',b='444555666';
const running={running:true,queued:true,message:'Linking the running game; the current run keeps its fixed queue.'};
const done={running:false,ok:true,queued:true,name:'Hando',allyCode:a,message:'Linked Hando; the current run keeps its fixed queue. This account will join the next run.'};

test('retained legacy success is quiet on first baseline, repeated status and reload',()=>{
  let time=10000;const notice=createConnectionNotice({now:()=>time});
  assert.equal(notice.read(done),null);time+=1000;assert.equal(notice.read({...done}),null);
  assert.equal(createConnectionNotice({now:()=>time}).read(done),null);
});
test('observed running to success shows original fields once for eight seconds',()=>{
  let time=10000;const notice=createConnectionNotice({now:()=>time});
  assert.equal(notice.read(running).kind,'running');time+=1000;
  assert.deepEqual(notice.read(done),{kind:'success',message:done.message,name:done.name,allyCode:a,queued:true});
  time+=7999;assert.equal(notice.read({...done}).message,done.message);
  time+=1;assert.equal(notice.read(done),null);time+=100;assert.equal(notice.read(done),null);
});
test('a later link start permits the same success payload without extending the prior completion',()=>{
  let time=1000;const notice=createConnectionNotice({now:()=>time,ttlMs:100});
  notice.read(running);notice.read(done);time+=101;assert.equal(notice.read(done),null);
  notice.read(running);time+=10;assert.equal(notice.read(done).kind,'success');
  time+=100;assert.equal(notice.read(done),null);
});
test('idle or end-of-run clears old queued copy and a new run cannot resurrect it',()=>{
  const notice=createConnectionNotice({now:()=>10000});
  notice.read(running);assert.ok(notice.read(done,{runActive:true}));
  assert.equal(notice.read(done,{runActive:false}),null);
  assert.equal(notice.read(done,{runActive:true}),null);
  notice.read(running);assert.ok(notice.read(done));
  assert.equal(notice.read(null),null);assert.equal(notice.read(done),null);
});
test('errors remain actionable without a TTL, then clear on cancel, idle or new link',()=>{
  let time=10000;const notice=createConnectionNotice({now:()=>time});
  const failure={running:false,ok:false,error:'Native session could not be linked.'};
  assert.equal(notice.read(failure).error,failure.error);time+=999999;
  assert.equal(notice.read(failure).message,failure.error);
  assert.equal(notice.read({...failure,cancelled:true}),null);
  assert.equal(notice.read(running).kind,'running');assert.equal(notice.read(done).kind,'success');
  notice.read(failure);assert.equal(notice.read({running:false}),null);
});
test('account scope hides another account, and independent windows do not replay a baseline',()=>{
  let time=10000;const one=createConnectionNotice({now:()=>time}),two=createConnectionNotice({now:()=>time});
  one.read(running,{accountCode:a});
  assert.equal(one.read(done,{accountCode:b}),null);assert.ok(one.read(done,{accountCode:a}));
  assert.equal(two.read(done,{accountCode:a}),null);
  assert.equal(one.read({running:false,ok:false,allyCode:a,error:'Action needed'},{accountCode:b}),null);
  time+=8000;assert.equal(one.read(done,{accountCode:a}),null);
});
test('a known running account does not authorize a different account completion',()=>{
  const notice=createConnectionNotice({now:()=>10000});
  notice.read({...running,allyCode:a});assert.equal(notice.read({...done,allyCode:b}),null);
});
test('success needs a native account identity and invalid scopes fail closed',()=>{
  const notice=createConnectionNotice({now:()=>10000});notice.read(running);
  assert.equal(notice.read({...done,allyCode:undefined},{accountCode:a}),null);
  notice.read(running);assert.equal(notice.read(done,{accountCode:'not-an-account'}),null);
  assert.ok(notice.read(done,{accountCode:a}));
});
test('verified recent completion timestamps can show without a locally observed start',()=>{
  let time=10000;const notice=createConnectionNotice({now:()=>time});
  const recent={...done,completedAtMs:9000};assert.equal(notice.read(recent).kind,'success');
  time=16999;assert.ok(notice.read(recent));time=17000;assert.equal(notice.read(recent),null);
  assert.equal(notice.read(recent),null);
  time=18000;assert.equal(notice.read({...done,completedAtMs:18000}).kind,'success');
});
test('old, future or malformed timestamps do not make a baseline completion fresh',()=>{
  for(const extra of [{completedAtMs:2000},{completedAtMs:10001},{completedAtMs:'10000'},{completedAtMs:NaN},{completedAtMs:Infinity}]){
    assert.equal(createConnectionNotice({now:()=>10000}).read({...done,...extra}),null);
  }
  assert.ok(createConnectionNotice({now:()=>10000}).read({...done,completedAt:9}));
});
test('only structural fields qualify; arbitrary names/messages are returned untouched',()=>{
  const notice=createConnectionNotice({now:()=>10000});
  notice.read(running);const exact={...done,name:'  <R2-D2> / Ω  ',message:'  Linked <R2-D2> / Ω. No name matching.  '};
  assert.equal(notice.read(exact).name,exact.name);assert.equal(notice.read(exact).message,exact.message);
  for(const value of [[],{},null,{running:1,message:'Linked'},{...done,ok:1},{...done,name:3},{...done,allyCode:'A111222333'},{...done,queued:1},{...running,ok:true},{running:false,ok:false,error:''}])assert.equal(notice.read(value),null);
});
test('clock rollback cannot extend or resurrect an expired notice',()=>{
  let time=10000;const notice=createConnectionNotice({now:()=>time});notice.read(running);notice.read(done);
  time=18000;assert.equal(notice.read(done),null);time=11000;assert.equal(notice.read(done),null);
});
test('no extra status events or scheduling are needed; reset clears local observation',()=>{
  let reads=0;const notice=createConnectionNotice({now:()=>{reads++;return 10000;}});
  notice.read(running);notice.read(done);assert.equal(reads,2);
  notice.reset();assert.equal(notice.read(done),null);assert.equal(reads,3);
  assert.throws(()=>createConnectionNotice({ttlMs:0}),TypeError);
});
