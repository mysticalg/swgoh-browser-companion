// Offline adapter for unity-asset-reader-animation 2.0.0 (MIT).
// Original implementation and license remain in the isolated tool installation.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import * as THREE from 'three';
const tool=path.resolve('work/animation-tools');
const source=fs.readFileSync(path.join(tool,'node_modules/unity-asset-reader-animation/dist/index.mjs'),'utf8');
if(!source.includes('function sampleHumanoid(')||!source.includes('function convertMuscleClip('))throw Error('Unsupported converter version');
const adapted=path.resolve('work/representative-motion/converter.mjs');
fs.writeFileSync(adapted,source.replace("from 'unity-asset-reader'","from '"+pathToFileURL(path.join(tool,'node_modules/unity-asset-reader/dist/index.mjs')).href+"'")+'\nexport {convertMuscleClip,sampleHumanoid};\n');
const {convertMuscleClip,sampleHumanoid}=await import(pathToFileURL(adapted));
const input=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const bytes=fs.readFileSync(input.model),size=bytes.readUInt32LE(12),gltf=JSON.parse(bytes.subarray(20,20+size).toString());
const nodes=gltf.nodes,parents=new Map(),names=new Map();
nodes.forEach((node,index)=>{
 for(const child of node.children||[])parents.set(child,index);
 const name=node.extras?.nativeBoneName;if(name){if(names.has(name))names.set(name,-1);else names.set(name,index);}
});
const tos=new Map((input.sourceAvatar||input.avatar)?.m_TOS||[]);
const target=bonePath=>names.get(bonePath?bonePath.split('/').at(-1):input.animatorRoot)??-1;
const localQuaternion=index=>{
 const node=nodes[index];if(node.rotation)return new THREE.Quaternion().fromArray(node.rotation);
 const p=new THREE.Vector3(),q=new THREE.Quaternion(),s=new THREE.Vector3();new THREE.Matrix4().fromArray(node.matrix||new THREE.Matrix4().toArray()).decompose(p,q,s);return q;
};
const curves=convertMuscleClip(input.clip,tos,(_,attribute)=>String(attribute)),tracks=new Map();
const add=(index,property,times,values,type)=>{
 if(index<0)return;const name=nodes[index].extras?.nativeBoneName;if(!name)return;
 if(!values.every(Number.isFinite))throw Error('Non-finite animation values');
 tracks.set(name+'.'+property,{bone:name,property,times,values:values.map(value=>Math.round(value*1e7)/1e7),type});
};
// The exported rig retains native local coordinates below its reflected root;
// do not mirror each joint again, which would invert the pose twice.
for(const [family,property,type,components] of [['rotation','quaternion','quaternion',['x','y','z','w']],['position','position','vector',['x','y','z']],['scale','scale','vector',['x','y','z']]]){
 for(const curve of curves[family])add(target(curve.path),property,curve.keyframes.map(key=>key.time),curve.keyframes.flatMap(key=>components.map(component=>key.value[component])),type);
}
const sampleAvatar=input.sourceAvatar||input.avatar;
const human=sampleAvatar?.m_Avatar?.m_Human?.data;
const samples=human?sampleHumanoid(sampleAvatar,curves.float,input.clip.m_SampleRate):null;
if(samples){
 const skeleton=human.m_Skeleton.data,mapped=skeleton.m_ID.map(id=>target(tos.get(id)));
 for(const bone of samples.bones){
  const index=mapped[bone.node];if(index<0)continue;
  const parent=mapped[skeleton.m_Node[bone.node].m_ParentId];let between=null;
  if(parent>=0){
   let at=parents.get(index);
   while(at!==undefined&&at!==parent){const q=localQuaternion(at);between=between?q.multiply(between):q;at=parents.get(at);}
   if(at!==parent)throw Error('Humanoid parent is outside the exported rig');
  }
  const values=[];let previous=null;
  for(const rotation of bone.rotations){
   const q=new THREE.Quaternion().fromArray(rotation);
   if(input.sourceAvatar){const rest=human.m_SkeletonPose.data.m_X[bone.node].q;const sourceRest=new THREE.Quaternion(rest.x,rest.y,rest.z,rest.w).normalize();q.premultiply(sourceRest.invert()).premultiply(localQuaternion(index));}
   if(between)q.premultiply(between.clone().invert());q.normalize();
   if(previous&&previous.dot(q)<0)q.set(-q.x,-q.y,-q.z,-q.w);values.push(...q.toArray());previous=q;
  }
  add(index,'quaternion',samples.times,values,'quaternion');
 }
}
const result={version:1,name:input.clip.m_Name,source:'Native AnimationClip and character Avatar',humanoid:Boolean(samples),duration:Math.max(...[...tracks.values()].flatMap(track=>track.times)),tracks:[...tracks.values()]};
// Humanoid streams contain decoder padding beyond the native playback span.
{const span=input.clip.m_MuscleClip?.m_StopTime-input.clip.m_MuscleClip?.m_StartTime;if(Number.isFinite(span)&&span>0)result.duration=Math.min(result.duration,span);}
if(!result.tracks.length||!Number.isFinite(result.duration)||result.duration<=0)throw Error('No playable native animation tracks');
fs.writeFileSync(process.argv[3],JSON.stringify(result));
console.log(JSON.stringify({name:result.name,humanoid:result.humanoid,tracks:result.tracks.length,duration:result.duration}));
