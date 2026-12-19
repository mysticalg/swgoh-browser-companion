// Standalone scene: no main.js, production Cantina, accounts, helper, or RPC.
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {REPRESENTATIVE_MOTION_MANIFEST_URL,REPRESENTATIVE_MOTION_MODELS,resolveRepresentativeMotion,createRepresentativePoseSession,loadRepresentativeModel} from '../../../cantina-representative-motion-catalogue.js';
const manifest=await fetch(REPRESENTATIVE_MOTION_MANIFEST_URL).then(r=>r.json());
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(1440,800);renderer.setPixelRatio(1);document.body.append(renderer.domElement);
const scene=new THREE.Scene();scene.background=new THREE.Color('#182333');scene.add(new THREE.HemisphereLight(0xffffff,0x555577,3));
const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(-3,8,6);scene.add(light);
const camera=new THREE.OrthographicCamera(-1.9,1.9,1.23,-1.23,.01,60);camera.position.set(2.5,2.6,-7);camera.lookAt(0,.85,0);
const loader=new GLTFLoader(),actors=[],hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(n=>n.toString(16).padStart(2,'0')).join('');
for(const [portraitId,key] of Object.entries(REPRESENTATIVE_MOTION_MODELS)){
 const r=manifest.rigs[key],loaded=await loadRepresentativeModel({manifest,portraitId,loader}),root=loaded.root;
 scene.add(root);root.updateMatrixWorld(true);
 const floor=new THREE.Mesh(new THREE.PlaneGeometry(5,5),new THREE.MeshStandardMaterial({color:0x374151,roughness:1}));floor.rotation.x=-Math.PI/2;floor.position.y=-.005;scene.add(floor);
 const mixer=new THREE.AnimationMixer(root),idle=mixer.clipAction(loaded.idleClip).play();mixer.update(0);
 actors.push({key,portraitId,root,mixer,idle,loaded,sessions:[]});
 document.querySelector('#labels').append(Object.assign(document.createElement('span'),{textContent:portraitId+' / VISASMARR (appearance only)'}));
}
function draw(){scene.updateMatrixWorld(true);renderer.render(scene,camera);}
function measureActor(a){let meshes=0;const box=new THREE.Box3();a.root.traverse(n=>{if(n.isSkinnedMesh){n.skeleton.update();n.computeBoundingBox();box.union(n.boundingBox.clone().applyMatrix4(n.matrixWorld));meshes++;}});return {key:a.key,meshes,minY:box.min.y,maxY:box.max.y,finite:[...box.min.toArray(),...box.max.toArray()].every(Number.isFinite),actions:a.mixer._actions.length,bindings:a.mixer._bindings.length};}
function measurements(){return actors.map(measureActor);}
window.poseFixture={ready:true,async pose(kind,fraction=.5){
 for(const a of actors){for(const session of a.sessions)session.dispose();a.sessions=[];
  const {binding,data}=await a.loaded.loadMotion(kind,{freeRadius:10});
  if(!binding.enabled)throw Error(binding.reason);
  const session=createRepresentativePoseSession(a.root,{mixer:a.mixer,idleAction:a.idle,binding,data});a.sessions.push(session);session.play();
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
draw();document.querySelector('#status').textContent='Ready — one exact representative; local native idle';

window.render_game_to_text=()=>JSON.stringify({ready:true,actors:measurements(),ownershipEvidence:false});
window.advanceTime=ms=>{for(const a of actors)for(const s of a.sessions)s.update(Math.min(ms/1000,.1),0);draw();};
