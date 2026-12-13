import test from 'node:test';
import assert from 'node:assert/strict';
import {createCantinaOwnedSnapshotFeed} from '../cantina-owned-snapshot-feed.js';
import {createCantinaArrivalFeedAdapter} from '../cantina-arrival-feed-adapter.js';
import {reduceArrivalEvidence} from '../cantina-activation-arrivals/evidence.js';
const A = '111222333', B = '444555666';
const catalogue = {units: {VADER:{type:1},REY:{type:1},AHSOKA:{type:1},HAN:{type:1},XWING:{type:2}}};
const definitionFor = definition => catalogue.units[definition] ? {definition,type:catalogue.units[definition].type,modelKey:null} : null;
const unit = definition => ({definition,instanceId:definition+'-native-instance',stars:3});
const row = (allyCode, revision, definitions, extra={}) => ({allyCode,snapshotRevision:'native:'+revision,syncedAt:100+revision,rosterCount:definitions.length,roster:definitions.map(unit),...extra});
const detail = (...rows) => ({status:{savedAccounts:[{allyCode:A},{allyCode:B}],accountBalances:{accounts:rows}}});
function fixture(session='app-view-one') {
  const adapter = createCantinaArrivalFeedAdapter({sourceGeneration:'owner-delivery',presentationSessionId:session});
  const feed = createCantinaOwnedSnapshotFeed({catalogue,eventTarget:null,onGap:adapter.breakContinuity});
  const states=new Map(),events=[];
  return {adapter,feed,states,events,observe(value) {
    const output=feed.update(value);
    for(const frame of output.frames){const sample=adapter.normalize(frame),result=reduceArrivalEvidence(states.get(sample.accountId),sample,{definitionFor});states.set(sample.accountId,result.state);events.push(...result.events);}
    return output;
  }};
}

test('actual producer envelopes drive baseline, one owned addition, ship exclusion and no invented activation receipt',()=>{
  const f=fixture();f.observe(detail(row(A,1,['VADER']),row(B,1,['REY'])));assert.equal(f.events.length,0);
  f.observe(detail(row(A,2,['VADER','REY']),row(B,2,['REY','XWING'])));
  assert.equal(f.events.length,1);assert.equal(f.events[0].accountId,A);assert.equal(f.events[0].unit.definition,'REY');
  assert.equal(f.events[0].proof.kind,'consecutive-complete-owned-addition');assert.equal(f.events[0].proof.sourceEventId,undefined);
  const sample=f.adapter.getLatest(A);assert(sample.units.every(unit=>unit.locked===false&&unit.source==='confirmed-inventory-unit'));
  assert.equal(f.adapter.normalize(f.feed.getLatest(A)),sample);
  f.observe(detail(row(A,2,['REY','VADER']),row(B,2,['XWING','REY'])));assert.equal(f.events.length,1);
});

test('a partial account forces silent rebasing while another account continues independently',()=>{
  const f=fixture();f.observe(detail(row(A,1,['VADER']),row(B,1,['REY'])));
  f.observe(detail(row(A,2,['VADER'],{rosterPartial:true}),row(B,2,['REY','HAN'])));
  assert.deepEqual(f.events.map(e=>[e.accountId,e.unit.definition]),[[B,'HAN']]);assert.equal(f.adapter.getLatest(A),null);
  f.observe(detail(row(A,3,['VADER','AHSOKA']),row(B,3,['REY','HAN'])));assert.equal(f.events.length,1);
  assert.equal(f.adapter.getLatest(A).sequence,2);
  f.observe(detail(row(A,4,['VADER','AHSOKA','REY']),row(B,4,['REY','HAN'])));
  assert.deepEqual(f.events.map(e=>[e.accountId,e.unit.definition]),[[B,'HAN'],[A,'REY']]);
});

test('new presentation session preserves durable known ownership and silently absorbs offline additions',()=>{
  const first=fixture();first.observe(detail(row(A,1,['VADER'])));
  const second=fixture('app-view-two');second.states.set(A,first.states.get(A));
  second.observe(detail(row(A,3,['VADER','REY'])));assert.equal(second.events.length,0);
  second.observe(detail(row(A,4,['VADER','REY','AHSOKA'])));assert.equal(second.events.length,1);assert.equal(second.events[0].unit.definition,'AHSOKA');
});

test('removing and restoring a saved account does not reset its delivery sequence within this presentation',()=>{
  const f=fixture();f.observe(detail(row(A,1,['VADER'])));
  f.observe(detail(row(A,2,['VADER'])));
  const removed=detail();removed.status.savedAccounts=[{allyCode:B}];f.observe(removed);
  assert.equal(f.adapter.getLatest(A),null);
  f.observe(detail(row(A,3,['VADER','REY'])));assert.equal(f.events.length,0);
  assert.equal(f.adapter.getLatest(A).sequence,3);
  f.observe(detail(row(A,4,['VADER','REY','HAN'])));assert.equal(f.events.length,1);assert.equal(f.events[0].unit.definition,'HAN');
});

test('adapter requires source-owned positive rarity and explicit lifecycle; it never substitutes an ID or rarity',()=>{
  assert.throws(()=>createCantinaArrivalFeedAdapter({}),TypeError);
  const f=fixture();const frame=f.feed.update(detail(row(A,1,['VADER']))).frames[0];
  for(const changed of [{...frame,provenance:{source:'portrait'}},{...frame,continuity:{baseline:false,generation:0}},
    {...frame,profile:{...frame.profile,roster:[{...frame.profile.roster[0],stars:undefined}]}},
    {...frame,profile:{...frame.profile,roster:[{...frame.profile.roster[0],instanceId:''}]}}])assert.throws(()=>f.adapter.normalize(changed),TypeError);
  f.adapter.normalize(frame);f.adapter.breakContinuity({allyCode:A,reason:'partial'});
  assert.throws(()=>f.adapter.normalize({...frame,continuity:{baseline:false,generation:1}}),TypeError);
  f.adapter.destroy();f.adapter.destroy();assert.equal(f.adapter.getLatest(A),null);assert.throws(()=>f.adapter.normalize(frame),TypeError);
});
