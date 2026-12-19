import {sourceFootprint,circlePolygon,polygonsSeparated,sweptSourceFootprint} from './modern-source-footprint.js';
const TAU=Math.PI*2,angle=a=>((a+Math.PI)%TAU+TAU)%TAU-Math.PI,finite=Number.isFinite;
const hash=text=>{let n=2166136261;for(const c of text)n=Math.imul(n^c.charCodeAt(0),16777619);return n>>>0;},random=s=>{s.random=(Math.imul(s.random,1664525)+1013904223)>>>0;return s.random/4294967296;};
const valid=f=>f&&['minX','maxX','minZ','maxZ'].every(k=>finite(f[k]))&&f.minX<f.maxX&&f.minZ<f.maxZ;

/** Full original source envelopes, including props, remain oriented. A full
 * rotation circle is retained as a diagnostic; it is not substituted for the
 * actual swept rectangle at every point along a fixed-heading run. */
export function createModernSourceWander({actors=[],passive=[],targets=[],sourceClear,onTransition=()=>{},maxMoving=2}={}){
 if(typeof sourceClear!=='function')throw TypeError('Original floor/obstacle sweep validator required');
 const idleHolds=new Map();let elapsed=0,dead=false;const states=actors.filter(a=>a.confirmedRoster===true&&a.sourceValidated===true&&typeof a.accountId==='string'&&/^\d{9}$/.test(a.accountId)&&typeof a.id==='string'&&a.id.length>0&&valid(a.footprint)&&['x','z','y','yaw','height','speed'].every(k=>finite(a[k]))).slice(0,12).map(a=>({...a,key:a.accountId+':'+a.id,home:{x:a.x,z:a.z},phase:'idle',wait:0,random:hash(a.accountId+':'+a.id),transitions:[],audit:null}));
 const transition=(s,phase,clip)=>{s.phase=phase;s.clip=clip;s.transitions.push({at:elapsed,phase,clip});if(s.transitions.length>30)s.transitions.shift();onTransition(s,{phase,to:clip,duration:.25});};
 const wait=(s,min=3,max=8)=>{s.wait=min+random(s)*(max-min);s.target=null;s.blocked=0;transition(s,'idle',s.idleClip);};
 for(const s of states){s.wait=1+random(s)*4;s.clip=s.idleClip;}
 function clear(from,to,others,sweeps){const sweep=sweptSourceFootprint(from,to);if(!sourceClear(sweep.polygon,{y:from.y,height:from.height,sourceFloor:from.sourceFloor,padding:sweep.padding}))return false;
  return others.every(other=>{const shape=sweeps?.get(other.key)||{polygon:other.footprint?sourceFootprint(other):circlePolygon(other),padding:0};return polygonsSeparated(sweep.polygon,shape.polygon,.06+sweep.padding+shape.padding);});}
 function canTurn(s,to,others,sweeps){const steps=Math.max(1,Math.ceil(Math.abs(to-s.yaw)/.12));let previous=s;for(let i=1;i<=steps;i++){const next={...s,yaw:s.yaw+(to-s.yaw)*i/steps};if(!clear(previous,next,others,sweeps))return false;previous=next;}return true;}
 function plan(s,others,sweeps){const audit=s.audit={attempts:(s.audit?.attempts||0)+1,at:elapsed,candidates:0,straightRejected:0,turnRejected:0,reason:'no-source-clear-route'},start=Math.floor(random(s)*Math.max(1,targets.length)),choices=[...(s.routeTargets||[]),s.home,...targets.map((_,i)=>targets[(start+i)%targets.length])].slice(0,64);
  for(const p of choices){if(audit.candidates>=64)break;if(!finite(p.x)||!finite(p.z)||Math.hypot(p.x-s.x,p.z-s.z)<1.1*(s.presentationScale||1))continue;audit.candidates++;const desired=Math.atan2(s.x-p.x,s.z-p.z),short=angle(desired-s.yaw),options=[s.yaw+short];if(Math.abs(short)>.1)options.push(s.yaw+short+(short>0?-TAU:TAU));const from={...s,yaw:options[0]},to={...from,x:p.x,z:p.z};if(!clear(from,to,others,sweeps)){audit.straightRejected++;continue;}const turn=options.find(yaw=>canTurn(s,yaw,others,sweeps));if(turn===undefined){audit.turnRejected++;continue;}const motionRoute=s.planSharedTravel?.({from,to});if(s.planSharedTravel&&!motionRoute){audit.motionRejected=(audit.motionRejected||0)+1;continue;}const accepted=motionRoute||p;if(!clear(from,{...to,x:accepted.x,z:accepted.z},others,sweeps))continue;audit.requestedTarget={x:p.x,z:p.z};audit.motionRoute=motionRoute||null;s.turnTo=turn;s.target={x:accepted.x,z:accepted.z};s.blocked=0;audit.reason='source-oriented-sweep-accepted';audit.target={...s.target};transition(s,'turn',s.idleClip);return true;}return false;}
 function update(seconds,{active=true}={}){if(dead||!active||!finite(seconds)||seconds<=0)return;const dt=Math.min(.1,seconds);elapsed+=dt;const sweeps=new Map(),ordered=[...states].sort((a,b)=>a.key.localeCompare(b.key));let moving=ordered.filter(s=>s.phase!=='idle').length,planned=false;
  for(const s of ordered){const others=[...states.filter(o=>o!==s),...passive];const reset=s.consumeMotionReset?.();if(reset){if(s.phase!=='idle'){wait(s,1,2);moving--;}continue;}if(idleHolds.has(s.key))continue;if(s.phase==='settle'){if(s.motionSettled?.()===true){wait(s);moving--;}continue;}if(s.phase==='idle'){s.wait-=dt;if(s.walkClip&&s.wait<=0&&moving<Math.min(2,maxMoving)&&!planned){planned=true;if(plan(s,others,sweeps))moving++;else wait(s,2,4);}continue;}
   if(s.phase==='turn'){if(s.canTurn&&s.canTurn()!==true)continue;const d=s.turnTo-s.yaw,next={...s,yaw:s.yaw+Math.sign(d)*Math.min(Math.abs(d),2.5*dt)};if(!clear(s,next,others,sweeps)){wait(s,1,2);moving--;continue;}sweeps.set(s.key,sweptSourceFootprint(s,next));s.yaw=next.yaw;if(Math.abs(s.turnTo-s.yaw)<1e-7)transition(s,'walk',s.walkClip);continue;}
   if(s.canAdvance&&s.canAdvance()!==true)continue;
   const d=Math.hypot(s.target.x-s.x,s.target.z-s.z),step=Math.min(d,s.speed*dt,s.getAdvanceBudget?s.getAdvanceBudget(dt):Infinity),next={...s,x:s.x+(s.target.x-s.x)*step/Math.max(1e-9,d),z:s.z+(s.target.z-s.z)*step/Math.max(1e-9,d)};
   if(!clear(s,next,others,sweeps)){s.blocked=(s.blocked||0)+dt;if(s.blocked>.8){s.cancelSharedTravel?.('source-sweep-blocked');wait(s,1,2);moving--;}continue;}
   sweeps.set(s.key,sweptSourceFootprint(s,next));s.x=next.x;s.z=next.z;s.blocked=0;if(step>=d-1e-7){if(s.motionSettled)transition(s,'settle',s.idleClip);else{wait(s);moving--;}}
  }
 }
 function acquireIdleHold(key){
  const state=states.find(s=>s.key===key);
  const settled=()=>state?.phase==='idle'&&(!state.motionSettled||state.motionSettled()===true);
  if(dead||!state||idleHolds.has(key)||!settled())return null;
  const token={};idleHolds.set(key,token);let released=false;
  const valid=()=>!released&&!dead&&idleHolds.get(key)===token&&states.includes(state)&&settled();
  return {valid,release(){if(released)return;released=true;if(idleHolds.get(key)===token)idleHolds.delete(key);}};
 }
 return {update,acquireIdleHold,getStates:()=>states,getDiagnostics:()=>({elapsed,moving:states.filter(s=>s.phase!=='idle').length,actors:states.map(({key,x,z,yaw,phase,wait,radius,footprint,sourceFloor,presentationScale,audit,transitions})=>({key,x,z,yaw,phase,wait,radius,footprint,sourceFloor,presentationScale,audit,transitions}))}),dispose(){dead=true;idleHolds.clear();states.length=0;}};
}
