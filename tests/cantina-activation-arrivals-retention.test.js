import test from 'node:test';
import assert from 'node:assert/strict';
import {reduceArrivalEvidence} from '../cantina-activation-arrivals/evidence.js';
const definitionFor = definition => ({definition,type:1,modelKey:null});
const sample = i => ({schema:'confirmed-account-roster/v1',confirmed:true,accountId:'private-account',sourceGeneration:'app-source',presentationSessionId:'app-view',
  scopeKey:'account-owned-roster/full/v1',revision:'read-'+i,sequence:i,observedAt:100+i,complete:true,cached:false,restored:false,partial:false,expectedCount:1,
  units:[{accountId:'private-account',definition:'VADER',instanceId:'native-vader',stars:7,locked:false,source:'confirmed-inventory-unit'}],
  activationReceipts:[{producer:'authoritative-unit-activation',confirmed:true,sourceEventId:'receipt-'+i,accountId:'private-account',definition:'VADER',instanceId:'native-vader',confirmedRevision:'read-'+i,sourceGeneration:'app-source',presentationSessionId:'app-view',observedAt:100+i}]});

test('long running confirmed deliveries retain bounded replay witnesses and permanent known ownership',()=>{
  let state;
  for(let i=0;i<1000;i++){
    const result=reduceArrivalEvidence(state,sample(i),{definitionFor});state=result.state;
    assert.equal(result.events.length,0);assert(state.revisions.length<=64);assert(state.receipts.length<=256);
  }
  assert.deepEqual(state.known,{VADER:'native-vader'});
  assert.equal(state.revisions.at(-1),'read-999');assert.equal(state.receipts.at(-1),JSON.stringify(['private-account','receipt-999']));
  const replay=reduceArrivalEvidence(state,{...sample(0),sequence:1000,observedAt:1100},{definitionFor});assert.equal(replay.events.length,0);
  assert.equal(replay.state.known.VADER,'native-vader');
});

test('oversized new samples are an explicit barrier, without expanding the caller ledger',()=>{
  const before=reduceArrivalEvidence(null,sample(0),{definitionFor}).state;
  const oversized={...sample(1),units:Array.from({length:2049},(_,i)=>({definition:'UNIT_'+i})),expectedCount:2049};
  const result=reduceArrivalEvidence(before,oversized,{definitionFor});
  assert.equal(result.reason,'source-sample-capacity-exceeded');assert.equal(result.events.length,0);
  assert.deepEqual(result.state.known,before.known);assert.equal(result.state.cursor,null);
});
