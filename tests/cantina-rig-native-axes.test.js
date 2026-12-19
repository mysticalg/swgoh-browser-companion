import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {readRig} from '../tools/owned-pose-rig.mjs';
import {RIG_NATIVE_AXES as manifest,verifyNativeAxesRig,nativeAxesDecision,bindNativeAxesClip,nativeAxesClipURL,sha256} from '../assets/cantina/rig-native-axes/loader.js';
const bytes=async file=>new Uint8Array(await fs.readFile(new URL('../'+file,import.meta.url)));
async function fixture(key='vader',kind='lookleft',scale=1){
 const row=manifest.rigs[key],model=await bytes(row.modelFile),rig=readRig(model);rig.root.scale.setScalar(scale);rig.root.updateMatrixWorld(true);
 const receipt=await verifyNativeAxesRig(model,{modelKey:key,definition:row.definition,avatarSha256:row.avatarSha256});
 const options={receipt,definition:row.definition,owned:true,kind,presentationScale:scale,eligible:true,reserveClearance:()=>true};
 return {row,model,rig,options,clip:row.clips[kind].file?new Uint8Array(await fs.readFile(nativeAxesClipURL(key,kind))):null};
}
test('exact target model/definition/Avatar are mandatory; no supported-rig substitution',async()=>{
 const f=await fixture();assert.equal(f.options.receipt.modelSha256,f.row.modelSha256);
 await assert.rejects(verifyNativeAxesRig(f.model,{modelKey:'vader',definition:'HANSOLO',avatarSha256:f.row.avatarSha256}),/Exact target/);
 await assert.rejects(verifyNativeAxesRig(f.model,{modelKey:'vader',definition:'VADER',avatarSha256:'wrong'}),/Avatar/);
 const changed=f.model.slice();changed[changed.length-1]^=1;
 await assert.rejects(verifyNativeAxesRig(changed,{modelKey:'vader',definition:'VADER',avatarSha256:f.row.avatarSha256}),/fingerprint/);
 assert.equal(nativeAxesDecision({...f.options,owned:false}).enabled,false);assert.equal(nativeAxesDecision({...f.options,receipt:{...f.options.receipt}}).enabled,false);
});
test('only measured, visually admitted native target candidates are enabled',async()=>{
 const f=await fixture();
 for(const kind of ['idle','lookleft','shoulder'])assert.equal(nativeAxesDecision({...f.options,kind}).enabled,true);
 assert.equal(nativeAxesDecision({...f.options,kind:'walk'}).enabled,false);
 assert.match(nativeAxesDecision({...f.options,kind:'walk'}).reason,/soles outside contact gate/);
 const han=await fixture('han','idle');assert.equal(nativeAxesDecision(han.options).enabled,true);
 for(const kind of ['walk','lookleft','shoulder']){assert.equal(nativeAxesDecision({...han.options,kind}).enabled,false);assert.match(nativeAxesDecision({...han.options,kind}).reason,/Generic/);assert.equal(nativeAxesClipURL('han',kind),null);}
 for(const key of ['luke_ep4','jediconsular']){
  const a=await fixture(key,'idle');for(const kind of Object.keys(a.row.clips))assert.equal(nativeAxesDecision({...a.options,kind}).enabled,false);
 }
});
test('returns inert clip for caller existing mixer and scaled full sweep reservation',async()=>{
 const scale=1.9821430206298827/manifest.rigs.vader.exportNormalizationScale,f=await fixture('vader','lookleft',scale);let reserved;
 const clip=await bindNativeAxesClip(f.rig.root,f.clip,{...f.options,reserveClearance:c=>(reserved=c,true)});
 assert(clip instanceof THREE.AnimationClip);assert.equal(clip.name,'hmn_cantina_standingfidget_lookleft');
 assert(Math.abs(reserved.radius-f.row.clips.lookleft.measurement.radius*scale)<1e-10);
 assert.deepEqual(reserved.bounds.min,f.row.clips.lookleft.measurement.fullSweptBounds.min.map(v=>v*scale));
 const original=f.rig.names.get('headJNT').quaternion.clone(),mixer=new THREE.AnimationMixer(f.rig.root),action=mixer.clipAction(clip);action.play();mixer.setTime(1);
 assert(1-Math.abs(original.dot(f.rig.names.get('headJNT').quaternion))>.01);
 mixer.stopAllAction();mixer.uncacheRoot(f.rig.root);
});
test('reference pose, whole rig, clip fingerprint and matching uniform scale are guarded',async()=>{
 const f=await fixture(),bad=f.clip.slice();bad[bad.length-1]^=1;
 await assert.rejects(bindNativeAxesClip(f.rig.root,bad,f.options),/fingerprint/);
 f.rig.names.get('Left_shldrJNT').quaternion.setFromAxisAngle(new THREE.Vector3(1,0,0),.2);
 await assert.rejects(bindNativeAxesClip(f.rig.root,f.clip,f.options),/restore exact reference/);f.rig.reset();
 f.rig.root.scale.set(1,1.1,1);f.rig.root.updateMatrixWorld(true);
 await assert.rejects(bindNativeAxesClip(f.rig.root,f.clip,f.options),/uniform scale/);f.rig.root.scale.setScalar(1);
 await assert.rejects(bindNativeAxesClip(f.rig.root,f.clip,{...f.options,reserveClearance:()=>false}),/reservation/);
 await assert.rejects(bindNativeAxesClip(f.rig.root,f.clip,{...f.options,eligible:false}),/eligibility/);
});
test('inspection cannot bypass exact identity, ownership or unavailable Generic target axes',async()=>{
 const f=await fixture('vader','walk');await assert.rejects(bindNativeAxesClip(f.rig.root,f.clip,f.options),/contact gate/);
 assert((await bindNativeAxesClip(f.rig.root,f.clip,{...f.options,inspection:true})) instanceof THREE.AnimationClip);
 await assert.rejects(bindNativeAxesClip(f.rig.root,f.clip,{...f.options,inspection:true,owned:false}),/ownership/);
 const han=await fixture('han','idle');await assert.rejects(bindNativeAxesClip(han.rig.root,han.clip,{...han.options,kind:'walk',inspection:true}),/Generic/);
});
test('all packaged tracks preserve exact target bones, finite values, endpoints and original source proof',async()=>{
 for(const [key,row] of Object.entries(manifest.rigs)){
  const model=await bytes(row.modelFile);assert.equal(await sha256(model),row.modelSha256);
  const avatar=JSON.parse(new TextDecoder().decode(await bytes('assets/cantina/rig-native-axes/source/'+key+'/avatar.json')));
  if(row.generic){assert.equal(avatar.m_Avatar.m_Human.data.m_Skeleton.data.m_Node.length,0);assert(avatar.m_Avatar.m_Human.data.m_HumanBoneIndex.every(i=>i===-1));}
  for(const [kind,c] of Object.entries(row.clips)){
   if(!c.file)continue;const b=await bytes('assets/cantina/rig-native-axes/'+c.file),d=JSON.parse(new TextDecoder().decode(b));assert.equal(await sha256(b),c.sha256);
   assert.equal(c.measurement.groundCorrection,0);assert(c.measurement.samples>=3);assert(c.measurement.landmarks.length===5);
   for(const t of d.tracks){assert(row.binding[t.bone]);assert(t.values.every(Number.isFinite));assert.equal(t.values.length,t.times.length*(t.property==='quaternion'?4:3));assert(t.times.every((v,i)=>v>=-.001&&(!i||v>t.times[i-1])));}
   if(c.enabled){assert(c.admission.contactPass);assert(c.admission.visualPassed);assert(!c.unrepresentedSourceChannels.some(p=>p.unresolved));assert(c.measurement.soleRange[0]>=-.008&&c.measurement.soleRange[1]<=.012);}
  }
 }
});
test('emitted Human joints match fingerprinted installed target-axis arithmetic references',async()=>{
 for(const key of ['vader','luke_ep4']){
  const row=manifest.rigs[key],rig=readRig(await bytes(row.modelFile));
  const avatar=JSON.parse(new TextDecoder().decode(await bytes('assets/cantina/rig-native-axes/source/'+key+'/avatar.json'))),h=avatar.m_Avatar.m_Human.data,tos=new Map(avatar.m_TOS),ref=JSON.parse(new TextDecoder().decode(await bytes('assets/cantina/rig-native-axes/source/'+key+'/native-math-reference.json')));
  assert.equal(ref.engineSha256,row.engineSha256);assert.equal(ref.targetAvatarSha256,row.avatarSha256);
  for(const [kind,reference] of Object.entries(ref.clips)){
   assert.equal(reference.originalClipTreeSha256,row.clips[kind].originalClipTreeSha256);
   const d=JSON.parse(new TextDecoder().decode(await bytes('assets/cantina/rig-native-axes/'+row.clips[kind].file)));
   for(const sample of reference.samples){
    rig.apply(d,sample.time);const matrices=[];
    h.m_Skeleton.data.m_Node.forEach((n,i)=>{const p=sample.local[i],v=x=>new THREE.Vector3(x.x,x.y,x.z),q=p.q,m=new THREE.Matrix4().compose(v(p.t),new THREE.Quaternion(q.x,q.y,q.z,q.w).normalize(),v(p.s));matrices.push(n.m_ParentId<0?m:m.premultiply(matrices[n.m_ParentId]));});
    for(const id of h.m_HumanBoneIndex.filter(i=>i>=0)){
     const name=tos.get(h.m_Skeleton.data.m_ID[id]).split('/').at(-1),actual=rig.names.get(name),expected=sample.local[id],q=new THREE.Quaternion(expected.q.x,expected.q.y,expected.q.z,expected.q.w).normalize(),p=new THREE.Vector3(expected.t.x,expected.t.y,expected.t.z),scale=new THREE.Vector3();
     if(id===h.m_HumanBoneIndex[0])matrices[id].decompose(p,q,scale);
     assert(1-Math.abs(q.dot(actual.quaternion))<1e-6,key+'/'+kind+'/'+name+' original axes');
     assert(actual.position.distanceTo(p)<1e-5,key+'/'+kind+'/'+name+' original body position');
    }
   }
  }
 }
});
