const excluded=new Set(['Currencies','Energy']);
const quantity=value=>typeof value==='number'&&Number.isSafeInteger(value)&&value>=0;
export function itemIdentity(row){return row&&typeof row.id==='string'&&row.id&&typeof row.category==='string'&&row.category&&!excluded.has(row.category)?JSON.stringify([row.category,row.id]):null;}
export function accumulateItems(ledger,profile,logs,now){
 ledger.items ||= {startedAt:now,known:false,values:{},totals:{},metadata:{},pending:{},unmatched:{},seen:{},events:[],buckets:{},snapshotAt:0};const state=ledger.items;
 const add=(key,amount,t)=>{if(!amount)return;state.totals[key]=(state.totals[key]||0)+amount;state.events.push({t,key,quantity:amount});const bucket=Math.floor(t/300000);state.buckets[bucket]=(state.buckets[bucket]||0)+amount;};
 for(const log of logs||[]){if(log.time*1000<=(state.floor||0)||log.level!=='success'||!/: claim verified$/.test(log.message||'')||log.time*1000<=state.startedAt)continue;for(const row of log.rewardItems||[]){const key=itemIdentity(row);if(!key)continue;state.metadata[key]={id:row.id,category:row.category,name:typeof row.name==='string'&&row.name?row.name:`Item ${row.id}`};for(const proof of row.loggedClaims||[]){if(typeof proof.id!=='string'||!proof.id||!quantity(proof.quantity??0)||!quantity(proof.bonus??0))continue;const identity=JSON.stringify([key,proof.id]);if(state.seen[identity])continue;state.seen[identity]=log.time*1000;let amount=(proof.quantity||0)+(proof.bonus||0);if(log.snapshotRevision&&log.snapshotRevision===state.revision||log.time*1000<=state.snapshotAt){const covered=Math.min(amount,state.unmatched[key]||0);state.unmatched[key]=(state.unmatched[key]||0)-covered;amount-=covered;}else state.pending[key]=(state.pending[key]||0)+amount;add(key,amount,log.time*1000);}}}
 if(Array.isArray(profile.inventoryItems)){
  const next={};for(const row of profile.inventoryItems){const key=itemIdentity(row);if(!key||!quantity(row.quantity))continue;next[key]=(next[key]||0)+row.quantity;state.metadata[key]={id:row.id,category:row.category,name:typeof row.name==='string'&&row.name?row.name:`Item ${row.id}`};}
  if(state.known){for(const key of new Set([...Object.keys(next),...Object.keys(state.values)])){const gain=Math.max(0,(next[key]||0)-(state.values[key]||0)-(state.pending[key]||0));state.unmatched[key]=(state.unmatched[key]||0)+gain;add(key,gain,now);}}
  state.pending={};state.values=next;state.known=true;state.snapshotAt=now;state.revision=profile.snapshotRevision||null;
 }
 const proofs=Object.keys(state.seen);if(proofs.length>5000){for(const key of proofs.sort((a,b)=>state.seen[a]-state.seen[b]).slice(0,-5000)){state.floor=Math.max(state.floor||0,state.seen[key]);delete state.seen[key];}state.retentionGap=true;}
 if(state.events.length>10000)state.retentionGap=true;state.events=state.events.slice(-10000);
 const identities=Object.keys(state.metadata);if(identities.length>10000){const expired=identities.filter(key=>!(key in state.values)).concat(identities.filter(key=>key in state.values)).slice(0,identities.length-10000);for(const key of expired){state.baseTotal=(state.baseTotal||0)+(state.totals[key]||0);delete state.totals[key];delete state.metadata[key];delete state.pending[key];delete state.unmatched[key];}state.retentionGap=true;}
 const bucket=Math.floor(now/300000);for(const key of Object.keys(state.buckets))if(Number(key)<bucket-8640)delete state.buckets[key];
 const available=state.known||Object.keys(state.totals).length>0;
 return {itemsGained:available?Object.values(state.totals).reduce((sum,value)=>sum+value,state.baseTotal||0):null,itemCollectionRate:available?(state.buckets[bucket]||0)/5:null};
}
