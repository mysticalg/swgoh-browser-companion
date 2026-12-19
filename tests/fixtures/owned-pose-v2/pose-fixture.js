// Standalone scene: no main.js, production Cantina, accounts, helper, or RPC.
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OWNED_MOTION_MANIFEST_URL,OWNED_MOTION_MODELS,resolveOwnedMotion,createOwnedPoseSession} from '../../../cantina-owned-motion-catalogue.js';
const manifest=await fetch(OWNED_MOTION_MANIFEST_URL).then(r=>r.json());
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(1440,800);renderer.setPixelRatio(1);document.body.append(renderer.domElement);
const scene=new THREE.Scene();scene.background=new THREE.Color('#182333');scene.add(new THREE.HemisphereLight(0xffffff,0x555577,3));
const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(-3,8,6);scene.add(light);
const camera=new THREE.OrthographicCamera(-5.8,5.8,3.22,-3.22,.01,60);camera.position.set(0,7,-13);camera.lookAt(0,.4,0);
const loader=new GLTFLoader(),actors=[],hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(n=>n.toString(16).padStart(2,'0')).join('');
for(const [definition,key] of Object.entries(OWNED_MOTION_MODELS)){
 const r=manifest.rigs[key],initialBinding=resolveOwnedMotion({manifest,account:{rosterConfirmed:true,ownedDefinitions:[definition]},definition,modelKey:key,modelSha256:r.modelSha256,avatar:r.avatar,kind:'walk',freeRadius:10});
 const bytes=await fetch(initialBinding.modelUrl).then(r=>r.arrayBuffer());
 if(await hash(bytes)!==r.modelSha256)throw Error('Model fingerprint mismatch '+key);
 const gltf=await loader.parseAsync(bytes,''),root=gltf.scene,index=actors.length;
 root.position.set((1-index%3)*3.6,0,index<3?1.9:-1.9);scene.add(root);root.updateMatrixWorld(true);
 const floor=new THREE.Mesh(new THREE.PlaneGeometry(3.4,3.4),new THREE.MeshStandardMaterial({color:0x374151,roughness:1}));floor.rotation.x=-Math.PI/2;floor.position.copy(root.position);floor.position.y=-.005;scene.add(floor);
 const names=new Map();root.traverse(n=>{if(n.userData.nativeBoneName)names.set(n.userData.nativeBoneName,n);});
 const idleBytes=await fetch(initialBinding.idleUrl).then(r=>r.arrayBuffer());if(await hash(idleBytes)!==r.idle.sha256)throw Error('Idle fingerprint mismatch');
 const idleData=JSON.parse(new TextDecoder().decode(idleBytes));
 const idleTracks=idleData.tracks.map(t=>{const node=names.get(t.bone);if(!node)throw Error('Idle joint missing '+t.bone);node.matrixAutoUpdate=true;return new (t.property==='quaternion'?THREE.QuaternionKeyframeTrack:THREE.VectorKeyframeTrack)(node.uuid+'.'+t.property,t.times,t.values);});
 const mixer=new THREE.AnimationMixer(root),idle=mixer.clipAction(new THREE.AnimationClip(idleData.name,idleData.duration,idleTracks)).play();mixer.update(0);
 actors.push({key,definition,root,mixer,idle,sessions:[],modelSha256:r.modelSha256,avatar:r.avatar});
 document.querySelector('#labels').append(Object.assign(document.createElement('span'),{textContent:definition}));
}
function draw(){scene.updateMatrixWorld(true);renderer.render(scene,camera);}
function measureActor(a){let meshes=0;const box=new THREE.Box3();a.root.traverse(n=>{if(n.isSkinnedMesh){n.skeleton.update();n.computeBoundingBox();box.union(n.boundingBox.clone().applyMatrix4(n.matrixWorld));meshes++;}});return {key:a.key,meshes,minY:box.min.y,maxY:box.max.y,finite:[...box.min.toArray(),...box.max.toArray()].every(Number.isFinite),actions:a.mixer._actions.length,bindings:a.mixer._bindings.length};}
function measurements(){return actors.map(measureActor);}
window.poseFixture={ready:true,async pose(kind,fraction=.5){
 for(const a of actors){for(const session of a.sessions)session.dispose();a.sessions=[];
  const binding=resolveOwnedMotion({manifest,account:{rosterConfirmed:true,ownedDefinitions:[a.definition]},definition:a.definition,modelKey:a.key,modelSha256:a.modelSha256,avatar:a.avatar,kind,freeRadius:10});
  if(!binding.enabled)throw Error(binding.reason);
  const bytes=await fetch(binding.url).then(r=>r.arrayBuffer());if(await hash(bytes)!==binding.sha256)throw Error('Sidecar fingerprint mismatch');
  const data=JSON.parse(new TextDecoder().decode(bytes)),session=createOwnedPoseSession(a.root,{mixer:a.mixer,idleAction:a.idle,binding,data});a.sessions.push(session);session.play();
  // Advance through the real idle-to-pose blend with bounded deltas.
  a.maxBlendSoleError=0;
  for(let i=0;i<Math.ceil(binding.duration*fraction*120);i++){
   if(!session.update(1/120,0))throw Error('Unsafe contact '+a.key);
   if(i<43)a.maxBlendSoleError=Math.max(a.maxBlendSoleError,Math.abs(measureActor(a).minY));
  }
 }
 document.querySelector('#status').textContent=kind+' — native clips; all seating/drinking requests retain standing idle';draw();return measurements().map((r,i)=>({...r,maxBlendSoleError:actors[i].maxBlendSoleError}));
 },verifyExit(){const rows=[];for(const a of actors){const s=a.sessions[0],before=a.root.matrixWorld.toArray();s.stop();let error=0;for(let i=0;i<48;i++){if(!s.update(1/120,0))throw Error('Unsafe exit '+a.key);error=Math.max(error,Math.abs(measureActor(a).minY));}rows.push({key:a.key,maxExitSoleError:error,active:s.active,rootUnchanged:before.every((v,i)=>v===a.root.matrixWorld.elements[i])});}return rows;
 },cleanup(){for(const a of actors){for(const s of a.sessions)s.dispose();a.sessions=[];a.mixer.stopAllAction();a.mixer.uncacheRoot(a.root);scene.remove(a.root);a.root.traverse(n=>{n.skeleton?.dispose();n.geometry?.dispose();for(const m of (Array.isArray(n.material)?n.material:[n.material]).filter(Boolean)){for(const v of Object.values(m))if(v?.isTexture)v.dispose();m.dispose();}});}scene.traverse(n=>{n.geometry?.dispose();n.material?.dispose();});scene.clear();renderer.renderLists.dispose();draw();const actorResults=measurements();renderer.dispose();const result={actors:actorResults,memory:{...renderer.info.memory}};renderer.forceContextLoss();return result;},measurements};
draw();document.querySelector('#status').textContent='Ready — six exact models; local native idle';
