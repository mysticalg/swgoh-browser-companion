import * as T from 'three';
import {sha256} from '../mandalorian-locomotion/rig.js';

const owners=new WeakMap(),cache=new Map(),receipts=new WeakMap();
const MODEL='9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20';
const AVATAR='be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3';
const mod=(x,d)=>((x%d)+d)%d;
export async function verifySharedWalk({manifestBytes,modelBytes,clipBytes,definition,avatarSha256}){
 if(!manifestBytes||await sha256(manifestBytes)!=='6516b2b1d9aa2fcfe3c0458dd99ebd968edc4ba5596a0b3ff8e15fd4f8c695cc')throw Error('Pinned shared-walk manifest required');
 const manifest=JSON.parse(new TextDecoder().decode(manifestBytes));
 if(definition!=='THEMANDALORIAN'||avatarSha256!==AVATAR||manifest.model.sha256!==MODEL||await sha256(modelBytes)!==MODEL)throw Error('Exact corrected THEMANDALORIAN model/Avatar required');
 const clips={};for(const key of ['idle','walk','enter_0','enter_1','enter_2','enter_3','exit']){
  const row=manifest.files[key],bytes=clipBytes[key];if(!row||!bytes||await sha256(bytes)!==row.sha256)throw Error('Source clip hash mismatch '+key);
  let data=cache.get(row.sha256);if(!data){data=JSON.parse(new TextDecoder().decode(bytes));if(!Number.isFinite(data.duration)||data.duration<=0)throw Error('Invalid duration');for(const t of data.tracks){const w=t.property==='quaternion'?4:3;if(!['position','scale','quaternion'].includes(t.property)||t.values.length!==t.times.length*w||!t.times.length||![...t.times,...t.values].every(Number.isFinite)||t.times.some((v,i)=>i&&v<=t.times[i-1]))throw Error('Malformed source track');}cache.set(row.sha256,data);}clips[key]=data;
 }
 const receipt=Object.freeze({verified:true});receipts.set(receipt,{manifest,clips});return receipt;
}
export function sharedWalkCacheSize(){return cache.size;}
export function sampleOriginalPose(names,data,time){
 const q=new T.Quaternion(),v=new T.Vector3();for(const t of data.tracks){const n=names.get(t.bone);if(!n)throw Error('Missing exact source node '+t.bone);let lo=0,hi=t.times.length-1;while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(t.times[mid]<=time)lo=mid;else hi=mid-1;}const j=Math.min(lo+1,t.times.length-1),span=t.times[j]-t.times[lo],a=span?T.MathUtils.clamp((time-t.times[lo])/span,0,1):0,w=t.property==='quaternion'?4:3;if(w===4)n.quaternion.fromArray(t.values,lo*w).slerp(q.fromArray(t.values,j*w),a);else n[t.property].fromArray(t.values,lo*w).lerp(v.fromArray(t.values,j*w),a);n.updateMatrix();}
}
/** No mixer, clock, navigation, renderer, fetch or resource disposal. The parent
 * MUST suspend its other pose writer before granting an exclusive lease. */
export async function createSharedWalk({root,receipt,outerScale=1,lease,reserveClearance,ground,rootFrame,support='measured-root',reducedMotion=false}={}){
 if(!receipts.has(receipt)||!root||owners.has(root)||!lease?.isCurrent?.()||typeof lease.setRootSupport!=='function'||typeof lease.release!=='function')throw Error('Verified source and exclusive parent pose lease required');
 if(!['measured-root','raw-reference'].includes(support)||!Number.isFinite(outerScale)||outerScale<=0)throw Error('Supported placement/positive uniform scale required');
 const {manifest:m,clips}=receipts.get(receipt),names=new Map(),meshes=[];
 root.traverse(n=>{if(n.userData.nativeBoneName){if(names.has(n.userData.nativeBoneName))throw Error('Duplicate source node');names.set(n.userData.nativeBoneName,n);}if(n.isSkinnedMesh)meshes.push(n);});
 const parts=new Map();for(const part of m.parts){const matches=[];for(const n of meshes)if(await sha256(n.geometry.attributes.position.array)===part.attributes.POSITION.sha256)matches.push(n);if(matches.length!==1)throw Error('Original skin part required '+part.name);const n=matches[0];for(const [a,b]of [['POSITION','position'],['NORMAL','normal'],['JOINTS_0','skinIndex'],['WEIGHTS_0','skinWeight']])if(await sha256(n.geometry.attributes[b].array)!==part.attributes[a].sha256)throw Error('Original skin attribute mismatch '+a);if(await sha256(new Float32Array(n.skeleton.boneInverses.flatMap(x=>x.toArray())))!==part.inverseBindsSha256||JSON.stringify(n.skeleton.bones.map(b=>b.userData.nativeBoneName))!==JSON.stringify(part.bones))throw Error('Original bind/bone order mismatch');parts.set(part.name,n);}
 for(const [name,row]of Object.entries(m.bindings)){const n=names.get(name);if(!n)throw Error('Source hierarchy missing '+name);let p=n.parent;while(p&&!p.userData.nativeBoneName)p=p.parent;if((p?.userData.nativeBoneName??null)!==row.parent)throw Error('Source parent mismatch '+name);if(n.position.distanceTo(new T.Vector3(...row.position))>1e-6||n.scale.distanceTo(new T.Vector3(...row.scale))>1e-6||1-Math.abs(n.quaternion.dot(new T.Quaternion(...row.quaternion)))>1e-6)throw Error('Original reference pose required before acquiring '+name);}
 root.updateMatrixWorld(true);const relative=new T.Matrix4().copy(root.matrixWorld).invert().multiply(names.get(m.prefab).matrixWorld).elements;if(relative.some((x,i)=>Math.abs(x-m.normalizationMatrix[i])>1e-6))throw Error('Original normalization/reflection changed');
 const rest=[...names.values()].map(n=>({n,p:n.position.clone(),q:n.quaternion.clone(),s:n.scale.clone()}));
 const envelope={bounds:Object.fromEntries(['min','max'].map(k=>[k,(support==='raw-reference'?m.envelope.raw:m.envelope.supported)[k].map(v=>v*outerScale)])),radius:m.envelope.radius*outerScale,maxRootSupport:m.envelope.supportBudget*outerScale,outerScale,policy:'APP measured-root support; pre-Avatar bridges; original shared walk'};
 envelope.margin=m.envelope.margin*outerScale;
 envelope.bounds.max[1]+=(m.envelope.supportBudget-m.envelope.measuredMaxSupport)*outerScale;
 const reservation=reserveClearance?.(envelope);if(!reservation?.release)throw Error('Full transition/weapon/support clearance reservation required');
 if(owners.has(root)||!lease.isCurrent()){reservation.release();throw Error('Pose lease changed while binding');}const token={};owners.set(root,token);
 let active='idle',time=0,pending=null,paused=false,hidden=false,disposed=false,stopped=false,last=null,reason=null,lift=0,sole=0,floorId=null,lastFloorRevision=-Infinity,walkDistance=0;
 const restore=()=>{for(const r of rest){r.n.position.copy(r.p);r.n.quaternion.copy(r.q);r.n.scale.copy(r.s);r.n.updateMatrix();}root.updateMatrixWorld(true);};
 function close(why='stop',restorePose=true){
  if(stopped)return;stopped=true;reason=why;
  try{if(lease.isCurrent()){if(restorePose)restore();lease.setRootSupport({worldLift:0,nominalLift:0,policy:'released'});}}
  finally{try{reservation.release();}finally{try{lease.release();}finally{if(owners.get(root)===token)owners.delete(root);}}}
 }
 function assertContext(){
  if(!lease.isCurrent())throw Error('pose-lease-lost');
  root.parent?.updateMatrixWorld(true);root.updateMatrixWorld(true);
  const s=root.getWorldScale(new T.Vector3());if(['x','y','z'].some(k=>Math.abs(s[k]-outerScale)>1e-6))throw Error('outer-scale-changed');
  const axes=[0,1,2].map(i=>new T.Vector3().setFromMatrixColumn(root.matrixWorld,i).normalize());
  if(axes[1].distanceTo(new T.Vector3(0,1,0))>1e-6||Math.abs(axes[0].dot(axes[2]))>1e-6||root.matrixWorld.determinant()<=0)throw Error('upright-uniform-root-required');
  const frame=rootFrame();if(frame.modelSha256!==MODEL||!Number.isFinite(frame.baseY)||Math.abs(root.getWorldPosition(new T.Vector3()).y-frame.baseY-lift)>1e-6)throw Error('model-or-base-changed');
  const f=ground(envelope);if(!f||f.verified!==true||f.planar!==true||f.coversEnvelope!==true||typeof f.id!=='string'||!f.id||!Number.isFinite(f.y)||!Number.isFinite(f.revision)||Math.abs(f.y-frame.baseY)>1e-6||f.revision<lastFloorRevision||(floorId!==null&&floorId!==f.id))throw Error('unsupported-or-stale-floor');floorId=f.id;lastFloorRevision=f.revision;return frame;
 }
 function apply(){root.parent?.updateMatrixWorld(true);assertContext();restore();sampleOriginalPose(names,clips[active],time);root.updateMatrixWorld(true);const inverse=new T.Matrix4().copy(root.matrixWorld).invert(),v=new T.Vector3();sole=Infinity;for(const [name,p]of Object.entries(m.probe)){const mesh=parts.get(name);for(const i of p.vertices){mesh.getVertexPosition(i,v).applyMatrix4(mesh.matrixWorld).applyMatrix4(inverse);sole=Math.min(sole,v.y);}}lift=support==='measured-root'?Math.max(0,-sole)*outerScale:0;if(!Number.isFinite(lift)||lift>envelope.maxRootSupport+1e-6)throw Error('measured-support-exceeds-reserved-bound');lease.setRootSupport({worldLift:lift,nominalLift:lift/outerScale,rawNominalSole:sole,policy:support});}
 function setMode(mode){if(disposed||stopped)throw Error('Stopped player; reacquire a lease for reentry');if(!['walk','idle'].includes(mode))throw Error('Only original shared walk/own idle');if(reducedMotion&&mode==='walk')return false;pending=mode===(active==='walk'?'walk':active==='idle'?'idle':active==='exit'?'idle':'walk')?null:mode;return true;}
 function update({now,distance,eligible=true,modelSha256=MODEL}={}){
  if(stopped||disposed)return state();if(!Number.isFinite(now)||!Number.isFinite(distance)||(last&&(now<last.now||distance<last.distance))){close('nonmonotonic-clock-or-distance');throw Error('Monotonic injected clock/accepted nav distance required');}
  if(!eligible||modelSha256!==MODEL){close('motion-or-model-conflict');return state();}const previous=last;last={now,distance};
  try{assertContext();if(paused||hidden||reducedMotion){apply();return state();}if(!previous){apply();return state();}
   const dt=now-previous.now,dd=distance-previous.distance;if(dt>1||dd>m.cadence.stridePerCycle*outerScale*2)throw Error('Bounded update required');let left=dt,travel=dd,guard=0;
   while(left>1e-10||travel>1e-10){if(++guard>100)throw Error('Playback boundary budget exceeded');const data=clips[active],isWalk=active==='walk',bridge=active.startsWith('enter_')||active==='exit';let boundary=data.duration-time,key=null;
    if(active==='idle'&&pending==='walk'){const step=data.duration/4,next=Math.ceil((time-1e-8)/step)*step;boundary=Math.max(0,next-time);key='enter_'+(Math.round(next/step)%4);}
    else if(isWalk&&pending==='idle'){boundary=time<1e-8?0:data.duration-time;key='exit';}
    if(boundary<1e-8&&(key||bridge)){active=key??(active==='exit'?'idle':'walk');time=key?0:.25;pending=null;continue;}
    if(!isWalk&&travel>1e-8)throw Error('nav-distance-during-stationary-transition');
    const advance=isWalk?travel/(m.cadence.stridePerCycle*outerScale)*data.duration:left;
    if(advance<=1e-12)break;const fraction=Math.min(1,boundary/advance),step=advance*fraction;time+=step;if(isWalk)walkDistance+=travel*fraction;left*=1-fraction;travel*=1-fraction;
    if(time>=data.duration-1e-9){if(bridge){active=active==='exit'?'idle':'walk';time=.25;}else time=0;}if(fraction===1)break;
   }apply();return state();
  }catch(e){close(e.message,lease.isCurrent());throw e;}
 }
 function state(){const distanceToExit=active==='walk'&&time>1e-8?((clips.walk.duration-time)/clips.walk.duration)*m.cadence.stridePerCycle*outerScale:0;return {active,time,pending,paused,hidden,reducedMotion,stopped,disposed,reason,rawNominalSole:sole,worldLift:lift,walkDistance,sourceDuration:clips.walk.duration,recommendedWorldSpeed:m.cadence.recommendedNominalSpeed*outerScale,distanceToExit,navDistanceBudget:active==='walk'&&!paused&&!hidden&&!reducedMotion&&!stopped?(pending==='idle'?distanceToExit:2*m.cadence.stridePerCycle*outerScale):0};}
 try{apply();}catch(e){close(e.message);throw e;}
 return {setMode,update,state,envelope,pause(v=true){paused=!!v;last=null;},hidden(v=true){hidden=!!v;last=null;},stop:close,dispose(){if(disposed)return;close('disposed');disposed=true;},sampleReference(key,t){if(stopped||disposed)throw Error('Stopped player');if(!['idle','walk'].includes(key))throw Error('Reference source only');active=key;time=T.MathUtils.clamp(t,0,clips[key].duration);pending=null;try{apply();}catch(e){close(e.message);throw e;}return state();}};
}
