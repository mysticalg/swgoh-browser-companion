// Exact UnitDef -> exported rig bindings. Vanity portraits do not prove ownership.
export const WALK_ROSTER_MODELS={JEDIKNIGHTCONSULAR:'jediconsular',VADER:'vader',AHSOKATANO:'ahsoka'};
export function latestConfirmedUnlocks(account,{limit=5}={}){
 const history=account?.cantinaUnlockHistory;
 if(account?.rosterConfirmed!==true||!Array.isArray(account.ownedDefinitions)||history?.source!=='confirmed-owned-additions'||history.baselineEstablished!==true)return [];
 const owned=new Set(account.ownedDefinitions||[]),seen=new Set();
 return (Array.isArray(history.events)?history.events:[]).filter(e=>owned.has(e?.definition)&&Number.isSafeInteger(e.sequence)&&e.sequence>0&&Number.isFinite(e.observedAt)&&e.observedAt>0&&typeof e.revision==='string'&&e.revision)
  .sort((a,b)=>b.sequence-a.sequence).filter(e=>{if(seen.has(e.definition))return false;seen.add(e.definition);return true;}).slice(0,Math.min(5,Math.max(0,limit)));
}
export function selectWanderingPatrons(accounts,{limit=4}={}){
 const queues=[],seenAccounts=new Set(),budget=Math.min(4,Math.max(0,limit));
 for(const account of Array.isArray(accounts)?accounts:[]){
  const code=String(account?.allyCode);
  if(!/^\d{9}$/.test(code)||seenAccounts.has(code)||account.rosterConfirmed!==true||!Array.isArray(account.ownedDefinitions))continue;
  seenAccounts.add(code);
  const recent=latestConfirmedUnlocks(account),recentIds=new Set(recent.map(e=>e.definition));
  const definitions=[...recent.map(e=>e.definition),...new Set(account.ownedDefinitions.filter(id=>!recentIds.has(id)).sort())];
  queues.push(definitions.filter(id=>typeof id==='string'&&Object.hasOwn(WALK_ROSTER_MODELS,id)).map(definition=>({account,definition,modelKey:WALK_ROSTER_MODELS[definition],id:`roster:${definition}`,selectionReason:recentIds.has(definition)?'Confirmed recent owned addition':'Owned-roster fallback (recent supported unlock evidence unavailable)'})));
 }
 const result=[];
 while(result.length<budget&&queues.some(q=>q.length))for(const queue of queues){if(queue.length&&result.length<budget)result.push(queue.shift());}
 return result;
}
