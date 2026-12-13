// Parent scene owns geometry/nav, exact assets, motion and persistence. No
// renderer, mixer, timer, RAF, fetch, global actor limit or account API here.
const assert=(v,m)=>{if(!v)throw Error(m);};
const methods=(v,names)=>v&&names.every(n=>typeof v[n]==='function');
const identityFields=['accountId','definition','instanceId','modelKey','modelSha256','avatarSha256'];
export function createActivationArrivals({scene,onStatus=()=>{},maxActive=1,maxPending=64,maxDelta=.1,maxTravelSeconds=120}={}) {
  assert(methods(scene,['resolveCapability','reserveArrival','loadActor','adoptResident','hasResident']),'Typed parent scene hooks required');
  assert(Number.isInteger(maxPending)&&maxPending>0,'Positive pending capacity required');
  assert(Number.isInteger(maxActive)&&maxActive>0&&Number.isFinite(maxDelta)&&maxDelta>0&&maxDelta<=.25&&Number.isFinite(maxTravelSeconds)&&maxTravelSeconds>0,'Bounded active/tick/time limits required');
  maxActive=Math.min(2,maxActive);const entries=new Map(),active=new Map(),residents=new Map(),seen=new Set(),seenUnits=new Set();let context=null,epoch=0,disposed=false,resetting=false;
  const unitKey=event=>JSON.stringify([event.accountId,event.unit.definition,event.unit.instanceId]);
  const emit=message=>{try{onStatus(message);}catch{/* Telemetry cannot interrupt cleanup or ownership transfer. */}};
  const status=(e,state,reason)=>{e.state=state;e.reason=reason;emit({eventKey:e.event.eventKey,state,reason});};
  const current=e=>!disposed&&context?.privateAllowed===true&&e.epoch===epoch&&!e.abort.signal.aborted&&context.accountIds.includes(e.event.accountId);
  function cleanup(resources,reason){const errors=[];if(resources.session){try{resources.session.restore(reason);}catch(e){errors.push(e);}try{resources.session.release();}catch(e){errors.push(e);}}if(resources.actor)try{resources.actor.disposeOwned(reason);}catch(e){errors.push(e);}if(resources.lease)try{resources.lease.releaseAll(reason);}catch(e){errors.push(e);}if(errors.length)emit({state:'cleanup-error',reason,errors:errors.map(String)});}
  function take(e){const r=e.resources;e.resources={};return r;}
  function cancelEntry(e,reason){e.abort.abort(reason);cleanup(take(e),reason);active.delete(e.event.eventKey);entries.delete(e.event.eventKey);status(e,'cancelled',reason);}
  function reset(reason){resetting=true;epoch++;try{for(const e of [...entries.values()])cancelEntry(e,reason);for(const r of residents.values())try{r.release(reason);}catch(error){emit({state:'cleanup-error',reason,errors:[String(error)]});}residents.clear();}finally{resetting=false;}}
  const identity=(event,cap)=>({...event.unit,accountId:event.accountId,modelSha256:cap.modelSha256,avatarSha256:cap.avatarSha256});
  function validateCapability(e,cap){assert(cap&&cap.definition===e.event.unit.definition&&cap.modelKey===e.event.unit.modelKey,'Exact definition/model capability required; no portrait proxy');assert(cap.originalRigVerified===true&&cap.idleVerified===true&&typeof cap.modelSha256==='string'&&typeof cap.avatarSha256==='string'&&typeof cap.evidenceKey==='string','Verified original rig/idle/source identity required');if(!context.reducedMotion)assert(cap.moveVerified===true&&['walk','run'].includes(cap.moveKind),'Verified native move unavailable');}
  async function start(e){
    active.set(e.event.eventKey,e);status(e,'resolving');
    try{
      const cap=await scene.resolveCapability(e.event,{signal:e.abort.signal,context});if(!current(e))return;
      if(!cap||cap.available===false||(!context.reducedMotion&&cap.moveVerified!==true)){active.delete(e.event.eventKey);status(e,'unavailable',cap?.reason||'verified-native-motion-unavailable');return;}
      validateCapability(e,cap);e.cap=cap;
      if(scene.hasResident(e.event)){cancelEntry(e,'already-admitted-by-parent');return;}
      const lease=await scene.reserveArrival({event:e.event,capability:cap,context,mode:context.reducedMotion?'static-idle':'arrival',signal:e.abort.signal});
      if(!current(e)){lease?.releaseAll?.('stale-reservation');return;}
      if(!lease){active.delete(e.event.eventKey);status(e,'waiting-route','no-safe-entry-route-destination');return;}
      e.resources.lease=lease;assert(methods(lease,['valid','releaseAll'])&&lease.fullSweepReserved===true&&lease.geometryEvidenceKey===context.geometryEvidenceKey,'Real floor/furniture/occupancy swept reservation required');assert(lease.valid(),'Reservation already invalid');
      if(!context.reducedMotion)assert(lease.entry?.verifiedSafe===true&&lease.route?.reachable===true&&lease.route?.authorship==='app-room-geometry','Verified real entry and app-authored reachable route required');
      assert(lease.destination?.verifiedSafe===true,'Safe assigned destination required');status(e,'loading');
      const actor=await scene.loadActor({event:e.event,capability:cap,context,signal:e.abort.signal});
      if(!current(e)){actor?.disposeOwned?.('stale-load');return;}
      e.resources.actor=actor;assert(methods(actor,['acquireMotion','disposeOwned']),'Owned actor handle required');const wanted=identity(e.event,cap);for(const key of identityFields)assert(actor.identity?.[key]===wanted[key],'Loaded actor identity mismatch: '+key);
      if(scene.hasResident(e.event)){cancelEntry(e,'already-admitted-by-parent');return;}
      const session=actor.acquireMotion({owner:e.owner,capability:cap,signal:e.abort.signal});e.resources.session=session;
      assert(session?.exclusive===true&&session.evidenceKey===cap.evidenceKey&&methods(session,['startAt','advance','settle','pause','restore','release']),'Exclusive verified motion/restore lease required');assert(lease.valid(),'Route lost while loading');
      session.startAt({placement:context.reducedMotion?lease.destination:lease.entry,mode:context.reducedMotion?'idle':cap.moveKind,reservation:lease});session.pause(!context.visible);
      status(e,context.reducedMotion?'settling':'moving');
    }catch(error){if(current(e))cancelEntry(e,String(error.message||error));else cleanup(take(e),'stale-or-aborted');}
  }
  function adopt(e){
    assert(current(e)&&e.resources.lease.valid(),'Stale/invalid arrival at handoff');const resources=take(e);let resident;
    try{resident=scene.adoptResident({...resources,event:e.event,context,signal:e.abort.signal,isCurrent:()=>current(e)});assert(resident&&typeof resident.release==='function'&&typeof resident.then!=='function','Synchronous atomic resident handoff required');}
    catch(error){cleanup(resources,'handoff-failed');throw error;}
    if(!current(e)){resident.release('stale-handoff');return;}
    residents.set(e.event.eventKey,resident);entries.delete(e.event.eventKey);active.delete(e.event.eventKey);status(e,'resident');
  }
  return {
    setContext(next){assert(!disposed,'Controller disposed');assert(next&&Array.isArray(next.accountIds)&&new Set(next.accountIds).size===next.accountIds.length&&['sourceGeneration','presentationSessionId','scopeKey','roomKey','geometryEvidenceKey'].every(k=>typeof next[k]==='string'&&next[k]),'Explicit source/session/account/room context required');const ids=[...next.accountIds].sort(),signature=JSON.stringify([ids,next.sourceGeneration,next.presentationSessionId,next.scopeKey,next.roomKey,next.geometryEvidenceKey,!!next.reducedMotion]);if(context?.signature!==signature||next.privateAllowed!==true)reset(next.privateAllowed?'context-change':'privacy');context={...next,accountIds:ids,signature,visible:next.visible!==false,privateAllowed:next.privateAllowed===true};for(const e of active.values())e.resources.session?.pause(!context.visible);return epoch;},
    get token(){return epoch;},
    enqueue(event,{token}={}){
      assert(!disposed,'Controller disposed');
      if(resetting||!context?.privateAllowed||token!==epoch||event?.schema!=='cantina-arrival-evidence/v1'||event.sourceGeneration!==context.sourceGeneration||event.presentationSessionId!==context.presentationSessionId||event.scopeKey!==context.scopeKey||!context.accountIds.includes(event.accountId))return {accepted:false,reason:'stale-or-out-of-scope'};
      if(typeof event.eventKey!=='string'||!event.unit||event.unit.accountId!==event.accountId||!event.unit.instanceId||!['authoritative-activation','consecutive-complete-owned-addition'].includes(event.proof?.kind))return {accepted:false,reason:'invalid-evidence'};
      if(seen.has(event.eventKey)||seenUnits.has(unitKey(event))||scene.hasResident(event))return {accepted:false,reason:'duplicate-or-existing-actor'};
      if(entries.size>=maxPending)return {accepted:false,reason:'queue-full-root-retains-outbox'};
      seen.add(event.eventKey);seenUnits.add(unitKey(event));
      const e={event:structuredClone(event),epoch,owner:Symbol('activation-arrival'),abort:new AbortController(),resources:{},state:'queued',elapsed:0};entries.set(event.eventKey,e);status(e,'queued');return {accepted:true};
    },
    async pump(){if(disposed||!context?.privateAllowed||!context.visible)return;const jobs=[];for(const e of entries.values()){if(active.size>=maxActive)break;if(e.state!=='queued')continue;jobs.push(start(e));}await Promise.allSettled(jobs);},
    update(seconds){assert(Number.isFinite(seconds)&&seconds>=0,'Nonnegative finite tick required');if(disposed||!context?.privateAllowed||!context.visible)return;const dt=Math.min(seconds,maxDelta);for(const e of [...active.values()]){if(!['moving','settling'].includes(e.state))continue;try{assert(current(e)&&e.resources.lease.valid(),'arrival-authority-or-reservation-lost');e.elapsed+=dt;assert(e.elapsed<=maxTravelSeconds,'bounded-arrival-timeout');const result=e.state==='moving'?e.resources.session.advance(dt,e.resources.lease):e.resources.session.settle(dt,e.resources.lease);assert(result?.safe===true,'Parent move must validate full swept occupancy before applying displacement');if(e.state==='moving'&&result.phase==='arrived')status(e,'settling');else if(e.state==='settling'&&result.phase==='idle')adopt(e);else if(result.phase==='blocked')cancelEntry(e,'route-blocked');}catch(error){cancelEntry(e,String(error.message||error));}}},
    retry(eventKey){const e=entries.get(eventKey);if(e&&['unavailable','waiting-route'].includes(e.state)){status(e,'queued');return true;}return false;},
    cancel(eventKey,reason='caller-cancel'){const e=entries.get(eventKey);if(e){cancelEntry(e,reason);return true;}const r=residents.get(eventKey);if(r){r.release(reason);residents.delete(eventKey);return true;}return false;},
    cancelAll(reason='caller-cancel'){reset(reason);},
    state(){return {token:epoch,pending:[...entries.values()].map(e=>({eventKey:e.event.eventKey,accountId:e.event.accountId,state:e.state,reason:e.reason})),active:active.size,residents:residents.size};},
    dispose(){if(disposed)return;reset('dispose');disposed=true;context=null;},
  };
}
