import * as THREE from 'three';
import {assertNativeScalePlacement,assertNativeSourceNormalization} from './cantina-native-scale.js';

// Vite emits content-hashed URLs; Node audit/tests use the same source paths.
// The try is deliberate: import.meta.glob is a Vite build macro, not a Node API.
let emittedAssets={};
try{emittedAssets=import.meta.glob('./assets/cantina/owned-poses-v2/*',{eager:true,query:'?url',import:'default'});}catch{}
const assetUrl=file=>{if(!/^[a-z0-9_-]+\.(json|glb)$/.test(file))throw Error('Invalid owned asset filename');const key='./assets/cantina/owned-poses-v2/'+file;return new URL(emittedAssets[key]||key,import.meta.url);};
export const OWNED_MOTION_MANIFEST_URL=assetUrl('manifest.json');
// Integration extends availability only. Keep latestConfirmedUnlocks and the
// primary owner's selection order unchanged; never derive ownership from vanity.
export const OWNED_MOTION_MODELS=Object.freeze({LUKESKYWALKER:'luke_ep4',PRINCESSLEIA:'leia_princess',HANSOLO:'han',OLDBENKENOBI:'obiwanep4',MACEWINDU:'macewindu',REY:'reyjakku'});
export const OWNED_MOTION_CLIPS=Object.freeze({walk:'hmn_barpatron_walk',lookleft:'hmn_cantina_standingfidget_lookleft',shoulder:'hmn_cantina_standingfidget_shoulder'});
const fallback=reason=>({enabled:false,fallback:'native-idle-standing',reason,chair:null,prop:null});

/** A model receipt must come from the actual loaded bytes, not a vanity key.
 * freeRadius is the navigation owner's measured unoccupied swept radius.
 * Contact fallback never moves, swaps, seats or attaches a prop to an actor.
 */
export function resolveOwnedMotion({manifest,account,definition,modelKey,modelSha256,avatar,kind,freeRadius=0,floorNormal=[0,1,0]}){
 if(account?.rosterConfirmed!==true||!Array.isArray(account.ownedDefinitions)||!account.ownedDefinitions.includes(definition))return fallback('unconfirmed ownership');
 if(!Object.hasOwn(OWNED_MOTION_MODELS,definition)||OWNED_MOTION_MODELS[definition]!==modelKey)return fallback('unsupported exact UnitDef/rig');
 const rig=manifest?.version===2?manifest.rigs?.[modelKey]:null;
 if(!rig||rig.definition!==definition||rig.modelSha256!==modelSha256||rig.avatar!==avatar)return fallback('model/Avatar fingerprint mismatch');
 if(!Object.hasOwn(OWNED_MOTION_CLIPS,kind))return fallback(rig.contactPolicy.reason);
 const name=OWNED_MOTION_CLIPS[kind],clip=rig.clips[name];
 if(!clip||!(clip.contact.clearanceRadius<=freeRadius))return fallback('insufficient weapon/body swept clearance');
 if(!Array.isArray(floorNormal)||floorNormal.length!==3||floorNormal.some(v=>!Number.isFinite(v))||Math.abs(floorNormal[0])+Math.abs(floorNormal[2])>1e-5||Math.abs(floorNormal[1]-1)>1e-5)return fallback('only a level verified floor is supported');
 return {enabled:true,definition,modelKey,modelSha256,avatar,name,kind,sha256:clip.sha256,
  modelUrl:assetUrl(modelKey+'.glb'),idleUrl:assetUrl(rig.idle.file),idleSha256:rig.idle.sha256,
  url:assetUrl(clip.file),duration:clip.duration,contact:clip.contact,
  loop:kind==='walk',blendSeconds:.35,chair:null,prop:null};
}

/** Call after checking SHA-256 of sidecar bytes against binding.sha256.
 * Strict binding rejects partial skeletons and duplicate named joints.
 */
export function ownedPoseClip(root,data,binding){
 if(!binding?.enabled||data.version!==1||data.name!==binding.name||data.duration!==binding.duration||
    data.rig?.definition!==binding.definition||data.rig?.modelKey!==binding.modelKey||data.rig?.modelSha256!==binding.modelSha256||data.rig?.avatar!==binding.avatar)throw Error('Owned pose identity mismatch');
 const names=new Map();root.traverse(n=>{const name=n.userData.nativeBoneName;if(name)names.set(name,names.has(name)?null:n);});
 const tracks=[],seen=new Set();
 for(const t of data.tracks){
  const n=names.get(t.bone),key=t.bone+'.'+t.property,width=t.property==='quaternion'?4:3;
  if(!n||seen.has(key)||!(t.property==='quaternion'||t.property==='position'&&t.bone==='pelvicJNT'))throw Error('Unsupported/ambiguous owned joint');
  if(!t.times.length||t.values.length!==t.times.length*width||!t.values.every(Number.isFinite)||t.times[0]!==0||t.times.at(-1)!==data.duration||t.times.some((v,i)=>!Number.isFinite(v)||v<0||v>data.duration||(i>0&&v<=t.times[i-1])))throw Error('Invalid owned track span');
  if(width===4)for(let i=0;i<t.values.length;i+=4)if(Math.abs(Math.hypot(...t.values.slice(i,i+4))-1)>1e-5)throw Error('Unnormalized owned rotation');
  seen.add(key);tracks.push(new (width===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack)(`${n.uuid}.${t.property}`,t.times,t.values));n.matrixAutoUpdate=true;
 }
 if(tracks.length!==22)throw Error('Incomplete owned pose');
 return new THREE.AnimationClip(data.name,data.duration,tracks);
}

/** Uses the actor's existing single mixer; caller advances it with capped dt.
 * stop/finished returns to the caller's exact native idle. No seat transitions.
 * Dispose before removing an actor; shared model resources remain caller-owned.
 */
export function assertOwnedPlacement(root){
 root?.parent?.updateWorldMatrix(true,false);root?.updateMatrixWorld(true);
 const contract=root?.userData?.nativeScaleContract;
 if(contract){
  const identity=root.userData.ownedMotionIdentity||root.userData.representativeMotionIdentity;
  if(!identity||identity.modelSha256!==contract.modelSha256||identity.definition!==contract.definition||identity.modelKey!==contract.modelKey)throw Error('Native scale contract does not match verified motion identity');
  let source=null;root.traverse(n=>{if(n.name===contract.normalizationNodeName){if(source)throw Error('Ambiguous normalization source');source=n;}});
  assertNativeSourceNormalization(source,contract,{modelSha256:identity.modelSha256});assertNativeScalePlacement(root,contract);return;
 }
 // updateMatrixWorld invokes SkinnedMesh's bind-matrix refresh; the base
 // updateWorldMatrix traversal alone leaves translated-parent skinning stale.
 const scale=root.getWorldScale(new THREE.Vector3()),up=new THREE.Vector3(0,1,0).applyQuaternion(root.getWorldQuaternion(new THREE.Quaternion()));
 if([scale.x,scale.y,scale.z].some(v=>Math.abs(v-1)>1e-5)||Math.abs(up.x)+Math.abs(up.z)>1e-5||up.y<.99999)throw Error('Owned pose placement requires unit scale and level yaw');
}

/** One shared correction around the actor's ONE mixer update, including blends.
 * contact may combine the verified sole probes of multiple cached actions.
 * No root transform is changed. Caller handles a false return by restoring idle.
 */
export function createOwnedContactGuard(root,{contact}){
 assertOwnedPlacement(root);
 let disposed=false;
 const meshes=new Map();root.traverse(n=>{if(n.isSkinnedMesh)meshes.set(n.name,n);});
 const probes=(contact?.soles||[]).map(p=>({mesh:meshes.get(p.mesh),vertices:p.vertices}));
 // Deterministic skeleton-only consumers can bind without rendering, but the
 // production/browser update hook requires actual skinned contact probes.
 const pelvis=[];root.traverse(n=>{if(n.userData.nativeBoneName==='pelvicJNT')pelvis.push(n);});
 const correction=new THREE.Vector3(),point=new THREE.Vector3(),origin=new THREE.Vector3();
 let state={ok:false,reason:'not sampled',floorY:null,soleY:null,correctionY:0};
 function beforeUpdate(){if(pelvis[0])pelvis[0].position.sub(correction);correction.set(0,0,0);}
 function afterUpdate(floorY){
  if(disposed||!Number.isFinite(floorY)||pelvis.length!==1||!probes.length||probes.some(p=>!p.mesh))throw Error('Verified skinned floor probes required');
  assertOwnedPlacement(root);for(const p of probes)p.mesh.skeleton.update();
  let sole=Infinity;
  for(const p of probes)for(const index of p.vertices){if(!Number.isSafeInteger(index)||index<0||index>=p.mesh.geometry.attributes.position.count)throw Error('Invalid sole probe');p.mesh.getVertexPosition(index,point);point.applyMatrix4(p.mesh.matrixWorld);sole=Math.min(sole,point.y);}
  const dy=floorY-sole;
  const limit=root.userData.nativeScaleContract?.toWorldLength(.15)??.15;
  state={ok:Number.isFinite(dy)&&Math.abs(dy)<=limit,reason:null,floorY,soleY:sole,correctionY:dy,correctionLimit:limit};
  if(!state.ok){state.reason='sole correction exceeds declared local 0.15-unit limit';return false;}
  const parent=pelvis[0].parent.matrixWorld.clone().invert();origin.set(0,0,0).applyMatrix4(parent);correction.set(0,dy,0).applyMatrix4(parent).sub(origin);
  pelvis[0].position.add(correction);root.updateMatrixWorld(true);for(const p of probes)p.mesh.skeleton.update();return true;
 }
 return {beforeUpdate,afterUpdate,get state(){return {...state};},dispose(){if(disposed)return;beforeUpdate();disposed=true;}};
}

export function createOwnedPoseSession(root,{mixer,idleAction,binding,data}){
 assertOwnedPlacement(root);
 const clip=ownedPoseClip(root,data,binding),action=mixer.clipAction(clip),blend=binding.blendSeconds;
 action.setLoop(binding.loop?THREE.LoopRepeat:THREE.LoopOnce,binding.loop?Infinity:1);action.clampWhenFinished=!binding.loop;
 let active=false,disposed=false;
 const guard=createOwnedContactGuard(root,{contact:data.contact});
 const beforeUpdate=()=>guard.beforeUpdate();
 const afterUpdate=floorY=>{const ok=guard.afterUpdate(floorY);if(!ok)stop();return ok;};
 const stop=()=>{if(!active||disposed)return;active=false;idleAction.enabled=true;idleAction.setEffectiveTimeScale(1).setEffectiveWeight(1).play();action.crossFadeTo(idleAction,blend,false);};
 const finished=e=>{if(e.action===action)stop();};mixer.addEventListener('finished',finished);
 return {clip,action,beforeUpdate,afterUpdate,update(dt,floorY){if(disposed)return false;beforeUpdate();mixer.update(Math.max(0,Math.min(.1,Number.isFinite(dt)?dt:0)));return afterUpdate(floorY);},get active(){return active;},play(){if(disposed||active)return false;active=true;action.stopFading().reset().setEffectiveWeight(1).setEffectiveTimeScale(1).play();idleAction.crossFadeTo(action,blend,false);return true;},stop,
  dispose(){if(disposed)return;guard.dispose();stop();disposed=true;mixer.removeEventListener('finished',finished);action.stop();mixer.uncacheAction(clip,root);mixer.uncacheClip(clip);idleAction.stopFading().setEffectiveWeight(1).play();}};
}
