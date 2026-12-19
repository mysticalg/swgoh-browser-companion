import * as T from 'three';
import manifest from './manifest.json' with {type:'json'};
import {sha256,mandalorianRigSignature} from './rig.js';
export {manifest as MANDALORIAN_LOCOMOTION};
const receipts=new WeakSet(),owners=new WeakMap(),parsed=new Map();
export async function verifyMandalorian(bytes,{definition,modelKey,avatarSha256}={}){
 if(definition!=='THEMANDALORIAN'||modelKey!=='mandalorian'||avatarSha256!==manifest.source.avatarSha256)throw Error('Exact owned-fallback THEMANDALORIAN identity/Avatar required; Beskar and portraits are distinct');
 const signature=await mandalorianRigSignature(bytes);if(['boneTreeSha256','geometrySkinSha256','imagesSha256'].some(k=>signature[k]!==manifest.ownerCompatibility.fingerprint[k]))throw Error('Original rig/skin fingerprint mismatch: use this exact original-skin model; owner rebaked skin and arbitrary/Beskar models are not accepted');
 const receipt=Object.freeze({signature});receipts.add(receipt);return receipt;
}
export function worldEnvelope(outerScale=1){
 if(!Number.isFinite(outerScale)||outerScale<=0)throw Error('Positive uniform outer scale required');
 const rows=Object.entries(manifest.measurements).filter(([k])=>k!=='walk').map(([,r])=>r),min=[0,1,2].map(i=>Math.min(...rows.map(r=>r.bounds.min[i]))*outerScale),max=[0,1,2].map(i=>Math.max(...rows.map(r=>r.bounds.max[i]))*outerScale);
 return {outerScale,nominalHeight:1.75*outerScale,bounds:{min,max},radius:Math.max(...[min[0],max[0]].flatMap(x=>[min[2],max[2]].map(z=>Math.hypot(x,z))))+.12*outerScale,margin:.12*outerScale,contact:manifest.measurements.native_run.lowestSoleRange.map(v=>v*outerScale),forward:[0,0,-1]};
}
/** Calls no RAF, fetch, account, scene/nav or resource disposal. Bind once at
 * reference pose. update(dt) is the SOLE updater of the supplied per-rig mixer;
 * the owner must not also update it. No global/shared-across-actors mixer is
 * supported. Without a supplied mixer this creates the rig's sole mixer.
 * Stop other actions on THIS rig before creation; caller retains scene control.
 */
export async function createMandalorianLocomotion({root,receipt,clipBytes,mixer,outerScale=1}={}){
 if(!receipts.has(receipt)||!root||owners.has(root))throw Error('Verified rig and exclusive one-owner motion binding required');
 const assertScale=()=>{const s=root.getWorldScale(new T.Vector3());if(['x','y','z'].some(k=>!Number.isFinite(s[k])||Math.abs(s[k]-outerScale)>1e-6))throw Error('Actual outer rig scale must match the declared positive uniform scale');};assertScale();
 const envelope=worldEnvelope(outerScale),names=new Map();root.traverse(n=>{const name=n.userData.nativeBoneName;if(name){if(names.has(name))throw Error('Duplicate native bone');names.set(name,n);}});
 const meshes=new Map(),partNames=new Set(manifest.loadedSkins.map(p=>p.name));root.traverse(n=>{if(n.isSkinnedMesh){let name=n.name;if(!partNames.has(name)&&partNames.has(n.parent?.userData.nativeBoneName))name=n.parent.userData.nativeBoneName;if(meshes.has(name))throw Error('Duplicate original skin part');meshes.set(name,n);}});
 for(const part of manifest.loadedSkins){const matches=[];for(const candidate of meshes.values())if(await sha256(candidate.geometry.attributes.position.array)===part.positionSha256)matches.push(candidate);const n=matches.length===1?matches[0]:null;if(!n)throw Error('Loaded original skin/bind poses missing: '+part.name+' / '+[...meshes.keys()].join(','));const actual={positionSha256:await sha256(n.geometry.attributes.position.array),normalSha256:await sha256(n.geometry.attributes.normal.array),bones:n.skeleton.bones.map(b=>b.userData.nativeBoneName),inverseBindsSha256:await sha256(new Float32Array(n.skeleton.boneInverses.flatMap(b=>b.toArray())))};const mismatches=Object.keys(actual).filter(k=>JSON.stringify(actual[k])!==JSON.stringify(part[k]));if(mismatches.length)throw Error('Loaded original skin/bind poses do not match verified bytes: '+part.name+' '+JSON.stringify({mismatches,actual}));}
 for(const [name,b] of Object.entries(manifest.ownerCompatibility.bindings)){const n=names.get(name);if(!n||n.position.distanceTo(new T.Vector3(...b.position))>1e-6||n.scale.distanceTo(new T.Vector3(...b.scale))>1e-6||1-Math.abs(n.quaternion.dot(new T.Quaternion(...b.quaternion)))>1e-6)throw Error('Restore exact owner reference rig before binding '+name);}
 const clips={};for(const [kind,row] of Object.entries(manifest.clips).filter(([k])=>k!=='walk')){const bytes=clipBytes?.[kind];if(!bytes||await sha256(bytes)!==row.sha256)throw Error('Original clip bytes/fingerprint required: '+kind);let data=parsed.get(row.sha256);if(!data){data=JSON.parse(new TextDecoder().decode(bytes));parsed.set(row.sha256,data);}const tracks=data.tracks.map(t=>{const n=names.get(t.bone),w=t.property==='quaternion'?4:3;if(!n||!['position','quaternion','scale'].includes(t.property)||t.values.length!==w*t.times.length||![...t.values,...t.times].every(Number.isFinite))throw Error('Unbound/nonfinite original track');n.matrixAutoUpdate=true;return w===4?new T.QuaternionKeyframeTrack(n.uuid+'.'+t.property,t.times,t.values):new T.VectorKeyframeTrack(n.uuid+'.'+t.property,t.times,t.values);});clips[kind]=new T.AnimationClip(data.name,data.duration,tracks);}
 if(owners.has(root))throw Error('Exclusive one-owner motion binding required');if(mixer&&mixer.getRoot()!==root)throw Error('Supplied mixer must belong to this rig');
 const ownMixer=!mixer;if(!mixer)mixer=new T.AnimationMixer(root);const actions=Object.fromEntries(Object.entries(clips).map(([k,c])=>{const a=mixer.clipAction(c,root).setLoop(manifest.clips[k].sourceLoop?T.LoopRepeat:T.LoopOnce,manifest.clips[k].sourceLoop?Infinity:1);a.clampWhenFinished=!manifest.clips[k].sourceLoop;return [k,a];}));
 let disposed=false,paused=false,mode=null,lease=null,active=null,pending=null,reason=null;const token={};owners.set(root,token);
 const weights=()=>Object.fromEntries(Object.entries(actions).map(([k,a])=>[k,a.getEffectiveWeight()]));
 function activate(key,time=0){for(const a of Object.values(actions))a.stop();active=key;const a=actions[key];a.reset().setEffectiveWeight(1).play();a.time=time;a.paused=paused;mixer.update(0);}
 function stop(why='caller-stop'){for(const a of Object.values(actions))a.stop();mode=null;active=null;pending=null;reason=why;const old=lease;lease=null;old?.release();}
 function setMode(next,{owned,eligible,reserveClearance}={}){
  if(disposed)throw Error('Disposed motion player');if(!['idle','run'].includes(next))throw Error('Only exact home idle and own run are enabled; donor walk is disabled');
  if(owned!==true||eligible!==true||typeof reserveClearance!=='function'){stop('ineligible');return false;}
  if(!lease){const reservation=reserveClearance(envelope);if(!reservation||typeof reservation.release!=='function'){reason='clearance-rejected';return false;}lease=reservation;}
  if(!active){mode=next;activate(next==='run'?'native_run':'idle');}else {const row=manifest.clips[active],eventual=row.localBridge?(row.to==='native_run'?'run':'idle'):mode;pending=next===eventual?null:next;}
  reason=null;return true;
 }
 function update(dt,{eligible=true}={}){
  if(disposed)return;if(!Number.isFinite(dt)||dt<0||dt>1)throw Error('Bounded finite dt in [0,1] required');if(!eligible){stop('motion-conflict');return;}
  try{assertScale();}catch(e){stop('scale-conflict');throw e;}
  if(paused)return;if(!active){if(!ownMixer)mixer.update(dt);return;}
  let left=dt,guard=0;while(left>1e-10){if(++guard>300)throw Error('Bounded playback step limit');const row=manifest.clips[active],time=actions[active].time;let boundary=Infinity,checkpoint;
   if(row.localBridge)boundary=row.duration-time;
   else if(pending){if(active==='idle'){const step=row.duration/4;checkpoint=Math.ceil((time-1e-8)/step)%4;let next=Math.ceil((time-1e-8)/step)*step;if(next<time-1e-7)next+=step;boundary=Math.max(0,next-time);}else boundary=time<1e-8?0:row.duration-time;}
   if(boundary<=1e-8){if(row.localBridge){mode=row.to==='native_run'?'run':'idle';activate(row.to,.25);if(pending===mode)pending=null;}else{const key=active==='idle'?'enter_'+checkpoint:'exit';activate(key);}continue;}
   const step=Math.min(left,1/120,boundary);mixer.update(step);left-=step;
   if(row.localBridge&&actions[active].time>=row.duration-1e-8){mode=row.to==='native_run'?'run':'idle';activate(row.to,.25);if(pending===mode)pending=null;}
  }
 }
 function pause(value=true){paused=Boolean(value);for(const a of Object.values(actions))a.paused=paused;}
 function dispose(){if(disposed)return;stop('disposed');for(const c of Object.values(clips))mixer.uncacheClip(c);if(ownMixer)mixer.uncacheRoot(root);if(owners.get(root)===token)owners.delete(root);disposed=true;}
 return {mixer,ownsMixer:ownMixer,envelope,setMode,update,pause,stop,dispose,state:()=>({mode,active,pending,paused,disposed,reason,weights:weights(),times:Object.fromEntries(Object.entries(actions).map(([k,a])=>[k,a.time])),reserved:!!lease,blending:active?!!manifest.clips[active].localBridge:false})};
}
