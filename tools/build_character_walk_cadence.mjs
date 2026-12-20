// Measure the existing relaxed walk on each exact rig. No run clips are used.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import * as THREE from 'three';
import {readRig} from './owned-pose-rig.mjs';
const hash=b=>createHash('sha256').update(b).digest('hex'),root='assets/cantina/owned-poses-v2/',out='assets/cantina/character-locomotion/';
const original=JSON.parse(fs.readFileSync(root+'manifest.json')),manifest={version:1,models:{}};fs.mkdirSync(out,{recursive:true});
// Generic Avatars have no target Human axes. Transfer the relaxed cycle in
// common actor-space rest axes, rather than copying donor local rotations.
const reference=readRig(fs.readFileSync(root+'macewindu.glb')),referenceWalk=JSON.parse(fs.readFileSync(root+'macewindu-hmn_barpatron_walk.json'));
const actor=rig=>rig.names.get([...rig.names.keys()].find(n=>n.startsWith('unit.char_')));
function frameQuaternion(rig,node){return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().copy(actor(rig).matrixWorld).invert().multiply(node.matrixWorld));}
const referenceRest=new Map([...reference.names].filter(([,n])=>n).map(([name,node])=>[name,frameQuaternion(reference,node)]));
function retargetRelaxedWalk(rig,data){
 rig.reset();const targetRest=new Map([...rig.names].filter(([,n])=>n).map(([name,node])=>[name,frameQuaternion(rig,node)])),names=referenceWalk.tracks.filter(t=>t.property==='quaternion'&&rig.names.get(t.bone)).map(t=>t.bone),depth=node=>{let d=0;while(node.parent){d++;node=node.parent;}return d;};names.sort((a,b)=>depth(rig.names.get(a))-depth(rig.names.get(b)));
 const times=Array.from({length:161},(_,i)=>data.duration*i/160),values=new Map(names.map(n=>[n,[]])),positions=[],pelvis=rig.names.get('pelvicJNT'),restPosition=pelvis.position.clone(),soleLookup=new Map(data.contact.soles.map(p=>[p.mesh,new Set(p.vertices)])),bounds=new THREE.Box3();
 for(const time of times){reference.apply(referenceWalk,time);rig.reset();for(const name of names){const node=rig.names.get(name),desired=frameQuaternion(reference,reference.names.get(name)).multiply(referenceRest.get(name).clone().invert()).multiply(targetRest.get(name));const parent=frameQuaternion(rig,node.parent);node.quaternion.copy(parent.invert().multiply(desired)).normalize();rig.root.updateMatrixWorld(true);const prior=values.get(name),q=node.quaternion.clone();if(prior.length&&new THREE.Quaternion().fromArray(prior,prior.length-4).dot(q)<0)q.set(-q.x,-q.y,-q.z,-q.w);prior.push(...q.toArray());}
  let sole=Infinity;rig.vertices((v,p,i)=>{if(soleLookup.get(p.node.name)?.has(i))sole=Math.min(sole,v.y);});const worldUp=new THREE.Vector3(0,-sole,0),inverse=pelvis.parent.matrixWorld.clone().invert(),origin=new THREE.Vector3().applyMatrix4(inverse);pelvis.position.copy(restPosition).add(worldUp.applyMatrix4(inverse).sub(origin));positions.push(...pelvis.position.toArray());rig.root.updateMatrixWorld(true);bounds.union(rig.bounds());
 }
 data.tracks=names.map(bone=>({bone,property:'quaternion',times,values:values.get(bone)}));data.tracks.push({bone:'pelvicJNT',property:'position',times,values:positions});data.contact.bounds={min:bounds.min.toArray(),max:bounds.max.toArray()};data.source='Original relaxed hmn_barpatron_walk; application rest-axis retarget from its supported humanoid binding';rig.reset();
}
for(const [modelKey,row]of Object.entries(original.rigs)){
 const model=fs.readFileSync(root+modelKey+'.glb');if(hash(model)!==row.modelSha256)throw Error('Exact model changed');
 const source=root+modelKey+'-hmn_barpatron_walk.json',bytes=fs.readFileSync(source),data=JSON.parse(bytes);if(hash(bytes)!==row.clips.hmn_barpatron_walk.sha256||data.name!=='hmn_barpatron_walk')throw Error('Relaxed walk changed');
 const rig=readRig(model);if(['leia_princess','han','reyjakku'].includes(modelKey))retargetRelaxedWalk(rig,data);
 const lookup=new Map(data.contact.soles.map(p=>[p.mesh,new Set(p.vertices)])),points=[],velocities=[];let low=Infinity,high=-Infinity;
 for(let i=0;i<=160;i++){rig.apply(data,data.duration*i/160);let sole=Infinity;rig.vertices((v,p,index)=>{if(lookup.get(p.node.name)?.has(index))sole=Math.min(sole,v.y);});low=Math.min(low,sole);high=Math.max(high,sole);points.push({sole,feet:['Left_ballJNT','Right_ballJNT'].map(n=>rig.names.get(n).getWorldPosition(new THREE.Vector3()))});}
 for(let i=1;i<points.length;i++)for(let foot=0;foot<2;foot++){const a=points[i-1].feet[foot],b=points[i].feet[foot],v=(b.z-a.z)/(data.duration/160);if(Math.max(a.y,b.y)<points[i].sole+.14&&v>.05&&v<2.5)velocities.push(v);}
 velocities.sort((a,b)=>a-b);const nominalSpeed=velocities[Math.floor(velocities.length/2)];if(!(nominalSpeed>.1&&nominalSpeed<2))throw Error('Unverified relaxed cadence');
 data.cadence={duration:data.duration,stride:nominalSpeed*data.duration,nominalSpeed,recommendedSpeed:nominalSpeed,measurement:'Median backward ball-joint stance travel on this exact target; phase follows accepted navigation distance'};
 data.contact.soleRange=[low,high];data.contact.preserveFlight=false;
 const file=modelKey+'.json',payload=JSON.stringify(data);fs.writeFileSync(out+file,payload);
 manifest.models[modelKey]={definition:row.definition,modelSha256:row.modelSha256,file,sha256:hash(payload),clip:data.name,source:{package:'owned-poses-v2',walkSha256:hash(bytes)},cadence:data.cadence};
 console.log(JSON.stringify({modelKey,clip:data.name,speed:nominalSpeed,stride:data.cadence.stride,sole:[low,high]}));
}
// Use the existing paired standing interaction. Transfer the arm chains
// relative to the chest, leaving the live idle stance and gaze independent.
const social='assets/cantina-owned-social-roster/',donor=JSON.parse(fs.readFileSync(social+'luke_ep4.json')),talk=donor.clips['914'];
const packed=fs.readFileSync(social+talk.file);
if(hash(packed)!==talk.sha256||talk.name!=='hmn_cantina_pairedstanding_interact_left_01_female')throw Error('Standing interaction identity changed');
const frames=new Float32Array(packed.buffer,packed.byteOffset,packed.byteLength/4);
const armNames=donor.hierarchy.map(n=>n.bone).filter(n=>/^(spine2JNT|(Left|Right)_(clav|shldr|elbw|wrst)JNT)$/.test(n));
const walkNames=referenceWalk.tracks.filter(t=>t.property==='quaternion').map(t=>t.bone),boneNames=[...new Set([...walkNames,...armNames])],cycles={};
const times=Array.from({length:161},(_,i)=>referenceWalk.duration*i/160),tracks=walkNames.map(bone=>({bone,times,values:[]}));
for(const time of times){reference.apply(referenceWalk,time);for(const t of tracks)t.values.push(...frameQuaternion(reference,reference.names.get(t.bone)).normalize().toArray());}
cycles.walk={name:referenceWalk.name,duration:referenceWalk.duration,tracks};
const rotation=m=>{const q=new THREE.Quaternion();m.decompose(new THREE.Vector3(),q,new THREE.Vector3());return q.normalize();};
const arms=armNames.map(bone=>({bone,times:[],values:[]}));
for(let i=0;i<talk.frameCount;i++){
 if(i%4&&i!==talk.frameCount-1)continue;
 const world=new Map();
 for(const [j,n] of donor.hierarchy.entries()){
  const m=new THREE.Matrix4().fromArray(frames,16*(i*talk.matrixCount+j));
  if(world.has(n.parentTransformPathId))m.premultiply(world.get(n.parentTransformPathId));
  world.set(n.transformPathId,m);
  const track=arms.find(t=>t.bone===n.bone);if(!track)continue;
  const delta=rotation(m).multiply(rotation(new THREE.Matrix4().fromArray(n.referenceActorMatrix)).invert());
  track.values.push(...delta.multiply(referenceRest.get(n.bone)).normalize().toArray());track.times.push(talk.times[i]);
 }
}
cycles.talk={name:talk.name,duration:talk.duration,tracks:arms};
reference.reset();const hip=reference.names.get('pelvicJNT').getWorldPosition(new THREE.Vector3()),ankle=reference.names.get('Left_ankleJNT').getWorldPosition(new THREE.Vector3()),generic={version:1,rest:Object.fromEntries(boneNames.map(n=>[n,referenceRest.get(n).toArray()])),legLength:hip.distanceTo(ankle),cycles};
const genericBytes=JSON.stringify(generic);fs.writeFileSync(out+'generic-source.json',genericBytes);manifest.generic={file:'generic-source.json',sha256:hash(genericBytes)};
fs.writeFileSync(out+'manifest.json',JSON.stringify(manifest,null,2)+'\n');
