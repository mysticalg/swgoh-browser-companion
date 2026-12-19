// Review/test transforms ONLY. Never writes production source or applies a patch.
import {patchWander,patchPopulation} from '../../tools/modern_cantina_shared_walk_patch.mjs';
const replace=(s,a,b)=>{if(s.split(a).length!==2)throw Error('Current parent hook moved/ambiguous: '+a.slice(0,80));return s.replace(a,b);};

export function reviewedWander(bytes){
 let s=patchWander(bytes); // Existing package verifies exact current wander SHA.
 s=replace(s,'let elapsed=0,dead=false;','const idleHolds=new Map();let elapsed=0,dead=false;');
 s=replace(s,"continue;}if(s.phase==='settle')","continue;}if(idleHolds.has(s.key))continue;if(s.phase==='settle')");
 s=replace(s,'return {update,getStates:',`function acquireIdleHold(key){
  const state=states.find(s=>s.key===key);
  const settled=()=>state?.phase==='idle'&&(!state.motionSettled||state.motionSettled()===true);
  if(dead||!state||idleHolds.has(key)||!settled())return null;
  const token={};idleHolds.set(key,token);let released=false;
  const valid=()=>!released&&!dead&&idleHolds.get(key)===token&&states.includes(state)&&settled();
  return {valid,release(){if(released)return;released=true;if(idleHolds.get(key)===token)idleHolds.delete(key);}};
 }
 return {update,acquireIdleHold,getStates:`);
 s=replace(s,'dispose(){dead=true;states.length=0;}','dispose(){dead=true;idleHolds.clear();states.length=0;}');
 return s;
}

export function reviewedPopulation(bytes){
 let s=patchPopulation(bytes);
 s=replace(s,'prepareSpecial?.(item)','prepareSpecial?.(item,{generation:version,signal,isCurrent:g=>!dead&&!signal.aborted&&version===generation&&g===version})');
 return s;
}

/** The controller owner inlines these small operations in its existing safePairs
 * /requestConversation functions. No population, renderer, or scheduler here. */
export function idleMobileEligible(handle,row,wander){
 if(!handle.mobile)return true;
 const state=wander?.getStates().find(state=>state.key===handle.id),motion=row?.motion?.motionState;
 return state?.phase==='idle'&&motion?.active==='idle'&&!motion.pending&&motion.disposed!==true;
}
export function claimIdleMobileHolds(handles,{rowFor,wanderFor}){
 const leases=[];
 for(const h of handles){
  if(!h.mobile)continue;
  const row=rowFor(h),wander=wanderFor(h);
  if(!idleMobileEligible(h,row,wander)){for(const lease of leases)lease.release();return null;}
  const lease=wander?.acquireIdleHold(h.id);
  if(!lease?.valid()){lease?.release();for(const prior of leases)prior.release();return null;}
  leases.push(lease);
 }
 let released=false;
 return {valid:()=>!released&&leases.every(lease=>lease.valid()),release(){if(released)return;released=true;for(const lease of leases)lease.release();}};
}
