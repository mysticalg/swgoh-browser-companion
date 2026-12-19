// Isolated deterministic parent adapter. No account data or runtime integration.
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone} from 'three/addons/utils/SkeletonUtils.js';
import {reduceArrivalEvidence} from '/cantina-activation-arrivals/evidence.js';
import {createActivationArrivals} from '/cantina-activation-arrivals/controller.js';
import {MANDALORIAN_LOCOMOTION as native,verifyMandalorian,createMandalorianLocomotion} from '/assets/cantina/mandalorian-locomotion/player.js';
import {prepareRoom,makeRoomPlanner,phaseBounds} from './room-proof.mjs';
const require=(v,m)=>{if(!v)throw Error(m);},json=async p=>(await fetch(p)).json(),bytes=async p=>new Uint8Array(await(await fetch(p)).arrayBuffer());
const asset='/assets/cantina/mandalorian-locomotion/',loader=new GLTFLoader(),parse=b=>loader.parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
const digest=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
const roomBytes=await bytes('/assets/cantina/cantina.glb');require(await digest(roomBytes)==='9cc5d81e374259c91515401bceb1407b7a2fb34bb5febea4d5206ba9e559f422','Pinned original room SHA');const room=prepareRoom((await parse(roomBytes)).scene);
const donor=await json('/assets/cantina/mandalorian-relaxed-walk/donor.json'),units=await json('/assets/roster-room-source-evidence/catalogue.json'),sourceBounds=await json('./motion-bounds.json');
const outer=Math.hypot(...donor.sourceActorRootWorld.slice(0,3))*.72/units.models.mandalorian.exporterNormalizationScale;
const planner=makeRoomPlanner(room,phaseBounds(sourceBounds,['native_run'],outer),{destinationEnvelope:phaseBounds(sourceBounds,['native_run','exit','idle'],outer)}),plan=planner.plan();require(plan&&plan.depth<=3,'Safe real entrance-area route required');
const modelBytes=await bytes(asset+native.model.file);require(await digest(modelBytes)===native.model.sha256,'Exact corrected 0a model SHA');require(sourceBounds.modelSha256===native.model.sha256&&sourceBounds.sourceAvatarSha256===native.source.avatarSha256,'Swept source rig mismatch');for(const k of ['native_run','exit','idle'])require(sourceBounds.clips[k].sha256===native.clips[k].sha256,'Swept source clip mismatch');
const receipt=await verifyMandalorian(modelBytes,{definition:'THEMANDALORIAN',modelKey:'mandalorian',avatarSha256:native.source.avatarSha256}),template=(await parse(modelBytes)).scene,clipBytes={};
for(const [key,row] of Object.entries(native.clips))if(key!=='walk')clipBytes[key]=await bytes(asset+row.file);
const scene3=new T.Scene();scene3.background=new T.Color('#14151c');scene3.add(room.group);scene3.add(new T.HemisphereLight(0xf4e8d4,0x4c3344,2.2));const light=new T.DirectionalLight(0xffe3be,2);light.position.set(-15,10,9);scene3.add(light);
const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(1200,800);renderer.setPixelRatio(1);renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;document.body.append(renderer.domElement);
const camera=new T.PerspectiveCamera(42,1.5,.05,150),middle=plan.start.clone().lerp(plan.end,.5);camera.position.copy(middle).addScaledVector(room.normal,8).addScaledVector(room.tangent,6);camera.position.y=room.floor.floorY+5.8;camera.lookAt(middle.clone().add(new T.Vector3(0,1.65,0)));camera.updateMatrixWorld(true);
// A visible line marks APP-authored safe placement, not native enter AI.
const routeLine=new T.Line(new T.BufferGeometry().setFromPoints(plan.route.points.map(p=>new T.Vector3(...p).add(new T.Vector3(0,.025,0)))),new T.LineBasicMaterial({color:0x5fffc3}));scene3.add(routeLine);
const label=document.querySelector('#label'),logs=[],actors=new Set(),residents=new Set(),leases=new Set();let phase='baseline',admissions=0,disposedActors=0,innerLeases=0;
const evidenceKey=native.model.sha256+':'+native.clips.native_run.sha256+':'+native.clips.idle.sha256;
const geometryKey='fixture-classic-original-triangles/v1';
const record=(s)=>{logs.push(s);};
const hooks={
 hasResident:e=>[...residents].some(a=>a.identity.instanceId===e.unit.instanceId&&a.identity.accountId===e.accountId),
 async resolveCapability(e){return {available:e.unit.definition==='THEMANDALORIAN'&&e.unit.modelKey==='mandalorian',definition:'THEMANDALORIAN',modelKey:'mandalorian',modelSha256:native.model.sha256,avatarSha256:native.source.avatarSha256,evidenceKey,originalRigVerified:true,idleVerified:true,moveVerified:true,moveKind:'run'};},
 async reserveArrival(){
  if(!planner.clear(plan.start,plan.end,plan.yaw)||!planner.clear(plan.end,plan.end,plan.yaw,null,planner.destinationBox))return null;
  const holder={boxes:[...planner.sweptBoxes(plan.start,plan.end,plan.yaw),...planner.sweptBoxes(plan.end,plan.end,plan.yaw,planner.destinationBox)]};planner.occupants.add(holder);let released=false;
  const lease={fullSweepReserved:true,geometryEvidenceKey:geometryKey,entry:plan.entry,route:plan.route,destination:plan.destination,
   valid:()=>!released&&leases.has(lease),holder,
   releaseAll(){if(released)return;released=true;planner.occupants.delete(holder);leases.delete(lease);record('reservation-released');},
   retainDestination(){holder.boxes=planner.sweptBoxes(plan.end,plan.end,plan.yaw,planner.destinationBox);},
  };leases.add(lease);return lease;
 },
 async loadActor({event,capability}){
  const rig=clone(template),stage=new T.Group();stage.scale.setScalar(outer);stage.add(rig);stage.updateMatrixWorld(true);
  const motion=await createMandalorianLocomotion({root:rig,receipt,clipBytes,outerScale:outer});let session=null,closed=false;
  const actor={rig,stage,motion,identity:{...event.unit,modelSha256:capability.modelSha256,avatarSha256:capability.avatarSha256},
   acquireMotion(){require(!session,'Exclusive pose owner');let lease,settling=false,restored=false,inner=null;
    // Sublease is deliberately narrower than the old player's all-action union:
    // this session permits only Run in transit; Run/exit/idle at destination.
    // Those complete phase volumes were sampled/reserved above. No enter bridge.
    const reserve=()=>{require(lease?.valid(),'Native phase has no real swept reservation');innerLeases++;let done=false;inner={release(){if(!done){done=true;innerLeases--;}}};return inner;};
    session={exclusive:true,evidenceKey,
     startAt({placement,mode,reservation}){lease=reservation;stage.position.fromArray(placement.position);stage.rotation.y=placement.yaw;stage.updateMatrixWorld(true);require(motion.setMode(mode==='run'?'run':'idle',{owned:true,eligible:true,reserveClearance:reserve}),'Native motion did not start');scene3.add(stage);actors.add(actor);},
     advance(dt){require(!settling,'No move after settle');const from=stage.position.clone(),delta=plan.end.clone().sub(from),step=Math.min(delta.length(),1.2*outer*dt),to=from.clone().addScaledVector(delta.normalize(),step);if(!planner.clear(from,to,stage.rotation.y,lease.holder))return {safe:false,phase:'blocked'};stage.position.copy(to);motion.update(dt);stage.updateMatrixWorld(true);return {safe:true,phase:stage.position.distanceTo(plan.end)<1e-7?'arrived':'moving'};},
     settle(dt){if(!settling){require(planner.clear(plan.end,plan.end,plan.yaw,lease.holder,planner.destinationBox),'Idle/exit no longer clear');settling=true;motion.setMode('idle',{owned:true,eligible:true,reserveClearance:reserve});}motion.update(dt);stage.updateMatrixWorld(true);return {safe:true,phase:motion.state().active==='idle'?'idle':'settling'};},
     pause:value=>motion.pause(value),restore(){if(restored)return;restored=true;motion.stop('arrival-restore');},release(){motion.dispose();},
    };return session;
   },
   disposeOwned(){if(closed)return;closed=true;motion.dispose();stage.removeFromParent();actors.delete(actor);residents.delete(actor);rig.traverse(n=>{if(n.isSkinnedMesh)n.skeleton.dispose();});disposedActors++;},
  };return actor;
 },
 adoptResident({actor,session,lease}){admissions++;residents.add(actor);lease.retainDestination();let released=false;return {release(){if(released)return;released=true;session.restore();session.release();actor.disposeOwned();lease.releaseAll();}};},
};
const controller=createActivationArrivals({scene:hooks,onStatus:record,maxActive:1});
const ctx={accountIds:['fixture-account-A'],sourceGeneration:'fixture-feed-1',presentationSessionId:'fixture-view-1',scopeKey:'account-owned-roster/full/v1',roomKey:'classic-fixture',geometryEvidenceKey:geometryKey,privateAllowed:true,visible:true,reducedMotion:false};controller.setContext(ctx);
const definitionFor=d=>d==='THEMANDALORIAN'?{definition:d,type:1,modelKey:'mandalorian'}:{definition:d,type:1,modelKey:'vader'};
const old={accountId:ctx.accountIds[0],definition:'VADER',instanceId:'deterministic-old-instance',stars:7,locked:false,source:'confirmed-inventory-unit'},newUnit={...old,definition:'THEMANDALORIAN',instanceId:'deterministic-new-instance'};
const snapshot=(sequence,units)=>({schema:'confirmed-account-roster/v1',confirmed:true,accountId:ctx.accountIds[0],sourceGeneration:ctx.sourceGeneration,presentationSessionId:ctx.presentationSessionId,scopeKey:ctx.scopeKey,revision:'fixture-revision-'+sequence,sequence,observedAt:1000+sequence,complete:true,cached:false,restored:false,partial:false,expectedCount:units.length,units});
let state;const baseline=reduceArrivalEvidence(state,snapshot(1,[old]),{definitionFor});state=baseline.state;require(!baseline.events.length,'Historical baseline must be silent');
function render(){label.innerHTML=`${phase}<small>Isolated deterministic feed · original corrected Mando rig/Run/home idle · APP-authored route/camera · no live integration</small>`;renderer.render(scene3,camera);}
function geometry(){const actor=[...actors][0];if(!actor)return null;actor.stage.updateMatrixWorld(true);const bounds=new T.Box3(),parts=[];actor.rig.traverse(n=>{if(!n.isSkinnedMesh)return;n.skeleton.update();const b=new T.Box3(),p=n.geometry.attributes.position;for(let i=0;i<p.count;i++){const v=new T.Vector3();n.getVertexPosition(i,v);b.expandByPoint(v.applyMatrix4(n.matrixWorld));}bounds.union(b);parts.push({name:n.name,min:b.min.toArray(),max:b.max.toArray()});});return {root:actor.stage.position.toArray(),native:actor.motion.state(),bounds:{min:bounds.min.toArray(),max:bounds.max.toArray()},parts};}
window.fixture={
 ready:true,
 async activate(){const next=reduceArrivalEvidence(state,snapshot(2,[old,newUnit]),{definitionFor});state=next.state;require(next.events.length===1,'One confirmed addition');require(controller.enqueue(next.events[0],{token:controller.token}).accepted,'Confirmed event admitted');await controller.pump();phase='Confirmed addition → native Run at safe entrance-area threshold';render();return this.report();},
 step(count=1){for(let i=0;i<count;i++){controller.update(1/120);for(const a of residents){a.motion.update(1/120);a.stage.updateMatrixWorld(true);}}phase=residents.size?'Arrived → original native home idle':controller.state().pending[0]?.state==='settling'?'Run → local pre-IK exit bridge → native idle':'Native Run → reserved assigned spot';render();return this.report();},
 pauseCheck(){const before=geometry();controller.setContext({...ctx,visible:false});controller.update(.1);const after=geometry();require(JSON.stringify([before.root,before.bounds,before.native.times])===JSON.stringify([after.root,after.bounds,after.native.times]),'Hidden animation moved');controller.setContext(ctx);return true;},
 replay(){const replay=reduceArrivalEvidence(state,snapshot(2,[old,newUnit]),{definitionFor});require(!replay.events.length,'Replay produced event');return this.report();},
 reservationCheck(){require(!planner.clear(plan.start,plan.end,plan.yaw),'Duplicate occupancy must reject full route');return true;},
 report(){return {phase,baselineEvents:baseline.events.length,admissions,controller:controller.state(),geometry:geometry(),modelSha256:native.model.sha256,avatarSha256:native.source.avatarSha256,outerScale:outer,route:plan.route,entry:plan.entry,destination:plan.destination,room:room.proof,camera:{position:camera.position.toArray(),target:middle.toArray(),authorship:'APP fixture camera'},checks:planner.checks,leases:leases.size,innerLeases,logs};},
 cleanup(){controller.dispose();require(actors.size===0&&leases.size===0&&innerLeases===0,'Owned resources survived teardown');require(template.children.length>0&&template.children.every(n=>n.parent===template),'Shared cache removed');renderer.dispose();return {actors:actors.size,leases:leases.size,innerLeases,disposedActors,sharedTemplateIntact:true};},
};render();
