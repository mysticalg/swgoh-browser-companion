// Counters describe observed changes since each account's own baseline.
// They are lower bounds when gains and spending occur between snapshots.
const resourceKeys={1:'credits',2:'crystals',19:'shipMaterials'};
import {accumulateCombat,COMBAT_METRICS} from './statistics-combat.js';
import {accumulateItems} from './statistics-items.js';
const finite=value=>value!==null&&value!==undefined&&Number.isFinite(Number(value));
export const normalizeStatisticsCode=value=>String(value||'').replace(/\D/g,'');
export function newStatisticsStore(){return {version:2,rows:[],accounts:{},seenLogs:[]};}
function signed(ledger,key,amount){if(!Number.isFinite(amount)||!amount)return;const name=key.startsWith('energy:')?'energy':key;const field=name+(amount>0?'Gained':'Spent');ledger.totals[field]=(ledger.totals[field]??0)+Math.abs(amount);}
function resources(profile,metrics){const result={};for(const key of Object.values(resourceKeys))if(finite(metrics[key]))result[key]=Number(metrics[key]);for(const row of profile.energy||[])if(finite(row.current))result[`energy:${row.type}`]=Number(row.current);return result;}
function quests(profile){const result={};for(const row of profile.objectives||[]){if(!row.id)continue;for(const [i,task] of (row.tasks||[]).entries()){if(!finite(task.current))continue;const id=task.id||`${row.id}:${i}:${task.target??''}`;result[id]=Number(task.current);}}return result;}
function initialLedger(){return {values:{},tasks:{},totals:{},observedAt:0,sourceAt:0,questSeen:false,gaps:0};}
export function ingestStatistics(store,profiles,events=[],now=Date.now(),combatEvents=[]){
 store.accounts ||= {};store.rows ||= [];const seen=new Set(store.seenLogs||[]),byName=new Map(),fresh=[];
 for(const row of profiles){const list=byName.get(row.profile.name)||[];list.push(row.code);byName.set(row.profile.name,list);}
 for(const event of events){const id=`${event.time}:${event.id}:${event.accountName}:${event.message}`;if(seen.has(id))continue;seen.add(id);if(!/^Account balance (increased|decreased) · confirmed after refresh$/.test(event.message||''))continue;const codes=byName.get(event.accountName)||[];if(codes.length===1)fresh.push({...event,code:codes[0]});}
 fresh.sort((a,b)=>a.time-b.time);
 let changed=false;
 for(const observation of profiles){
  const {code,profile,metrics}=observation;if(!code)continue;const ledger=store.accounts[code]||initialLedger(),previous=store.rows.findLast(row=>row.code===code),baseline=ledger.observedAt>0,sourceAt=Number(profile.balanceSyncedAt||profile.syncedAt||0)*1000;
  let touched=false;
  if(baseline)for(const event of fresh.filter(row=>row.code===code&&row.time*1000>ledger.observedAt))for(const item of event.rewardItems||[]){
   const key=item.category==='Energy'?`energy:${item.id}`:item.category==='Currencies'?resourceKeys[item.id]:null;
   if(!key||!finite(item.balance)||!finite(item.quantity)||!['gained','spent'].includes(item.direction))continue;
   const amount=Number(item.quantity)*(item.direction==='gained'?1:-1),before=Number(item.balance)-amount;
   if(key in ledger.values){if(ledger.values[key]!==before){signed(ledger,key,before-ledger.values[key]);ledger.gaps++;}signed(ledger,key,amount);} // A new resource still needs its own baseline.
   ledger.values[key]=Number(item.balance);touched=true;
  }
  const stale=sourceAt&&ledger.sourceAt&&sourceAt<ledger.sourceAt;
  if(!stale){
   for(const [key,value] of Object.entries(resources(profile,metrics))){if(key in ledger.values&&ledger.values[key]!==value){signed(ledger,key,value-ledger.values[key]);ledger.gaps++;}else if(!(key in ledger.values)){const name=key.startsWith('energy:')?'energy':key;ledger.totals[name+'Gained']??=0;ledger.totals[name+'Spent']??=0;}ledger.values[key]=value;}
   if(Array.isArray(profile.objectives)){const tasks=quests(profile);if(Object.keys(tasks).length){ledger.questSeen=true;ledger.totals.questProgressGained??=0;}for(const [key,value] of Object.entries(tasks)){if(key in ledger.tasks)ledger.totals.questProgressGained+=Math.max(0,value-ledger.tasks[key]);ledger.tasks[key]=value;}}
  }
  const merged={...previous?.metrics,...Object.fromEntries(Object.entries(stale?{}:metrics).filter(([,value])=>value!==null))};
  if(finite(merged.level))merged.level=Math.max(1,Math.min(85,Math.max(Number(previous?.metrics.level)||1,Number(merged.level))));
  for(const key of ['creditsGained','crystalsGained','shipMaterialsGained','energyGained','energySpent'])merged[key]=ledger.totals[key]??null;
  merged.questProgressGained=ledger.questSeen?ledger.totals.questProgressGained:null;
  touched=accumulateCombat(ledger,combatEvents,code,now)||touched;
  for(const key of Object.keys(COMBAT_METRICS))merged['combat_'+key]=ledger.combat.totals[key]??null;
  Object.assign(merged,accumulateItems(ledger,stale?{}:profile,events.filter(row=>byName.get(row.accountName)?.length===1&&byName.get(row.accountName)[0]===code),now));
  const sample={t:now,code,name:profile.name||previous?.name||'SWGoH account',metrics:merged,incomplete:true,gaps:ledger.gaps};
  if(!previous||JSON.stringify(previous.metrics)!==JSON.stringify(merged)||touched){store.rows.push(sample);changed=true;}
  ledger.name=profile.name||previous?.name||ledger.name;ledger.observedAt=now;ledger.sourceAt=Math.max(ledger.sourceAt,sourceAt);store.accounts[code]=ledger;
 }
 store.rows=store.rows.slice(-5000);store.seenLogs=[...seen].slice(-1600);return changed;
}

/** Time-based coordinates retain missing intervals and bound SVG complexity. */
export function statisticsPlotPoints(points,key,limit=180){
 // Classify continuity before sampling: omitted points must neither create a
 // time gap nor conceal a missing metric or an actual interval without samples.
 let segment=0,previous=null;
 const rows=points.map(row=>{const t=Number(row.t),value=finite(row.metrics?.[key])?Number(row.metrics[key]):null;if(value===null){previous=null;return {t,value,segment:null};}if(!previous||t-previous.t>900000)segment++;const point={t,value,segment};previous=point;return point;});if(rows.length<=limit)return rows;
 const step=(rows.length-1)/(limit-1),out=[];for(let i=0;i<limit;i++)out.push(rows[Math.round(i*step)]);return out;
}
