// Pure transition over caller-owned durable state. No persistence, feed, clock,
// account fetch, event-text parsing or scene work occurs in this module.
const text = v => typeof v === 'string' && v.length > 0 && v.length <= 512;
const integer = v => Number.isSafeInteger(v) && v >= 0;
const definitionId = v => typeof v === 'string' && /^[A-Z0-9_]+$/.test(v);
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const sameOwned = (a,b) => Object.keys(a).length===Object.keys(b).length && Object.keys(a).every(k=>Object.hasOwn(b,k)&&same(a[k],b[k]));
const MAX_REVISIONS = 64, MAX_RECEIPTS = 256, MAX_UNITS = 2048;
export const emptyArrivalEvidence = () => ({version:1, known:{}, receipts:[], revisions:[], context:null, cursor:null, lastSequence:-1, lastObservedAt:0});

export function reduceArrivalEvidence(previous, sample, {definitionFor} = {}) {
  if (typeof definitionFor !== 'function') throw Error('Exact game-definition catalogue resolver required');
  const state = structuredClone(previous || emptyArrivalEvidence());
  if (state.version !== 1) throw Error('Unsupported caller ledger version');
  state.receipts = state.receipts.slice(-MAX_RECEIPTS);
  state.revisions = state.revisions.slice(-MAX_REVISIONS);
  const result = (reason,events=[]) => ({state, events, reason});
  const barrier = reason => { state.cursor=null; return result(reason); };
  if (!sample || sample.schema !== 'confirmed-account-roster/v1' || sample.confirmed !== true ||
      ![sample.accountId,sample.sourceGeneration,sample.scopeKey,sample.presentationSessionId,sample.revision].every(text) ||
      !integer(sample.sequence) || !Number.isFinite(sample.observedAt) || sample.observedAt<=0) return barrier('untrusted-envelope');
  if (sample.scopeKey !== 'account-owned-roster/full/v1') return barrier('not-full-account-scope');
  const context={accountId:sample.accountId,generation:sample.sourceGeneration,scope:sample.scopeKey,session:sample.presentationSessionId};
  if (state.context && state.context.accountId !== sample.accountId) throw Error('Ledger/account substitution');
  const sameContext=same(context,state.context);
  if (sameContext && (sample.sequence<=state.lastSequence || sample.observedAt<state.lastObservedAt)) return result('stale-or-replayed-delivery');
  if (!sameContext) { state.context=context; state.cursor=null; state.revisions=[]; state.lastSequence=-1; state.lastObservedAt=0; }
  const priorObservedAt=state.lastObservedAt;
  state.lastSequence=sample.sequence; state.lastObservedAt=sample.observedAt;
  if (Array.isArray(sample.units) && sample.units.length > MAX_UNITS || Array.isArray(sample.activationReceipts) && sample.activationReceipts.length > MAX_RECEIPTS)
    return barrier('source-sample-capacity-exceeded');
  if (sample.complete!==true || sample.cached===true || sample.restored===true || sample.partial===true ||
      !Array.isArray(sample.units) || sample.expectedCount!==sample.units.length ||
      (sample.activationReceipts!==undefined&&!Array.isArray(sample.activationReceipts))) return barrier('incomplete-cached-or-restored');
  const owned={}, definitions=new Set(), instances=new Set();
  for (const row of sample.units) {
    if (!row || row.accountId!==sample.accountId || !definitionId(row.definition) || definitions.has(row.definition)) return barrier('invalid-or-cross-account-row');
    definitions.add(row.definition);
    const meta=definitionFor(row.definition);
    if (!meta || meta.definition!==row.definition || ![1,2].includes(meta.type)) return barrier('unknown-definition-universe');
    if (meta.type===2) continue;
    if (!Number.isInteger(row.stars) || row.stars<0 || row.stars>7 || typeof row.locked!=='boolean') return barrier('unknown-ownership-row');
    if (row.stars===0 && row.locked===true) continue; // locked/shard placeholder is not collected
    if (row.locked || row.source!=='confirmed-inventory-unit' || !text(row.instanceId) || instances.has(row.instanceId)) return barrier('ambiguous-owned-instance');
    const initialStars=Number.isInteger(meta.initialStars)&&meta.initialStars>=1&&meta.initialStars<=7?meta.initialStars:1;
    if (row.stars<initialStars) return barrier('below-source-initial-rarity');
    instances.add(row.instanceId);
    owned[row.definition]={accountId:sample.accountId,definition:row.definition,instanceId:row.instanceId,modelKey:meta.modelKey??null,stars:row.stars};
  }
  if (state.revisions.includes(sample.revision)) {
    if (state.cursor?.revision===sample.revision && sameOwned(state.cursor.owned,owned)) { state.cursor.sequence=sample.sequence; return result('unchanged-revision'); }
    return barrier('restored-or-mutated-revision');
  }
  const prior=state.cursor;
  const losses=Object.keys(state.known).some(d=>!owned[d]);
  const identityDrift=Object.keys(owned).some(d=>state.known[d] && state.known[d]!==owned[d].instanceId);
  const consecutive=sameContext && prior && prior.sequence+1===sample.sequence && !losses && !identityDrift;
  const newUnits=Object.values(owned).filter(u=>!Object.hasOwn(state.known,u.definition));
  if (Object.keys(state.known).length + newUnits.length > MAX_UNITS) return barrier('ownership-history-capacity-exceeded');
  const events=[];
  for (const unit of newUnits) {
    const receipt=(sample.activationReceipts||[]).find(r=>r?.producer==='authoritative-unit-activation' && r.confirmed===true && text(r.sourceEventId) && r.accountId===sample.accountId && r.definition===unit.definition && r.instanceId===unit.instanceId && r.confirmedRevision===sample.revision && r.sourceGeneration===sample.sourceGeneration && r.presentationSessionId===sample.presentationSessionId && Number.isFinite(r.observedAt) && r.observedAt>=priorObservedAt && r.observedAt<=sample.observedAt);
    const receiptKey=receipt?JSON.stringify([sample.accountId,receipt.sourceEventId]):null;
    if (!sameContext || (!consecutive && !receipt) || losses || identityDrift || (receiptKey&&state.receipts.includes(receiptKey))) continue;
    const proof=receipt?{kind:'authoritative-activation',sourceEventId:receipt.sourceEventId,confirmedRevision:sample.revision}:{kind:'consecutive-complete-owned-addition',beforeRevision:prior.revision,afterRevision:sample.revision,beforeSequence:prior.sequence,afterSequence:sample.sequence};
    // Application dedup witness, NEVER represented as a native game event ID.
    const eventKey=JSON.stringify([sample.accountId,sample.sourceGeneration,proof.kind,receipt?.sourceEventId??prior.revision,sample.revision,unit.definition,unit.instanceId]);
    events.push({schema:'cantina-arrival-evidence/v1',eventKey,accountId:sample.accountId,sourceGeneration:sample.sourceGeneration,presentationSessionId:sample.presentationSessionId,scopeKey:sample.scopeKey,observedAt:sample.observedAt,unit,proof});
    if(receiptKey)state.receipts.push(receiptKey);
  }
  for (const unit of Object.values(owned)) state.known[unit.definition]=unit.instanceId;
  // Historical receipts encountered in a baseline cannot replay later.
  for (const r of sample.activationReceipts||[]) if(text(r?.sourceEventId)&&r.accountId===sample.accountId) {
    const key=JSON.stringify([sample.accountId,r.sourceEventId]);if(!state.receipts.includes(key))state.receipts.push(key);
  }
  state.revisions.push(sample.revision);
  state.receipts = state.receipts.slice(-MAX_RECEIPTS);
  state.revisions = state.revisions.slice(-MAX_REVISIONS);
  state.cursor=losses||identityDrift?null:{revision:sample.revision,sequence:sample.sequence,owned};
  return result(events.length?'confirmed-owned-addition':!sameContext?'silent-baseline':!consecutive?'continuity-baseline':'no-addition',events);
}

/** Root's transaction must persist reducer state AND its events into its existing
 * outbox atomically. notify is a wake-up only; this module owns no second store. */
export function createArrivalObserver({ledger,definitionFor,notify=()=>{}}) {
  if(typeof ledger?.transact!=='function')throw Error('Injected durable ledger transaction required');
  return {async observe(sample){const result=await ledger.transact(sample.accountId,state=>reduceArrivalEvidence(state,sample,{definitionFor}));if(result.events.length)await notify(result.events);return result;}};
}
