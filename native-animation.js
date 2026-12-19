import * as THREE from 'three';

// Sidecars contain local joint transforms decoded from the native clip and Avatar.
export function nativeAnimationClip(root,data){
 if(data?.version!==1||!Array.isArray(data.tracks)||!(data.duration>0))throw Error('Invalid native animation');
 const bones=new Map();root.traverse(node=>{const name=node.userData.nativeBoneName;if(name)bones.set(name,bones.has(name)?null:node);});
 const tracks=[];
 for(const track of data.tracks){
  const node=bones.get(track.bone),width=track.property==='quaternion'?4:3;
  if(!node||!['quaternion','position','scale'].includes(track.property))continue;
  if(!track.times?.length||track.values?.length!==track.times.length*width||!track.times.every(Number.isFinite)||!track.values.every(Number.isFinite))throw Error('Invalid native animation track');
  // Unity's float32 sample start can be a few microseconds below zero.
  if(track.times.some((time,i)=>time<-.001||(i&&time<track.times[i-1])))throw Error('Unsorted native animation track');
  const Track=width===4?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack;
  // UUID bindings survive punctuation in native names and target this clone only.
  tracks.push(new Track(`${node.uuid}.${track.property}`,track.times.map(time=>Math.max(0,time)),track.values));node.matrixAutoUpdate=true;
 }
 if(!tracks.length)throw Error('Native animation has no matching joints');
 return new THREE.AnimationClip(data.name,data.duration,tracks);
}

export function createNativeIdle(root,data,seed=0){
 const clip=nativeAnimationClip(root,data),mixer=new THREE.AnimationMixer(root),action=mixer.clipAction(clip);
 action.play();mixer.setTime((seed*.371)%clip.duration);root.updateMatrixWorld(true);
 const fidgets=(data.alternates||[]).map(alternate=>nativeAnimationClip(root,alternate));
 let previous=null,elapsed=0,nextFidget=8+(seed%5)*2.7,activeFidget=null,fidgetNumber=0;
 return {name:clip.name,clip,mixer,get currentClip(){return activeFidget?.action.getClip().name||clip.name;},sample(seconds){
  const delta=previous===null?0:Math.max(0,Math.min(.1,seconds-previous));previous=seconds;elapsed+=delta;
  if(fidgets.length&&!activeFidget&&elapsed>=nextFidget){
   const variation=fidgets[(seed+fidgetNumber++)%fidgets.length],next=mixer.clipAction(variation);next.reset().setLoop(THREE.LoopOnce,1);next.clampWhenFinished=true;next.play();action.crossFadeTo(next,.35,false);activeFidget={action:next,until:elapsed+Math.max(.4,variation.duration-.35)};
  }else if(activeFidget&&elapsed>=activeFidget.until){
   action.enabled=true;action.play();activeFidget.action.crossFadeTo(action,.35,false);activeFidget=null;nextFidget=elapsed+12+(seed%4)*3;
  }
  mixer.update(delta);
 },dispose(){mixer.stopAllAction();mixer.uncacheRoot(root);}};
}

/** One mixer per actor; reuse decoded actions and blend without extra timers. */
export function createNativeMotion(root,idleData,walkData,seed=0,extras=[]){
 const mixer=new THREE.AnimationMixer(root),clips=[idleData,walkData,...extras].map(data=>nativeAnimationClip(root,data)),actions=new Map(clips.map(clip=>[clip.name,mixer.clipAction(clip)]));
 let active=null,previous=null;
 function play(name,duration=.25){const next=actions.get(name);if(!next||next===active)return false;next.stopFading().reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();if(active)active.crossFadeTo(next,duration,false);active=next;return true;}
 play(idleData.name);mixer.setTime((seed*.371)%clips[0].duration);
 return {name:idleData.name,mixer,play,sample(seconds){const dt=previous===null?0:Math.max(0,Math.min(.1,seconds-previous));previous=seconds;mixer.update(dt);},dispose(){mixer.stopAllAction();mixer.uncacheRoot(root);}};
}
