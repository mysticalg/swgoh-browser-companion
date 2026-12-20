import {addressedLine} from './address.js';
import {hash} from './cohort.js';
const identity=a=>a.accountKey+':'+a.instanceId;
const validActor=a=>a&&typeof a.accountKey==='string'&&typeof a.instanceId==='string'&&typeof a.definition==='string'&&a.id===identity(a);
/** Parent-clock driven, single conversation, no timers/network/mixer/nav. A
 * synchronous request callback returns an exclusive lifecycle lease. Parent
 * handles approach, orientations, native clip compatibility and reservations. */
export function createInteractionScheduler({database,seed,isOwned,isCurrent,safePairs,requestConversation,onTurn=()=>{},onClear=()=>{},audio=null,
 pairCooldown=120,speakerCooldown=30,conversationGap=15,approachTimeout=8,historyLimit=512,turnGap=.8}={}) {
 if(!database||typeof seed!=='string'||![isOwned,isCurrent,safePairs,requestConversation].every(f=>typeof f==='function'))throw TypeError('Confirmed actor, placement and lease callbacks required');
 const history=new Map(),speakers=new Map(),definitionPairs=new Map(),speakerDefinitions=new Map();let active=null,dead=false,lastNow=-Infinity,nextAt=0,serial=0,pacing=1,enabled=true,lastReason=null,lastPolicy='';
 function trim(map){while(map.size>historyLimit)map.delete(map.keys().next().value);}
 function remember(key,value){history.delete(key);history.set(key,value);trim(history);}
 function clearTurn(){if(!active)return;const sound=active.sound;active.sound=null;try{sound?.stop();}finally{active.lease.onTurnEnd?.();if(active.caption){active.caption=false;onClear();}}}
 function cancel(reason='cancel',now=lastNow){
  const prior=active;if(!prior)return false;lastReason=reason;
  const errors=[];try{clearTurn();}catch(e){errors.push(e);}active=null;
  try{prior.lease.restore(reason);}catch(e){errors.push(e);}finally{try{prior.lease.release();}catch(e){errors.push(e);}}
  const outcome={at:now,visit:prior.visit+1,outcome:reason};remember(prior.pairKey,outcome);definitionPairs.delete(prior.definitionPair);definitionPairs.set(prior.definitionPair,outcome);trim(definitionPairs);nextAt=now+conversationGap*Math.min(1,pacing);
  if(errors.length)throw new AggregateError(errors,'Conversation cleanup failed');return true;
 }
 function owned(a){return validActor(a)&&(database.ownershipDefinitions||database.characters)[a.definition]?.type===1&&isOwned(a)===true&&isCurrent(a)===true;}
 function startTurn(now){
  const state=active,t=state.exchange.turns[state.turn],actor=t.speaker===state.a.definition?state.a:state.b;
  // Same-definition cross-account actors alternate by turn, not by UnitDef.
  const speaker=state.a.definition===state.b.definition?(state.turn%2?state.b:state.a):actor;
  state.caption=true;state.turnAt=now;state.phase='speaking';state.sound=null;
  speakers.delete(speaker.id);speakers.set(speaker.id,now);trim(speakers);speakerDefinitions.delete(speaker.definition);speakerDefinitions.set(speaker.definition,now);trim(speakerDefinitions);
  const listener=speaker===state.a?state.b:state.a;
  const firstAddress=!state.addressed.has(listener.id);
  const name=database.characters[listener.definition]?.name||listener.displayName;
  const text=firstAddress?addressedLine(t,name):t.text;
  if(t.voiceMode==='speech'&&t.kind==='original')state.addressed.add(listener.id);
  const readSeconds=Math.max(2.8,Math.min(11,1.4+text.length/15))*pacing;
  state.until=now+readSeconds;
  state.lease.onTurn?.({speaker,listener,turn:t});
  onTurn({conversationId:state.id,exchangeId:state.exchange.id,index:state.turn,speaker,listener,turn:t,caption:text,source:database.sources[state.exchange.source],duration:readSeconds});
  try{state.sound=audio?.play?.({...t,definition:speaker.definition});}catch{state.sound=null;}
  if(state.sound&&Number.isFinite(state.sound.duration)&&state.sound.duration>0)state.until=now+Math.max(readSeconds,Math.min(30,state.sound.duration)+.3);
 }
 function update({now,actors=[],visible=true,privacy=false,modal=false,reducedMotion=false,scopeRevision='',pacing:pace=pacing}={}){
  if(dead)return null;if(!Number.isFinite(now)||now<lastNow)throw TypeError('Monotonic seconds required');lastNow=now;
  pacing=Math.max(.7,Math.min(1.8,Number.isFinite(pace)?pace:1));
  const policy=JSON.stringify([Boolean(reducedMotion),scopeRevision]);
  if(lastPolicy&&policy!==lastPolicy)cancel('policy-change',now);lastPolicy=policy;
  if(!enabled||!visible||privacy||modal){cancel(privacy?'privacy':modal?'modal':!visible?'hidden':'disabled',now);nextAt=Math.max(nextAt,now+conversationGap);return null;}
  let current;try{current=new Map(actors.filter(owned).map(a=>[a.id,a]));}catch(e){cancel('ownership-callback-failed',now);throw e;}
  if(active){const s=active;
   try{
    if(![s.a,s.b].every(a=>current.get(a.id)===a)||!s.lease.valid()){cancel('actor-scope-or-lease-change',now);return null;}
    s.lease.update?.(now,{reducedMotion});
    if(s.phase==='approaching'){
     if(now-s.started>approachTimeout){cancel('approach-timeout',now);return null;}
     if(s.lease.ready()===true&&(!s.loading||now-s.started>=.75))startTurn(now);
    }else if(s.phase==='speaking'&&now>=s.until){
     // duration/end synchronization bounded by timeout if an audio device stalls.
     if(s.sound?.ended?.()===false&&now<s.turnAt+32)return state();
     clearTurn();s.phase='gap';s.until=now+Math.max(.8,Number.isFinite(turnGap)?turnGap:.8)*Math.min(1,pacing);
    }else if(s.phase==='gap'&&now>=s.until){
     s.turn++;if(s.turn>=s.exchange.turns.length){cancel('complete',now);return null;}startTurn(now);
    }
   }catch(e){cancel('callback-failed',now);throw e;}
   return state();
  }
  if(now<nextAt||current.size<2)return null;
  if(current.size>128)throw RangeError('Bounded scheduler supports at most 128 injected actors');
  const pairs=safePairs([...current.values()],{reducedMotion})||[];
  if(!Array.isArray(pairs)||pairs.length>8192)throw RangeError('Bounded safe-pair list required');
  const choices=[];
  for(const p of pairs){const a=current.get(p.a?.id),b=current.get(p.b?.id);if(!a||!b||a===b||a!==p.a||b!==p.b)continue;
   const pairKey=[a.id,b.id].sort().join('|'),definitionPair=[a.definition,b.definition].sort().join('|'),prior=history.get(pairKey),definitionPrior=definitionPairs.get(definitionPair);
   if(prior&&now-prior.at<pairCooldown||definitionPrior&&now-definitionPrior.at<pairCooldown||[a,b].some(x=>now-(speakers.get(x.id)??-Infinity)<speakerCooldown||now-(speakerDefinitions.get(x.definition)??-Infinity)<speakerCooldown))continue;
   // Pair geometry/lease actor order stays parent-owned. Dialogue direction
   // alternates on a canonical definition order, independent of body packing.
   const visit=Math.max(prior?.visit||0,definitionPrior?.visit||0),definitions=[a.definition,b.definition].sort();
   const from=definitions[visit%2],to=definitions[1-visit%2];
   const variant=hash(seed+'|'+definitionPair+'|variant')+Math.floor(visit/2),exchange=database.lookup(from,to,{variant});if(!exchange)continue;
   choices.push({a,b,pairKey,definitionPair,visit,variant,exchange,slot:p.slot,rank:hash(seed+'|'+pairKey+'|'+serial)});
  }
  choices.sort((a,b)=>a.rank-b.rank||a.pairKey.localeCompare(b.pairKey));
  for(const c of choices){
   let lease;
   try{lease=requestConversation({actors:[c.a,c.b],exchange:c.exchange,slot:c.slot,exclusive:true,posePolicy:reducedMotion?'attention-only':'verified-native-only',maxMoving:2});}
   catch{continue;}
   if(!lease)continue;
   if(!['valid','ready','restore','release'].every(k=>typeof lease[k]==='function')){try{lease.restore?.('invalid-contract');}finally{lease.release?.();}continue;}
   let admitted=false;try{admitted=lease.valid()===true;}catch{}
   if(!admitted){try{lease.restore('invalid-lease');}finally{lease.release();}continue;}
   active={...c,lease,addressed:new Set(),id:++serial,started:now,phase:'approaching',turn:0,caption:false,sound:null};
   // Fetch this exchange while the speaker turns, even when it was outside
   // the initial audio cache. Slow or missing audio falls back to captions.
   try{const loading=audio?.preload?.(c.exchange.turns),stateAtStart=active;
    if(loading?.then){stateAtStart.loading=true;const ready=()=>{stateAtStart.loading=false;};loading.then(ready,ready);}
    if(lease.ready()===true&&!stateAtStart.loading)startTurn(now);}catch(e){cancel('begin-failed',now);throw e;}return state();
  }
  nextAt=now+1;return null;
 }
 function state(){return active?{id:active.id,phase:active.phase,turn:active.turn,exchangeId:active.exchange.id,actors:[active.a.id,active.b.id],until:active.until}:null;}
 return {update,cancel,state,setEnabled(value){enabled=Boolean(value);if(!enabled)cancel('disabled');},setPacing(value){pacing=Math.max(.7,Math.min(1.8,value));},
  inspect:()=>({active:state(),historySize:history.size,speakerHistorySize:speakers.size,definitionPairHistorySize:definitionPairs.size,speakerDefinitionHistorySize:speakerDefinitions.size,nextAt,lastReason,conversations:serial}),
  dispose(){if(dead)return;try{cancel('dispose');}finally{dead=true;history.clear();speakers.clear();definitionPairs.clear();speakerDefinitions.clear();audio?.stop?.();}}};
}
