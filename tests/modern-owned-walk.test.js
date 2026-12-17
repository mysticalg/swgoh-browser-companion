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
  const entry={definition,modelKey,account:{allyCode:'123456789',rosterConfirmed:true,ownedDefinitions:[definition]}},prepared=await prepareModernOwnedWalk({entry,prepareNativeMotion:e=>library.load(e),roomMatrix:new THREE.Matrix4().toArray()}),stand=new THREE.Group();
  assert(prepared);assert.equal(prepared.collisionPolicy,'humanoid-body/native-weapon-overhang');assert(prepared.visualFootprint.minX<=prepared.visualFootprint.maxX);assert(prepared.radius<.6);const mounted=await prepared.mount(stand,0,0);assert(mounted.head);assert(prepared.radius>0&&prepared.height>1);assert(prepared.footprint.minX<prepared.footprint.maxX);mounted.motion.play(mounted.walkClip);
  for(let i=0;i<100;i++){mounted.motion.sample(i/60);assert.equal(mounted.motion.disabled,false,definition);assert(mounted.motion.canAdvance);}
  assert.equal(mounted.motion.currentClip,mounted.walkClip);mounted.motion.play(mounted.idleClip);for(let i=100;i<130;i++)mounted.motion.sample(i/60);assert.equal(mounted.motion.currentClip,mounted.idleClip);assert.equal(mounted.motion.motionState.active,'idle');prepared.release();assert.equal(stand.children.length,0);
 }}finally{library.dispose();}
});
test('unowned and unsupported identities never request a model',async()=>{for(const entry of [null,{definition:'LUKESKYWALKER',modelKey:'luke_ep4',account:{rosterConfirmed:false,ownedDefinitions:['LUKESKYWALKER']}},{definition:'DROID',modelKey:'droid',account:{rosterConfirmed:true,ownedDefinitions:['DROID']}}])assert.equal(await prepareModernOwnedWalk({entry,prepareNativeMotion(){throw Error('must not request');}}),null);});
