// Exact-target Avatar muscle decoding. Only new isolated package/work paths.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
import * as THREE from 'three';
import {readRig} from './owned-pose-rig.mjs';
const work=path.resolve('work/cantina-rig-native-axes'),out=path.resolve('assets/cantina/rig-native-axes');
const read=p=>JSON.parse(fs.readFileSync(p)),hash=b=>crypto.createHash('sha256').update(b).digest('hex'),write=(p,d)=>{fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,JSON.stringify(d)+'\n');};
const input=read(path.join(work,'inputs.json'));
const V=p=>new THREE.Vector3(p.x,p.y,p.z),Q=p=>new THREE.Quaternion(p.x,p.y,p.z,p.w).normalize();
async function decoder(){
 const base=path.resolve('work/animation-tools/node_modules'),source=fs.readFileSync(path.join(base,'unity-asset-reader-animation/dist/index.mjs'),'utf8');
 const p=path.join(work,'native-decoder.mjs');
 if(!source.includes('function humanRotations(')||!source.includes('function muscleIndex('))throw Error('Unsupported original decoder');
 fs.writeFileSync(p,source.replace("from 'unity-asset-reader'",`from '${pathToFileURL(path.join(base,'unity-asset-reader/dist/index.mjs')).href}'`)+'\nexport {convertMuscleClip,evaluate,muscleIndex,humanRotations};\n');
 return import(pathToFileURL(p));
}
if(process.argv.includes('--decode')){
 const api=await decoder(),rigs={};
 for(const [key,row] of Object.entries(input.rigs)){
  const clips={};
  for(const [kind,source] of Object.entries(row.clips)){
   const clip=source.clip,curves=api.convertMuscleClip(clip,new Map(row.avatar.m_TOS),(_,a)=>String(a)),start=clip.m_MuscleClip.m_StartTime,duration=clip.m_MuscleClip.m_StopTime-start;
   if(start!==0||!(duration>0))throw Error('Unverified native playback range');
   const map=new Map(curves.float.map(c=>[c.attribute,c])),value=(name,t)=>map.has(name)?api.evaluate(map.get(name).keyframes,t):name.endsWith('.w')?1:0;
   const keys=Object.values(curves).flat().flatMap(c=>c.keyframes.map(k=>k.time)).filter(t=>t>=0&&t<=duration);
   const times=[...new Set([0,duration,...keys,...Array.from({length:Math.ceil(duration*60)},(_,i)=>Math.min(i/60,duration))].map(Math.fround))].sort((a,b)=>a-b).filter((t,i,a)=>!i||t-a[i-1]>1e-7);times[times.length-1]=duration;
   const samples=times.map(time=>{
    const muscles=Array(95).fill(0);for(const c of curves.float){const i=api.muscleIndex(c.attribute);if(i>=0)muscles[i]=api.evaluate(c.keyframes,time);}
    const vector=(name,width=3)=>Object.fromEntries('xyzw'.slice(0,width).split('').map(c=>[c,value(name+'.'+c,time)]));
    // Original normalized body position/rotation are evaluated unchanged; the
    // installed arithmetic consumes the TARGET Human scale and pre/post axes.
    return {time,muscles,body:{t:vector('RootT'),q:vector('RootQ',4),s:{x:1,y:1,z:1}}};
   });
   clips[kind]={name:clip.m_Name,duration,samples,curves};
  }
  rigs[key]={clips};
 }
 write(path.join(work,'decoded.json'),{rigs});
}

if(process.argv.includes('--package')){
 const decoded=read(path.join(work,'decoded.json')),native=read(path.join(work,'native-poses.json'));
 const manifest={version:1,source:'Exact target Avatar native Human axes/body/twist arithmetic; no source-rest transfer or floor correction',sourceRoom:input.room,rigs:{}};
 for(const [key,row] of Object.entries(input.rigs)){
  const modelBytes=fs.readFileSync(row.model),rig=readRig(modelBytes),h=row.avatar.m_Avatar.m_Human.data,tos=new Map(row.avatar.m_TOS),humanIds=h.m_HumanBoneIndex.filter(i=>i>=0),clips={};
  if(hash(modelBytes)!==row.modelSha256)throw Error('Model fingerprint drift');
  const rootNode=rig.names.get(row.animator);if(!rootNode)throw Error('Missing exact native actor');
  const binding={};for(const [name,node] of rig.names){if(!node)throw Error('Ambiguous native bone');binding[name]={position:node.position.toArray(),quaternion:node.quaternion.toArray(),scale:node.scale.toArray(),parent:node.parent?.userData.nativeBoneName||null};}
  const nativeNames=new Map(h.m_Skeleton.data.m_ID.map((id,i)=>[i,(tos.get(id)||'').split('/').at(-1)]));
  if(!native[key].generic){
   const reference={engineSha256:native[key].engineSha256,targetAvatarSha256:row.avatarSha256,clips:{}};
   for(const [kind,clip] of Object.entries(native[key].clips)){const ids=[0,Math.floor(clip.samples.length/2),clip.samples.length-1];reference.clips[kind]={originalClipTreeSha256:row.clips[kind].treeSha256,samples:ids.map(i=>clip.samples[i])};}
   write(path.join(out,'source',key,'native-math-reference.json'),reference);
  }
  const poseClips=native[key].generic?{idle:{name:decoded.rigs[key].clips.idle.name,duration:decoded.rigs[key].clips.idle.duration,samples:[]}}:native[key].clips;
  for(const [kind,clip] of Object.entries(poseClips)){
   const tracks=new Map(),times=clip.samples.map(f=>f.time),original=decoded.rigs[key].clips[kind].curves;
   const add=(bone,property,times,values)=>{if(!rig.names.get(bone))throw Error('Missing target bone '+bone);tracks.set(bone+'.'+property,{bone,property,times,values});};
   // Preserve exact non-human attachment channels only if the target actually
   // owns that native path. A source-specific weapon is never transplanted.
   const direct=[],unrepresentedSourceChannels=[];
   for(const [family,property,width] of [['rotation','quaternion',4],['position','position',3],['scale','scale',3]])for(const curve of original[family]){
    const bone=curve.path.split('/').at(-1);if(!bone)continue;
    if(!rig.names.get(bone)){
     // Exact served Han GLB omits this unused left weapon branch entirely;
     // original right-hand pistol/renderers remain in the verified fingerprint.
     const unusedWeaponBranch=['Left_wpn_offsetJNT','Left_wpnJNT'].includes(bone);
     unrepresentedSourceChannels.push({bone,property,unresolved:!unusedWeaponBranch,reason:unusedWeaponBranch?'No node, skin influence or attachment in the exact verified target GLB':'Original native path hash/name has no exact target binding; candidate remains disabled'});continue;
    }
    add(bone,property,curve.keyframes.map(k=>k.time),curve.keyframes.flatMap(k=>'xyzw'.slice(0,width).split('').map(c=>k.value[c])));direct.push(bone+'.'+property);
   }
   const frames=clip.samples.map(frame=>{
    const local=frame.local.map(p=>({position:V(p.t),quaternion:Q(p.q),scale:V(p.s)})),matrices=[];
    h.m_Skeleton.data.m_Node.forEach((node,i)=>{const p=local[i],m=new THREE.Matrix4().compose(p.position,p.quaternion,p.scale);matrices.push(node.m_ParentId<0?m:m.premultiply(matrices[node.m_ParentId]));});
    const hips=h.m_HumanBoneIndex[0];matrices[hips].decompose(local[hips].position,local[hips].quaternion,local[hips].scale);return local;
   });
   for(const id of humanIds){const bone=nativeNames.get(id);if(!rig.names.get(bone))throw Error('Target Human bone absent '+bone);
    // Human ancestors map to exact rig ancestors. Non-human intervening joints
    // would need separately recovered local composition; fail rather than guess.
    const parentId=h.m_Skeleton.data.m_Node[id].m_ParentId;
    if(id!==h.m_HumanBoneIndex[0]&&nativeNames.get(parentId)!==binding[bone].parent)throw Error('Unrecovered target intermediate parent '+bone);
    for(const property of ['position','quaternion','scale']){
     let previous=null;const values=frames.flatMap(f=>{const v=f[id][property].clone();if(property==='quaternion'){v.normalize();if(previous&&previous.dot(v)<0)v.set(-v.x,-v.y,-v.z,-v.w);previous=v;}return v.toArray();});add(bone,property,times,values);
    }
   }
   const data={version:1,name:clip.name,duration:clip.duration,source:'Original curves on exact target Avatar; installed Human axes/body/twist math, no IK scheduling or floor offset',tracks:[...tracks.values()]};
   const file=key+'-'+kind+'.json';write(path.join(out,file),data);write(path.join(out,'source',key,kind+'-curves.json'),original);
   const measurement=measure(rig,data);
   const contact=measurement.measurement.soleRange,contactPass=contact[0]>=-.008&&contact[1]<=.012,unresolved=unrepresentedSourceChannels.some(c=>c.unresolved),visualPassed=(key==='vader'&&['idle','lookleft','shoulder'].includes(kind))||(key==='han'&&kind==='idle');
   const enabled=contactPass&&!unresolved&&visualPassed;
   const blockers=[];
   if(!contactPass)blockers.push(`Original soles outside contact gate: ${contact.map(v=>(v*1000).toFixed(3)).join('..')} normalized mm; no floor correction`);
   if(unresolved)blockers.push('Original direct source path hashes lack exact target bindings');
   if(!visualPassed)blockers.push('Not visually admitted as a relaxed production candidate');
   clips[kind]={file,name:data.name,sha256:hash(fs.readFileSync(path.join(out,file))),duration:data.duration,originalClipTreeSha256:row.clips[kind].treeSha256,directChannels:direct,unrepresentedSourceChannels,...measurement,enabled,blocker:blockers.join('; ')||null,entryFamily:key+(kind==='idle'?'-native-home':'-native-room-standing'),admission:{contactPass,contactGate:[-.008,.012],visualPassed,proof:'work/cantina-rig-native-axes/before-after-*.png and relaxed-*.png; no native Animator transition claim',nativeFeetIKScheduling:false,groundCorrection:0}};
  }
  if(native[key].generic)for(const kind of ['walk','lookleft','shoulder'])clips[kind]={enabled:false,blocker:native[key].reason,originalClipTreeSha256:row.clips[kind].treeSha256};
  manifest.rigs[key]={definition:row.definition,modelFile:row.model,modelSha256:row.modelSha256,avatarSha256:row.avatarSha256,avatarPathId:row.avatarPathId,bundle:row.bundle,bundleSha256:row.bundleSha256,nativeAnimator:row.animator,exportNormalizationScale:Math.abs(rootNode.scale.y),binding,engineSha256:native[key].engineSha256||null,methods:native[key].methods||[],generic:native[key].generic===true,clips};
 }
 write(path.join(out,'manifest.json'),manifest);
 console.log(JSON.stringify(Object.fromEntries(Object.entries(manifest.rigs).map(([key,r])=>[key,Object.fromEntries(Object.entries(r.clips).map(([k,c])=>[k,c.measurement?{sole:c.measurement.soleRange,height:c.measurement.anatomicalHeightRange}:c.blocker]))]))));
}

function measure(rig,data){
 const foot=/(?:ankle|ball|toe|foot)/i,head=/headJNT|helmet/i,exclude=/^(swd_|rfl_|pst_|stf_|fx_|vfx_|effect)/i;
 const envelope=new THREE.Box3(),body=new THREE.Box3(),sole=[Infinity,-Infinity],height=[Infinity,-Infinity],landmarks=[];
 const times=[...new Set(data.tracks.flatMap(t=>t.times))].sort((a,b)=>a-b),sampleTimes=[...new Set([...times,...times.slice(1).map((t,i)=>(t+times[i])/2)])].sort((a,b)=>a-b);
 for(const time of sampleTimes){rig.apply(data,time);let low=Infinity,high=-Infinity;
  rig.vertices((v,p,i)=>{envelope.expandByPoint(v);if(exclude.test(p.node.name))return;body.expandByPoint(v);if(!p.skin)return;let f=0,g=0;for(let k=0;k<4;k++){const bone=rig.nodes[p.skin.joints[p.joints[i*4+k]]].userData.nativeBoneName||'';if(foot.test(bone))f+=p.weights[i*4+k];if(head.test(bone))g+=p.weights[i*4+k];}if(f>.2)low=Math.min(low,v.y);if(g>.2)high=Math.max(high,v.y);});
  sole[0]=Math.min(sole[0],low);sole[1]=Math.max(sole[1],low);height[0]=Math.min(height[0],high-low);height[1]=Math.max(height[1],high-low);
 }
 for(const time of [0,data.duration/4,data.duration/2,data.duration*3/4,data.duration]){rig.apply(data,time);const points={};for(const name of ['headJNT','pelvicJNT','Left_shldrJNT','Right_shldrJNT','Left_elbwJNT','Right_elbwJNT','Left_wrstJNT','Right_wrstJNT','Left_ankleJNT','Right_ankleJNT','Left_ballJNT','Right_ballJNT'])points[name]=rig.names.get(name)?.getWorldPosition(new THREE.Vector3()).toArray();landmarks.push({time,points});}
 rig.reset();return {measurement:{samples:sampleTimes.length,soleRange:sole,anatomicalHeightRange:height,fullSweptBounds:{min:envelope.min.toArray(),max:envelope.max.toArray()},bodySweptBounds:{min:body.min.toArray(),max:body.max.toArray()},radius:Math.max(...[envelope.min.x,envelope.max.x].flatMap(x=>[envelope.min.z,envelope.max.z].map(z=>Math.hypot(x,z))))+.12,landmarks,units:'existing exact GLB normalized units; convert uniform presentation scale coherently',groundCorrection:0}};
}
