export const COMBAT_METRICS={battlesCompleted:'Confirmed battles completed',wins:'Wins',losses:'Losses',kills:'Enemies defeated',damageDealt:'Damage dealt',damageTaken:'Damage taken',healing:'Healing',debuffsApplied:'Debuffs applied',buffsApplied:'Buffs applied',assists:'Assists',revives:'Revives',criticalHits:'Critical hits',turns:'Turns'};
const counts=new Set(['battlesCompleted','wins','losses','kills','debuffsApplied','buffsApplied','assists','revives','criticalHits','turns']);
export function confirmedCombatEvent(row){
 if(row?.source!=='confirmed-battle-result'||row.confirmed!==true||typeof row.eventId!=='string'||!row.eventId||!/^\d{9}$/.test(String(row.allyCode||'').replace(/\D/g,''))||!Number.isFinite(row.occurredAt)||row.occurredAt<=0||!row.metrics||typeof row.metrics!=='object')return null;
 const metrics={};for(const key of Object.keys(COMBAT_METRICS)){if(!(key in row.metrics))continue;const value=row.metrics[key];if(typeof value!=='number'||!Number.isFinite(value)||value<0||value>Number.MAX_SAFE_INTEGER||counts.has(key)&&!Number.isSafeInteger(value))return null;metrics[key]=value;}
 if(!Object.keys(metrics).length)return null;
 return {id:row.eventId,code:String(row.allyCode).replace(/\D/g,''),t:row.occurredAt*1000,metrics};
}
export function accumulateCombat(ledger,rows,code,now){
 ledger.combat ||= {startedAt:now,seen:{},floor:0,totals:{}};const state=ledger.combat;let changed=false;
 for(const row of rows||[]){const event=confirmedCombatEvent(row);if(!event||event.code!==code||event.t<=state.startedAt||event.t<=state.floor||event.t>now+1000||event.id in state.seen)continue;state.seen[event.id]=event.t;for(const [key,value] of Object.entries(event.metrics))state.totals[key]=(state.totals[key]??0)+value;changed=true;}
 const ids=Object.keys(state.seen);if(ids.length>2000){for(const id of ids.sort((a,b)=>state.seen[a]-state.seen[b]).slice(0,-2000)){state.floor=Math.max(state.floor,state.seen[id]);delete state.seen[id];}}
 return changed;
}
