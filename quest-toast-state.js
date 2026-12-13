const validCount=n=>Number.isSafeInteger(n)&&n>=0;
const code=value=>String(value||'').replace(/\D/g,'');
// Canonical credit achievement stages in objective-catalogue.json.gz share
// CHALLENGE_EARN_CREDITS_NAME. Guild Earner and other earn objectives differ.
const completionOnlyIds=new Set(['earn-credits','earn-credits1','earn-credits2']);
export const completionOnlyQuest=row=>row?.category==='achievements'&&!row.parentId&&completionOnlyIds.has(row.id);
export function normalizeQuest(row,parent=null){
 if(!row||typeof row.id!=='string'||!row.id||!validCount(row.current)||!validCount(row.target)||!row.target)return null;
 const claimed=row.claimed===true,complete=row.current>=row.target,blocked=Boolean(row.claimBlocked||row.passGated||complete&&!claimed&&row.ready===false);
 return {id:row.id,parentId:row.parentId||parent,category:row.category||'quests',name:String(row.name||'Quest'),description:String(row.description||row.name||row.id),current:Math.min(row.current,row.target),rawCurrent:row.current,target:row.target,claimed,blocked,blockReason:typeof row.claimBlocked==='string'?row.claimBlocked:row.passGated?'Episode Pass required':'Claim requirements not met',ready:complete&&!claimed&&!blocked&&row.ready!==false,complete,lifecycle:String(row.expiresAt||0)};
}
export function confirmedQuestFrames(status){
 const frames=new Map();
 for(const profile of [...(status.accountBalances?.accounts||[]),...(status.multiRun?.accounts||[]),status.profile||{}]){
  const feed=profile?.questToasts||(profile===status.profile&&Array.isArray(profile.objectives)&&typeof profile.snapshotRevision==='string'?{source:'confirmed-objectives',complete:true,allyCode:profile.allyCode,revision:profile.snapshotRevision,timestamp:profile.syncedAt,quests:profile.objectives}:null);
  if(feed?.source==='confirmed-objectives'&&feed.complete===true&&code(feed.allyCode)===code(profile.allyCode)){
   const previous=frames.get(feed.allyCode);if(!previous||(feed.observedAt??feed.timestamp)>=(previous.observedAt??previous.timestamp))frames.set(feed.allyCode,{...feed,name:profile.name||''});
  }
 }
 return [...frames.values()];
}
/** Local delivery policy: silent baselines, observed edges, bounded FIFO/coalescing.
 * Native sort/dwell/reload policy is not known; no claim inferred from absence. */
export function createQuestToastQueue({now=()=>Date.now(),maxQueued=60,lifetime=120000}={}){
 const accounts=new Map(),queue=[];let sequence=0;
 function ingest(frame){
  const key=code(frame?.allyCode);if(frame?.source!=='confirmed-objectives'||frame.complete!==true||key.length!==9||typeof frame.revision!=='string'||!frame.revision||!Number.isFinite(frame.timestamp)||!Array.isArray(frame.quests))return false;
  const old=accounts.get(key),revision=frame.revision,at=Number.isFinite(frame.observedAt)?frame.observedAt:frame.timestamp,match=/^(.*):(\d+)$/.exec(revision),previousMatch=old&&/^(.*):(\d+)$/.exec(old.revision);
  if(old&&(old.revisions.includes(revision)||at<old.timestamp||match&&previousMatch&&match[1]===previousMatch[1]&&BigInt(match[2])<=BigInt(previousMatch[2])||at===old.timestamp&&match&&previousMatch&&match[1]!==previousMatch[1]))return false;
  const identity=row=>JSON.stringify([row.parentId||null,row.id]),lifecycle=row=>JSON.stringify([row.parentId||null,row.id,row.lifecycle]);
  const quests=new Map();function add(rows,parent){for(const raw of rows){const row=normalizeQuest(raw,parent);if(row&&!quests.has(identity(row)))quests.set(identity(row),row);if(Array.isArray(raw?.tasks))add(raw.tasks,raw.id);}}add(frame.quests);
  // Keep observed completion/claim edges across numerical drift and temporary
  // absence. Only native expiry/task identity establishes a different lifecycle.
  // Quiet completed baselines also consume their edges. Retention is bounded.
  const edges=new Map(old?.edges||[]);
  for(const row of quests.values()){
   const token=lifecycle(row),seen=edges.get(token)||{},prior=old?.quests.get(identity(row));
   if(prior&&row.lifecycle===prior.lifecycle){
   // Reset counters/claim flags establish a new quiet baseline, not completion.
   const reset=!(row.claimed&&!prior.claimed)&&(row.current<prior.current||prior.claimed&&!row.claimed);
   const kind=reset?null:completionOnlyQuest(row)?row.complete&&!prior.complete&&!seen.countComplete?row.blocked?'claim-unmet':'complete':null:row.claimed&&!prior.claimed&&!seen.claimed?'claimed':row.complete&&!prior.complete&&!seen.countComplete?row.blocked?'claim-unmet':'complete':row.complete&&prior.blocked&&!row.blocked&&!row.claimed&&!seen.complete?'complete':row.current>prior.current&&!row.complete&&!row.claimed&&!seen.countComplete?'progress':null;
   if(kind){
   const event={key:`${key}:${++sequence}`,allyCode:key,accountName:frame.name||'',quest:row,previous:prior.current,kind,at:now(),revision};
   const pending=queue.find(e=>e.allyCode===key&&identity(e.quest)===identity(row)&&e.quest.lifecycle===row.lifecycle);
   if(pending){event.key=pending.key;event.previous=pending.previous;queue[queue.indexOf(pending)]=event;}else queue.push(event);
   }}
   edges.delete(token);edges.set(token,{countComplete:Boolean(seen.countComplete||row.complete),complete:Boolean(seen.complete||row.complete&&!row.blocked),claimed:Boolean(seen.claimed||row.claimed)});
  }
  while(edges.size>512)edges.delete(edges.keys().next().value);
  accounts.set(key,{quests,edges,revision,timestamp:at,revisions:[...(old?.revisions||[]),revision].slice(-64)});
  while(accounts.size>32)accounts.delete(accounts.keys().next().value);
  if(queue.length>maxQueued)queue.splice(0,queue.length-maxQueued);return true;
 }
 return {ingest,take(limit=3){while(queue.length&&now()-queue[0].at>lifetime)queue.shift();return queue.splice(0,limit);},pending:()=>queue.length,clear:()=>queue.splice(0)};
}
