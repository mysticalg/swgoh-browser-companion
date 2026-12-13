const TAU=Math.PI*2;
import {segmentBoxInterval} from './cantina-navigation.js';
const finite=value=>typeof value==='number'&&Number.isFinite(value);
const hash=text=>{let value=2166136261;for(const char of String(text))value=Math.imul(value^char.charCodeAt(0),16777619);return value>>>0;};
const random=state=>{state.random=(Math.imul(state.random,1664525)+1013904223)>>>0;return state.random/4294967296;};
const angle=value=>((value+Math.PI)%TAU+TAU)%TAU-Math.PI;
export function turnToward(current,target,maxStep){return current+Math.max(-maxStep,Math.min(maxStep,angle(target-current)));}
const actorScale=state=>finite(state?.presentationScale)&&state.presentationScale>0?state.presentationScale:1;
const gap=(state,value,other)=>value*Math.max(actorScale(state),actorScale(other));
/** Separation of two complete, fixed-yaw source-pose rectangles. */
export function fixedActorsClear(a,b){
 const corners=actor=>{const f=actor?.fixedFootprint;if(!f||!['minX','maxX','minZ','maxZ','yaw'].every(k=>finite(f[k]))||f.minX>=f.maxX||f.minZ>=f.maxZ||!finite(actor.x)||!finite(actor.z))return null;const c=Math.cos(f.yaw),s=Math.sin(f.yaw);return [[f.minX,f.minZ],[f.maxX,f.minZ],[f.maxX,f.maxZ],[f.minX,f.maxZ]].map(([x,z])=>({x:actor.x+c*x+s*z,z:actor.z-s*x+c*z}));};
 const ac=corners(a),bc=corners(b);if(!ac||!bc)return false;
 for(const points of [ac,bc])for(let i=0;i<2;i++){const edge={x:points[i+1].x-points[i].x,z:points[i+1].z-points[i].z},length=Math.hypot(edge.x,edge.z),axis={x:-edge.z/length,z:edge.x/length},project=values=>values.map(p=>p.x*axis.x+p.z*axis.z),ap=project(ac),bp=project(bc),pad=gap(a,.05,b);if(Math.max(...ap)+pad<Math.min(...bp)||Math.max(...bp)+pad<Math.min(...ap))return true;}
 return false;
}
export function sweptActorClear(start,end,other,radius){
 if(other.fixedFootprint){
  const f=other.fixedFootprint;if(!['minX','maxX','minZ','maxZ','yaw'].every(k=>finite(f[k]))||f.minX>=f.maxX||f.minZ>=f.maxZ)return false;
  const c=Math.cos(f.yaw),s=Math.sin(f.yaw),local=p=>({x:c*(p.x-other.x)-s*(p.z-other.z),z:s*(p.x-other.x)+c*(p.z-other.z)}),a=local(start),b=local(end);
  if(segmentBoxInterval(a,b,f))return false;
  const pointBox=p=>Math.hypot(Math.max(f.minX-p.x,0,p.x-f.maxX),Math.max(f.minZ-p.z,0,p.z-f.maxZ)),dx=b.x-a.x,dz=b.z-a.z,l=dx*dx+dz*dz,pointSegment=p=>{const t=l?Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.z-a.z)*dz)/l)):0;return Math.hypot(p.x-a.x-dx*t,p.z-a.z-dz*t);};
  const distance=Math.min(pointBox(a),pointBox(b),...[[f.minX,f.minZ],[f.minX,f.maxZ],[f.maxX,f.minZ],[f.maxX,f.maxZ]].map(([x,z])=>pointSegment({x,z})));
  return distance>radius+gap(start,.05,other);
 }
 const dx=end.x-start.x,dz=end.z-start.z,length=dx*dx+dz*dz,t=length?Math.max(0,Math.min(1,((other.x-start.x)*dx+(other.z-start.z)*dz)/length)):0;return Math.hypot(start.x+dx*t-other.x,start.z+dz*t-other.z)>radius+other.radius+gap(start,.05,other);
}
const clipId=clip=>typeof clip==='string'&&clip.length?clip:clip?.verified===true&&typeof clip.name==='string'&&clip.name?clip.name:null;
const verifiedWalk=clip=>clip?.verified===true?clipId(clip):null;
/** Caller drives updates only while visible. This module owns no timers, Three objects or RPCs. */
export function createCantinaWander({navigation,targets=[],staticActors=[],seed=1,maxMoving=2,maxActors=4,maxDelta=.1,turnRate=2.5,pauseMin=3,pauseMax=8,onTransition=()=>{}}={}){
 maxMoving=Math.min(2,Math.max(0,maxMoving));
 maxActors=Number.isSafeInteger(maxActors)?Math.min(12,Math.max(1,maxActors)):4;
 const actors=new Map(),passive=staticActors.filter(a=>finite(a?.x)&&finite(a?.z)&&finite(a?.radius)&&a.radius>0).map((a,i)=>({...a,key:a.key||'static:'+i}));let elapsed=0,destroyed=false,externalReservations=[];
 const yawTo=(state,x,z)=>Math.atan2(state.x-x,state.z-z); // glTF actor forward is -Z, matching existing Cantina placements.
 const transition=(state,phase,clip,duration=.25)=>{if(state.phase===phase&&state.clip===clip)return;const previous=state.clip;state.phase=phase;state.clip=clip;(state.transitions??=[]).push({at:elapsed,phase,clip});if(state.transitions.length>24)state.transitions.shift();onTransition(state,{from:previous,to:clip,phase,duration});};
 function wait(state,min=pauseMin,max=pauseMax){if(state.phase==='context')state.pairCooldown=elapsed+10+random(state)*5;state.wait=min+random(state)*Math.max(0,max-min);state.route=null;state.target=null;state.partner=null;transition(state,'idle',state.idleClip);}
 function setActors(input){
  if(destroyed)return;const retained=new Set();
  for(const actor of input||[]){if(retained.size>=maxActors)break;if(!(actor?.confirmedRoster===true||actor?.verifiedAppearance===true&&actor.role==='account')||typeof actor.id!=='string'||typeof actor.accountId!=='string'||!finite(actor.x)||!finite(actor.z))continue;const key=`${actor.accountId}:${actor.id}`;if(retained.has(key))continue;retained.add(key);const old=actors.get(key);if(old&&old.modelKey===actor.modelKey){old.contexts=actor.contexts||old.contexts;old.walkClip=verifiedWalk(actor.walkClip);old.idleClip=clipId(actor.idleClip);old.yawLocked=actor.yawLocked===true;old.fixedFootprint=old.yawLocked?actor.fixedFootprint:null;old.canAdvance=typeof actor.canAdvance==='function'?actor.canAdvance:null;if(!old.walkClip&&['walk','turn'].includes(old.phase))wait(old);continue;}
   const scale=actorScale(actor),state={key,id:actor.id,accountId:actor.accountId,modelKey:actor.modelKey,role:actor.role,x:actor.x,z:actor.z,yaw:finite(actor.yaw)?actor.yaw:0,presentationScale:scale,radius:finite(actor.radius)&&actor.radius>0?actor.radius:.55*scale,speed:finite(actor.speed)&&actor.speed>0?Math.min(actor.speed,2*scale):.7*scale,idleClip:clipId(actor.idleClip),walkClip:verifiedWalk(actor.walkClip),contexts:actor.contexts||[],phase:'idle',clip:clipId(actor.idleClip),wait:0,route:null,target:null,partner:null,random:hash(`${seed}:${key}`),blocked:0};
   state.yawLocked=actor.yawLocked===true;state.fixedFootprint=state.yawLocked?actor.fixedFootprint:null;state.canAdvance=typeof actor.canAdvance==='function'?actor.canAdvance:null;state.homeTarget={x:actor.x,z:actor.z};actors.set(key,state);wait(state,1,5);state.nextFidget=elapsed+8+random(state)*5;
  }
  for(const key of actors.keys())if(!retained.has(key))actors.delete(key);
 }
 function plan(state,others){
  const audit=state.navigation={attempts:(state.navigation?.attempts||0)+1,at:elapsed,reason:null,targets:targets.length,tooNear:0,staticBlocked:0,dynamicBlocked:0,occupied:0,pathSearches:0,pathFailures:0,rejected:[]};
  const reject=(reason,target)=>{audit.reason=reason;if(target&&audit.rejected.length<4)audit.rejected.push({x:target.x,z:target.z,reason});return false;};
  if(state.yawLocked)return reject('fixed-yaw');if(!state.walkClip)return reject('no-verified-locomotion');if(!navigation?.available)return reject('no-navigation');if(!navigation.isWalkable(state,state.radius))return reject('start-static-blocked');
  const start=Math.floor(random(state)*Math.max(1,targets.length)),reserved=externalReservations.filter(r=>r.ownerKey!==state.key),extra=[...others.map(other=>({minX:other.x-other.radius,maxX:other.x+other.radius,minZ:other.z-other.radius,maxZ:other.z+other.radius})),...reserved];
  audit.startDynamicClear=navigation.isWalkable(state,state.radius,extra);
  // A finite floor sample need not include an actor's exact admitted start.
  // Retain that known placement as a last-choice return destination, rechecked
  // against the same current floor, props and actors on every attempt.
  const choices=targets.map((_,i)=>targets[(start+i)%targets.length]).concat(state.homeTarget);
  audit.targets=choices.length;
  for(let i=0;i<choices.length;i++){const target=choices[i];if(!finite(target.x)||!finite(target.z)||Math.hypot(target.x-state.x,target.z-state.z)<1.5){audit.tooNear++;continue;}if(!navigation.isWalkable(target,state.radius)){audit.staticBlocked++;continue;}if(!navigation.isWalkable(target,state.radius,reserved)){audit.dynamicBlocked++;continue;}if(others.some(other=>!sweptActorClear({...target,presentationScale:state.presentationScale},target,other,state.radius))){audit.occupied++;continue;}if(audit.pathSearches>=3)break;audit.pathSearches++;
   // Match the full-circle sweep used during actual movement. A circle is
   // contained by its square AABB, so the old inflated squares falsely blocked
   // safe diagonal starts/targets; source radii and weapons remain unchanged.
   const direct=navigation.isSegmentClear(state,target,state.radius,reserved)&&others.every(other=>sweptActorClear(state,target,other,state.radius));
   let route=direct?[{x:state.x,z:state.z},{x:target.x,z:target.z}]:navigation.findPath(state,target,{radius:state.radius,extraObstacles:extra});
   if(route?.length>1&&route.some((p,j)=>j&&others.some(other=>!sweptActorClear({...route[j-1],presentationScale:state.presentationScale},p,other,state.radius))))route=null;
   if(!route||route.length<2){audit.pathFailures++;reject('path-rejected',target);continue;}state.route=route;state.routeIndex=1;state.target=target;state.blocked=0;audit.reason=direct?'route-accepted-circle-sweep':'route-accepted';audit.destination={x:target.x,z:target.z,source:target===state.homeTarget?'admitted-start-return':'floor-target'};transition(state,'turn',state.idleClip);return true;}return reject(audit.startDynamicClear?'no-safe-candidate-or-route':'start-square-blocked-but-circle-clear');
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
   const a=states[i];if(a.yawLocked||a.externalControlled||a.phase!=='idle'||a.partner||a.wait<1||elapsed<(a.pairCooldown||0))continue;
   for(let j=i+1;j<states.length;j++){
    const b=states[j];if(b.yawLocked||b.externalControlled||b.phase!=='idle'||b.partner||b.wait<1||elapsed<(b.pairCooldown||0))continue;
    const distance=Math.hypot(a.x-b.x,a.z-b.z);
    if(distance<a.radius+b.radius+gap(a,.3,b)||distance>gap(a,3,b)||!navigation.isSegmentClear(a,b,Math.min(a.radius,b.radius)*.25))continue;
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
  for(const state of states){const others=[...states.filter(other=>other!==state),...passive];
   if(state.phase==='turn'){
    const next=state.route?.[state.routeIndex];if(!next){wait(state);moving--;continue;}const target=yawTo(state,next.x,next.z);state.yaw=turnToward(state.yaw,target,turnRate*dt);if(Math.abs(angle(target-state.yaw))<.12)transition(state,'walk',state.walkClip);
   }else if(state.phase==='walk'){
    // Native phase-gated entry/exit bridges own their sole mixer. A route must
    // not translate the wrapper while that player is still entering its run.
    if(state.canAdvance&&state.canAdvance()!==true){state.motionWaitSeconds=(state.motionWaitSeconds||0)+dt;continue;}
    const next=state.route?.[state.routeIndex];if(!next){arrive(state);moving--;continue;}if(Math.abs(angle(yawTo(state,next.x,next.z)-state.yaw))>.2){transition(state,'turn',state.idleClip);continue;}const dx=next.x-state.x,dz=next.z-state.z,distance=Math.hypot(dx,dz),travel=Math.min(distance,state.speed*dt),candidate={x:state.x+(distance?dx/distance*travel:0),z:state.z+(distance?dz/distance*travel:0)};
    if(!navigation.isSegmentClear(state,candidate,state.radius)||others.some(other=>!sweptActorClear(state,candidate,other,state.radius))){state.blocked+=dt;if(state.blocked>.8){wait(state,1,2);moving--;}continue;}state.blocked=0;state.yaw=turnToward(state.yaw,yawTo(state,next.x,next.z),turnRate*dt);state.x=candidate.x;state.z=candidate.z;if(travel>=distance-1e-6){state.routeIndex++;if(state.routeIndex>=state.route.length){arrive(state);moving--;}}
   }else if(state.phase==='context'){
    state.wait-=dt;if(state.partner){const partner=actors.get(state.partner);if(!partner||partner.partner!==state.key||elapsed>=state.contextUntil)wait(state);}else if(state.wait<=0)wait(state);
   }else{
    state.wait-=dt;
    if(!state.externalControlled&&elapsed>=state.nextFidget&&(state.yawLocked||navigation?.isWalkable(state,state.radius)&&others.every(other=>Math.hypot(state.x-other.x,state.z-other.z)>state.radius+other.radius+gap(state,.2,other)))){
     const context=contextFor(state,{contextKey:'relaxed-standing',pose:'standing',verifiedAnchor:true});state.nextFidget=elapsed+14+random(state)*8;
     if(context){state.wait=Math.min(8,context.duration-.25);transition(state,'context',clipId(context.clip));continue;}
    }
    if(!state.externalControlled&&state.wait<=0&&moving<maxMoving&&plans<1){plans++;if(plan(state,others))moving++;else wait(state,2,4);}
   }
   if(!state.yawLocked&&!['walk','turn'].includes(state.phase)&&finite(state.facing))state.yaw=turnToward(state.yaw,state.facing,turnRate*dt);
  }
  if(navigation?.available)pair(states);
 }
 function applyCommands(commands){
  externalReservations=Object.values(commands||{}).map(c=>c?.reservation).filter(r=>r&&['minX','maxX','minZ','maxZ'].every(k=>finite(r[k])));
  const accepted=Object.create(null);
  for(const command of Object.values(commands||{})){
   const state=actors.get(command?.actorKey);if(!state||state.role!=='account'||state.accountId!==command.accountId||!command.command)continue;
   if(command.command==='release'){state.externalControlled=false;state.gatheringPhase=null;state.facing=null;wait(state,1,3);continue;}
   if(!['route','hold','stop','fidget'].includes(command.command))continue;
   state.externalControlled=true;state.gatheringPhase=command.phase;state.gatheringLook=command.look;
   if(finite(command.facingYaw))state.facing=command.facingYaw;
   if(command.command==='route'){
    accepted[state.key]=false;
    const route=command.route,others=[...[...actors.values()].filter(a=>a!==state),...passive];
    if(state.yawLocked||!state.walkClip||command.walkClip!==state.walkClip||!Array.isArray(route)||route.length<2||route.some(p=>!finite(p.x)||!finite(p.z))||Math.hypot(route[0].x-state.x,route[0].z-state.z)>gap(state,.4)||others.filter(a=>['walk','turn'].includes(a.phase)).length>=maxMoving)continue;
    if(route.some((p,i)=>i&&(!navigation.isSegmentClear(route[i-1],p,state.radius)||others.some(other=>!sweptActorClear(route[i-1],p,other,state.radius)))))continue;
    state.route=route.map(p=>({...p}));state.routeIndex=1;state.target=command.target;state.blocked=0;transition(state,'turn',state.idleClip);accepted[state.key]=true;
   }else if(command.command==='fidget'){
    const context=state.contexts.find(c=>c.verified&&c.contactFree&&c.clip===command.clip&&c.pose==='standing');
    if(context&&!['walk','turn'].includes(state.phase)){state.wait=Math.min(8,context.duration-.25);transition(state,'context',context.clip);}
   }else if(['walk','turn'].includes(state.phase))wait(state,1,2);
  }
  return accepted;
 }
 return {setActors,applyCommands,update,getStates:()=>[...actors.values()],getDiagnostics:()=>({elapsed,externalReservations:externalReservations.length,moving:[...actors.values()].filter(s=>['walk','turn'].includes(s.phase)).length,actors:[...actors.values()].map(s=>({key:s.key,modelKey:s.modelKey,radius:s.radius,presentationScale:s.presentationScale,phase:s.phase,wait:s.wait,nextFidget:s.nextFidget,walkClip:s.walkClip,yawLocked:s.yawLocked,externalControlled:s.externalControlled||false,motionWaitSeconds:s.motionWaitSeconds||0,navigation:s.navigation||null,transitions:s.transitions||[]}))}),get elapsed(){return elapsed;},dispose(){actors.clear();destroyed=true;}};
}
