export function hash(text){let n=2166136261;for(const c of String(text))n=Math.imul(n^c.charCodeAt(0),16777619);return n>>>0;}
const flags=['loaned','borrowed','preview','temporary','npc','isNpc'];
/** Pure recommendation only. Parent owns the FOUR TOTAL actor population. */
export function selectCohort(input,characters,{seed,previous=[],preferredDefinitions=[],uniqueDefinitions=false}={}) {
 if(typeof seed!=='string'||!seed)throw TypeError('A session seed is required');
 if(input?.ready!==true||!Array.isArray(input.scope?.accounts)||!Array.isArray(input.frames))return [];
 const mobile=new Set(preferredDefinitions);const result=[],scope=new Set(input.scope.accounts),queues=[];
 for(const accountKey of [...scope].sort()){
  if(!/^\d{9}$/.test(accountKey))continue;
  const matches=input.frames.filter(f=>f?.profile?.allyCode===accountKey);
  if(matches.length!==1)continue;
  const frame=matches[0],p=frame.profile;
  if(frame.source!=='confirmed-snapshot'||frame.confirmed!==true||typeof p.snapshotRevision!=='string'||!p.snapshotRevision||!Number.isFinite(p.syncedAt)||p.syncedAt<=0||!Array.isArray(p.roster)||p.rosterCount!==p.roster.length||['preview','isOpponent','rosterPartial'].some(k=>p[k]===true))continue;
  const instanceCounts=new Map(),definitionCounts=new Map();
  for(const row of p.roster){const def=row?.definition??row?.definitionId;instanceCounts.set(row?.instanceId,(instanceCounts.get(row?.instanceId)||0)+1);definitionCounts.set(def,(definitionCounts.get(def)||0)+1);}
  const owned=p.roster.filter(u=>{
   const d=u?.definition??u?.definitionId;
   return characters[d]?.type===1&&(u.type===undefined||u.type===1)&&typeof u.instanceId==='string'&&u.instanceId.length>0&&u.instanceId.length<=256&&u.instanceId!=='0'&&instanceCounts.get(u.instanceId)===1&&definitionCounts.get(d)===1&&u.owned!==false&&u.isOwned!==false&&!flags.some(k=>u[k]===true);
  }).map(u=>({id:accountKey+':'+u.instanceId,accountKey,instanceId:u.instanceId,definition:u.definition??u.definitionId,revision:p.snapshotRevision,ownership:{source:'confirmed-snapshot',confirmed:true,type:1}}));
  const byId=new Map(owned.map(u=>[u.id,u])),kept=[];
  if(uniqueDefinitions){
   const history=p.cantinaUnlockHistory,events=history?.source==='confirmed-owned-additions'&&history.baselineEstablished===true&&Array.isArray(history.events)?history.events:[],recent=new Map();
   for(const e of events)if(Number.isSafeInteger(e?.sequence)&&e.sequence>0&&Number.isFinite(e.observedAt)&&e.observedAt>0&&typeof e.revision==='string'&&e.revision)recent.set(e.definition,Math.max(recent.get(e.definition)||0,e.sequence));
   const prior=new Map(previous.filter(u=>u.accountKey===accountKey).map((u,i)=>[u.id,i]));
   owned.sort((a,b)=>(recent.get(b.definition)||0)-(recent.get(a.definition)||0)||(prior.get(a.id)??1e6)-(prior.get(b.id)??1e6)||Number(mobile.has(b.definition))-Number(mobile.has(a.definition))||hash(seed+'|'+a.id)-hash(seed+'|'+b.id)||a.id.localeCompare(b.id));
   queues.push(owned.map(u=>({...u,selectionSource:recent.has(u.definition)?'confirmed-unlock-order':'stable-owned-roster-fallback',unlockSequence:recent.get(u.definition)||null})));continue;
  }
  for(const old of previous)if(old.accountKey===accountKey&&byId.get(old.id)?.definition===old.definition&&!kept.some(u=>u.id===old.id))kept.push(byId.get(old.id));
  if(kept.length>=4){result.push(...kept.slice(0,4));continue;}
  const ranks=owned.filter(u=>!kept.some(k=>k.id===u.id)).sort((a,b)=>Number(mobile.has(b.definition))-Number(mobile.has(a.definition))||hash(seed+'|'+a.id)-hash(seed+'|'+b.id)||a.id.localeCompare(b.id));
  result.push(...[...kept,...ranks].slice(0,4));
 }
 if(uniqueDefinitions){const used=new Set();for(let round=0;round<4;round++)for(const queue of queues){while(queue.length&&used.has(queue[0].definition))queue.shift();const row=queue.shift();if(row){used.add(row.definition);result.push(row);}}}
 return result;
}
