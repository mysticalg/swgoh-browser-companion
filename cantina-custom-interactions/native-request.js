import {createStandingPairPlayer} from '../assets/cantina-owned-interactions/player.js';
/** Optional bridge to the existing immutable native source player. Parent must
 * supply settled, facing safe slots + a combined attention/motion lease. Native
 * actors are the EXACT already-admitted provider objects, never rebuilt rigs.
 * This is no generic retargeter. Incompatible rigs use attention only. */
export function createNativeConversationRequest({library,acquireAttention,reserveSwept,eligible}={}){
 if(![acquireAttention,reserveSwept,eligible].every(f=>typeof f==='function'))throw TypeError('Parent attention, swept reservations and eligibility required');
 return function request({actors,posePolicy,slot}){
  if(!actors.every(a=>eligible(a)===true))return null;
  const attention=acquireAttention({actors,slot,maxMoving:2,exclusive:true,reducedMotion:posePolicy==='attention-only'});if(!attention)return null;
  let player=null,dead=false,last=null,nativeAttempted=false;
  const valid=()=>!dead&&attention.valid()&&actors.every(a=>eligible(a)===true);
  function release(){if(dead)return;dead=true;try{player?.dispose();}finally{attention.release();}}
  return {valid,ready:()=>valid()&&attention.ready()===true,
   update(now){
    if(!valid())return;
    attention.update?.(now);
    if(attention.ready()!==true)return;
    if(!nativeAttempted){nativeAttempted=true;
     if(posePolicy!=='attention-only'&&library&&actors.every(a=>a.nativeActor)){
      // The source player checks source/model/avatar/skin identity, role phase,
      // original skin verification, exclusive rig leases and complete bounds.
      player=createStandingPairPlayer(library,{eligible:n=>actors.some(a=>a.nativeActor===n&&eligible(a)===true)&&valid(),reserve:bounds=>reserveSwept(bounds,{actors,slot})});
      try{player.begin(actors.map(a=>a.nativeActor),{outerScales:actors.map(a=>a.nativeActor.outerScale)});}catch{player.dispose();player=null;}
     }
    }
    if(player?.state)player.update(last===null?0:Math.max(0,Math.min(.1,now-last)));last=now;
   },
   restore(reason){try{player?.cancel(reason);}finally{attention.restore(reason);}},release,
   get mode(){return player?'verified-native-standing':'parent-attention-only';}};
 };
}
