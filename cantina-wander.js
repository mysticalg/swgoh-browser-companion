const TAU=Math.PI*2;
const finite=value=>typeof value==='number'&&Number.isFinite(value);
const hash=text=>{let value=2166136261;for(const char of String(text))value=Math.imul(value^char.charCodeAt(0),16777619);return value>>>0;};
const random=state=>{state.random=(Math.imul(state.random,1664525)+1013904223)>>>0;return state.random/4294967296;};
const angle=value=>((value+Math.PI)%TAU+TAU)%TAU-Math.PI;
export function turnToward(current,target,maxStep){return current+Math.max(-maxStep,Math.min(maxStep,angle(target-current)));}
export function sweptActorClear(start,end,other,radius){const dx=end.x-start.x,dz=end.z-start.z,length=dx*dx+dz*dz,t=length?Math.max(0,Math.min(1,((other.x-start.x)*dx+(other.z-start.z)*dz)/length)):0;return Math.hypot(start.x+dx*t-other.x,start.z+dz*t-other.z)>radius+other.radius+.05;}
const clipId=clip=>typeof clip==='string'&&clip.length?clip:clip?.verified===true&&typeof clip.name==='string'&&clip.name?clip.name:null;
const verifiedWalk=clip=>clip?.verified===true?clipId(clip):null;
/** Caller drives updates only while visible. This module owns no timers, Three objects or RPCs. */
export function createCantinaWander({navigation,targets=[],seed=1,maxMoving=2,maxActors=4,maxDelta=.1,turnRate=2.5,pauseMin=3,pauseMax=8,onTransition=()=>{}}={}){
 maxMoving=Math.min(2,Math.max(0,maxMoving));
 maxActors=Number.isSafeInteger(maxActors)?Math.min(12,Math.max(1,maxActors)):4;
 const actors=new Map();let elapsed=0,destroyed=false;
 const yawTo=(state,x,z)=>Math.atan2(state.x-x,state.z-z); // glTF actor forward is -Z, matching existing Cantina placements.
 const transition=(state,phase,clip,duration=.25)=>{if(state.phase===phase&&state.clip===clip)return;const previous=state.clip;state.phase=phase;state.clip=clip;onTransition(state,{from:previous,to:clip,phase,duration});};
 function wait(state,min=pauseMin,max=pauseMax){if(state.phase==='context')state.pairCooldown=elapsed+10+random(state)*5;state.wait=min+random(state)*Math.max(0,max-min);state.route=null;state.target=null;state.partner=null;transition(state,'idle',state.idleClip);}
 function setActors(input){
  if(destroyed)return;const retained=new Set();
  for(const actor of input||[]){if(retained.size>=maxActors)break;if(!(actor?.confirmedRoster===true||actor?.verifiedAppearance===true&&actor.role==='account')||typeof actor.id!=='string'||typeof actor.accountId!=='string'||!finite(actor.x)||!finite(actor.z))continue;const key=`${actor.accountId}:${actor.id}`;if(retained.has(key))continue;retained.add(key);const old=actors.get(key);if(old&&old.modelKey===actor.modelKey){old.contexts=actor.contexts||old.contexts;old.walkClip=verifiedWalk(actor.walkClip);old.idleClip=clipId(actor.idleClip);if(!old.walkClip&&['walk','turn'].includes(old.phase))wait(old);continue;}
   const state={key,id:actor.id,accountId:actor.accountId,modelKey:actor.modelKey,x:actor.x,z:actor.z,yaw:finite(actor.yaw)?actor.yaw:0,radius:finite(actor.radius)&&actor.radius>0?actor.radius:.55,speed:finite(actor.speed)&&actor.speed>0?Math.min(actor.speed,2):.7,idleClip:clipId(actor.idleClip),walkClip:verifiedWalk(actor.walkClip),contexts:actor.contexts||[],phase:'idle',clip:clipId(actor.idleClip),wait:0,route:null,target:null,partner:null,random:hash(`${seed}:${key}`),blocked:0};
   actors.set(key,state);wait(state,1,5);state.nextFidget=elapsed+8+random(state)*5;
  }
  for(const key of actors.keys())if(!retained.has(key))actors.delete(key);
 }
 function plan(state,others){
  if(!state.walkClip||!navigation?.available||!navigation.isWalkable(state,state.radius))return false;
  const start=Math.floor(random(state)*Math.max(1,targets.length)),extra=others.map(other=>({minX:other.x-other.radius,maxX:other.x+other.radius,minZ:other.z-other.radius,maxZ:other.z+other.radius}));
  let searches=0;
  for(let i=0;i<targets.length;i++){const target=targets[(start+i)%targets.length];if(!finite(target.x)||!finite(target.z)||Math.hypot(target.x-state.x,target.z-state.z)<1.5||!navigation.isWalkable(target,state.radius))continue;if(others.some(other=>Math.hypot(target.x-other.x,target.z-other.z)<state.radius+other.radius+.2))continue;if(searches++>=3)break;const route=navigation.findPath(state,target,{radius:state.radius,extraObstacles:extra});if(!route||route.length<2)continue;state.route=route;state.routeIndex=1;state.target=target;state.blocked=0;transition(state,'turn',state.idleClip);return true;}return false;
 }
 function contextFor(state,target){
  if(!target?.contextKey||target.pose!=='standing'||target.verifiedAnchor!==true)return null;
  const choices=state.contexts.filter(context=>context.verified===true&&context.contactFree===true&&!context.pairKey&&context.key===target.contextKey&&context.pose==='standing'&&clipId(context.clip)&&finite(context.duration)&&context.duration>.5);
  return choices[Math.floor(random(state)*choices.length)]||null;
 }
 function arrive(state){const target=state.target,context=contextFor(state,target);state.route=null;state.target=target;state.wait=pauseMin+random(state)*Math.max(0,pauseMax-pauseMin);if(context){state.wait=Math.min(8,context.duration-.25);transition(state,'context',clipId(context.clip));}else transition(state,'idle',state.idleClip);if(finite(target?.lookX)&&finite(target?.lookZ))state.facing=yawTo(state,target.lookX,target.lookZ);}
 function pair(states){
  const valid=c=>c.verified===true&&c.contactFree===true&&c.verifiedRoles===true&&c.pose==='standing'&&c.pairKey&&c.role&&c.partnerRole&&c.role!==c.partnerRole&&clipId(c.clip)&&finite(c.duration)&&c.duration>.5;
  for(let i=0;i<states.length;i++){
   const a=states[i];if(a.phase!=='idle'||a.partner||a.wait<1||elapsed<(a.pairCooldown||0))continue;
   for(let j=i+1;j<states.length;j++){
    const b=states[j];if(b.phase!=='idle'||b.partner||b.wait<1||elapsed<(b.pairCooldown||0))continue;
    const distance=Math.hypot(a.x-b.x,a.z-b.z);
    if(distance<a.radius+b.radius+.3||distance>3||!navigation.isSegmentClear(a,b,Math.min(a.radius,b.radius)*.25))continue;
    let pose,other;
    for(const candidate of a.contexts.filter(valid)){const match=b.contexts.find(c=>valid(c)&&c.pairKey===candidate.pairKey&&c.role===candidate.partnerRole&&c.partnerRole===candidate.role);if(match){pose=candidate;other=match;break;}}
    if(!other)continue;
    const until=elapsed+Math.min(6,pose.duration-.25,other.duration-.25);
    a.partner=b.key;b.partner=a.key;a.contextUntil=until;b.contextUntil=until;a.facing=yawTo(a,b.x,b.z);b.facing=yawTo(b,a.x,a.z);
    transition(a,'context',clipId(pose.clip));transition(b,'context',clipId(other.clip));break;
   }
  }
 }
 function update(seconds,{active=true}={}){
  if(destroyed||!active||!finite(seconds)||seconds<=0)return;const dt=Math.min(maxDelta,seconds);elapsed+=dt;const states=[...actors.values()].sort((a,b)=>a.key.localeCompare(b.key));let moving=states.filter(state=>['walk','turn'].includes(state.phase)).length,plans=0;
  for(const state of states){const others=states.filter(other=>other!==state);
   if(state.phase==='turn'){
    const next=state.route?.[state.routeIndex];if(!next){wait(state);moving--;continue;}const target=yawTo(state,next.x,next.z);state.yaw=turnToward(state.yaw,target,turnRate*dt);if(Math.abs(angle(target-state.yaw))<.12)transition(state,'walk',state.walkClip);
   }else if(state.phase==='walk'){
    const next=state.route?.[state.routeIndex];if(!next){arrive(state);moving--;continue;}if(Math.abs(angle(yawTo(state,next.x,next.z)-state.yaw))>.2){transition(state,'turn',state.idleClip);continue;}const dx=next.x-state.x,dz=next.z-state.z,distance=Math.hypot(dx,dz),travel=Math.min(distance,state.speed*dt),candidate={x:state.x+(distance?dx/distance*travel:0),z:state.z+(distance?dz/distance*travel:0)};
    if(!navigation.isSegmentClear(state,candidate,state.radius)||others.some(other=>!sweptActorClear(state,candidate,other,state.radius))){state.blocked+=dt;if(state.blocked>.8){wait(state,1,2);moving--;}continue;}state.blocked=0;state.yaw=turnToward(state.yaw,yawTo(state,next.x,next.z),turnRate*dt);state.x=candidate.x;state.z=candidate.z;if(travel>=distance-1e-6){state.routeIndex++;if(state.routeIndex>=state.route.length){arrive(state);moving--;}}
   }else if(state.phase==='context'){
    state.wait-=dt;if(state.partner){const partner=actors.get(state.partner);if(!partner||partner.partner!==state.key||elapsed>=state.contextUntil)wait(state);}else if(state.wait<=0)wait(state);
   }else{
    state.wait-=dt;
    if(elapsed>=state.nextFidget&&navigation?.isWalkable(state,state.radius)&&others.every(other=>Math.hypot(state.x-other.x,state.z-other.z)>state.radius+other.radius+.2)){
     const context=contextFor(state,{contextKey:'relaxed-standing',pose:'standing',verifiedAnchor:true});state.nextFidget=elapsed+14+random(state)*8;
     if(context){state.wait=Math.min(8,context.duration-.25);transition(state,'context',clipId(context.clip));continue;}
    }
    if(state.wait<=0&&moving<maxMoving&&plans<1){plans++;if(plan(state,others))moving++;else wait(state,2,4);}
   }
   if(!['walk','turn'].includes(state.phase)&&finite(state.facing))state.yaw=turnToward(state.yaw,state.facing,turnRate*dt);
  }
  if(navigation?.available)pair(states);
 }
 return {setActors,update,getStates:()=>[...actors.values()],get elapsed(){return elapsed;},dispose(){actors.clear();destroyed=true;}};
}
