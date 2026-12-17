import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone} from 'three/addons/utils/SkeletonUtils.js';
import modelUrl from '../owned-poses-v2/han.glb?url';
import {HAN_NATIVE_GESTURE as m,loadHanNativeGestureAssets,verifyHanNativeGestureRig,placeHanNativeGestureRig,buildHanNativeGestureClips,createHanNativeGesturePlayer} from '../../../cantina-native-gesture-player.js';

const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setPixelRatio(1);renderer.setSize(1440,900);document.body.append(renderer.domElement);
const scene=new THREE.Scene();scene.background=new THREE.Color('#172435');scene.add(new THREE.HemisphereLight(0xffffff,0x657687,2.4));const light=new THREE.DirectionalLight(0xffe7ce,3.2);light.position.set(-3,5,-4);scene.add(light);
const camera=new THREE.PerspectiveCamera(39,1.6,.05,40);camera.position.set(3.15,2.6,-4.8);camera.lookAt(0,.7,0);
const floor=new THREE.Mesh(new THREE.PlaneGeometry(7,7),new THREE.MeshStandardMaterial({color:'#384a5a',roughness:1}));floor.rotation.x=-Math.PI/2;floor.position.y=-.0001;scene.add(floor);
const grid=new THREE.GridHelper(7,14,0x677a8d,0x4a5e70);grid.position.y=.0001;scene.add(grid);
const ring=new THREE.Mesh(new THREE.RingGeometry(m.footprint.radius-.012,m.footprint.radius,128),new THREE.MeshBasicMaterial({color:'#56baff',side:THREE.DoubleSide,transparent:true,opacity:.8}));ring.rotation.x=-Math.PI/2;ring.position.y=.002;scene.add(ring);
const table=new THREE.Mesh(new THREE.BoxGeometry(.5,.8,.5),new THREE.MeshStandardMaterial({color:'#be7450'}));table.position.set(-2,.4,1.4);scene.add(table);
const prop=new THREE.Mesh(new THREE.CylinderGeometry(.16,.16,.5,16),new THREE.MeshStandardMaterial({color:'#dbbe62'}));prop.position.set(2,.25,.9);scene.add(prop);
const actorProxy=new THREE.Mesh(new THREE.CapsuleGeometry(.24,.8,4,10),new THREE.MeshStandardMaterial({color:'#5ea9b9'}));actorProxy.position.set(2.5,.65,-.7);scene.add(actorProxy);

const modelBytes=await (await fetch(modelUrl)).arrayBuffer(),gltf=await new GLTFLoader().parseAsync(modelBytes,''),root=gltf.scene;
await verifyHanNativeGestureRig(root,modelBytes);placeHanNativeGestureRig(root);scene.add(root);root.updateMatrixWorld(true);
const sharedClone=clone(root); // Same immutable GPU assets, separate skeleton.
const assets=await loadHanNativeGestureAssets(),clips=buildHanNativeGestureClips(root,assets),mixer=new THREE.AnimationMixer(root),idle=mixer.clipAction(clips.idle).play();mixer.update(0);root.updateMatrixWorld(true);
const context={definition:'HANSOLO',modelKey:'han',owned:true,accountKey:'synthetic-fixture-generation',walking:false,modal:false,hidden:false};
const reservations={held:false,released:0,granted:0,valid:true,mode:'free',requests:[]};let player;
function collides(required,mesh){mesh.updateMatrixWorld(true);const box=new THREE.Box3().setFromObject(mesh),x=Math.max(box.min.x,Math.min(required.center[0],box.max.x)),z=Math.max(box.min.z,Math.min(required.center[2],box.max.z));return Math.hypot(x-required.center[0],z-required.center[2])<=required.radius;}
function reserve(required){
 reservations.requests.push(required);const floorClear=Math.abs(required.center[0])+required.radius<3.5&&Math.abs(required.center[2])+required.radius<3.5;
 if(!floorClear||[table,prop,actorProxy].some(mesh=>collides(required,mesh)))return {granted:false};
 reservations.held=true;reservations.granted++;let released=false;
 return {granted:true,center:[...required.center],reservedRadius:required.radius,isValid:()=>reservations.valid,release(){if(released)throw Error('Duplicate reservation release');released=true;reservations.held=false;reservations.released++;}};
}
const makePlayer=()=>createHanNativeGesturePlayer(root,{mixer,assets,idleAction:idle,eligibility:()=>context,reserve,floorY:0});player=makePlayer();
const sourceSoles=new Set();
root.traverse(mesh=>{
 if(!mesh.isSkinnedMesh)return;mesh.skeleton.update();const position=mesh.geometry.attributes.position,indices=mesh.geometry.attributes.skinIndex,weights=mesh.geometry.attributes.skinWeight;
 for(let i=0;i<position.count;i++){
  const p=mesh.getVertexPosition(i,new THREE.Vector3()).applyMatrix4(mesh.matrixWorld);if(p.y>.12)continue;let legWeight=0;
  for(let k=0;k<4;k++){const bone=mesh.skeleton.bones[indices.getComponent(i,k)],name=bone.userData.nativeBoneName||'';if(/(ankle|ball)JNT$/.test(name))legWeight+=weights.getComponent(i,k);}
  if(legWeight>.2)sourceSoles.add(mesh.uuid+':'+i);
 }
});
const resources={geometries:new Set(),materials:new Set(),textures:new Set(),skeletons:new Set()},disposals={geometries:0,materials:0,textures:0,skeletons:0};
for(const model of [root,sharedClone])model.traverse(n=>{if(n.geometry)resources.geometries.add(n.geometry);for(const material of [n.material].flat().filter(Boolean)){resources.materials.add(material);for(const value of Object.values(material))if(value?.isTexture)resources.textures.add(value);}if(n.isSkinnedMesh)resources.skeletons.add(n.skeleton);});
for(const kind of ['geometries','materials','textures'])for(const resource of resources[kind])resource.addEventListener('dispose',()=>disposals[kind]++);
for(const skeleton of resources.skeletons){const original=skeleton.dispose.bind(skeleton);skeleton.dispose=()=>{disposals.skeletons++;original();};}
let lastFootprint=player.footprint(),minSole=Infinity,maxSole=-Infinity,maxOutside=0,frameCount=0;const rootMatrix=root.matrixWorld.toArray();
function geometry(){
 root.updateMatrixWorld(true);let sole=Infinity;const bounds=new THREE.Box3(),weaponBounds=new THREE.Box3(),point=new THREE.Vector3();let meshes=0;
 const reservedBox=new THREE.Box3(new THREE.Vector3().fromArray(lastFootprint.bounds.min),new THREE.Vector3().fromArray(lastFootprint.bounds.max));
 root.traverse(mesh=>{
  if(!mesh.isMesh)return;meshes++;if(mesh.isSkinnedMesh)mesh.skeleton.update();const position=mesh.geometry.attributes.position;
  for(let i=0;i<position.count;i++){
   mesh.getVertexPosition(i,point);point.applyMatrix4(mesh.matrixWorld);bounds.expandByPoint(point);
   if(/^(pst_|rfl_|swd_|stf_)/.test(mesh.name))weaponBounds.expandByPoint(point);
   if(sourceSoles.has(mesh.uuid+':'+i))sole=Math.min(sole,point.y);
   maxOutside=Math.max(maxOutside,reservedBox.distanceToPoint(point),Math.max(0,Math.hypot(point.x-lastFootprint.center[0],point.z-lastFootprint.center[2])-lastFootprint.radius));
  }
 });
 minSole=Math.min(minSole,sole);maxSole=Math.max(maxSole,sole);frameCount++;
 return {sole,bounds:{min:bounds.min.toArray(),max:bounds.max.toArray()},weaponBounds:{min:weaponBounds.min.toArray(),max:weaponBounds.max.toArray()},meshes,rootUnchanged:root.matrixWorld.toArray().every((v,i)=>v===rootMatrix[i]),maxOutside};
}
function draw(){scene.updateMatrixWorld(true);renderer.render(scene,camera);const s=player.state;document.querySelector('#status').textContent=`${m.clips.fidget.name} | phase=${s.phase} | gesture t=${s.nativeTime.toFixed(3)} / ${m.clips.fidget.duration.toFixed(3)} s\n1.75 m nominal rig; original steps, pivots and pistol intact. Reserved radius=${m.footprint.radius.toFixed(3)} m; held=${reservations.held}. ${s.lastReason}`;}
function begin(){const result=player.start();if(result.started)lastFootprint=result.footprint;draw();return result;}
function advance(seconds){let remaining=seconds;while(remaining>1e-9){const dt=Math.min(1/120,remaining);player.update(dt);geometry();remaining-=dt;}draw();return {state:player.state,geometry:geometry(),reservations:{...reservations,requests:reservations.requests.length}};}
function setObstacle(mode){table.position.set(-2,.4,1.4);prop.position.set(2,.25,.9);actorProxy.position.set(2.5,.65,-.7);if(mode==='table')table.position.set(0,.4,-1.1);if(mode==='prop')prop.position.set(.8,.25,-.8);if(mode==='actor')actorProxy.position.set(.9,.65,.2);reservations.mode=mode;draw();}
window.hanGestureFixture={ready:true,begin,advance,setObstacle,get state(){return player.state;},get proof(){return {minSole,maxSole,maxOutside,frameCount,rootUnchanged:root.matrixWorld.toArray().every((v,i)=>v===rootMatrix[i]),disposals:{...disposals},sourceSoles:sourceSoles.size,reservations:{held:reservations.held,granted:reservations.granted,released:reservations.released}};},
 pauseResume(){player.pause();const before={state:player.state,clock:mixer.time,matrices:[]};root.traverse(n=>before.matrices.push(n.matrixWorld.toArray()));advance(2);const after=[];root.traverse(n=>after.push(n.matrixWorld.toArray()));const frozen=mixer.time===before.clock&&JSON.stringify(after)===JSON.stringify(before.matrices)&&player.state.elapsed===before.state.elapsed;player.resume();advance(.2);return {frozen,resumed:player.state.elapsed>before.state.elapsed};},
 modalFreeze(){context.modal=true;const clock=mixer.time;advance(1);context.modal=false;return mixer.time===clock;},
 walkConflict(){context.walking=true;player.update(.01);const result={state:player.state,idleWeight:idle.getEffectiveWeight(),held:reservations.held};context.walking=false;draw();return result;},
 repeatAndDispose(){player.stop();for(let i=0;i<10;i++){if(!begin().started)throw Error('Repeated start rejected');advance(.15);player.stop();}const before={...disposals};player.dispose();player.dispose();const after={...disposals},retained={actions:mixer._actions.length,bindings:mixer._bindings.length,idleWeight:idle.getEffectiveWeight()};player=makePlayer();begin();advance(.3);player.dispose();return {before,after,retained,afterReplacement:{...disposals},actions:mixer._actions.length,granted:reservations.granted,released:reservations.released,sharedGeometry:root.children.length>0&&sharedClone.children.length>0};},
 cleanup(){player.dispose();mixer.stopAllAction();mixer.uncacheRoot(root);for(const skeleton of resources.skeletons)skeleton.dispose();for(const texture of resources.textures)texture.dispose();for(const material of resources.materials)material.dispose();for(const g of resources.geometries)g.dispose();scene.remove(root);scene.traverse(n=>{if(n.geometry&&!resources.geometries.has(n.geometry))n.geometry.dispose();for(const material of [n.material].flat().filter(Boolean))if(!resources.materials.has(material))material.dispose();});scene.clear();renderer.renderLists.dispose();renderer.render(scene,camera);renderer.dispose();return {actions:mixer._actions.length,bindings:mixer._bindings.length,memory:{...renderer.info.memory},held:reservations.held};}
};geometry();draw();
