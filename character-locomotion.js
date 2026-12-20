import * as THREE from 'three';
import {nativeAnimationClip} from './native-animation.js';
let emitted={};
try{emitted=import.meta.glob('./assets/cantina/character-locomotion/*.json',{eager:true,query:'?url',import:'default'});}catch{}
const url=name=>new URL(emitted['./assets/cantina/character-locomotion/'+name]||'./assets/cantina/character-locomotion/'+name,import.meta.url);
const caches=new WeakMap();
let genericPromise;
export function loadGenericCharacterMotion(){return genericPromise??=(async()=>{const manifest=await (await fetch(url('manifest.json'))).json(),row=manifest.generic;if(row?.file!=='generic-source.json')throw Error('Generic motion catalogue unavailable');const response=await fetch(url(row.file));if(!response.ok)throw Error('Generic motion unavailable');const bytes=await response.arrayBuffer(),sha=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(b=>b.toString(16).padStart(2,'0')).join('');if(sha!==row.sha256)throw Error('Generic motion fingerprint mismatch');return JSON.parse(new TextDecoder().decode(bytes));})().catch(e=>{genericPromise=null;throw e;});}
export async function loadCharacterLocomotion(modelKey,identity,{fetcher=fetch}={}){
 if(!/^[a-z0-9_]+$/.test(modelKey))throw Error('Invalid locomotion model');
 let cache=caches.get(fetcher);if(!cache){cache=new Map();caches.set(fetcher,cache);}
 if(!cache.has('manifest'))cache.set('manifest',fetcher(url('manifest.json')).then(r=>{if(!r.ok)throw Error('Locomotion catalogue unavailable');return r.json();}));
 const manifest=await cache.get('manifest'),row=manifest.version===1&&manifest.models?.[modelKey];
 if(!row||row.definition!==identity.definition||row.modelSha256!==identity.modelSha256||row.file!==modelKey+'.json')throw Error('Character locomotion identity mismatch');
 if(!cache.has(modelKey))cache.set(modelKey,(async()=>{const response=await fetcher(url(row.file));if(!response.ok)throw Error('Character locomotion unavailable');const bytes=await response.arrayBuffer(),digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(b=>b.toString(16).padStart(2,'0')).join('');if(digest!==row.sha256)throw Error('Character locomotion checksum mismatch');const data=JSON.parse(new TextDecoder().decode(bytes));if(data.name!==row.clip||!(data.cadence?.stride>0)||!(data.cadence?.recommendedSpeed>0))throw Error('Invalid character cadence');return data;})().catch(e=>{cache.delete(modelKey);throw e;}));
 return cache.get(modelKey);
}

/** One mixer; source phase follows accepted travel, including blocked frames. */
export function createCharacterLocomotion(root,{idleData,walkData,supportRoot,stand,floorY,seed=0}){
 const restPose=[];root.updateMatrixWorld(true);root.traverse(node=>restPose.push({node,matrix:node.matrix.clone(),auto:node.matrixAutoUpdate,visible:node.visible}));
 // Keep the character's own upper-body/weapon idle on its own layer. Only
 // pelvis and leg tracks crossfade to the shared walking cycle.
 const lowerBody=track=>track.bone==='pelvicJNT'||/^(Left|Right)_(hip|knee|ankle|ball|toe)JNT$/.test(track.bone);
 const idleClip=nativeAnimationClip(root,{...idleData,tracks:idleData.tracks.filter(lowerBody)}),upperClip=nativeAnimationClip(root,{...idleData,name:idleData.name+'::upper-body',tracks:idleData.tracks.filter(t=>!lowerBody(t))}),walkClip=nativeAnimationClip(root,{...walkData,tracks:walkData.tracks.filter(lowerBody)}),mixer=new THREE.AnimationMixer(root),idle=mixer.clipAction(idleClip),upper=mixer.clipAction(upperClip),walk=mixer.clipAction(walkClip);
 idle.play();upper.play();idle.time=upper.time=(Math.abs(seed)*.371)%idleClip.duration;walk.setEffectiveTimeScale(0);
 const meshes=new Map();root.traverse(n=>{if(n.isSkinnedMesh)meshes.set(n.name,n);});
 const probes=walkData.contact.soles.map(p=>({mesh:meshes.get(p.mesh),vertices:p.vertices}));
 if(probes.some(p=>!p.mesh))throw Error('Native locomotion sole binding missing');
 const point=new THREE.Vector3(),last=stand.getWorldPosition(new THREE.Vector3()),scale=stand.getWorldScale(new THREE.Vector3()).y,stride=walkData.cadence.stride*scale;
 let active='idle',previous=null,phase=0,acceptedDistance=0,playbackRate=0,dead=false,disabled=false,correction=0;
 const updateSupport=()=>{
  supportRoot.position.y=-walkData.contact.soleRange[0]*(walk.isScheduled()?walk.getEffectiveWeight():0);stand.updateMatrixWorld(true);
  let sole=Infinity;for(const p of probes){p.mesh.skeleton.update();for(const index of p.vertices){p.mesh.getVertexPosition(index,point);point.applyMatrix4(p.mesh.matrixWorld);sole=Math.min(sole,point.y);}}
  correction=Math.max(0,floorY()-sole);if(!Number.isFinite(correction)||correction>.2*scale){disabled=true;return;}
  supportRoot.position.y+=correction/scale;stand.updateMatrixWorld(true);
 };
 const motion={name:idleData.name,mixer,
  get currentClip(){return active==='walk'?walkData.name:idleData.name;},get disabled(){return disabled;},get canAdvance(){return !dead&&!disabled;},
  get recommendedSpeed(){return walkData.cadence.recommendedSpeed*scale;},
  get contactState(){return {correctionY:correction,disabled};},
  get motionState(){return {active,pending:false,source:'native-relaxed-walk',acceptedDistance,stride,phase,playbackRate};},
  captureRestPose:()=>restPose,
  play(name,duration=.3){const next=name===walkData.name?'walk':name===idleData.name?'idle':null;if(dead||disabled||!next||next===active)return false;const from=active==='walk'?walk:idle,to=next==='walk'?walk:idle;to.enabled=true;to.stopFading().setEffectiveWeight(1).play();if(next==='walk'){walk.time=phase;walk.setEffectiveTimeScale(0);}else idle.setEffectiveTimeScale(1);from.stopFading().crossFadeTo(to,THREE.MathUtils.clamp(duration,0,.35),false);active=next;return true;},
  sample(seconds){if(dead)return false;const dt=previous===null?0:THREE.MathUtils.clamp(seconds-previous,0,.1);previous=seconds;const current=stand.getWorldPosition(new THREE.Vector3()),distance=current.distanceTo(new THREE.Vector3(last.x,current.y,last.z));last.copy(current);
   if(active==='walk'&&!disabled){acceptedDistance+=distance;const advance=distance/stride*walkData.duration;phase=(phase+advance)%walkData.duration;walk.time=phase;playbackRate=dt>0?advance/dt:0;}else playbackRate=0;
   mixer.update(dt);updateSupport();return !disabled;},
  dispose(){if(dead)return;dead=true;mixer.stopAllAction();mixer.uncacheRoot(root);supportRoot.position.y=0;},
 };
 mixer.update(0);updateSupport();return motion;
}
