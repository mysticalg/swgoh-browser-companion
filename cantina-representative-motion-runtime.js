import * as THREE from 'three';
import {nativeAnimationClip} from './native-animation.js';
import {createOwnedContactGuard} from './cantina-owned-motion-catalogue.js';
import {REPRESENTATIVE_MOTION_MANIFEST_URL,REPRESENTATIVE_MOTION_CLIPS,resolveRepresentativeMotion,representativePoseClip} from './cantina-representative-motion-catalogue.js';

const exact=Object.freeze({portraitId:'PLAYERPORTRAIT_VISAS',definition:'VISASMARR',modelKey:'visas_marr',avatar:'545065041599138601'});
const roots=new WeakMap(),hashPattern=/^[a-f0-9]{64}$/;
const supports=value=>value?.portraitId===exact.portraitId&&value?.definition===exact.definition&&value?.modelKey===exact.modelKey;
const selected=patron=>supports({...patron,portraitId:patron?.account?.portraitId})&&(patron.portraitId===undefined||patron.portraitId===exact.portraitId);
const accountKey=account=>account.allyCode??account.accountKey??account.id??account;
const freeze=value=>{if(value&&typeof value==='object'&&!Object.isFrozen(value)){Object.values(value).forEach(freeze);Object.freeze(value);}return value;};
const parse=buffer=>JSON.parse(new TextDecoder().decode(buffer));
const identityMatches=(value,receipt)=>value&&['portraitId','definition','modelKey','modelSha256','avatar','avatarSha256'].every(key=>value[key]===receipt[key]);

// Retain the exact native idle's weapon/scale tracks as well as its pelvis track.
// nativeAnimationClip alone permits unmatched joints, so check completeness here.
function exactIdleClip(root,data,receipt){
 if(data?.version!==1||data.name!=='hmn_sbr_visasmarr_idle'||!identityMatches(data.rig,receipt)||!Number.isFinite(data.duration)||!(data.duration>0)||!Array.isArray(data.tracks)||data.tracks.length!==28)throw Error('Representative native idle identity mismatch');
 const seen=new Set();
 for(const track of data.tracks){
  const width=track.property==='quaternion'?4:3,key=track.bone+'.'+track.property;
  if(seen.has(key)||!['quaternion','position','scale'].includes(track.property)||!track.times?.length||track.values?.length!==track.times.length*width||!track.values.every(Number.isFinite)||track.times.some((time,i)=>!Number.isFinite(time)||time<0||time>data.duration+1e-6||(i>0&&time<=track.times[i-1])))throw Error('Invalid representative native idle track');
  if(width===4)for(let i=0;i<track.values.length;i+=4)if(Math.abs(Math.hypot(...track.values.slice(i,i+4))-1)>1e-5)throw Error('Unnormalized representative idle rotation');
  seen.add(key);
 }
 const clip=nativeAnimationClip(root,data);if(clip.tracks.length!==data.tracks.length)throw Error('Incomplete representative native idle skeleton');return clip;
}

function disposeTemplate(root){
 const geometry=new Set(),materials=new Set(),textures=new Set(),skeletons=new Set();
 root.traverse(node=>{if(node.geometry)geometry.add(node.geometry);if(node.skeleton)skeletons.add(node.skeleton);for(const material of [node.material].flat().filter(Boolean))materials.add(material);});
 for(const material of materials){for(const value of Object.values(material))if(value?.isTexture)textures.add(value);for(const uniform of Object.values(material.uniforms||{}))for(const value of [uniform?.value].flat())if(value?.isTexture)textures.add(value);}
 skeletons.forEach(s=>s.dispose());textures.forEach(t=>t.dispose());materials.forEach(m=>m.dispose());geometry.forEach(g=>g.dispose());
}

/** Cosmetic selected-portrait motion only. No roster/unlock evidence is consumed
 * or produced. The owner still selects actors, reserves routes and drives frames.
 */
export function createRepresentativeMotionLibrary({loader,prepareAvatarRender,fetcher=globalThis.fetch,crypto=globalThis.crypto}={}){
 if(typeof loader?.parseAsync!=='function'||typeof fetcher!=='function'||!crypto?.subtle)throw Error('Representative motion requires loader, fetch and SHA-256');
 const templates=new Set(),released=new WeakSet(),motions=new Set();
 let manifestPromise,assetPromise,disposed=false;
 const live=()=>{if(disposed)throw Error('Representative motion library disposed');};
 const release=template=>{templates.delete(template);if(!released.has(template)){released.add(template);disposeTemplate(template);}};
 async function bytes(url){const response=await fetcher(url);if(!response?.ok)throw Error(`Representative asset unavailable (${response?.status??'no response'})`);return response.arrayBuffer();}
 async function verified(url,expected){
  if(!hashPattern.test(expected))throw Error('Invalid representative asset fingerprint');
  const buffer=await bytes(url),digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)),v=>v.toString(16).padStart(2,'0')).join('');
  if(digest!==expected)throw Error('Representative asset SHA-256 mismatch');return buffer;
 }
 async function loadAssets(){
  if(!manifestPromise){const promise=bytes(REPRESENTATIVE_MOTION_MANIFEST_URL).then(parse).then(freeze).catch(error=>{if(manifestPromise===promise)manifestPromise=undefined;throw error;});manifestPromise=promise;}
  const manifest=await manifestPromise;live();const rig=manifest.rigs?.[exact.modelKey];
  if(manifest.version!==1||manifest.scope!=='vanity-representative-only'||manifest.ownershipEvidence!==false||!rig||!supports({...rig,modelKey:exact.modelKey})||rig.appearanceOnly!==true||rig.avatar!==exact.avatar||!hashPattern.test(rig.avatarSha256)||rig.modelFile!==`assets/cantina/representative-motion/${exact.modelKey}.glb`||rig.idle?.file!==`${exact.modelKey}-idle.json`||rig.idle.name!=='hmn_sbr_visasmarr_idle')throw Error('Representative manifest exact-portrait identity mismatch');
  const radius=Math.max(rig.idle.contact?.clearanceRadius??NaN,...Object.values(REPRESENTATIVE_MOTION_CLIPS).map(name=>rig.clips?.[name]?.contact?.clearanceRadius??NaN))+.12;
  if(!Number.isFinite(radius)||radius<=0)throw Error('Representative swept clearance missing');
  const receipt=freeze({...exact,modelSha256:rig.modelSha256,avatarSha256:rig.avatarSha256,appearanceOnly:true,ownershipEvidence:false});
  const bindings=Object.keys(REPRESENTATIVE_MOTION_CLIPS).map(kind=>resolveRepresentativeMotion({manifest,...receipt,kind,freeRadius:radius,floorNormal:[0,1,0]}));
  if(bindings.some(b=>!b.enabled))throw Error('Representative exact motion binding rejected');
  for(const binding of bindings)if(rig.clips[binding.name].file!==`${exact.modelKey}-${binding.name}.json`)throw Error('Representative asset path mismatch');
  // Verify every selected file before even parsing the GLB.
  const [modelBytes,idleBytes,...poseBytes]=await Promise.all([verified(bindings[0].modelUrl,rig.modelSha256),verified(bindings[0].idleUrl,rig.idle.sha256),...bindings.map(b=>verified(b.url,b.sha256))]);
  live();const idleData=freeze(parse(idleBytes)),poseData=poseBytes.map(buffer=>freeze(parse(buffer)));
  let template;
  try{
   const gltf=await loader.parseAsync(modelBytes,new URL('.',bindings[0].modelUrl).href);template=gltf.scene;
   if(!template?.isObject3D)throw Error('Representative model scene missing');templates.add(template);live();
   if(prepareAvatarRender)await prepareAvatarRender(gltf);live();
   exactIdleClip(template,idleData,receipt);poseData.forEach((data,i)=>representativePoseClip(template,data,bindings[i]));
   // Identical parsed native bytes, including its own weapon/contact tracks.
   template.userData.nativeAnimation=idleData;template.userData.representativeMotionIdentity=receipt;
   return {template,idleData,walkData:poseData[0],poses:Object.freeze(poseData.slice(1)),poseData,bindings,radius,receipt};
  }catch(error){if(template)release(template);throw error;}
 }
 function createMotion(record,patron,root,seed=0,{floorY,onUnsafe}={}){
  live();if(!selected(patron))throw Error('Representative motion requires the exact selected Visas portrait');
  const identity=root?.userData?.representativeMotionIdentity;
  if(!identityMatches(identity,record.receipt)||identity.appearanceOnly!==true||identity.ownershipEvidence!==false)throw Error('Actor is not a clone of the verified representative model');
  if(!Number.isFinite(floorY)&&typeof floorY!=='function')throw Error('Representative motion requires actual world-space floorY');
  const boundAccount=accountKey(patron.account),owner=roots.get(root);if(owner){if(owner.library!==library||owner.account!==boundAccount)throw Error('Actor already owns another representative mixer/account');return owner.motion;}
  const idleClip=exactIdleClip(root,record.idleData,record.receipt),clips=[idleClip,...record.poseData.map((data,i)=>representativePoseClip(root,data,record.bindings[i]))];
  const soles=new Map();for(const data of [record.idleData,...record.poseData])for(const sole of data.contact.soles){if(!soles.has(sole.mesh))soles.set(sole.mesh,new Set());sole.vertices.forEach(v=>soles.get(sole.mesh).add(v));}
  // This imported guard concerns geometry/placement only, never roster ownership.
  const guard=createOwnedContactGuard(root,{contact:{soles:[...soles].map(([mesh,vertices])=>({mesh,vertices:[...vertices]}))}});
  const mixer=new THREE.AnimationMixer(root),actions=new Map(clips.map((clip,i)=>{const action=mixer.clipAction(clip),loop=i<2;action.setLoop(loop?THREE.LoopRepeat:THREE.LoopOnce,loop?Infinity:1);action.clampWhenFinished=!loop;return [clip.name,action];}));
  const idle=actions.get(idleClip.name),outgoing=new Map(),samples=idleClip.tracks.map(track=>{const separator=track.name.lastIndexOf('.');return {node:root.getObjectByProperty('uuid',track.name.slice(0,separator)),property:track.name.slice(separator+1),interpolant:track.createInterpolant()};});
  let active=null,previous=null,elapsed=0,dead=false,disabled=false,unsafeReason=null;
  function restoreIdle(){for(const {node,property,interpolant} of samples)node[property].fromArray(interpolant.evaluate(idle.time%idleClip.duration));root.parent?.updateWorldMatrix(true,false);root.updateMatrixWorld(true);}
  function unsafe(reason){
   if(disabled||dead)return;disabled=true;unsafeReason=reason;guard.beforeUpdate();outgoing.clear();for(const action of actions.values())action.stopFading().stop();
   idle.enabled=true;idle.setEffectiveTimeScale(1).setEffectiveWeight(1).play();active=idle;restoreIdle();
   if(typeof onUnsafe==='function')onUnsafe({reason,...record.receipt,contactState:guard.state});
  }
  function play(name,duration=.35){
   if(dead||disabled)return false;const next=actions.get(name);if(!next||next===active)return false;
   const blend=Number.isFinite(duration)?THREE.MathUtils.clamp(duration,0,.35):.35;
   next.stopFading().reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();outgoing.delete(next);
   for(const action of actions.values())if(action!==next&&action.isScheduled()){action.stopFading();if(blend){action.fadeOut(blend);outgoing.set(action,elapsed+blend);}else{action.stop();outgoing.delete(action);}}
   if(active&&blend)next.fadeIn(blend);active=next;return true;
  }
  const finished=event=>{if(event.action===active&&active!==idle&&active!==actions.get(record.walkData.name))play(idleClip.name);};
  mixer.addEventListener('finished',finished);play(idleClip.name,0);idle.time=(Number.isFinite(seed)?Math.abs(seed)*.371:0)%idleClip.duration;restoreIdle();
  const motion={name:idleClip.name,mixer,play,get currentClip(){return active?.getClip().name||idleClip.name;},get disabled(){return disabled;},get contactState(){return {...guard.state,disabled,reason:unsafeReason||guard.state.reason};},
   sample(seconds){
    if(dead)return false;const now=Number.isFinite(seconds)?seconds:previous,dt=previous===null||now===null?0:Math.max(0,Math.min(.1,now-previous));if(Number.isFinite(now))previous=now;elapsed+=dt;
    guard.beforeUpdate();root.parent?.updateWorldMatrix(true,false);root.updateMatrixWorld(true);mixer.update(dt);
    for(const [action,until] of outgoing)if(elapsed>=until){action.stop();outgoing.delete(action);}
    if(disabled)return false;
    // Account switches fail closed even when the caller accidentally retains an actor.
    if(!selected(patron)||accountKey(patron.account)!==boundAccount){unsafe('selected account/portrait changed');return false;}
    try{if(!guard.afterUpdate(typeof floorY==='function'?floorY(root):floorY))unsafe(guard.state.reason);}catch(error){unsafe(error.message);}
    return !disabled;
   },
   dispose(){if(dead)return;guard.dispose();dead=true;mixer.removeEventListener('finished',finished);outgoing.clear();mixer.stopAllAction();mixer.uncacheRoot(root);roots.delete(root);motions.delete(motion);}
  };
  roots.set(root,{library,account:boundAccount,motion});motions.add(motion);return motion;
 }
 const library={supports,
  async load(patron){
   live();if(!selected(patron))throw Error('Representative motion requires the exact selected Visas portrait');const key=accountKey(patron.account);
   if(!assetPromise){const promise=loadAssets().catch(error=>{if(assetPromise===promise)assetPromise=undefined;throw error;});assetPromise=promise;}
   const record=await assetPromise;live();if(!selected(patron)||accountKey(patron.account)!==key)throw Error('Selected representative changed while loading');
   return Object.freeze({template:record.template,idleData:record.idleData,walkData:record.walkData,poses:record.poses,radius:record.radius,createMotion:(root,seed,options)=>createMotion(record,patron,root,seed,options)});
  },
  dispose(){if(disposed)return;disposed=true;for(const motion of [...motions])motion.dispose();for(const template of [...templates])release(template);assetPromise=undefined;}
 };
 return library;
}
