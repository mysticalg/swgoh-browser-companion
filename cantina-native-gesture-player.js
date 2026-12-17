import * as THREE from 'three';
import manifest from './assets/cantina/gesture-playback/manifest.json' with {type:'json'};

const deepFreeze=value=>{if(value&&typeof value==='object'&&!Object.isFrozen(value)){for(const child of Object.values(value))deepFreeze(child);Object.freeze(value);}return value;};
export const HAN_NATIVE_GESTURE=deepFreeze(manifest);
let emitted={};try{emitted=import.meta.glob('./assets/cantina/gesture-playback/han-*.json',{eager:true,query:'?url',import:'default'});}catch{}
const urlFor=file=>new URL(emitted[`./assets/cantina/gesture-playback/${file}`]||`./assets/cantina/gesture-playback/${file}`,import.meta.url);
const rigReceipts=new WeakMap(),assetReceipts=new WeakSet(),players=new WeakMap();let cachedAssets=null;
const bytesOf=value=>value instanceof ArrayBuffer?new Uint8Array(value):new Uint8Array(value.buffer,value.byteOffset,value.byteLength);
export async function hanGestureSha256(bytes){return [...new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256',bytesOf(bytes)))].map(n=>n.toString(16).padStart(2,'0')).join('');}

/** Static asset reads only; immutable decoded curves are shared between actors. */
export async function loadHanNativeGestureAssets({fetchImpl=globalThis.fetch}={}){
 if(fetchImpl===globalThis.fetch&&cachedAssets)return cachedAssets;
 const pending=(async()=>{
  const result={};
  for(const kind of ['idle','fidget']){
   const ref=manifest.clips[kind],response=await fetchImpl(urlFor(ref.file));if(!response.ok)throw Error('Han native clip unavailable');
   const bytes=await response.arrayBuffer();if(await hanGestureSha256(bytes)!==ref.sha256)throw Error('Han native clip fingerprint mismatch');
   const data=JSON.parse(new TextDecoder().decode(bytes));if(data.version!==1||data.name!==ref.name||data.duration!==ref.duration||data.tracks.length!==ref.tracks)throw Error('Han native clip identity mismatch');
   result[kind]=data;
  }
  assetReceipts.add(result);return deepFreeze(result);
 })();
 if(fetchImpl===globalThis.fetch){cachedAssets=pending;pending.catch(()=>{if(cachedAssets===pending)cachedAssets=null;});}
 return pending;
}

/** The caller must parse THESE verified GLB bytes into this skeleton-aware root.
 * Identity is exact HANSOLO/han; portrait selection is never ownership evidence.
 */
export async function verifyHanNativeGestureRig(root,modelBytes){
 if(!root?.isObject3D||root.userData.nativeBoneName)throw Error('An external GLTF scene/actor wrapper is required');
 const bytes=bytesOf(modelBytes);if(await hanGestureSha256(bytes)!==manifest.model.sha256)throw Error('Exact Han GLB fingerprint mismatch');
 const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
 if(view.getUint32(0,true)!==0x46546c67)throw Error('Invalid Han GLB');
 const doc=JSON.parse(new TextDecoder().decode(bytes.subarray(20,20+view.getUint32(12,true)))),expected=new Map(),actual=new Map(),parents=new Map();
 doc.nodes.forEach((node,i)=>{for(const child of node.children||[])parents.set(child,i);if(node.extras?.nativeBoneName){const name=node.extras.nativeBoneName;if(expected.has(name))throw Error('Ambiguous native Han source joint');expected.set(name,i);}});
 root.traverse(node=>{const name=node.userData.nativeBoneName;if(name){if(actual.has(name))throw Error('Ambiguous native Han joint');actual.set(name,node);}});
 if(expected.size!==actual.size)throw Error('Incomplete exact Han hierarchy');
 for(const [name,index] of expected){
  const node=actual.get(name);if(!node)throw Error('Missing native Han joint '+name);
  let p=parents.get(index);while(p!==undefined&&!doc.nodes[p].extras?.nativeBoneName)p=parents.get(p);
  let a=node.parent;while(a&&a!==root&&!a.userData.nativeBoneName)a=a.parent;
  if((p===undefined?null:doc.nodes[p].extras.nativeBoneName)!==(a?.userData.nativeBoneName||null))throw Error('Exact Han hierarchy mismatch');
 }
 const receipt=deepFreeze({definition:'HANSOLO',modelKey:'han',sha256:manifest.model.sha256,avatar:manifest.model.avatar});rigReceipts.set(root,receipt);return receipt;
}

/** One constant model placement, before animation. Never changes native curves,
 * feet, pelvis or hand props. Put its parent anchor on the caller's floor.
 */
export function placeHanNativeGestureRig(root){
 if(!rigReceipts.has(root)||!Number.isFinite(manifest.placement.scale))throw Error('Verified Han placement metadata required');
 root.scale.setScalar(manifest.placement.scale);root.position.y=manifest.placement.groundOffset;root.updateMatrix();root.updateMatrixWorld(true);
 return {...manifest.placement};
}

export function buildHanNativeGestureClips(root,assets){
 if(!rigReceipts.has(root)||!assetReceipts.has(assets))throw Error('Verified exact Han rig/assets required');
 const names=new Map();root.traverse(n=>{if(n.userData.nativeBoneName)names.set(n.userData.nativeBoneName,n);});
 const result={};
 for(const kind of ['idle','fidget']){
  const data=assets[kind],tracks=[],seen=new Set();
  for(const t of data.tracks){
   const node=names.get(t.bone),width=t.property==='quaternion'?4:3,key=t.bone+'.'+t.property;
   if(!node||seen.has(key)||!['quaternion','position','scale'].includes(t.property)||!t.times.length||t.values.length!==t.times.length*width||!t.values.every(Number.isFinite)||t.times.some((time,i)=>!Number.isFinite(time)||time<-.001||(i&&time<t.times[i-1])))throw Error('Invalid original Han curve binding');
   if(width===4)for(let i=0;i<t.values.length;i+=4)if(Math.abs(Math.hypot(...t.values.slice(i,i+4))-1)>.0011)throw Error('Invalid compressed native Han rotation');
   seen.add(key);node.matrixAutoUpdate=true;
   const Track=width===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack;
   // Preserve every original key/value, including authored position/scale and
   // quaternion compression error. Three tracks use native Float32 storage.
   tracks.push(new Track(`${node.uuid}.${t.property}`,t.times,t.values));
  }
  result[kind]=new THREE.AnimationClip(data.name,data.duration,tracks);
 }
 return result;
}

const sameClip=(a,b)=>a.name===b.name&&a.duration===b.duration&&a.tracks.length===b.tracks.length&&a.tracks.every((t,i)=>{const u=b.tracks[i];return t.name===u.name&&t.times.length===u.times.length&&t.values.length===u.values.length&&t.times.every((v,j)=>v===u.times[j])&&t.values.every((v,j)=>v===u.values[j]);});
const finite=n=>typeof n==='number'&&Number.isFinite(n);
const nativeExitAt=()=>manifest.clips.fidget.duration*manifest.transitions.exit.normalizedExitTime;
const nativeEndAt=()=>nativeExitAt()+manifest.transitions.exit.seconds;

/** Explicit shared-mixer integration: THIS update() is the sole mixer driver
 * while used. No RAF, timer, listener, poll, account lookup or game request.
 * Caller reserve() must lease the ENTIRE supplied world footprint, not a point.
 */
export function createHanNativeGesturePlayer(root,{mixer,assets,idleAction=null,eligibility,reserve,floorY}={}){
 if(players.has(root))throw Error('Han rig already has a gesture owner');
 if(!mixer||mixer.getRoot()!==root||mixer.timeScale!==1||typeof eligibility!=='function'||typeof reserve!=='function'||!finite(floorY)||!manifest.footprint)throw Error('Explicit mixer, eligibility, reservation and verified floor required');
 root.updateMatrixWorld(true);const initialPlacement=placementReason();if(initialPlacement)throw Error(initialPlacement);
 const clips=buildHanNativeGestureClips(root,assets),ownsIdle=!idleAction;
 if(ownsIdle&&mixer.stats.actions.inUse)throw Error('Supply the existing exact home idle when sharing an active mixer');
 if(idleAction&&(idleAction.getMixer()!==mixer||idleAction.getRoot()!==root||!sameClip(idleAction.getClip(),clips.idle)))throw Error('Supplied idle must be the exact native Han home clip on this mixer');
 if(!idleAction)idleAction=mixer.clipAction(clips.idle).setLoop(THREE.LoopRepeat,Infinity).play();
 const action=mixer.clipAction(clips.fidget).setLoop(THREE.LoopOnce,1);action.clampWhenFinished=true;
 if(ownsIdle){mixer.update(0);root.updateMatrixWorld(true);}
 let phase='idle',elapsed=0,paused=false,disposed=false,lease=null,accountKey=null,placement=null,lastReason='ready',highestNativeTime=0,completed=0;
 const active=()=>phase==='entering'||phase==='fidget'||phase==='returning';
 function context(){try{return eligibility()||{};}catch{return {};}}
 function competingAction(){return mixer._actions.some(other=>other!==action&&other!==idleAction&&other.isRunning()&&other.getEffectiveWeight()>1e-6);}
 function eligibilityReason(c){if(c.definition!=='HANSOLO'||c.modelKey!=='han'||c.owned!==true)return 'exact Han ownership not confirmed by caller';if(typeof c.accountKey!=='string'||!c.accountKey)return 'account/generation key required';if(c.walking)return 'walking conflict';return null;}
 function worldMatrix(){root.updateMatrixWorld(true);return root.matrixWorld.toArray();}
 function placementReason(){
  const s=root.getWorldScale(new THREE.Vector3()),up=new THREE.Vector3(0,1,0).applyQuaternion(root.getWorldQuaternion(new THREE.Quaternion())),p=root.getWorldPosition(new THREE.Vector3());
  if([s.x,s.y,s.z].some(v=>Math.abs(v-manifest.placement.scale)>1e-5)||Math.abs(up.x)+Math.abs(up.z)>1e-5||up.y<.99999)return 'nominal 1.75m uniform scale and level yaw required';
  if(Math.abs(p.y+manifest.placement.restBounds.min[1]*s.y-floorY)>1e-5)return 'native rest-floor anchor mismatch';
  if(mixer.timeScale!==1)return 'native 1x mixer clock required';return null;
 }
 function footprint(){
  const reason=placementReason();if(reason)throw Error(reason);
  const box=new THREE.Box3(new THREE.Vector3().fromArray(manifest.footprint.nativeBounds.min),new THREE.Vector3().fromArray(manifest.footprint.nativeBounds.max)).applyMatrix4(root.matrixWorld),padding=manifest.footprint.margin;
  box.expandByScalar(padding);const center=root.getWorldPosition(new THREE.Vector3());
  return deepFreeze({definition:'HANSOLO',modelKey:'han',radius:manifest.footprint.radius,center:center.toArray(),floorY,bounds:{min:box.min.toArray(),max:box.max.toArray()},nativeDuration:manifest.clips.fidget.duration,reserveUntilSeconds:nativeEndAt(),includes:['native idle','entry blend','complete native fidget','native exit blend','held pistol','holster']});
 }
 function validLease(){try{return lease?.isValid()===true;}catch{return false;}}
 function release(){const current=lease;lease=null;if(current){try{current.release();}catch{lastReason+='; reservation release failed';}}}
 function restoreIdle(){idleAction.enabled=true;idleAction.paused=false;idleAction.stopFading().setEffectiveWeight(1).setEffectiveTimeScale(1).play();}
 function stop({reason='caller stop',restoreIdle:restore=true}={}){
  if(disposed)return false;highestNativeTime=Math.max(highestNativeTime,action.time);action.stop();
  if(restore&&!competingAction())restoreIdle();else {idleAction.stopFading().setEffectiveWeight(0);if(ownsIdle)idleAction.stop();}
  mixer.update(0);root.updateMatrixWorld(true);
  phase='idle';lastReason=reason;accountKey=null;placement=null;release();return true;
 }
 function beginExit(){
  phase='returning';idleAction.stopFading().reset().setLoop(THREE.LoopRepeat,Infinity).setEffectiveTimeScale(1).setEffectiveWeight(1).play();idleAction.enabled=true;idleAction.paused=false;
  idleAction.time=manifest.transitions.exit.idleNormalizedOffset*manifest.clips.idle.duration;
  action.crossFadeTo(idleAction,manifest.transitions.exit.seconds,false);
 }
 function start(){
  if(disposed||active())return {started:false,reason:disposed?'disposed':'already playing'};
  const c=context(),reason=eligibilityReason(c)||placementReason()||(competingAction()?'competing animation action':null)||(paused||c.modal||c.hidden?'paused/hidden/modal':null);if(reason){lastReason=reason;return {started:false,reason};}
  const required=footprint(),reservedPlacement=worldMatrix();let offered;
  try{offered=reserve(required,{accountKey:c.accountKey,root});}catch{lastReason='reservation callback failed';return {started:false,reason:lastReason};}
  const radiusOK=finite(offered?.reservedRadius)&&offered.reservedRadius>=required.radius;
  const centerOK=Array.isArray(offered?.center)&&offered.center.length===3&&offered.center.every((v,i)=>finite(v)&&Math.abs(v-required.center[i])<1e-6);
  if(!offered||offered.granted!==true||!radiusOK||!centerOK||typeof offered.release!=='function'||typeof offered.isValid!=='function'){lastReason='full swept footprint not reserved';if(offered?.granted&&typeof offered.release==='function'){lease=offered;release();}return {started:false,reason:lastReason};}
  lease=offered;if(!validLease()){release();lastReason='invalid footprint reservation';return {started:false,reason:lastReason};}
  const confirmed=context();
  if(eligibilityReason(confirmed)||confirmed.accountKey!==c.accountKey||confirmed.modal||confirmed.hidden||worldMatrix().some((v,i)=>Math.abs(v-reservedPlacement[i])>1e-7)){release();lastReason='eligibility/placement changed during reservation';return {started:false,reason:lastReason};}
  restoreIdle();action.stopFading().reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();idleAction.crossFadeTo(action,manifest.transitions.enter.seconds,false);
  mixer.update(0);root.updateMatrixWorld(true);
  phase='entering';elapsed=0;highestNativeTime=0;accountKey=c.accountKey;placement=reservedPlacement;lastReason='playing';return {started:true,footprint:required};
 }
 function update(seconds){
  if(disposed)return snapshot();const c=context();
  if(active()){
   const reason=eligibilityReason(c)||(c.accountKey!==accountKey?'account/generation changed':null)||placementReason()||(competingAction()?'competing animation action':null);
   if(reason){stop({reason,restoreIdle:reason!=='competing animation action'&&!c.walking&&c.owned===true&&c.accountKey===accountKey});return snapshot();}
   if(worldMatrix().some((v,i)=>Math.abs(v-placement[i])>1e-7)){stop({reason:'external placement changed',restoreIdle:false});return snapshot();}
   if(!validLease()){stop({reason:'clearance reservation lost'});return snapshot();}
  }
  if(paused||c.modal||c.hidden)return snapshot();
  let remaining=finite(seconds)?Math.max(0,Math.min(.1,seconds)):0;
  while(remaining>1e-10){
   const boundary=phase==='entering'?manifest.transitions.enter.seconds:phase==='fidget'?nativeExitAt():phase==='returning'?nativeEndAt():Infinity;
   const step=Math.min(remaining,Math.max(0,boundary-elapsed));
   if(step>1e-10){mixer.update(step);root.updateMatrixWorld(true);remaining-=step;if(active()){elapsed+=step;highestNativeTime=Math.max(highestNativeTime,action.time);}}
   if(active()&&elapsed>=boundary-1e-9){
    if(phase==='entering')phase='fidget';else if(phase==='fidget')beginExit();else {completed++;stop({reason:'native complete'});}
   }else if(step<=1e-10)break;
  }
  return snapshot();
 }
 function snapshot(){return {phase,active:active(),paused,elapsed,nativeTime:action.time,highestNativeTime,completed,reserved:!!lease,lastReason,disposed};}
 const player={start,update,stop,footprint,get state(){return snapshot();},get active(){return active();},pause(){paused=true;},resume(){paused=false;},dispose(){if(disposed)return;const c=context();stop({reason:'disposed',restoreIdle:!c.walking&&c.owned===true&&c.definition==='HANSOLO'});action.stop();mixer.uncacheAction(clips.fidget,root);mixer.uncacheClip(clips.fidget);if(ownsIdle){idleAction.stop();mixer.uncacheAction(clips.idle,root);mixer.uncacheClip(clips.idle);}disposed=true;players.delete(root);}};
 players.set(root,player);return player;
}
