import * as THREE from 'three';
import {createStandingPairPlayer} from './assets/cantina-owned-interactions/player.js';

const SUPPORTED={AHSOKATANO:'ahsoka',VADER:'vader'},flags=['loaned','borrowed','preview','temporary','npc','isNpc'],finite=Number.isFinite;
const key=entry=>entry.account.allyCode+':'+entry.id;
const union=(a,b)=>({min:a.min.map((v,i)=>Math.min(v,b.min[i])),max:a.max.map((v,i)=>Math.max(v,b.max[i]))});
const hash=text=>{let value=2166136261;for(const c of text)value=Math.imul(value^c.charCodeAt(0),16777619);return value>>>0;};

/** Complete held native roster membership, never a portrait or shard balance.
 * The immutable UnitDef catalogue supplies character type when the native
 * roster projection omits it; a conflicting explicit type is rejected. */
export function confirmedSocialOwnership(entry,input,catalogue){
 const account=entry?.account,definition=entry?.definition;if(!SUPPORTED[definition]||entry.modelKey!==SUPPORTED[definition]||account?.rosterConfirmed!==true||!account.ownedDefinitions?.includes(definition)||!/^\d{9}$/.test(account.allyCode)||input?.ready!==true||!input.scope?.accounts?.includes(account.allyCode)||catalogue?.units?.[definition]?.type!==1)return null;
 const frames=input.frames?.filter(f=>f?.source==='confirmed-snapshot'&&f.confirmed===true&&f.profile?.allyCode===account.allyCode);if(frames?.length!==1)return null;const p=frames[0].profile;
 if(typeof p.snapshotRevision!=='string'||!p.snapshotRevision||!finite(p.syncedAt)||p.syncedAt<=0||!Array.isArray(p.roster)||p.rosterCount!==p.roster.length||['preview','isOpponent','rosterPartial'].some(k=>p[k]===true))return null;
 const rows=p.roster.filter(u=>(u?.definition||u?.definitionId)===definition);if(rows.length!==1)return null;const unit=rows[0];
 if(typeof unit.instanceId!=='string'||!unit.instanceId||unit.instanceId==='0'||unit.instanceId.length>256||unit.type!==undefined&&unit.type!==1||unit.owned===false||unit.isOwned===false||flags.some(k=>unit[k]===true)||p.roster.filter(u=>u?.instanceId===unit.instanceId).length!==1)return null;
 return {source:'confirmed-snapshot',confirmed:true,accountKey:account.allyCode,revision:p.snapshotRevision,instanceId:unit.instanceId,definition,type:1};
}
export function selectOwnedStandingPair(entries,input,catalogue){const candidates=entries.filter(e=>confirmedSocialOwnership(e,input,catalogue));return ['AHSOKATANO','VADER'].map(d=>candidates.find(e=>e.definition===d)).filter(Boolean);}

function sourcePose(actor,bounds,x,z,y,yaw){const footprint={minX:bounds.min[0]-.05,maxX:bounds.max[0]+.05,minZ:bounds.min[2]-.05,maxZ:bounds.max[2]+.05};return {id:actor.id,x,z,y,yaw,height:bounds.max[1]-Math.min(0,bounds.min[1]),radius:Math.max(...[footprint.minX,footprint.maxX].flatMap(x=>[footprint.minZ,footprint.maxZ].map(z=>Math.hypot(x,z)))),footprint,sourceFloor:'912'};}
function visiblePose(camera,pose,height){const p=new THREE.Vector3(pose.x,pose.y+height*.6,pose.z).project(camera);return p.z>-1&&p.z<1&&p.x>-.55&&p.x<.9&&p.y>-.7&&p.y<.7;}

/** Authored pair/cooldown policy over original native role frames. No timer,
 * mixer, account request or native social/contact parity is introduced. */
function unavailableSocial(reason) {
 return {ready:false,reason,rows:[],sync(){return false;},pause(){},update(){return false;},
  getState:()=>({ready:false,reason}),measure:()=>[],dispose(){}};
}

export async function createOwnedSocialRuntime({provider,entries,input,catalogue,placement,actorRoot,camera,generation,isCurrent,signal,onReleased=()=>{},playerFactory=createStandingPairPlayer}={}){
 const selected=selectOwnedStandingPair(entries,input(),catalogue);if(selected.length!==2)return unavailableSocial('compatible-confirmed-owned-pair-unavailable');
 if(!actorRoot?.isObject3D||!camera?.isCamera||typeof placement?.reserveSourceActors!=='function'||!Number.isSafeInteger(generation)||typeof isCurrent!=='function')throw TypeError('Source stage, safe reservations and current scene generation required');actorRoot.updateWorldMatrix(true,false);if(actorRoot.matrixWorld.elements.some((v,i)=>Math.abs(v-new THREE.Matrix4().elements[i])>1e-9))throw Error('Social source-unit host must retain its explicit identity world frame');
 const actors=[],rows=[],gates=[],idleLeases=[];let dead=false,paused=false,reservation=null,player=null,cycles=0,elapsed=0,cooldown=2+(hash(selected.map(key).join('|'))%2000)/1000,lastReason=null,lastFailure=null,reduced=false;
 const current=(entry,proof)=>{const now=confirmedSocialOwnership(entry,input(),catalogue);return !dead&&!signal?.aborted&&isCurrent(generation)===true&&now?.instanceId===proof.instanceId;};
 function releaseIdle(){for(const lease of idleLeases.splice(0).reverse())try{lease.release();}catch{}}
 function cancel(reason){lastReason=reason;try{player?.cancel(reason);}finally{releaseIdle();}}
 function dispose(reason='dispose'){if(dead)return;cancel(reason);dead=true;signal?.removeEventListener('abort',abort);try{player?.dispose();}finally{for(const actor of actors)actor.release();reservation?.release();onReleased(rows.map(row=>key(row.entry)),reason);}}
 const abort=()=>dispose('scene-abort');
 function valid(){return !dead&&!signal?.aborted&&isCurrent(generation)===true&&reservation?.valid()===true&&actors.every((a,i)=>a.valid()&&current(selected[i],a.ownership));}
 function updateHeads(){for(const row of rows){if(!row.socialActor.valid())continue;row.anchor.updateWorldMatrix(true,true);row.head.position.fromArray(row.socialActor.headAnchor()).applyMatrix4(row.anchor.matrixWorld.clone().invert());row.head.updateMatrixWorld(true);}}
 function holdIdle(dt){if(!idleLeases.length){for(const actor of actors){const target=provider.library.target(actor.modelKey),owner=Symbol('native-role-idle'),lease=actor.adapter.acquire({owner,identity:target.receipt,restoreRequired:true});idleLeases.push({...lease,owner,target,world:actor.root.matrixWorld.toArray()});}}
  idleLeases.forEach((lease,i)=>{const id=actors[i].capability.role==='left'?'912':'913',duration=lease.target.clips.get(id).row.duration,time=reduced?0:elapsed%duration;if(!lease.valid()){lastFailure={actor:actors[i].id,actorValid:actors[i].valid(),current:current(selected[i],actors[i].ownership),gateHeld:Boolean(gates[i].token),worldBefore:lease.world,worldNow:actors[i].root.matrixWorld.toArray()};throw Error('Native role idle lease became invalid');}lease.apply(lease.target.frame(id,time),{owner:lease.owner,sourceOnly:true,phase:'idle'});});
 }
 try{
  for(const entry of selected){const proof=confirmedSocialOwnership(entry,input(),catalogue),state={token:null,restores:0,releases:0};gates.push(state);const motionAuthority={acquire(){if(state.token||dead)throw Error('Standing rig has another pose owner');const token=Symbol('standing-rig-owner');state.token=token;let done=false;return {exclusive:true,mixersPaused:true,valid:()=>!done&&state.token===token&&current(entry,proof),restore(){state.restores++;},release(){if(done)return;done=true;state.releases++;if(state.token===token)state.token=null;}};}};
   actors.push(await provider.acquire({id:key(entry),definition:entry.definition,modelKey:entry.modelKey,ownership:proof},{signal,generation,isCurrent:()=>current(entry,proof),stageBasis:{verified:true,id:'modern-original-scale-one-native-units',sourceRef:'Original Modern room scale-one positive mounting frame, one source Z reflection already inside room; source-compatible RH actor basis',nativeToStageMatrix:new THREE.Matrix4().toArray()},placement:new THREE.Matrix4(),motionAuthority}));
  }
  const bounds=actors.map(a=>union(a.capability.sweptBounds,a.measure().total)),floor=placement.sourceGeometry().floors.find(f=>f.id==='912');if(!floor)throw Error('Original main floor unavailable');
  const centers=[{x:-1.45,z:.75},{x:-1.45,z:-.75},{x:-1.6,z:2.5},{x:-4.9,z:2.7}];for(let i=1;i<=512;i++)centers.push({x:-6+8*((i*.618033988749895)%1),z:-6+12*((i*.414213562373095)%1)});
  search:for(const center of centers)for(const gap of [1.35,1.6,1.9,2.2])for(const angle of [0,Math.PI/4,-Math.PI/4,Math.PI/2]){const dx=Math.sin(angle)*gap/2,dz=Math.cos(angle)*gap/2,poses=actors.map((a,i)=>sourcePose(a,bounds[i],center.x+(i?-dx:dx),center.z+(i?-dz:dz),floor.y,angle+(i?Math.PI:0)));if(!poses.every((p,i)=>visiblePose(camera,p,bounds[i].max[1])))continue;reservation=placement.reserveSourceActors(poses);if(reservation)break search;}
  if(!reservation)throw Error('No visible complete-source pair clearance');
  for(let i=0;i<actors.length;i++){const actor=actors[i],entry=selected[i],spot=reservation.poses[i],q=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),spot.yaw);actor.root.matrix.compose(new THREE.Vector3(spot.x,spot.y,spot.z),q,new THREE.Vector3(1,1,1));actor.root.matrix.decompose(actor.root.position,actor.root.quaternion,actor.root.scale);actor.root.matrixWorldNeedsUpdate=true;actorRoot.add(actor.root);actor.root.updateMatrixWorld(true);const head=new THREE.Object3D();actor.root.add(head);actor.root.userData={allyCode:entry.account.allyCode,actorId:entry.id,definition:entry.definition,modelKey:entry.modelKey,modelSha256:actor.modelSha256,modelMissing:false,role:entry.role,nativeScale:{outerScale:1,roomScale:1,nativeWorldScale:1,sourceRef:'Original exact weighted social actor conversion once, inside source scale-one stage'},motionSource:'original-native-standing-role',sourceFloor:spot.sourceFloor,sourceFloorY:spot.y,radius:spot.radius,height:spot.height,footprint:spot.footprint,anatomicalSoleLocal:null,soleDatumOffset:0};rows.push({anchor:actor.root,head,lease:actor,entry,spot,motion:null,socialActor:actor,travelling:false});}
  player=playerFactory(provider.library,{eligible:a=>valid()&&actors.includes(a),reserve(footprints){if(!valid()||footprints.some((f,i)=>f.actorId!==actors[i].id||f.modelSha256!==actors[i].modelSha256))return null;let held=true;return {fullFootprintReserved:true,valid:()=>held&&valid(),release(){held=false;}};}});
  signal?.addEventListener('abort',abort,{once:true});if(!valid())throw Error('Standing ownership or reservation changed');holdIdle(0);updateHeads();
  return {ready:true,rows,sync(){if(!valid())dispose('ownership-or-clearance-change');},pause(reason='hidden-or-modal'){if(dead||paused)return;paused=true;cancel(reason);cooldown=2;updateHeads();},
   update(dt,{active=true,reducedMotion=false}={}){if(dead)return false;if(!valid()){dispose('ownership-or-clearance-change');return false;}if(!active){if(!paused)this.pause();return false;}paused=false;if(!finite(dt)||dt<0)throw TypeError('Finite nonnegative social timestep required');dt=Math.min(.1,dt);elapsed+=dt;if(reduced!==Boolean(reducedMotion)){reduced=Boolean(reducedMotion);cancel('reduced-motion-change');cooldown=2;}try{if(reduced){holdIdle(0);}else if(player.state){if(!player.update(dt)){cycles++;cooldown=5+(hash(selected.map(key).join('|')+cycles)%3000)/1000;holdIdle(0);}}else{cooldown-=dt;if(cooldown<=0){releaseIdle();player.begin(actors,{signal,outerScales:actors.map(a=>a.outerScale)});}else holdIdle(dt);}updateHeads();return true;}catch(error){dispose('native-frame-or-owner-failure');throw error;}},
   getState:()=>({ready:!dead,paused,reducedMotion:reduced,elapsed,cooldown,cycles,phase:player?.state?.phase||(paused?'restored-own-idle':'native-role-idle'),time:player?.state?.time??null,reservation:reservation?.valid()||false,lastReason,lastFailure,actors:actors.map((a,i)=>({key:key(selected[i]),definition:a.definition,modelSha256:a.modelSha256,currentFrame:a.currentFrame,worldMatrix:a.root.matrix.toArray(),sourceBounds:bounds[i],gateHeld:Boolean(gates[i].token),restores:gates[i].restores,releases:gates[i].releases}))}),
   measure:()=>dead?[]:actors.map(a=>({id:a.id,definition:a.definition,head:a.headAnchor(),...a.measure(),worldBounds:a.sweptWorldBounds(),sourceFootRanges:a.capability.soleRanges})),dispose};
 }catch(error){dispose('admission-failed');return unavailableSocial(error.code||error.message||'Native standing pair unavailable');}
}
