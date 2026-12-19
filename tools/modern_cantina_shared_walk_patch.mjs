// Exact, reviewable changes exercised IN MEMORY against the read-only snapshot.
// Not a production source rewriter. Parent applies these few hooks itself.
import {createHash} from 'node:crypto';
export const PARENT_WANDER_SHA='3244eeb2cc1b7b8af6d95c1cbc0763038026d90118cf97967cafa0b5dcf5bd6f';
const hash=b=>createHash('sha256').update(b).digest('hex');
const replace=(s,a,b)=>{if(s.split(a).length!==2)throw Error('Parent hook moved/ambiguous: '+a.slice(0,70));return s.replace(a,b);};
export function patchWander(bytes){if(hash(bytes)!==PARENT_WANDER_SHA)throw Error('Parent wander snapshot changed; review hooks again');let s=bytes.toString();
 s=replace(s,'s.turnTo=turn;s.target={x:p.x,z:p.z};',`const motionRoute=s.planSharedTravel?.({from,to});if(s.planSharedTravel&&!motionRoute){audit.motionRejected=(audit.motionRejected||0)+1;continue;}const accepted=motionRoute||p;if(!clear(from,{...to,x:accepted.x,z:accepted.z},others,sweeps))continue;audit.requestedTarget={x:p.x,z:p.z};audit.motionRoute=motionRoute||null;s.turnTo=turn;s.target={x:accepted.x,z:accepted.z};`);
 s=replace(s,"for(const s of ordered){const others=[...states.filter(o=>o!==s),...passive];if(s.phase==='idle')",`for(const s of ordered){const others=[...states.filter(o=>o!==s),...passive];const reset=s.consumeMotionReset?.();if(reset){if(s.phase!=='idle'){wait(s,1,2);moving--;}continue;}if(s.phase==='settle'){if(s.motionSettled?.()===true){wait(s);moving--;}continue;}if(s.phase==='idle')`);
 s=replace(s,'step=Math.min(d,s.speed*dt)',`step=Math.min(d,s.speed*dt,s.getAdvanceBudget?s.getAdvanceBudget(dt):Infinity)`);
 s=replace(s,"if(s.blocked>.8){wait(s,1,2);moving--;}","if(s.blocked>.8){s.cancelSharedTravel?.('source-sweep-blocked');wait(s,1,2);moving--;}");
 s=replace(s,"if(step>=d-1e-7){wait(s);moving--;}","if(step>=d-1e-7){if(s.motionSettled)transition(s,'settle',s.idleClip);else{wait(s);moving--;}}");
 return s;
}
export function patchPopulation(bytes){let s=bytes.toString();s=replace(s,"motionSource:'original-run-mandalorian'","motionSource:special.motionSource||'original-run-mandalorian'");s=replace(s,"sourceCapability:'original-run-mandalorian'","sourceCapability:special.sourceCapability||'original-run-mandalorian'");return s;}
