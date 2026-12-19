import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {createHash} from 'node:crypto';import * as T from 'three';
import {readRig} from '../tools/owned-pose-rig.mjs';
const dir='assets/cantina/mandalorian-locomotion/',manifest=JSON.parse(fs.readFileSync(dir+'manifest.json')),report=JSON.parse(fs.readFileSync('work/cantina-activation-arrivals/browser-evidence.json')),sha=b=>createHash('sha256').update(b).digest('hex');
test('actual browser native deformation matches independent original-skin/clip replay at the recorded times',()=>{
 const bytes=fs.readFileSync(dir+manifest.model.file);assert.equal(sha(bytes),manifest.model.sha256);assert.equal(manifest.model.sha256,'9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20');let maxError=0;const shapes=[];
 for(const frame of report.frames.filter(f=>f.geometry)){
  assert.equal(frame.modelSha256,manifest.model.sha256);assert.equal(frame.avatarSha256,manifest.source.avatarSha256);const key=frame.geometry.native.active,clip=fs.readFileSync(dir+manifest.clips[key].file);assert.equal(sha(clip),manifest.clips[key].sha256);
  const rig=readRig(bytes);rig.apply(JSON.parse(clip),frame.geometry.native.times[key]);const box=new T.Box3(),local=new T.Box3();rig.vertices(v=>{local.expandByPoint(v);box.expandByPoint(v.clone().multiplyScalar(frame.outerScale).applyAxisAngle(new T.Vector3(0,1,0),frame.entry.yaw).add(new T.Vector3(...frame.geometry.root)));});
  for(const side of ['min','max'])for(let i=0;i<3;i++){const error=Math.abs(box[side].toArray()[i]-frame.geometry.bounds[side][i]);maxError=Math.max(maxError,error);assert(error<2e-5,`${frame.name} native original-skin replay drift ${error}`);}shapes.push(local.min.toArray().concat(local.max.toArray()));
 }
 assert(new Set(shapes.map(s=>s.map(v=>v.toFixed(4)).join(','))).size>=5,'Actual skin must deform, not rigidly translate');assert(maxError<2e-5);
});
test('source entrance route, complete phases, no replay, local-only requests and zero owned resource leaks',()=>{
 assert.equal(report.errors.length,0);assert.equal(report.replay.admissions,1);assert.equal(report.replay.residents,1);assert.equal(report.frames[0].baselineEvents,0);assert.equal(report.frames[0].geometry,null);
 const entry=report.frames[1],idle=report.frames.at(-1);assert.equal(entry.entry.sourceDoorMesh,'kad_walldoor_03e_mesh');assert.equal(entry.route.authorship,'app-room-geometry');assert.equal(entry.room.solidTriangles,25543);assert(entry.checks.rejections>0);assert.equal(idle.geometry.native.active,'idle');assert(idle.geometry.root.every((v,i)=>Math.abs(v-idle.destination.position[i])<1e-6));assert(report.frames.some(f=>f.geometry?.native.active==='exit'));
 for(const request of report.requests)assert(!/helper|rpc|account|api|refresh/i.test(request));assert.deepEqual(report.cleanup,{actors:0,leases:0,innerLeases:0,disposedActors:1,sharedTemplateIntact:true});
});
