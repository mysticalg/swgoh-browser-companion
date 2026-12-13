import * as THREE from 'three';
import {nativeAnimationClip} from './native-animation.js';
import {OWNED_MOTION_MODELS,OWNED_MOTION_CLIPS,OWNED_MOTION_MANIFEST_URL,resolveOwnedMotion,ownedPoseClip,createOwnedContactGuard} from './cantina-owned-motion-catalogue.js';

const rootOwners=new WeakMap();
const digestPattern=/^[a-f0-9]{64}$/;
const freeze=value=>{if(value&&typeof value==='object'&&!Object.isFrozen(value)){Object.values(value).forEach(freeze);Object.freeze(value);}return value;};
const owns=patron=>patron?.account?.rosterConfirmed===true&&Array.isArray(patron.account.ownedDefinitions)&&patron.account.ownedDefinitions.includes(patron.definition)&&Object.hasOwn(OWNED_MOTION_MODELS,patron.definition)&&OWNED_MOTION_MODELS[patron.definition]===patron.modelKey;
const accountIdentity=account=>account.allyCode??account.accountKey??account.id??account;
const json=bytes=>JSON.parse(new TextDecoder().decode(bytes));

function disposeTemplates(templates){
 const geometries=new Set(),materials=new Set(),textures=new Set(),skeletons=new Set();
 for(const root of templates)root.traverse(node=>{
  if(node.geometry)geometries.add(node.geometry);
  if(node.skeleton)skeletons.add(node.skeleton);
  for(const material of [node.material].flat().filter(Boolean))materials.add(material);
 });
 for(const material of materials){
  for(const value of Object.values(material))if(value?.isTexture)textures.add(value);
  for(const uniform of Object.values(material.uniforms||{}))for(const value of [uniform?.value].flat())if(value?.isTexture)textures.add(value);
 }
 skeletons.forEach(s=>s.dispose());textures.forEach(t=>t.dispose());materials.forEach(m=>m.dispose());geometries.forEach(g=>g.dispose());
}

/** Lazy exact-rig assets only; the caller skeleton-clones template at unit scale.
 * No account selection, root movement, frame loop, timer or game request lives here.
 */
export function createOwnedMotionLibrary({loader,prepareAvatarRender,fetcher=globalThis.fetch,crypto=globalThis.crypto}={}){
 if(typeof loader?.parseAsync!=='function'||typeof fetcher!=='function'||!crypto?.subtle)throw Error('Owned motion requires loader, fetch and SHA-256');
 const cache=new Map(),templates=new Set(),released=new WeakSet(),motions=new Set();
 let manifestPromise,disposed=false;
 const ensureLive=()=>{if(disposed)throw Error('Owned motion library disposed');};
 const release=template=>{templates.delete(template);if(!released.has(template)){released.add(template);disposeTemplates([template]);}};
 async function bytes(url){const response=await fetcher(url);if(!response?.ok)throw Error(`Owned motion asset unavailable (${response?.status??'no response'})`);return response.arrayBuffer();}
 async function verified(url,expected){
  if(!digestPattern.test(expected))throw Error('Invalid owned asset fingerprint');
  const buffer=await bytes(url),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)),v=>v.toString(16).padStart(2,'0')).join('');
  if(hash!==expected)throw Error('Owned asset SHA-256 mismatch');
  return buffer;
 }
 async function assets(patron){
  if(!manifestPromise){const promise=bytes(OWNED_MOTION_MANIFEST_URL).then(json).then(freeze).catch(error=>{if(manifestPromise===promise)manifestPromise=undefined;throw error;});manifestPromise=promise;}
  const manifest=await manifestPromise;ensureLive();
  const rig=manifest.version===2?manifest.rigs?.[patron.modelKey]:null;
  if(!rig||rig.definition!==patron.definition||rig.modelFile!==`assets/cantina/owned-poses-v2/${patron.modelKey}.glb`||rig.idle?.file!==`${patron.modelKey}-idle.json`||typeof rig.avatar!=='string'||!/^[-]?\d+$/.test(rig.avatar))throw Error('Owned manifest exact-rig identity mismatch');
  const radius=Math.max(...Object.values(OWNED_MOTION_CLIPS).map(name=>rig.clips?.[name]?.contact?.clearanceRadius??NaN));
  if(!Number.isFinite(radius)||radius<=0)throw Error('Owned manifest swept clearance missing');
  const bindings=Object.keys(OWNED_MOTION_CLIPS).map(kind=>resolveOwnedMotion({manifest,...patron,modelSha256:rig.modelSha256,avatar:rig.avatar,kind,freeRadius:radius,floorNormal:[0,1,0]}));
  if(bindings.some(b=>!b.enabled))throw Error('Owned motion binding rejected');
  for(const binding of bindings)if(rig.clips[binding.name].file!==`${patron.modelKey}-${binding.name}.json`)throw Error('Owned motion asset path mismatch');
  // Check EVERY selected asset before the model is handed to GLTFLoader.
  const [modelBytes,idleBytes,...clipBytes]=await Promise.all([verified(bindings[0].modelUrl,rig.modelSha256),verified(bindings[0].idleUrl,rig.idle.sha256),...bindings.map(b=>verified(b.url,b.sha256))]);
  ensureLive();
  const idleData=freeze(json(idleBytes)),poseData=clipBytes.map(buffer=>freeze(json(buffer)));
  if(idleData.version!==1||idleData.name!==rig.idle.name||!(idleData.duration>0)||!Array.isArray(idleData.tracks))throw Error('Owned native idle identity mismatch');
  let template;
  try{
   const gltf=await loader.parseAsync(modelBytes,new URL('.',bindings[0].modelUrl).href);
   template=gltf.scene;if(!template?.isObject3D)throw Error('Owned model scene missing');
   templates.add(template);ensureLive();
   if(prepareAvatarRender)await prepareAvatarRender(gltf);
   ensureLive();
   // Compile now too: wrong skeleton/sidecar identities never reach the owner.
   nativeAnimationClip(template,idleData);poseData.forEach((data,i)=>ownedPoseClip(template,data,bindings[i]));
   template.userData.nativeAnimation=idleData;
   template.userData.ownedMotionIdentity=freeze({definition:patron.definition,modelKey:patron.modelKey,modelSha256:rig.modelSha256,avatar:rig.avatar});
   return {template,idleData,walkData:poseData[0],poses:Object.freeze(poseData.slice(1)),radius,bindings,poseData};
  }catch(error){if(template)release(template);throw error;}
 }
 function createMotion(record,patron,root,seed=0,{floorY,onUnsafe}={}){
  ensureLive();if(!owns(patron))throw Error('Owned motion requires confirmed exact ownership');
  const identity=root?.userData?.ownedMotionIdentity,binding=record.bindings[0];
  if(patron.definition!==binding.definition||patron.modelKey!==binding.modelKey||!identity||identity.definition!==binding.definition||identity.modelKey!==binding.modelKey||identity.modelSha256!==binding.modelSha256||identity.avatar!==binding.avatar)throw Error('Actor is not a clone of the verified owned model');
  if(!Number.isFinite(floorY)&&typeof floorY!=='function')throw Error('Owned motion requires actual world-space floorY');
  const owner=rootOwners.get(root);
  if(owner){if(owner.library!==library||owner.modelKey!==patron.modelKey||owner.account!==accountIdentity(patron.account))throw Error('Actor already owns another motion mixer/account');return owner.motion;}
  const idleClip=nativeAnimationClip(root,record.idleData),clips=[idleClip,...record.poseData.map((data,i)=>ownedPoseClip(root,data,record.bindings[i]))];
  const soles=new Map();for(const data of record.poseData)for(const sole of data.contact.soles){if(!soles.has(sole.mesh))soles.set(sole.mesh,new Set());sole.vertices.forEach(v=>soles.get(sole.mesh).add(v));}
  const guard=createOwnedContactGuard(root,{contact:{soles:[...soles].map(([mesh,vertices])=>({mesh,vertices:[...vertices]}))}});
  const mixer=new THREE.AnimationMixer(root),actions=new Map(clips.map((clip,i)=>{
   const action=mixer.clipAction(clip),loop=i<2;action.setLoop(loop?THREE.LoopRepeat:THREE.LoopOnce,loop?Infinity:1);action.clampWhenFinished=!loop;return [clip.name,action];
  }));
  const idle=actions.get(idleClip.name),outgoing=new Map(),idleSamples=idleClip.tracks.map(track=>{
   const separator=track.name.lastIndexOf('.'),node=root.getObjectByProperty('uuid',track.name.slice(0,separator));
   return {node,property:track.name.slice(separator+1),interpolant:track.createInterpolant()};
  });
  let active=null,previous=null,elapsed=0,dead=false,disabled=false,unsafeReason=null;
  function restoreIdlePose(){
   for(const {node,property,interpolant} of idleSamples)node[property].fromArray(interpolant.evaluate(idle.time%idleClip.duration));
   root.updateWorldMatrix(true,true);
  }
  function unsafe(reason){
   if(disabled||dead)return;disabled=true;unsafeReason=reason;guard.beforeUpdate();outgoing.clear();
   for(const action of actions.values())action.stopFading().stop();
   idle.enabled=true;idle.setEffectiveTimeScale(1).setEffectiveWeight(1).play();active=idle;restoreIdlePose();
   if(typeof onUnsafe==='function')onUnsafe({reason,definition:patron.definition,modelKey:patron.modelKey,contactState:guard.state});
  }
  function play(name,duration=.35){
   if(dead||disabled)return false;
   const next=actions.get(name);if(!next||next===active)return false;
   const blend=Number.isFinite(duration)?THREE.MathUtils.clamp(duration,0,.35):.35;
   next.stopFading().reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();outgoing.delete(next);
   for(const action of actions.values())if(action!==next&&action.isScheduled()){
    action.stopFading();if(blend){action.fadeOut(blend);outgoing.set(action,elapsed+blend);}else{action.stop();outgoing.delete(action);}
   }
   if(active&&blend)next.fadeIn(blend);active=next;return true;
  }
  const finished=event=>{if(event.action===active&&active!==idle&&active!==actions.get(record.walkData.name))play(idleClip.name);};
  mixer.addEventListener('finished',finished);play(idleClip.name,0);idle.time=(Number.isFinite(seed)?Math.abs(seed)*.371:0)%idleClip.duration;restoreIdlePose();
  const motion={name:idleClip.name,mixer,play,
   get currentClip(){return active?.getClip().name||idleClip.name;},get disabled(){return disabled;},
   get contactState(){return {...guard.state,disabled,reason:unsafeReason||guard.state.reason};},
   sample(seconds){
    if(dead)return false;
    const now=Number.isFinite(seconds)?seconds:previous,dt=previous===null||now===null?0:Math.max(0,Math.min(.1,now-previous));
    if(Number.isFinite(now))previous=now;elapsed+=dt;
    guard.beforeUpdate();root.updateWorldMatrix(true,true);
    // Sole correction and all four actions share this exactly-once update.
    mixer.update(dt);
    for(const [action,until] of outgoing)if(elapsed>=until){action.stop();outgoing.delete(action);}
    if(disabled)return false;
    try{if(!guard.afterUpdate(typeof floorY==='function'?floorY(root):floorY))unsafe(guard.state.reason);}catch(error){unsafe(error.message);}
    return !disabled;
   },
   dispose(){
    if(dead)return;guard.dispose();dead=true;mixer.removeEventListener('finished',finished);outgoing.clear();mixer.stopAllAction();mixer.uncacheRoot(root);rootOwners.delete(root);motions.delete(motion);
   }
  };
  rootOwners.set(root,{library,modelKey:patron.modelKey,account:accountIdentity(patron.account),motion});motions.add(motion);return motion;
 }
 const library={supports:definition=>Object.hasOwn(OWNED_MOTION_MODELS,definition),
  async load(patron){
   ensureLive();if(!owns(patron))throw Error('Owned motion requires confirmed exact ownership');
   const selected={...patron};
   if(!cache.has(selected.modelKey)){
    const key=selected.modelKey,promise=assets(selected).catch(error=>{if(cache.get(key)===promise)cache.delete(key);throw error;});cache.set(key,promise);
   }
   const record=await cache.get(selected.modelKey);ensureLive();if(!owns(patron)||patron.definition!==selected.definition||patron.modelKey!==selected.modelKey||accountIdentity(patron.account)!==accountIdentity(selected.account))throw Error('Owned ownership changed while loading');
   return Object.freeze({template:record.template,idleData:record.idleData,walkData:record.walkData,poses:record.poses,radius:record.radius,createMotion:(root,seed,options)=>createMotion(record,patron,root,seed,options)});
  },
  dispose(){if(disposed)return;disposed=true;for(const motion of [...motions])motion.dispose();for(const template of [...templates])release(template);cache.clear();}
 };
 return library;
}
