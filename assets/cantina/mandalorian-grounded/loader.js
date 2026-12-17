import * as THREE from 'three';
import manifest from './manifest.json' with {type:'json'};
import {mandalorianRigSignature,sha256} from './rig.js';
export {manifest as MANDALORIAN_GROUNDED};
const receipts=new WeakSet();
/** No fetch, account inference, mixer, clock, scene mutation or polling. */
export async function verifyGroundedMandalorian(bytes,{definition,modelKey,avatarSha256}={}){
 if(definition!=='THEMANDALORIAN'||modelKey!=='mandalorian'||avatarSha256!==manifest.source.avatarSha256)throw Error('Exact THEMANDALORIAN/model/Avatar required; Beskar and vanity proxies are distinct');
 const signature=await mandalorianRigSignature(bytes);
 if(['boneTreeSha256','geometrySkinSha256','imagesSha256'].some(k=>signature[k]!==manifest.ownerCompatibility.fingerprint[k]))throw Error('Owner Mandalorian reference rig/mesh/skin fingerprint mismatch');
 const receipt=Object.freeze({definition,modelKey,avatarSha256,sha256:await sha256(bytes),signature});receipts.add(receipt);return receipt;
}
export function groundedDecision({receipt,definition,owned,kind}={}){
 if(!receipts.has(receipt)||definition!=='THEMANDALORIAN'||owned!==true)return {enabled:false,reason:'Caller-confirmed owned THEMANDALORIAN and verified exact rig required'};
 const row=manifest.clips[kind];return row?{enabled:row.enabled,reason:row.blocker||null,clearance:manifest.measurements[kind].clearance,entryFamily:row.entryFamily}: {enabled:false,reason:'No recovered native clip'};
}
/** Caller loads bytes on demand from its asset cache. Returned clip is used by
 * the caller's existing mixer only. Asset validity does not schedule a stance
 * change: caller must approve entry/exit family and reserve the entire sweep. */
export async function bindGroundedMandalorianClip(root,bytes,{receipt,definition,owned,kind,eligible,reserveClearance,inspection=false}={}){
 if(!receipts.has(receipt)||definition!=='THEMANDALORIAN'||owned!==true)throw Error('Exact verified rig and caller-confirmed ownership required even for inspection');
 const decision=groundedDecision({receipt,definition,owned,kind});
 if(!decision.enabled&&!inspection)throw Error(decision.reason||'Native contact gate disabled');
 if(eligible!==true||typeof reserveClearance!=='function')throw Error('Caller eligibility and full swept-clearance reservation required');
 const row=manifest.clips[kind];if(!row||await sha256(bytes)!==row.sha256)throw Error('Original converted clip fingerprint mismatch');
 const data=JSON.parse(new TextDecoder().decode(bytes)),names=new Map();root.traverse(n=>{const name=n.userData.nativeBoneName;if(name){if(names.has(name))throw Error('Duplicate native bone');names.set(name,n);}});
 for(const [name,binding] of Object.entries(manifest.ownerCompatibility.bindings)){const n=names.get(name);if(!n)throw Error('Missing exact owner bone '+name);if(n.position.distanceTo(new THREE.Vector3(...binding.position))>1e-6||n.scale.distanceTo(new THREE.Vector3(...binding.scale))>1e-6||1-Math.abs(n.quaternion.dot(new THREE.Quaternion(...binding.quaternion)))>1e-6)throw Error('Owner must stop other motion and restore the verified reference rig before binding '+name);}
 const tracks=data.tracks.map(t=>{const node=names.get(t.bone),width=t.property==='quaternion'?4:3;if(!node||!['position','quaternion','scale'].includes(t.property)||t.values.length!==t.times.length*width||![...t.times,...t.values].every(Number.isFinite))throw Error('Invalid original bone binding');node.matrixAutoUpdate=true;const Track=width===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack;return new Track(`${node.uuid}.${t.property}`,t.times,t.values);});
 if(reserveClearance(decision.clearance)!==true)throw Error('Caller full swept-clearance reservation rejected');
 return new THREE.AnimationClip(data.name,data.duration,tracks);
}
