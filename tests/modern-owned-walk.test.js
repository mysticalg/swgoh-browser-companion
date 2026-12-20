import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {webcrypto} from 'node:crypto';
import * as THREE from 'three';
import {numericRig} from '../tools/shared_humanoid_walk_test_rig.mjs';
import {createOwnedMotionLibrary} from '../cantina-owned-motion-runtime.js';
import {OWNED_MOTION_MODELS} from '../cantina-owned-motion-catalogue.js';
import {prepareModernOwnedWalk} from '../modern-owned-walk.js';
test('all six source-proven owned humanoids walk on the Modern scale-one floor and restore own idle',async()=>{
 const library=createOwnedMotionLibrary({loader:{parseAsync:async bytes=>({scene:await numericRig(bytes)})},crypto:webcrypto,fetcher:async url=>new Response(await fs.readFile(url))});
 try{for(const [definition,modelKey]of Object.entries(OWNED_MOTION_MODELS)){
  const entry={definition,modelKey,account:{allyCode:'123456789',rosterConfirmed:true,ownedDefinitions:[definition]}},prepared=await prepareModernOwnedWalk({entry,prepareNativeMotion:e=>library.load(e),roomMatrix:new THREE.Matrix4().toArray(),locomotionOptions:{fetcher:async url=>new Response(await fs.readFile(url))}}),stand=new THREE.Group();
  assert(prepared);assert.equal(prepared.collisionPolicy,'humanoid-body/native-weapon-overhang');assert(prepared.visualFootprint.minX<=prepared.visualFootprint.maxX);assert(prepared.radius<.6);const mounted=await prepared.mount(stand,0,0);assert(mounted.head);assert(prepared.radius>0&&prepared.height>1);assert(prepared.footprint.minX<prepared.footprint.maxX);mounted.motion.play(mounted.walkClip);
  assert.equal(mounted.walkClip,'hmn_barpatron_walk');
  assert(mounted.motion.recommendedSpeed>.4&&mounted.motion.recommendedSpeed<.9,'all rigs must use a relaxed walking pace');
  const idleData=JSON.parse(await fs.readFile(new URL(`../assets/cantina/owned-poses-v2/${modelKey}-idle.json`,import.meta.url))),walkData=JSON.parse(await fs.readFile(new URL(`../assets/cantina/character-locomotion/${modelKey}.json`,import.meta.url))),bones=new Map();prepared.model.traverse(n=>{if(n.userData.nativeBoneName)bones.set(n.userData.nativeBoneName,n);});
  const armTracks=idleData.tracks.filter(t=>t.property==='quaternion'&&/(clav|shldr|elbw|wrst|wpn).*JNT$/.test(t.bone)).map(t=>({bone:t.bone,sample:new THREE.QuaternionKeyframeTrack('',t.times.map(t=>Math.max(0,t)),t.values).createInterpolant()}));
  assert(armTracks.length>=6,'original arm and weapon pose tracks must be available');
  const kneeTracks=walkData.tracks.filter(t=>t.property==='quaternion'&&/^(Left|Right)_kneeJNT$/.test(t.bone)).map(t=>({bone:t.bone,sample:new THREE.QuaternionKeyframeTrack('',t.times,t.values).createInterpolant()}));
  mounted.motion.sample(0);
  const start=mounted.motion.motionState,travel=.35;
  for(let i=1;i<=60;i++){stand.position.z=-travel*i/60;mounted.motion.sample(i/60);assert.equal(mounted.motion.disabled,false,definition);assert(mounted.motion.canAdvance);
   for(const {bone,sample}of armTracks){const expected=new THREE.Quaternion().fromArray(sample.evaluate(mounted.motion.mixer.time%idleData.duration)).normalize();assert(bones.get(bone).quaternion.clone().normalize().angleTo(expected)<1e-5,definition+' must retain its native idle '+bone);}
   if(i>=30)for(const {bone,sample}of kneeTracks){const expected=new THREE.Quaternion().fromArray(sample.evaluate(mounted.motion.motionState.phase)).normalize();assert(bones.get(bone).quaternion.clone().normalize().angleTo(expected)<1e-5,definition+' leg animation must remain unchanged');}
  }
  const walked=mounted.motion.motionState;
  assert(Math.abs(walked.acceptedDistance-travel)<1e-7,definition);
  assert(walked.stride>.6&&walked.stride<1.1,'a generic rig must not exaggerate the stride');
  assert(Math.abs(walked.phase-(start.phase+travel/walked.stride*1.3333334922790527))<1e-6,definition);
  for(let i=61;i<100;i++)mounted.motion.sample(i/60);
  assert.equal(mounted.motion.motionState.phase,walked.phase,'blocked frames must not treadmill');
  assert.equal(mounted.motion.currentClip,mounted.walkClip);mounted.motion.play(mounted.idleClip);for(let i=100;i<130;i++)mounted.motion.sample(i/60);assert.equal(mounted.motion.currentClip,mounted.idleClip);assert.equal(mounted.motion.motionState.active,'idle');prepared.release();assert.equal(stand.children.length,0);
 }}finally{library.dispose();}
});
test('unowned and unsupported identities never request a model',async()=>{for(const entry of [null,{definition:'LUKESKYWALKER',modelKey:'luke_ep4',account:{rosterConfirmed:false,ownedDefinitions:['LUKESKYWALKER']}},{definition:'DROID',modelKey:'droid',account:{rosterConfirmed:true,ownedDefinitions:['DROID']}}])assert.equal(await prepareModernOwnedWalk({entry,prepareNativeMotion(){throw Error('must not request');}}),null);});
