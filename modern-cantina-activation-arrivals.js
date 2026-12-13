import * as THREE from 'three';
import {prepareModernMandalorian} from './modern-cantina-motion.js';
import {sourceFootprint,sweptSourceFootprint} from './modern-source-footprint.js';
import {MANDALORIAN_LOCOMOTION as native} from './assets/cantina/mandalorian-locomotion/player.js';
import {MODERN_BASE_COMMIT} from './assets/cantina-modern-runtime/room.mjs';

export const MODERN_ARRIVAL_ROOM_KEY='modern:'+MODERN_BASE_COMMIT;
export const MODERN_ARRIVAL_GEOMETRY_KEY=MODERN_ARRIVAL_ROOM_KEY+':floor912-door1423-inner-aisle-v1';
const finite=Number.isFinite,abort=()=>new DOMException('Arrival cancelled','AbortError');
export const modernArrivalIdentityKey=e=>JSON.stringify([e.accountId,e.unit.definition,e.unit.instanceId]);
const safeRelease=(lease,reason)=>{try{lease?.release?.(reason);}catch{/* Other owned resources still need release. */}};

/** An explicitly authored INSIDE-door aisle, not a native spawn/door controller.
 * Door local +Z transformed through the original room basis points inward.
 * Every complete body/weapon/idle/run/bridge sweep still needs shared admission. */
export function modernArrivalCandidates({room,placement,footprint,radius,height}){
 const markers=room.getMarkers(),door=markers.markers.find(m=>m.nodeId==='1423');
 if(markers.doorNodeId!=='1423'||markers.floorNodeId!=='912'||!door?.worldMatrix)return [];
 const matrix=new THREE.Matrix4().fromArray(markers.nativeToRoomMatrix).multiply(new THREE.Matrix4().fromArray(door.worldMatrix));
 const origin=new THREE.Vector3().setFromMatrixPosition(matrix),inward=new THREE.Vector3(0,0,1).transformDirection(matrix),side=new THREE.Vector3(1,0,0).transformDirection(matrix);
 if(Math.abs(inward.y)>.001||Math.abs(side.y)>.001)return [];
 const floor=placement.sourceGeometry().floors.find(f=>f.id==='912');if(!floor)return [];
 const choices=[];
 // The original closed door/frame and stacked crates block the threshold for
 // the complete held-prop envelope. Start in the first proven INSIDE aisle;
 // this deliberately makes no door traversal/spawn-marker claim.
 for(const lateral of [.45,.3,0,.6,-.3])for(const inset of [4.2,4.5,4.8])for(const distance of [1.5,2,2.6]){
  const entryPoint=origin.clone().addScaledVector(inward,inset).addScaledVector(side,lateral),end=entryPoint.clone().addScaledVector(inward,distance),yaw=Math.atan2(entryPoint.x-end.x,entryPoint.z-end.z),entry={x:entryPoint.x,y:floor.y,z:entryPoint.z,yaw,footprint,radius,height,sourceFloor:'912',verifiedSafe:true},destination={...entry,x:end.x,z:end.z};
  const sweep=sweptSourceFootprint(entry,destination);
  if(placement.sourceSweepClear(sweep.polygon,{...entry,padding:sweep.padding}))choices.push({entry,destination,polygon:sweep.polygon,padding:sweep.padding,distance,doorNodeId:'1423',floorNodeId:'912',authorship:'app-room-geometry'});
 }
 return choices;
}

/** ParentScene hooks for the existing arrival controller. No observer, storage,
 * timer, mixer scheduler, renderer or navigation engine is installed here.
 * Shared synchronous reservation/admission callbacks must not re-enter these
 * hooks. The parent normal actor pool must exclude a claimed exact instance. */
export function createModernCantinaActivationArrivals({room,placement,actorRoot,prepareNativeMotion,sourceReceipt,
 isOwned,hasResident,claimAdmission,reserveMover,roomKey=MODERN_ARRIVAL_ROOM_KEY,geometryEvidenceKey=MODERN_ARRIVAL_GEOMETRY_KEY,
 prepareActor=prepareModernMandalorian,onDiagnostic=()=>{}}={}){
 if(!room?.root?.isObject3D||room.root.userData.nativeRoomVariant!=='modern'||room.root.scale.distanceTo(new THREE.Vector3(1,1,1))>1e-9||room.root.userData.baseCommit!==MODERN_BASE_COMMIT||!actorRoot?.isObject3D||!['reserveSourceActors','sourceSweepClear','sourceGeometry'].every(k=>typeof placement?.[k]==='function')||![prepareNativeMotion,isOwned,hasResident,claimAdmission,reserveMover,prepareActor].every(f=>typeof f==='function'))throw TypeError('Exact Modern room, shared placement/admission/mover hooks and verified motion preparation required');
 room.root.updateMatrixWorld(true);actorRoot.updateWorldMatrix(true,false);
 if(actorRoot.matrixWorld.clone().invert().multiply(room.root.matrixWorld).elements.some((v,i)=>Math.abs(v-(i%5===0?1:0))>1e-9))throw TypeError('Arrival actorRoot must share the unchanged Modern mounting frame');
 const mountingFrame=room.root.matrixWorld.clone();
 const sameFrame=()=>{room.root.updateWorldMatrix(true,false);actorRoot.updateWorldMatrix(true,false);return [room.root.matrixWorld,actorRoot.matrixWorld].every(m=>m.elements.every((v,i)=>Math.abs(v-mountingFrame.elements[i])<1e-9));};
 const records=new Map();let dead=false,lastReason=null;
 const diagnostic=(record,phase,reason=null)=>{lastReason=reason;record&&(record.phase=phase);try{onDiagnostic({key:record?.key||null,phase,reason});}catch{}};
 const contextOK=(event,context)=>{try{return !dead&&sameFrame()&&event.schema==='cantina-arrival-evidence/v1'&&context?.privateAllowed===true&&context.roomKey===roomKey&&context.geometryEvidenceKey===geometryEvidenceKey&&event.sourceGeneration===context.sourceGeneration&&event.presentationSessionId===context.presentationSessionId&&event.scopeKey===context.scopeKey&&context.scopeKey==='account-owned-roster/full/v1'&&context.accountIds?.includes(event.accountId)&&isOwned(event,context)===true;}catch{return false;}};
 const exact=e=>/^\d{9}$/.test(e?.accountId||'')&&e.unit?.accountId===e.accountId&&e.unit.definition===native.definition&&e.unit.modelKey===native.modelKey&&typeof e.unit.instanceId==='string'&&e.unit.instanceId!==''&&e.unit.instanceId!=='0'&&Number.isInteger(e.unit.stars)&&e.unit.stars>0&&e.unit.stars<=7;
 const releaseDynamic=r=>{if(!r.dynamicReleased&&!r.mounting){r.dynamicReleased=true;r.dynamic.release();}};
 function cleanup(r,reason='released'){
  if(r.disposed)return;r.disposed=true;r.paused=true;r.anchor?.removeFromParent();r.signal?.removeEventListener('abort',r.onAbort);safeRelease(r.occupied,reason);safeRelease(r.mover,reason);safeRelease(r.admitted,reason);safeRelease(r.admission,reason);releaseDynamic(r);if(records.get(r.event.eventKey)===r)records.delete(r.event.eventKey);diagnostic(r,'released',reason);
 }
 const valid=r=>!r.disposed&&!r.signal.aborted&&contextOK(r.event,r.context)&&r.admission?.valid()===true&&r.occupied?.valid()===true&&(r.retained||!r.mover||r.mover.valid()===true);
 function step(r,dt){if(!finite(dt)||dt<0||dt>.25)throw TypeError('Bounded arrival tick required');if(r.paused||r.reduced)return;r.clock+=dt;r.motion.sample(r.clock);r.updates++;r.anchor.updateMatrixWorld(true);}
 function checked(r,reservation){return reservation===r.reservation&&valid(r);}
 function retainDestination(r){
  if(r.retained)return valid(r);if(!valid(r))return false;
  // Both calls are the existing synchronous placement owner: no await, events,
  // callbacks or rendering can observe the replacement gap. Roll back on fail.
  const old=r.occupied;r.occupied=null;old.release();const next=placement.reserveSourceActors([r.plan.destination]);
  if(!next){r.occupied=placement.reserveSourceActors([{...r.plan.entry,reservedPolygon:r.plan.polygon}]);return false;}
  r.occupied=next;r.retained=true;safeRelease(r.mover,'arrival-settled');r.mover=null;return true;
 }
 const scene={
  hasResident(event){return hasResident(event)===true;},
  async resolveCapability(event,{signal,context}){
   if(!exact(event)||!contextOK(event,context)||signal.aborted)return {available:false,reason:'exact-confirmed-owned-Mandalorian-unavailable'};
   if(records.has(event.eventKey))cleanup(records.get(event.eventKey),'capability-replaced');
   const entry={definition:event.unit.definition,modelKey:event.unit.modelKey,id:event.unit.instanceId,role:'confirmed-arrival',account:{allyCode:event.accountId,rosterConfirmed:true,ownedDefinitions:[event.unit.definition]}};
   const dynamic=await prepareActor({entry,prepareNativeMotion,sourceReceipt,roomMatrix:room.root.matrixWorld.toArray()});
   if(!dynamic)return {available:false,reason:'verified-native-run-unavailable'};
   if(dead||signal.aborted||!contextOK(event,context)){dynamic.release();throw abort();}
   if(dynamic.definition!==native.definition||dynamic.modelSha256!==native.model.sha256||dynamic.contract?.metadata?.modelSha256!==native.model.sha256||dynamic.contract?.metadata?.nativeActorScale!==1||dynamic.contract?.metadata?.roomScale!==1||!['minX','maxX','minZ','maxZ'].every(k=>finite(dynamic.footprint?.[k]))){dynamic.release();throw Error('Exact restored-skin original source-unit Mandalorian required');}
   const cap={available:true,definition:native.definition,modelKey:native.modelKey,modelSha256:native.model.sha256,avatarSha256:native.source.avatarSha256,evidenceKey:native.model.sha256+':'+native.clips.native_run.sha256,originalRigVerified:true,idleVerified:true,moveVerified:true,moveKind:'run'};
   const r={key:modernArrivalIdentityKey(event),event,context,signal,dynamic,cap,clock:0,updates:0,phase:'prepared',disposed:false,dynamicReleased:false,mounting:false,retained:false,paused:false,reduced:context.reducedMotion===true};r.onAbort=()=>cleanup(r,'signal-abort');signal.addEventListener('abort',r.onAbort,{once:true});records.set(event.eventKey,r);diagnostic(r,'prepared');return cap;
  },
  async reserveArrival({event,capability,context,mode,signal}){
   const r=records.get(event.eventKey);if(!r||r.cap!==capability||signal.aborted||!contextOK(event,context))return null;
   r.admission=claimAdmission({event,identityKey:r.key,signal});if(!r.admission||!['valid','adopt','release'].every(k=>typeof r.admission[k]==='function')||!r.admission.valid()){cleanup(r,'normal-pool-admission-unavailable');return null;}
   if(mode==='arrival'){r.mover=reserveMover({event,identityKey:r.key,signal});if(!r.mover||!['valid','release'].every(k=>typeof r.mover[k]==='function')||!r.mover.valid()){cleanup(r,'shared-mover-budget');return null;}}
   for(const plan of modernArrivalCandidates({room,placement,...r.dynamic})){const pose=mode==='static-idle'?plan.destination:{...plan.entry,reservedPolygon:plan.polygon},occupied=placement.reserveSourceActors([pose]);if(occupied){r.plan=plan;r.occupied=occupied;break;}}
   if(!r.occupied){cleanup(r,'no-source-clear-inner-door-aisle');return null;}
   const reservation={fullSweepReserved:true,geometryEvidenceKey,entry:r.plan.entry,destination:r.plan.destination,route:{reachable:true,authorship:'app-room-geometry',points:[r.plan.entry,r.plan.destination],doorNodeId:'1423',floorNodeId:'912',distance:r.plan.distance,polygon:r.plan.polygon},valid:()=>valid(r),releaseAll:reason=>cleanup(r,reason)};r.reservation=reservation;diagnostic(r,'reserved');return reservation;
  },
  async loadActor({event,capability,context,signal}){
   const r=records.get(event.eventKey);if(!r||r.cap!==capability||!valid(r))throw Error('Current exclusive arrival reservation required');
   const stand=new THREE.Group(),start=r.reduced?r.plan.destination:r.plan.entry;stand.name='modern-confirmed-arrival:'+r.key;stand.position.set(start.x,start.y,start.z);stand.rotation.y=start.yaw;r.anchor=stand;r.mounting=true;
   try{const binding=await r.dynamic.mount(stand,0,start.y);r.motion=binding.motion;r.head=binding.head;r.binding=binding;
    if(!valid(r)||signal.aborted||!contextOK(event,context))throw abort();
    stand.userData={allyCode:event.accountId,actorId:event.unit.instanceId,definition:event.unit.definition,instanceId:event.unit.instanceId,modelKey:native.modelKey,modelSha256:native.model.sha256,avatarSha256:native.source.avatarSha256,role:'confirmed-arrival',sourceFloor:'912',sourceFloorY:start.y,nativeScale:r.dynamic.contract.metadata,motionSource:'original-run-mandalorian'};
   }catch(error){cleanup(r,'actor-load-failed');throw error;}finally{r.mounting=false;if(r.disposed)releaseDynamic(r);}
   let owned=false;
   const session={exclusive:true,evidenceKey:capability.evidenceKey,
    startAt({placement:point,mode,reservation}){if(!checked(r,reservation)||!point.verifiedSafe||point!== (r.reduced?r.plan.destination:r.plan.entry))throw Error('Exact reserved start placement required');stand.position.set(point.x,point.y,point.z);stand.rotation.y=point.yaw;r.motion.play(mode==='run'?r.binding.walkClip:r.binding.idleClip);actorRoot.add(stand);stand.updateMatrixWorld(true);diagnostic(r,mode==='run'?'moving':'settling');},
    advance(dt,reservation){if(!checked(r,reservation))return {safe:false,phase:'blocked'};if(r.paused)return {safe:true,phase:'moving'};step(r,dt);if(!r.motion.canAdvance)return {safe:true,phase:'moving'};
     const to=r.plan.destination,d=Math.hypot(to.x-stand.position.x,to.z-stand.position.z),distance=Math.min(d,r.dynamic.contract.toWorldSpeed(.7)*dt),from={...r.plan.entry,x:stand.position.x,z:stand.position.z,yaw:stand.rotation.y},next={...from,x:stand.position.x+(to.x-stand.position.x)*distance/Math.max(d,1e-12),z:stand.position.z+(to.z-stand.position.z)*distance/Math.max(d,1e-12)},sweep=sweptSourceFootprint(from,next);
     if(!placement.sourceSweepClear(sweep.polygon,{...next,padding:sweep.padding})||!valid(r))return {safe:false,phase:'blocked'};stand.position.set(next.x,to.y,next.z);stand.updateMatrixWorld(true);return {safe:true,phase:distance>=d-1e-9?'arrived':'moving'};
    },
    settle(dt,reservation){if(!checked(r,reservation))return {safe:false,phase:'blocked'};if(!r.settling){r.settling=true;r.motion.play(r.binding.idleClip);diagnostic(r,'settling');}step(r,dt);const s=r.motion.motionState;return {safe:true,phase:s.active==='idle'&&!s.pending?'idle':'settling'};},
    pause(value){r.paused=Boolean(value);},restore(){r.paused=true;stand.removeFromParent();},release(){cleanup(r,'motion-release');}};
   r.session=session;
   return r.actor={identity:{...event.unit,accountId:event.accountId,modelSha256:native.model.sha256,avatarSha256:native.source.avatarSha256},acquireMotion({capability:cap,signal:s}){if(owned||cap!==capability||s!==signal||!valid(r))throw Error('Single exclusive source pose lease required');owned=true;return session;},disposeOwned:reason=>cleanup(r,reason)};
  },
  adoptResident({event,actor,session,lease,isCurrent}){
   const r=records.get(event.eventKey);if(!r||r.actor!==actor||r.session!==session||r.reservation!==lease||!isCurrent()||!valid(r)||!retainDestination(r))throw Error('Atomic current destination admission required');
   // A parent that iterates its pool after controller.update may see the newly
   // admitted row in that SAME turn. Do not tick its sole pose updater twice.
   r.firstResidentUpdate=true;
   const row={identity:{...r.actor.identity},anchor:r.anchor,head:r.head,spot:{...r.plan.destination},source:'confirmed-owned-activation-arrival',motionSource:'original-home-idle',update(dt,{visible=true,reducedMotion=false}={}){if(r.phase!=='resident'||r.disposed)return;if(!valid(r)){cleanup(r,'resident-authority-lost');return;}r.paused=!visible;r.reduced=Boolean(reducedMotion);if(r.firstResidentUpdate){r.firstResidentUpdate=false;return;}step(r,dt);},release:reason=>cleanup(r,reason)};
   const admitted=r.admission.adopt({row,isCurrent});if(!admitted||typeof admitted.then==='function'||typeof admitted.release!=='function'||!isCurrent()){safeRelease(admitted,'stale-adoption');cleanup(r,'admission-rejected');throw Error('Synchronous parent-owned resident handoff required');}r.admitted=admitted;r.row=row;diagnostic(r,'resident');return {release:reason=>cleanup(r,reason)};
  },
 };
 return {scene,roomKey,geometryEvidenceKey,getActors:()=>[...records.values()].filter(r=>r.anchor).map(r=>({key:r.key,anchor:r.anchor,head:r.head,phase:r.phase,motion:r.motion?.motionState,identity:r.actor?.identity,updates:r.updates,resident:r.row||null,route:r.plan})),diagnostics:()=>({lastReason,prepared:records.size,actors:[...records.values()].map(r=>({key:r.key,phase:r.phase,retained:r.retained,valid:r.occupied?valid(r):false,updates:r.updates,position:r.anchor?.position.toArray()||null,motion:r.motion?.motionState||null,modelSha256:r.dynamic.modelSha256,outerScale:r.dynamic.contract.outerScale,route:r.plan||null}))}),dispose(){if(dead)return;dead=true;for(const r of [...records.values()])cleanup(r,'adapter-dispose');}};
}
