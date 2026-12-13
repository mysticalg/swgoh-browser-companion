import * as THREE from 'three';

// Vite emits content-hashed URLs; Node audit/tests use the same source paths.
// The try is deliberate: import.meta.glob is a Vite build macro, not a Node API.
let emittedAssets={};
try{emittedAssets=import.meta.glob('./assets/cantina/representative-motion/*',{eager:true,query:'?url',import:'default'});}catch{}
const assetUrl=file=>{if(!/^[a-z0-9_-]+\.(json|glb)$/.test(file))throw Error('Invalid representative asset filename');const key='./assets/cantina/representative-motion/'+file;return new URL(emittedAssets[key]||key,import.meta.url);};
export const REPRESENTATIVE_MOTION_MANIFEST_URL=assetUrl('manifest.json');
// Selected cosmetic appearances only. This module never establishes ownership.
export const REPRESENTATIVE_MOTION_MODELS=Object.freeze({PLAYERPORTRAIT_VISAS:'visas_marr'});
export const REPRESENTATIVE_MOTION_CLIPS=Object.freeze({walk:'hmn_barpatron_walk',lookleft:'hmn_cantina_standingfidget_lookleft',shoulder:'hmn_cantina_standingfidget_shoulder'});
const fallback=reason=>({enabled:false,fallback:'native-idle-standing',reason,chair:null,prop:null});

/** Use a verified byte receipt from loadRepresentativeModel below.
 * freeRadius is the navigation owner's measured unoccupied swept radius.
 * Contact fallback never moves, swaps, seats or attaches a prop to an actor.
 */
export function resolveRepresentativeMotion({manifest,portraitId,definition,modelKey,modelSha256,avatar,avatarSha256,kind,freeRadius=0,floorNormal=[0,1,0]}){
 if(!Object.hasOwn(REPRESENTATIVE_MOTION_MODELS,portraitId)||REPRESENTATIVE_MOTION_MODELS[portraitId]!==modelKey||definition!=='VISASMARR')return fallback('unsupported direct portrait/UnitDef identity');
 const rig=manifest?.version===1&&manifest.scope==='vanity-representative-only'&&manifest.ownershipEvidence===false?manifest.rigs?.[modelKey]:null;
 if(!rig||rig.portraitId!==portraitId||rig.definition!==definition||rig.modelSha256!==modelSha256||rig.avatar!==avatar||rig.avatarSha256!==avatarSha256)return fallback('model/Avatar fingerprint mismatch');
 if(!Object.hasOwn(REPRESENTATIVE_MOTION_CLIPS,kind))return fallback(rig.contactPolicy.reason);
 const name=REPRESENTATIVE_MOTION_CLIPS[kind],clip=rig.clips[name];
 const requiredFreeRadius=clip?Math.max(clip.contact.clearanceRadius,rig.idle.contact.clearanceRadius)+.12:Infinity;
 if(!clip||!Number.isFinite(freeRadius)||!(requiredFreeRadius<=freeRadius))return fallback('insufficient weapon/body swept clearance');
 if(!Array.isArray(floorNormal)||floorNormal.length!==3||floorNormal.some(v=>!Number.isFinite(v))||Math.abs(floorNormal[0])+Math.abs(floorNormal[2])>1e-5||Math.abs(floorNormal[1]-1)>1e-5)return fallback('only a level verified floor is supported');
 return {enabled:true,appearanceOnly:true,ownershipEvidence:false,portraitId,definition,modelKey,modelSha256,avatar,avatarSha256,name,kind,sha256:clip.sha256,
  modelUrl:assetUrl(modelKey+'.glb'),idleUrl:assetUrl(rig.idle.file),idleSha256:rig.idle.sha256,
  url:assetUrl(clip.file),duration:clip.duration,contact:clip.contact,requiredFreeRadius,
  loop:kind==='walk',blendSeconds:.35,chair:null,prop:null};
}

/** Call after checking SHA-256 of sidecar bytes against binding.sha256.
 * Strict binding rejects partial skeletons and duplicate named joints.
 */
export function representativePoseClip(root,data,binding){
 if(!binding?.enabled||data.version!==1||data.name!==binding.name||data.duration!==binding.duration||
    data.rig?.portraitId!==binding.portraitId||data.rig?.avatarSha256!==binding.avatarSha256||data.rig?.definition!==binding.definition||data.rig?.modelKey!==binding.modelKey||data.rig?.modelSha256!==binding.modelSha256||data.rig?.avatar!==binding.avatar)throw Error('Representative pose identity mismatch');
 const names=new Map();root.traverse(n=>{const name=n.userData.nativeBoneName;if(name)names.set(name,names.has(name)?null:n);});
 const tracks=[],seen=new Set();
 for(const t of data.tracks){
  const n=names.get(t.bone),key=t.bone+'.'+t.property,width=t.property==='quaternion'?4:3;
  if(!n||seen.has(key)||!(t.property==='quaternion'||t.property==='position'&&t.bone==='pelvicJNT'))throw Error('Unsupported/ambiguous representative joint');
  if(!t.times.length||t.values.length!==t.times.length*width||!t.values.every(Number.isFinite)||t.times[0]!==0||t.times.at(-1)!==data.duration||t.times.some((v,i)=>!Number.isFinite(v)||v<0||v>data.duration||(i>0&&v<=t.times[i-1])))throw Error('Invalid representative track span');
  if(width===4)for(let i=0;i<t.values.length;i+=4)if(Math.abs(Math.hypot(...t.values.slice(i,i+4))-1)>1e-5)throw Error('Unnormalized representative rotation');
  seen.add(key);tracks.push(new (width===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack)(`${n.uuid}.${t.property}`,t.times,t.values));n.matrixAutoUpdate=true;
 }
 if(tracks.length!==22)throw Error('Incomplete representative pose');
 return new THREE.AnimationClip(data.name,data.duration,tracks);
}

/** Uses the actor's existing single mixer; caller advances it with capped dt.
 * stop/finished returns to the caller's exact native idle. No seat transitions.
 * Dispose before removing an actor; shared model resources remain caller-owned.
 */
export function createRepresentativePoseSession(root,{mixer,idleAction,binding,data}){
 const scale=root.getWorldScale(new THREE.Vector3()),up=new THREE.Vector3(0,1,0).applyQuaternion(root.getWorldQuaternion(new THREE.Quaternion()));
 if([scale.x,scale.y,scale.z].some(v=>Math.abs(v-1)>1e-5)||Math.abs(up.x)+Math.abs(up.z)>1e-5||up.y<.99999)throw Error('Representative pose placement requires unit scale and level yaw');
 const clip=representativePoseClip(root,data,binding),action=mixer.clipAction(clip),blend=binding.blendSeconds;
 action.setLoop(binding.loop?THREE.LoopRepeat:THREE.LoopOnce,binding.loop?Infinity:1);action.clampWhenFinished=!binding.loop;
 let active=false,disposed=false;
 const meshes=new Map();root.traverse(n=>{if(n.isSkinnedMesh)meshes.set(n.name,n);});
 const probes=(data.contact.soles||[]).map(p=>({mesh:meshes.get(p.mesh),vertices:p.vertices}));
 // Deterministic skeleton-only consumers can bind without rendering, but the
 // production/browser update hook requires actual skinned contact probes.
 const pelvis=[];root.traverse(n=>{if(n.userData.nativeBoneName==='pelvicJNT')pelvis.push(n);});
 const correction=new THREE.Vector3(),point=new THREE.Vector3(),origin=new THREE.Vector3();
 function beforeUpdate(){if(pelvis[0])pelvis[0].position.sub(correction);correction.set(0,0,0);}
 function afterUpdate(floorY){
  if(disposed||!Number.isFinite(floorY)||!probes.length||probes.some(p=>!p.mesh))throw Error('Verified skinned floor probes required');
  root.updateMatrixWorld(true);for(const p of probes)p.mesh.skeleton.update();
  let sole=Infinity;
  for(const p of probes)for(const index of p.vertices){if(!Number.isSafeInteger(index)||index<0||index>=p.mesh.geometry.attributes.position.count)throw Error('Invalid sole probe');p.mesh.getVertexPosition(index,point);point.applyMatrix4(p.mesh.matrixWorld);sole=Math.min(sole,point.y);}
  const dy=floorY-sole;
  if(!Number.isFinite(dy)||Math.abs(dy)>.15){stop();return false;}
  const parent=pelvis[0].parent.matrixWorld.clone().invert();origin.set(0,0,0).applyMatrix4(parent);correction.set(0,dy,0).applyMatrix4(parent).sub(origin);
  pelvis[0].position.add(correction);root.updateMatrixWorld(true);for(const p of probes)p.mesh.skeleton.update();return true;
 }
 const stop=()=>{if(!active||disposed)return;active=false;idleAction.enabled=true;idleAction.setEffectiveTimeScale(1).setEffectiveWeight(1).play();action.crossFadeTo(idleAction,blend,false);};
 const finished=e=>{if(e.action===action)stop();};mixer.addEventListener('finished',finished);
 return {clip,action,beforeUpdate,afterUpdate,update(dt,floorY){if(disposed)return false;beforeUpdate();mixer.update(Math.max(0,Math.min(.1,Number.isFinite(dt)?dt:0)));return afterUpdate(floorY);},get active(){return active;},play(){if(disposed||active)return false;active=true;action.stopFading().reset().setEffectiveWeight(1).setEffectiveTimeScale(1).play();idleAction.crossFadeTo(action,blend,false);return true;},stop,
  dispose(){if(disposed)return;beforeUpdate();stop();disposed=true;mixer.removeEventListener('finished',finished);action.stop();mixer.uncacheAction(clip,root);mixer.uncacheClip(clip);idleAction.stopFading().setEffectiveWeight(1).play();}};
}

/** Local immutable asset loader. Inject GLTFLoader; no account or scene side effects.
 * Returns an appearance receipt, never an owned roster membership receipt.
 */
export async function loadRepresentativeModel({manifest,portraitId,loader,fetchAsset=globalThis.fetch}){
 const key=Object.hasOwn(REPRESENTATIVE_MOTION_MODELS,portraitId)?REPRESENTATIVE_MOTION_MODELS[portraitId]:null;
 const r=manifest?.rigs?.[key];
 if(!r||r.portraitId!==portraitId||manifest.version!==1||manifest.scope!=='vanity-representative-only'||manifest.ownershipEvidence!==false)throw Error('Unsupported representative identity');
 const read=async(file,sha)=>{
  if(!/^[a-f0-9]{64}$/.test(sha))throw Error('Missing asset hash');
  const response=await fetchAsset(assetUrl(file));if(!response.ok)throw Error('Representative asset fetch failed');
  const bytes=await response.arrayBuffer();
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(v=>v.toString(16).padStart(2,'0')).join('');
  if(digest!==sha)throw Error('Representative asset hash mismatch');return bytes;
 };
 const modelBytes=await read(key+'.glb',r.modelSha256),idleBytes=await read(r.idle.file,r.idle.sha256);
 const gltf=await loader.parseAsync(modelBytes,''),root=gltf.scene;
 const names=new Map();root.traverse(n=>{const name=n.userData.nativeBoneName;if(name)names.set(name,names.has(name)?null:n);});
 const data=JSON.parse(new TextDecoder().decode(idleBytes)),seen=new Set();
 const tracks=data.tracks.map(t=>{
  const n=names.get(t.bone),w=t.property==='quaternion'?4:3,k=t.bone+'.'+t.property;
  if(!n||seen.has(k)||!['quaternion','position','scale'].includes(t.property)||!t.times.length||t.values.length!==t.times.length*w||!t.values.every(Number.isFinite)||t.times.some((v,i)=>!Number.isFinite(v)||v<0||(i>0&&v<=t.times[i-1])))throw Error('Invalid exact idle track');
  seen.add(k);n.matrixAutoUpdate=true;
  return new (w===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack)(n.uuid+'.'+t.property,t.times,t.values);
 });
 const idleClip=new THREE.AnimationClip(data.name,data.duration,tracks);
 const receipt={portraitId,definition:r.definition,modelKey:key,modelSha256:r.modelSha256,avatar:r.avatar,avatarSha256:r.avatarSha256,appearanceOnly:true,ownershipEvidence:false};
 return {root,gltf,idleClip,receipt,idleContact:r.idle.contact,async loadMotion(kind,placement){
  const binding=resolveRepresentativeMotion({manifest,...receipt,freeRadius:placement?.freeRadius,floorNormal:placement?.floorNormal,kind});
  if(!binding.enabled)return {binding,data:null};
  const bytes=await read(r.clips[binding.name].file,binding.sha256);
  const motion=JSON.parse(new TextDecoder().decode(bytes));
  representativePoseClip(root,motion,binding);return {binding,data:motion};
 }};
}
