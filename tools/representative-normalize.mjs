// Normalize and clamp native decoded tracks, then ground actual skinned soles.
import fs from 'node:fs';
import * as THREE from 'three';
import {readRig,weaponHeadDistance} from './owned-pose-rig.mjs';

export function normalizePose(rig,raw,nativeIdle=false){
 const data=structuredClone(raw),duration=data.duration;
 if(!(duration>0))throw Error('Invalid playback span');
 // No target translation/scale or weapon tracks may be borrowed from the source.
 if(data.tracks.some(t=>t.property!=='quaternion'&&!(nativeIdle&&/^Right_wpn(_offset)?JNT$/.test(t.bone)&&['position','scale'].includes(t.property))))throw Error('Unexpected source translation/scale; explicit adaptation required');
 for(const t of data.tracks){
  if(!rig.names.has(t.bone))throw Error('Unmatched target joint '+t.bone);
  if(t.property!=='quaternion'){
   if(t.values.length!==t.times.length*3||!t.values.every(Number.isFinite)||t.times[0]!==0)throw Error('Invalid native weapon track');
   const times=t.times.filter(v=>v<=duration),values=t.values.slice(0,times.length*3);
   rig.apply(raw,duration);if(times.at(-1)<duration){times.push(duration);values.push(...rig.names.get(t.bone)[t.property].toArray());}
   t.times=times;t.values=values;continue;
  }
  const q=new THREE.Quaternion(),previous=new THREE.Quaternion(),times=[],values=[];
  if(t.times.length*4!==t.values.length)throw Error('Malformed quaternion track');
  for(let i=0;i<t.times.length;i++){
   const time=Math.max(0,t.times[i]);
   if(!Number.isFinite(time)||!t.values.slice(i*4,i*4+4).every(Number.isFinite))throw Error('Non-finite track');
   if(time>duration)break;
   if(times.length&&time<=times.at(-1))continue;
   q.fromArray(t.values,i*4);if(q.lengthSq()<.5)throw Error('Degenerate rotation');q.normalize();
   if(times.length&&previous.dot(q)<0)q.set(-q.x,-q.y,-q.z,-q.w);
   times.push(time);values.push(...q.toArray());previous.copy(q);
  }
  if(times[0]!==0)throw Error('Missing start sample');
  // Sample the native endpoint with quaternion interpolation, excluding padding.
  rig.apply(raw,duration);q.copy(rig.names.get(t.bone).quaternion).normalize();
  if(previous.dot(q)<0)q.set(-q.x,-q.y,-q.z,-q.w);
  if(times.at(-1)<duration){times.push(duration);values.push(...q.toArray());}
  t.times=times;t.values=values;
 }
 rig.reset();const restBounds=rig.bounds();
 // Select sole vertices by original rest geometry, never a weapon tip or cape.
 // Both ankles/balls must be present. Vertex selection follows leg skin joints.
 for(const n of ['Left_ankleJNT','Right_ankleJNT','Left_ballJNT','Right_ballJNT','pelvicJNT'])if(!rig.names.has(n))throw Error('Unverified foot/pelvis layout '+n);
 const soles=new Set(),soleMeshes=new Map();
 rig.vertices((v,p,i)=>{if(!p.skin||v.y>restBounds.min.y+.12)return;let leg=0;for(let k=0;k<4;k++){const name=rig.nodes[p.skin.joints[p.joints[i*4+k]]].userData.nativeBoneName;if(/(ankle|ball)JNT$/.test(name||''))leg+=p.weights[i*4+k];}if(leg>.2){soles.add(p.positions.byteOffset+':'+i);if(!soleMeshes.has(p.node.name))soleMeshes.set(p.node.name,new Set());soleMeshes.get(p.node.name).add(i);}});
 if(soles.size<6)throw Error('No proved skinned sole vertices');
 const soleMin=()=>{let y=Infinity;rig.vertices((v,p,i)=>{if(soles.has(p.positions.byteOffset+':'+i))y=Math.min(y,v.y);});return y;};
 const baseline=soleMin(),pelvis=rig.names.get('pelvicJNT'),index=rig.nodes.indexOf(pelvis),rest=rig.rest[index].position;
 const times=[...new Set(data.tracks.flatMap(t=>t.times))].sort((a,b)=>a-b),values=[],envelope=new THREE.Box3();
 let correctionMax=0,errorMax=0,pelvisMin=Infinity,pelvisMax=-Infinity,minHeadClearance=Infinity;
 // Correct only pelvis elevation; rest local X/Z, root and all weapons stay exact.
 const positionTrack={bone:'pelvicJNT',property:'position',type:'vector',times,values};
 for(const time of times){
  rig.apply(data,time);const correction=baseline-soleMin();correctionMax=Math.max(correctionMax,Math.abs(correction));
  const inverse=pelvis.parent.matrixWorld.clone().invert(),a=new THREE.Vector3(0,0,0).applyMatrix4(inverse),b=new THREE.Vector3(0,correction,0).applyMatrix4(inverse).sub(a);
  pelvis.position.copy(rest).add(b);rig.root.updateMatrixWorld(true);values.push(...pelvis.position.toArray());
  errorMax=Math.max(errorMax,Math.abs(soleMin()-baseline));envelope.union(rig.bounds());
  minHeadClearance=Math.min(minHeadClearance,weaponHeadDistance(rig));
  const y=pelvis.getWorldPosition(new THREE.Vector3()).y;pelvisMin=Math.min(pelvisMin,y);pelvisMax=Math.max(pelvisMax,y);
 }
 if(correctionMax>.22)throw Error('Unsafe vertical adaptation '+correctionMax);
 if(minHeadClearance<.14)throw Error('Weapon enters conservative head exclusion sphere');
 data.tracks.push(positionTrack);
 data.contact={mode:'standing-skinned-sole',soleVertexCount:soles.size,soles:[...soleMeshes].map(([mesh,indices])=>({mesh,vertices:[...indices].sort((a,b)=>a-b)})),floorY:baseline,maxVerticalCorrection:correctionMax,
  maxSampledSoleError:errorMax,pelvisY:[pelvisMin,pelvisMax],minWeaponHeadDistance:minHeadClearance,headExclusionRadius:.14,bounds:{min:envelope.min.toArray(),max:envelope.max.toArray()},
  clearanceRadius:Math.max(...[envelope.min.x,envelope.max.x].flatMap(x=>[envelope.min.z,envelope.max.z].map(z=>Math.hypot(x,z))))+.12,
  interpolationTolerance:.015,blendSeconds:.35,chair:null,prop:null};
 rig.reset();return data;
}

if(process.argv[1]?.endsWith('representative-normalize.mjs')){
 const rig=readRig(fs.readFileSync(process.argv[2])),raw=JSON.parse(fs.readFileSync(process.argv[3]));
 const result=normalizePose(rig,raw,process.argv[5]==='--native-idle');fs.writeFileSync(process.argv[4],JSON.stringify(result));
 console.log(JSON.stringify({clip:result.name,contact:result.contact}));
}
