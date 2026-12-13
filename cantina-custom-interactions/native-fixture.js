import * as THREE from 'three';
import {createCantinaSocialActorProvider} from '../cantina-social-actor-provider.js';
import {createNativeConversationRequest} from './native-request.js';
import {createInteractionScheduler} from './scheduler.js';
import {createDialogueDatabase} from './database.js';
import {mountConversationView} from './view.js';
const host=document.querySelector('#stage'),status=document.querySelector('#status'),json=async p=>(await fetch(p)).json();
const [raw,manifest]=await Promise.all([json('/assets/cantina-custom-interactions/database.json'),json('/character-models/manifest.json')]);
const db=createDialogueDatabase(raw),provider=await createCantinaSocialActorProvider({manifest,baseURL:new URL('/character-models/manifest.json',location.href),maxActors:2});
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(1);host.prepend(renderer.domElement);renderer.setClearColor('#101c2b');
const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(40,1,.1,60);camera.position.set(7,3.5,9);camera.lookAt(0,1,0);scene.add(new THREE.HemisphereLight('#e6f5ff','#263b52',2.5));const key=new THREE.DirectionalLight('#ffefcc',3);key.position.set(4,8,5);scene.add(key);
const floor=new THREE.Mesh(new THREE.PlaneGeometry(20,20),new THREE.MeshStandardMaterial({color:'#293b4b',roughness:1}));floor.rotation.x=-Math.PI/2;floor.position.y=-.08;scene.add(floor);
const actors=[],gates=[];let current=true,held=false,reservations=0,restores=0,releases=0,now=0,leaseMode=null;
for(const [i,definition] of ['AHSOKATANO','VADER'].entries()){
 const gate={held:false,restores:0,releases:0};gates.push(gate);const id='111111111:fixture-'+definition;
 const nativeActor=await provider.acquire({id,definition,ownership:{source:'confirmed-snapshot',confirmed:true,accountKey:'111111111',revision:'fixture',instanceId:'fixture-'+definition,definition,type:1}},
  {generation:1,isCurrent:()=>current,stageBasis:{verified:true,id:'native-fixture-source-units',sourceRef:'Identity stage in original source units; no Modern room claim',nativeToStageMatrix:new THREE.Matrix4().toArray()},placement:new THREE.Matrix4().makeTranslation(i?1.8:-1.8,0,0),motionAuthority:{acquire(){if(gate.held)throw Error('Pose already owned');gate.held=true;let done=false;return {exclusive:true,mixersPaused:true,valid:()=>!done&&current,restore(){gate.restores++;},release(){if(done)return;done=true;gate.held=false;gate.releases++;}};}}});
 scene.add(nativeActor.root);actors.push({id,accountKey:'111111111',instanceId:'fixture-'+definition,definition,root:nativeActor.root,head:nativeActor.headAnchor,nativeActor,displayName:raw.characters[definition].name});
}
const request=createNativeConversationRequest({library:provider.library,eligible:a=>current&&actors.includes(a)&&a.nativeActor.valid(),
 acquireAttention(){if(held)return null;held=true;const rotations=actors.map(a=>a.root.quaternion.clone());actors.forEach((a,i)=>{a.root.lookAt(actors[1-i].root.position);a.root.rotateY(Math.PI);a.root.updateMatrixWorld(true);});let done=false;
  return {valid:()=>!done&&current,ready:()=>true,restore(){restores++;actors.forEach((a,i)=>{a.root.quaternion.copy(rotations[i]);a.root.updateMatrixWorld(true);});},release(){if(done)return;done=true;held=false;releases++;}};
 },reserveSwept(bounds){
  const boxes=bounds.map((r,i)=>new THREE.Box3(new THREE.Vector3().fromArray(r.bounds.min),new THREE.Vector3().fromArray(r.bounds.max)).applyMatrix4(actors[i].root.matrixWorld));
  if(boxes[0].intersectsBox(boxes[1])||boxes.some(b=>Math.max(Math.abs(b.min.x),Math.abs(b.max.x),Math.abs(b.min.z),Math.abs(b.max.z))>9))return null;
  reservations++;let active=true;return {fullFootprintReserved:true,valid:()=>active&&current,release(){if(active){active=false;reservations--;}}};
 }});
const view=mountConversationView({host,projectHead(actor){const p=new THREE.Vector3().fromArray(actor.nativeActor.headAnchor()).project(camera);return {x:(p.x+1)*host.clientWidth/2,y:(1-p.y)*host.clientHeight/2,visible:p.z>-1&&p.z<1};},onEnabled:v=>scheduler.setEnabled(v),onPacing:v=>scheduler.setPacing(v)});
const scheduler=createInteractionScheduler({database:db,seed:'native-fixture',isOwned:a=>actors.includes(a),isCurrent:()=>current,safePairs:()=>[{a:actors[0],b:actors[1]}],requestConversation:intent=>{const lease=request(intent);leaseMode=lease;return lease;},onTurn:t=>view.show(t),onClear:()=>view.hide()});
const resize=()=>{renderer.setSize(host.clientWidth,host.clientHeight,false);camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix();};const observer=new ResizeObserver(resize);observer.observe(host);resize();
function frame(delta){now+=delta;scheduler.update({now,actors,visible:!document.hidden});view.update({visible:!document.hidden});renderer.render(scene,camera);}
window.nativeFixture={ready:true,step:frame,inspect:()=>({now,mode:leaseMode?.mode,frames:actors.map(a=>a.nativeActor.currentFrame),gates,reservations,restores,releases,state:scheduler.state()}),cancel(){scheduler.cancel('fixture-cancel');},dispose(){scheduler.dispose();view.dispose();current=false;actors.forEach(a=>a.nativeActor.release());provider.dispose();observer.disconnect();renderer.setAnimationLoop(null);renderer.dispose();}};
renderer.setAnimationLoop(()=>frame(1/60));status.textContent='Exact Ahsoka/Vader rigs · original native standing idles/gestures · exclusive leases · no mixer or game calls';
