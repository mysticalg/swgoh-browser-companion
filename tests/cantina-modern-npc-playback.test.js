import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {attachModernNativeNpcPlayback,sampleB7Pose,MANIFEST_SHA256} from '../assets/cantina-modern-npc-playback/playback.mjs';
const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules';
const T=await import(pathToFileURL(resolve(lib,'three/build/three.module.js')).href);
const root=resolve('.'),raw=await readFile('assets/cantina-modern-npc-playback/manifest.json'),manifest=JSON.parse(raw);
const poseRaw=await readFile('assets/cantina-modern-npc-playback/b7n5-idle-poses.f32');
const poses=new Float32Array(poseRaw.buffer.slice(poseRaw.byteOffset,poseRaw.byteOffset+poseRaw.byteLength));
const gold=JSON.parse(await readFile('work/cantina-modern-npc-playback/native-goldens.json'));
const resolver=p=>new URL(p,'https://private.invalid/starwars/');
const fetched=[];
const fetcher=async(url,options)=>{fetched.push({url:String(url),credentials:options.credentials});const p=new URL(url).pathname.slice('/starwars/'.length),raw=await readFile(resolve(root,p));return {ok:true,arrayBuffer:async()=>raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength)};};
function fakeRoom(){
 const root=new T.Group();let disposed=false,skinUpdates=0;
 for(const [id,r] of Object.entries(manifest.rest)){const n=new T.Object3D();n.userData={nativeNodeId:id,nativeTransformId:'source-'+id};n.position.set(...'xyz'.split('').map(k=>r.m_LocalPosition[k]));n.quaternion.set(...'xyzw'.split('').map(k=>r.m_LocalRotation[k]));n.scale.set(...'xyz'.split('').map(k=>r.m_LocalScale[k]));root.add(n);}
 for(const id of manifest.rendererIds){const mesh=new T.Group();mesh.isSkinnedMesh=true;mesh.userData.nativeRendererId=id;mesh.skeleton={update:()=>skinUpdates++};root.add(mesh);}
 return {root,getDiagnostics:()=>({disposed,baseCommit:manifest.sceneCommit,records:{nodes:1723,skinned:9},actorPlayback:manifest.actorNodeIds.map(nodeId=>({nodeId,supported:false}))}),dispose:()=>{disposed=true;},skinUpdates:()=>skinUpdates};
}
const localSnapshot=room=>room.root.children.filter(n=>n.userData.nativeTransformId).map(n=>[n.userData.nativeNodeId,...n.position,...n.quaternion,...n.scale]);

test('pose table identity, native exact-frame numerics and deterministic source phase wrap',()=>{
 assert.equal(createHash('sha256').update(raw).digest('hex'),MANIFEST_SHA256);
 assert.equal(createHash('sha256').update(poseRaw).digest('hex'),manifest.b7n5.poseSha256);
 let maxError=0;
 for(const g of gold.samples){const result=sampleB7Pose(T,{...manifest.b7n5,loop:false},poses,g.input.time);for(let i=0;i<result.length;i++)for(let k=0;k<10;k++)maxError=Math.max(maxError,Math.abs(result[i][k]-g.selected[i][k]));}
 assert.ok(maxError<1e-6,'Native original CPU frame discrepancy '+maxError);
 assert.deepEqual(sampleB7Pose(T,manifest.b7n5,poses,0),sampleB7Pose(T,manifest.b7n5,poses,manifest.b7n5.duration));
 const errors=gold.offGrid.map(row=>{const result=sampleB7Pose(T,manifest.b7n5,poses,row.input.time);return Math.max(...manifest.b7n5.bones.flatMap((b,i)=>{const p=row.avatar[b.avatarIndex],v=[...Object.values(p.t),...Object.values(p.q),...Object.values(p.s)];return v.map((x,k)=>Math.abs(x-result[i][k]));}));});
 assert.ok(Math.max(...errors)<1e-5);
});

test('single attachment, private-path inputs, only owned TRS, restore and reentry',async()=>{
 const room=fakeRoom(),before=localSnapshot(room),other=new T.Object3D();other.position.set(3,4,5);room.root.add(other);
 const p=await attachModernNativeNpcPlayback({room,THREE:{Quaternion:T.Quaternion},resolveAsset:resolver,fetcher});
 await assert.rejects(attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,fetcher}),/already attached/);
 p.update(.75);assert.notDeepEqual(localSnapshot(room),before);assert.deepEqual(other.position.toArray(),[3,4,5]);assert.ok(room.skinUpdates()>0);
 assert.throws(()=>p.update(NaN),/Finite/);assert.throws(()=>p.update(-1),/nonnegative/);
 p.dispose();p.dispose();assert.deepEqual(localSnapshot(room),before);assert.equal(p.update(0),false);assert.equal(p.getDiagnostics().ownership.activeLease,false);
 const next=await attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,fetcher});next.update(1);next.dispose();assert.deepEqual(localSnapshot(room),before);
 assert.ok(fetched.every(c=>c.url.startsWith('https://private.invalid/starwars/assets/cantina-modern-npc-playback/')&&c.credentials==='same-origin'));
});

test('pre-abort, late aborted bytes, corrupt bytes and parent teardown release attachment',async()=>{
 const room=fakeRoom(),before=localSnapshot(room),pre=new AbortController();pre.abort();
 await assert.rejects(attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,fetcher:()=>{throw Error('must not fetch');},signal:pre.signal}),{name:'AbortError'});
 const mid=new AbortController();let calls=0;
 await assert.rejects(attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,signal:mid.signal,fetcher:async(u,o)=>{calls++;const response=await fetcher(u,o);return {ok:true,arrayBuffer:async()=>{const b=await response.arrayBuffer();if(calls===2)mid.abort();return b;}};}}),{name:'AbortError'});
 assert.deepEqual(localSnapshot(room),before);
 await assert.rejects(attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,fetcher:async()=>({ok:true,arrayBuffer:async()=>new ArrayBuffer(2)})}),/hash mismatch/);
 const signal=new AbortController(),p=await attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,fetcher,signal:signal.signal});p.update(.5);signal.abort();assert.deepEqual(localSnapshot(room),before);
 const next=await attachModernNativeNpcPlayback({room,THREE:T,resolveAsset:resolver,fetcher});room.dispose();assert.equal(next.update(1),false);assert.equal(next.getDiagnostics().reason,'parent-disposed');
});
