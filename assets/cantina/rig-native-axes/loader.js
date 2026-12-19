import * as THREE from 'three';
import manifest from './manifest.json' with {type:'json'};
const freeze=value=>{if(value&&typeof value==='object'&&!Object.isFrozen(value)){for(const child of Object.values(value))freeze(child);Object.freeze(value);}return value;};
freeze(manifest);
export {manifest as RIG_NATIVE_AXES};
const receipts=new WeakMap();
const fail=message=>{throw Error(message);};
// Static URL expressions are intentional: Vite emits each sidecar but does
// not fetch/decode one until the existing caller cache requests it.
const clipURLs={
 'han-idle.json':new URL('./han-idle.json',import.meta.url),
 'vader-idle.json':new URL('./vader-idle.json',import.meta.url),
 'vader-walk.json':new URL('./vader-walk.json',import.meta.url),
 'vader-lookleft.json':new URL('./vader-lookleft.json',import.meta.url),
 'vader-shoulder.json':new URL('./vader-shoulder.json',import.meta.url),
 'jediconsular-idle.json':new URL('./jediconsular-idle.json',import.meta.url),
 'luke_ep4-idle.json':new URL('./luke_ep4-idle.json',import.meta.url),
 'luke_ep4-walk.json':new URL('./luke_ep4-walk.json',import.meta.url),
 'luke_ep4-lookleft.json':new URL('./luke_ep4-lookleft.json',import.meta.url),
 'luke_ep4-shoulder.json':new URL('./luke_ep4-shoulder.json',import.meta.url),
};
export async function sha256(bytes){
 if(!globalThis.crypto?.subtle)fail('Native rig verification requires WebCrypto on HTTPS or localhost');
 const value=bytes instanceof ArrayBuffer?bytes:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
 return [...new Uint8Array(await crypto.subtle.digest('SHA-256',value))].map(v=>v.toString(16).padStart(2,'0')).join('');
}
/** No model substitution or generic muscle retarget. Caller supplies exact
 * already-cached model bytes and confirmed identity/ownership independently. */
export async function verifyNativeAxesRig(bytes,{definition,modelKey,avatarSha256}={}){
 const row=manifest.rigs[modelKey];
 if(!row||row.definition!==definition||row.avatarSha256!==avatarSha256)fail('Exact target definition/model/Avatar required');
 if(await sha256(bytes)!==row.modelSha256)fail('Exact served model fingerprint mismatch');
 const receipt=Object.freeze({definition,modelKey,avatarSha256,modelSha256:row.modelSha256});receipts.set(receipt,row);return receipt;
}
function identity({receipt,definition,owned}={}){
 const row=receipts.get(receipt);return row&&row.definition===definition&&owned===true?row:null;
}
function scaledMeasurement(row,scale){
 const m=row.measurement;
 return {radius:m.radius*scale,bounds:{min:m.fullSweptBounds.min.map(v=>v*scale),max:m.fullSweptBounds.max.map(v=>v*scale)},soleRange:m.soleRange.map(v=>v*scale),presentationScale:scale,sourceUnits:m.units};
}
export function nativeAxesDecision(options={}){
 const rig=identity(options),scale=options.presentationScale??1;
 if(!rig)return {enabled:false,reason:'Caller-confirmed ownership and exact verified target rig required'};
 if(!Number.isFinite(scale)||scale<=0||scale>10)return {enabled:false,reason:'Declared positive uniform presentation scale required'};
 const clip=rig.clips[options.kind];
 if(!clip)return {enabled:false,reason:'No original native clip for this target'};
 return {enabled:clip.enabled===true,reason:clip.blocker||null,kind:options.kind,entryFamily:clip.entryFamily||null,clearance:clip.measurement?scaledMeasurement(clip,scale):null};
}
export function nativeAxesClipURL(modelKey,kind){
 const file=manifest.rigs[modelKey]?.clips[kind]?.file;
 if(!file)return null;
 return clipURLs[file]?new URL(clipURLs[file]):null;
}
/** Returns an inert AnimationClip for the caller's EXISTING mixer. Does not
 * create a mixer, fetch, schedule, play, offset soles or modify arms. The owner
 * must stop conflicting actions and restore this exact reference rig first. */
export async function bindNativeAxesClip(root,bytes,options={}){
 const rig=identity(options);if(!rig)fail('Exact verified target and confirmed ownership required');
 const row=rig.clips[options.kind],decision=nativeAxesDecision(options);
 if(!decision.enabled&&options.inspection!==true)fail(decision.reason||'Native admission gate disabled');
 if(!row?.file)fail(row?.blocker||'No supported target clip');
 if(options.eligible!==true||typeof options.reserveClearance!=='function')fail('Caller eligibility and full swept-clearance reservation required');
 if(await sha256(bytes)!==row.sha256)fail('Original native-axis clip fingerprint mismatch');
 const scale=options.presentationScale??1,world=root.getWorldScale(new THREE.Vector3()),up=new THREE.Vector3(0,1,0).applyQuaternion(root.getWorldQuaternion(new THREE.Quaternion()));
 if([world.x,world.y,world.z].some(v=>Math.abs(v-scale)>1e-5)||Math.abs(up.x)+Math.abs(up.z)>1e-5||up.y<.99999)fail('Placement must match declared uniform scale and level yaw');
 const names=new Map();root.traverse(node=>{const name=node.userData.nativeBoneName;if(name){if(names.has(name))fail('Ambiguous target bone');names.set(name,node);}});
 if(names.size!==Object.keys(rig.binding).length)fail('Exact target bone set differs');
 for(const [name,b] of Object.entries(rig.binding)){
  const node=names.get(name);
  if(!node||node.position.distanceTo(new THREE.Vector3(...b.position))>1e-6||node.scale.distanceTo(new THREE.Vector3(...b.scale))>1e-6||1-Math.abs(node.quaternion.dot(new THREE.Quaternion(...b.quaternion)))>1e-6||(node.parent?.userData.nativeBoneName||null)!==b.parent)fail('Stop motion and restore exact reference target before binding '+name);
 }
 const data=JSON.parse(new TextDecoder().decode(bytes));
 if(data.version!==1||!(data.duration>0)||data.duration!==row.duration||!Array.isArray(data.tracks)||!data.tracks.length)fail('Invalid original clip');
 const nodes=new Set(),seen=new Set(),tracks=data.tracks.map(t=>{
  const node=names.get(t.bone),width=t.property==='quaternion'?4:3,key=t.bone+'.'+t.property;
  if(!node||!['position','quaternion','scale'].includes(t.property)||seen.has(key)||!t.times?.length||t.values?.length!==t.times.length*width||![...t.times,...t.values].every(Number.isFinite)||t.times.some((v,i)=>v<-.001||(i&&v<=t.times[i-1])))fail('Invalid original target track');
  seen.add(key);nodes.add(node);const Track=width===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack;return new Track(`${node.uuid}.${t.property}`,t.times.map(v=>Math.max(0,v)),t.values);
 });
 if(options.reserveClearance(decision.clearance)!==true)fail('Caller rejected scaled full swept-clearance reservation');
 for(const node of nodes)node.matrixAutoUpdate=true;
 return new THREE.AnimationClip(data.name,data.duration,tracks);
}
