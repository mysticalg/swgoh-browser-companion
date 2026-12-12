import {ingestStatistics,newStatisticsStore,normalizeStatisticsCode} from './statistics-model.js';
/** Replay only the helper's sanitized confirmed schema, never optimistic action summaries. */
export function applyTelemetryPage(store,page,metricsForProfile){
 if(page?.version!==1||!Array.isArray(page.events))return false;let changed=false;store.telemetryCursor ||= 0;
 if(page.retentionGap)store.retentionGap=true;
 for(const event of page.events){if(!Number.isSafeInteger(event.sequence)||event.sequence<=store.telemetryCursor)continue;const code=normalizeStatisticsCode(event.allyCode),now=Number(event.occurredAt)*1000;store.telemetryCursor=event.sequence;if(!/^\d{9}$/.test(code)||!Number.isFinite(now)||now<=0)continue;
  if(event.kind==='snapshot'&&event.source==='confirmed-snapshot'&&event.profile?.snapshotRevision){const profile={...event.profile,allyCode:code};changed=ingestStatistics(store,[{code,profile,metrics:metricsForProfile(profile)}],[],now)||changed;}
  else if(event.kind==='item-grant'&&event.source==='verified-receipt'&&typeof event.receiptId==='string'&&Array.isArray(event.items)){
   const previous=store.rows.findLast(row=>row.code===code),profile={allyCode:code,name:previous?.name||'SWGoH account'};
   if(!store.accounts[code])ingestStatistics(store,[{code,profile,metrics:metricsForProfile(profile)}],[],now-1);
   const log={id:event.eventId,time:event.occurredAt,level:'success',accountName:profile.name,message:'Receipt: claim verified',snapshotRevision:event.verifiedRevision,rewardItems:event.items.map(row=>({...row,loggedClaims:[{id:event.receiptId,quantity:row.quantity,bonus:row.bonus||0}]}))};
   changed=ingestStatistics(store,[{code,profile,metrics:metricsForProfile(profile)}],[log],now)||changed;
  }else if(event.kind==='battle'&&event.source==='confirmed-battle-result'&&event.confirmed===true){const previous=store.rows.findLast(row=>row.code===code),profile={allyCode:code,name:previous?.name||'SWGoH account'};if(!store.accounts[code])ingestStatistics(store,[{code,profile,metrics:metricsForProfile(profile)}],[],now-1);changed=ingestStatistics(store,[{code,profile,metrics:metricsForProfile(profile)}],[],now,[event])||changed;}
 }
 return changed;
}
export function emptyTelemetryStore(){return {...newStatisticsStore(),telemetryCursor:0};}
