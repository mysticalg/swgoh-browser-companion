import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as T from 'three';
import {numericRig} from '../tools/shared_humanoid_walk_test_rig.mjs';
import {attachGenericCantinaWalk,createCantinaTalkGesture} from '../cantina-character-overlays.js';
const source=JSON.parse(await fs.readFile(new URL('../assets/cantina/character-locomotion/generic-source.json',import.meta.url)));
async function actor(){
 const model=await numericRig(await fs.readFile(new URL('../assets/cantina/owned-poses-v2/macewindu.glb',import.meta.url))),anchor=new T.Group(),scene=new T.Group();scene.add(anchor);anchor.position.set(3,0,4);anchor.add(model);scene.updateMatrixWorld(true);
 const rest=[];model.traverse(node=>rest.push({node,matrix:node.matrix.clone()}));
 return {anchor,spot:{x:3,y:0,z:4},handle:{facingYaw:Math.PI},lease:{object:model,facing:{yaw:Math.PI},pose:{name:'idle'},animation:{captureRestPose:()=>rest},release(){}}};
}
test('generic navigation follows the body centre and the rendered forward axis',async()=>{
 const row=await actor();assert(attachGenericCantinaWalk(row,source));assert.equal(row.handle.facingYaw,0);assert.equal(row.navigationYawOffset,0);assert(row.lease.bodyRadius>=.45);
 let pelvis;row.model.traverse(n=>{if(n.userData.nativeBoneName==='pelvicJNT')pelvis=n;});
 for(let i=0;i<50;i++){row.anchor.position.z-=.01;row.motion.restoreIdlePose();row.motion.play(row.motionBinding.walkClip);row.motion.sample(i/30);const p=pelvis.getWorldPosition(new T.Vector3()),a=row.anchor.getWorldPosition(new T.Vector3());assert(Math.hypot(p.x-a.x,p.z-a.z)<1e-6,'collision origin must stay under the hips '+JSON.stringify({i,p:p.toArray(),a:a.toArray()}));}
 const names=new Map();row.model.traverse(n=>names.set(n.userData.nativeBoneName,n));const forward=new T.Vector3();for(const side of ['Left','Right'])forward.add(names.get(side+'_ballJNT').getWorldPosition(new T.Vector3()).sub(names.get(side+'_ankleJNT').getWorldPosition(new T.Vector3())));assert(forward.z<0,'relaxed forward walk must face negative Z before navigation yaw');row.lease.release();
});
test('standing speech gestures preserve spine, pelvis and legs through the entire talk cycle',async()=>{
 const row=await actor();attachGenericCantinaWalk(row,source);const gesture=createCantinaTalkGesture(row,source);assert(gesture);const stable=[];row.model.traverse(node=>{if(/^(pelvic|spine[12]|Left_(hip|knee)|Right_(hip|knee))JNT$/.test(node.userData.nativeBoneName))stable.push({node,matrix:node.matrix.clone()});});assert(stable.length>=7);gesture.setSpeaking(true);
 let armChanged=false;for(let i=0;i<100;i++){gesture.restoreIdlePose();gesture.sample(i/30);for(const {node,matrix}of stable)assert(node.matrix.equals(matrix),'seated torso pitch must never reach the standing body');if(i>10){let elbow;row.model.traverse(n=>{if(n.userData.nativeBoneName==='Left_elbwJNT')elbow=n;});armChanged ||= elbow.matrixAutoUpdate===false;}}
 assert(armChanged);gesture.setSpeaking(false);for(let i=100;i<120;i++){gesture.restoreIdlePose();gesture.sample(i/30);}assert.equal(gesture.getState().weight,0);row.lease.release();
});

test('speaker and listener aim at a partner at eye height on a rotated, reflected rig',async()=>{
 const row=await actor();attachGenericCantinaWalk(row,source);
 const head=row.motion.captureRestPose().find(r=>r.node.userData.nativeBoneName==='headJNT').node;
 const gesture=createCantinaTalkGesture(row,source),partner=new T.Object3D();
 row.anchor.rotation.y=1.15;row.anchor.updateMatrixWorld(true);
 const forward=new T.Vector3(0,0,-1).transformDirection(row.anchor.matrixWorld).transformDirection(head.matrixWorld.clone().invert());
 const here=head.getWorldPosition(new T.Vector3());
 partner.position.copy(here).add(new T.Vector3(.25,.18,-2).applyQuaternion(row.anchor.quaternion));
 gesture.lookAt(partner);
 for(let i=0;i<60;i++){
  gesture.restoreIdlePose();gesture.setSpeaking(i<30);gesture.sample(i/30);
  if(i>10)assert(forward.clone().transformDirection(head.matrixWorld).dot(partner.position.clone().sub(here).normalize())>.9999,'both roles must maintain eye-level aim');
 }
 gesture.lookAt(null);for(let i=60;i<80;i++){gesture.restoreIdlePose();gesture.sample(i/30);}
 assert.equal(gesture.getState().gaze,0);row.lease.release();
});
