import * as THREE from 'three';
import {createRosterRoomSourceProvider} from '../roster-room-source-provider.js';
import {createDialogueDatabase} from './database.js';
import {createInteractionScheduler} from './scheduler.js';
import {selectCohort} from './cohort.js';
import {mountConversationView} from './view.js';
import {createClassicVoicebox} from './audio/voicebox.js';
const json=async p=>{const r=await fetch(p);if(!r.ok)throw Error('Missing fixture asset '+p);return r.json();};
const [raw,catalogue,bindings,manifest]=await Promise.all([json('/assets/cantina-custom-interactions/database.json'),json('/assets/roster/catalogue.json'),json('/assets/cantina/roster-models.json'),json('/character-models/manifest.json')]);
const db=createDialogueDatabase(raw),host=document.querySelector('#stage'),status=document.querySelector('#status'),task=document.querySelector('#task');
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(1.5,devicePixelRatio));renderer.setClearColor('#101c2b');host.prepend(renderer.domElement);
const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(38,1,.1,120);scene.add(new THREE.HemisphereLight('#ddf6ff','#354056',2.4));const light=new THREE.DirectionalLight('#fff4dd',3);light.position.set(4,9,7);scene.add(light);
const floor=new THREE.Mesh(new THREE.CylinderGeometry(14,14,.12,64),new THREE.MeshStandardMaterial({color:'#263848',roughness:.8}));floor.position.y=-.08;scene.add(floor);
const grid=new THREE.GridHelper(28,28,'#315c6e','#263e4b');grid.position.y=.001;scene.add(grid);
const provider=await createRosterRoomSourceProvider({catalogue,bindings,manifest,baseURL:new URL('/character-models/manifest.json',location.href),maxTemplates:12,maxTextureSize:256,maxBytes:256*1024**2});
const scenarios=[['LUKESKYWALKER','OLDBENKENOBI','HANSOLO','PRINCESSLEIA'],['VADER','ANAKINKNIGHT','PADMEAMIDALA','GENERALSKYWALKER'],['R2D2_LEGENDARY','C3POLEGENDARY','WAMPA','HERMITYODA'],['AHSOKATANO','VADER','JEDIKNIGHTLUKE','GRANDMASTERLUKE'],['WICKET','CHIEFCHIRPA','EWOKSCOUT','PAPLOO']];
let actors=[],leases=[],scenario=0,privacy=false,reduced=false,generation=0,now=0,serial=0,activeLease=null,errors=[],scheduler;
const timings=[];
const classic=await json('/assets/cantina-custom-interactions/audio/classic-manifest.json');let voicebox=null,audioContext=null,soundOn=true,rosterOpen=false,lastSample=null;
async function playClick(actor,scope){if(privacy||!soundOn)return;audioContext??=new AudioContext();await audioContext.resume();
 if(!voicebox)voicebox=createClassicVoicebox({context:audioContext,destination:audioContext.destination,clips:classic.clips,characters:raw.characters,baseURL:new URL('/assets/cantina-custom-interactions/audio/classic/',location.href),isOwned:a=>actors.includes(a),isCurrent:(a,s)=>a.generation===generation&&s===(rosterOpen?'roster':'cantina'),now:()=>now,seed:'fixture-clicks',onBeforePlay:()=>scheduler.cancel('character-click'),onSample:({sample,handle})=>{lastSample={id:sample.id,definition:handle.definition,identityScope:sample.identityScope};status.textContent=handle.displayName+' · original classic sample';}});
 await voicebox.playCharacter(actor,{scope});}
const raycaster=new THREE.Raycaster();renderer.domElement.addEventListener('pointerdown',event=>{const r=renderer.domElement.getBoundingClientRect();raycaster.setFromCamera(new THREE.Vector2((event.clientX-r.left)/r.width*2-1,-(event.clientY-r.top)/r.height*2+1),camera);const hits=raycaster.intersectObjects(actors.map(a=>a.root),true);if(hits.length){let node=hits[0].object;while(node){const actor=actors.find(a=>a.root===node);if(actor){playClick(actor,'cantina');break;}node=node.parent;}}});
function rosterCards(){const box=document.querySelector('#rosterCards');box.replaceChildren();for(const actor of actors){const b=document.createElement('button');b.textContent=actor.displayName;b.dataset.definition=actor.definition;b.addEventListener('click',()=>playClick(actor,'roster'));box.append(b);}box.hidden=!rosterOpen;}
const view=mountConversationView({host,projectHead(actor){const v=actor.head.clone().applyMatrix4(actor.root.matrixWorld).project(camera);return {x:(v.x+1)*host.clientWidth/2,y:(1-v.y)*host.clientHeight/2,visible:v.z>-1&&v.z<1&&v.x>=-1&&v.x<=1&&v.y>=-1&&v.y<=1};},reservedRects(){const h=host.getBoundingClientRect(),r=task.getBoundingClientRect();return [{left:r.left-h.left,top:r.top-h.top,right:r.right-h.left,bottom:r.bottom-h.top}];},onEnabled:v=>scheduler?.setEnabled(v),onPacing:v=>scheduler?.setPacing(v)});
function createScheduler(){return createInteractionScheduler({database:db,seed:'fixture-'+scenario,conversationGap:1,pairCooldown:12,speakerCooldown:1,isOwned:a=>actors.includes(a),isCurrent:a=>a.generation===generation,
 safePairs:()=>actors.length>=2?[{a:actors[(serial*2)%actors.length],b:actors[(serial*2+1)%actors.length],slot:'fixture-clear-static-slots'}]:[],
 requestConversation({actors:pair,posePolicy}){
  // Fixture host choreography uses clear, pre-spaced stationary slots. Only
  // whole actor yaw changes; no bone editing, native gesture or walking claim.
  if(activeLease)return null;const old=pair.map(a=>a.root.quaternion.clone());let held=true;pair.forEach((a,i)=>{if(posePolicy!=='attention-only')a.root.lookAt(pair[1-i].root.position.x,a.root.position.y,pair[1-i].root.position.z);});
  if(posePolicy!=='attention-only')pair.forEach(a=>a.root.rotateY(Math.PI));
  activeLease={valid:()=>held,ready:()=>true,restore(){pair.forEach((a,i)=>a.root.quaternion.copy(old[i]));},release(){held=false;activeLease=null;serial++;}};return activeLease;
 },onTurn:t=>view.show(t),onClear:()=>view.hide()});}
async function load(){window.fixture.ready=false;voicebox?.stop();const g=++generation;scheduler?.dispose();view.hide();for(const l of leases)l.release();leases=[];actors=[];errors=[];serial=0;
 const count=Number(document.querySelector('#accounts').value),definitions=scenarios[scenario],frames=Array.from({length:count},(_,i)=>({source:'confirmed-snapshot',confirmed:true,profile:{allyCode:String(111111111+i),snapshotRevision:'fixture',syncedAt:1,rosterCount:4,roster:definitions.map(d=>({definition:d,instanceId:d,type:1}))}}));
 const cohort=selectCohort({ready:true,scope:{accounts:frames.map(f=>f.profile.allyCode)},frames},raw.characters,{seed:'fixture'});
 // Preserve scenario order for readable relationship sequence, not selection bias.
 cohort.sort((a,b)=>a.accountKey.localeCompare(b.accountKey)||definitions.indexOf(a.definition)-definitions.indexOf(b.definition));
 status.textContent='Loading '+cohort.length+' confirmed native actors…';
 for(let i=0;i<cohort.length;i++){
  const row=cohort[i],lease=await provider.acquire(row);if(g!==generation){lease.release?.();return;}if(lease.pending){errors.push(row.definition+': '+lease.reason);continue;}
  leases.push(lease);const object=lease.object;
  const scale=lease.scaleContract.toWorldLength(1);object.scale.setScalar(scale);
  object.position.set((i%8-(Math.min(cohort.length,8)-1)/2)*2.6,-lease.anatomy.soleY*scale,Math.floor(i/8)*3.4);scene.add(object);object.updateMatrixWorld(true);
  const head=new THREE.Vector3().fromArray(lease.anatomy.headAnchor);
  actors.push({...row,generation:g,root:object,head,displayName:raw.characters[row.definition].name,exactRig:{modelSha256:lease.modelSha256,sourceValidated:lease.sourceValidated}});
 }
 camera.position.set(0,Math.max(5,actors.length*.19),Math.max(16,actors.length*.45));camera.lookAt(0,1,Math.max(0,(Math.ceil(actors.length/8)-1)*1.7));
 scheduler=createScheduler();rosterCards();status.textContent=actors.length+' actors · '+count+' account(s)'+(errors.length?' · '+errors.length+' pending assets':' · no game requests');window.fixture.ready=true;
}
const resize=()=>{renderer.setSize(host.clientWidth,host.clientHeight,false);camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix();};new ResizeObserver(resize).observe(host);
document.querySelector('#accounts').addEventListener('change',load);document.querySelector('#next').addEventListener('click',()=>{scenario=(scenario+1)%scenarios.length;load();});
document.querySelector('#privacy').addEventListener('click',e=>{privacy=!privacy;e.target.textContent='Privacy '+(privacy?'on':'off');});document.querySelector('#motion').addEventListener('click',e=>{reduced=!reduced;e.target.textContent='Motion '+(reduced?'reduced':'on');});
document.querySelector('#sound').addEventListener('click',e=>{soundOn=!soundOn;voicebox?.setMuted(!soundOn);e.target.textContent='Sound '+(soundOn?'on':'off');});document.querySelector('#roster').addEventListener('click',e=>{rosterOpen=!rosterOpen;voicebox?.stop();scheduler.cancel('fixture-room-switch');rosterCards();e.target.textContent=rosterOpen?'Show Cantina':'Show roster';});
window.fixture={ready:false,inspect:()=>({actors:actors.length,errors,scheduler:scheduler?.inspect(),audio:voicebox?.inspect(),lastSample,timingP95:timings.slice().sort((a,b)=>a-b)[Math.floor(timings.length*.95)]}),step(seconds){now+=seconds;scheduler.update({now,actors,privacy,reducedMotion:reduced,visible:true,scopeRevision:String(generation)});view.update({privacy});},projectedActors:()=>actors.map(a=>{const p=a.head.clone().applyMatrix4(a.root.matrixWorld).project(camera);return {id:a.id,definition:a.definition,x:(p.x+1)*host.clientWidth/2,y:(1-p.y)*host.clientHeight/2};}),dispose(){generation++;voicebox?.dispose();audioContext?.close();scheduler?.dispose();view.dispose();for(const l of leases)l.release();provider.destroy();renderer.setAnimationLoop(null);renderer.dispose();}};
renderer.setAnimationLoop(()=>{const start=performance.now();now+=1/60;scheduler?.update({now,actors,privacy,reducedMotion:reduced,visible:!document.hidden,modal:rosterOpen,scopeRevision:String(generation)});voicebox?.update({visible:!document.hidden,privacy,scope:rosterOpen?'roster':'cantina'});scene.updateMatrixWorld(true);view.update({privacy,visible:!document.hidden&&!rosterOpen});renderer.render(scene,camera);timings.push(performance.now()-start);if(timings.length>600)timings.shift();});
resize();await load();
