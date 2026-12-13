import {initNativeSounds,updateSoundEnabled,nativeEffectsContext,nativeEffectsEnabled,nativeEffectsVolume} from './ui-sfx.js';
import {mountQuestToastAudio} from './quest-toast-audio.js';
import {initCantinaAudio} from './cantina-audio.js';
import './ui-audio.css';
import {prepareCantinaRender,menuInterval,menuPixelRatio,nextPixelRatio,cantinaModelKey,prepareNativeAvatarRender,advanceMenuClock} from './cantina-render.js';
import {CANTINA_SPOTS,chooseCantinaSpot,furnitureCollider} from './cantina-layout.js';
import {createCantinaIdle} from './cantina-idle.js';
import {createNativeIdle,createNativeMotion} from './native-animation.js';
import {createCantinaFloor} from './cantina-floor.js';
import {createCantinaNavigation} from './cantina-navigation.js';
import {createCantinaWander} from './cantina-wander.js';
import {selectWanderingPatrons,WALK_ROSTER_MODELS} from './cantina-roster-patrons.js';
import {accountActorIdentity} from './cantina-identity.js';
import {layoutCantinaLabels} from './cantina-label-layout.js';
import {createOwnedMotionLibrary} from './cantina-owned-motion-runtime.js';
import {createRepresentativeMotionLibrary} from './cantina-representative-motion-runtime.js';
import rosterCatalogue from './assets/roster/catalogue.json';
import {attachNativeCups,nativePatronActions} from './cantina-native-props.js';
const nativeDrinkFiles=import.meta.glob('./assets/cantina/poses/*-drink.json',{eager:true,query:'?url',import:'default'});
const walkFiles=import.meta.glob('./assets/cantina/locomotion/*.json',{eager:true,query:'?url',import:'default'});
const idleFiles=import.meta.glob('./assets/cantina/animations/*.json',{eager:true,query:'?url',import:'default'});
const poseFiles=import.meta.glob('./assets/cantina/poses/*-hmn_*.json',{eager:true,query:'?url',import:'default'}),poseData=new Map();
const standingPoseNames=['hmn_cantina_standingfidget_shoulder','hmn_cantina_standingfidget_lookleft'];
async function loadStandingPoses(key){
 if(!poseData.has(key))poseData.set(key,Promise.all(Object.entries(poseFiles).filter(([path])=>standingPoseNames.some(name=>path.endsWith(`/poses/${key}-${name}.json`))).map(async([,url])=>{const response=await fetch(url);if(!response.ok)throw Error('Native standing pose unavailable');return response.json();})).catch(()=>[]));
 return poseData.get(key);
}
const walkData=new Map();let cantinaNavigation=null,cantinaWander=null,wanderingActors=new Map(),wanderFrame=0;
import {registerPrivateAccounts} from './privacy-mode.js';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import cantinaUrl from './assets/cantina/cantina.glb?url';
import avatarManifest from './assets/cantina/avatars.json';
import rosterModelCatalogue from './assets/cantina/roster-models.json';
import nativePatrons from './assets/cantina/patrons/manifest.json';
import {rosterModelForUnit,cantinaModelForAccount,publishedModelUrls,publishedAnimationUrls} from './roster-models.js';
import './multi-account.css';
import './style.css';
import './roster.css';
import './statistics.css';
import './inbox.css';
import './settings-persistence.js';
import './account-roster.js';
import {Battle,MISSIONS} from './engine.js';
import {gameIcon} from './game-icons.js';
import {mountCantinaResourceHud} from './cantina-resource-hud.js';
import './cantina-resource-hud.css';
import './cantina-population.css';
import './cantina-menu-layout.css';
const nativePatronFrustum=new THREE.Frustum(),nativePatronProjection=new THREE.Matrix4();
const patronFiles=import.meta.glob('./assets/cantina/patrons/*.{glb,json}',{eager:true,query:'?url',import:'default'}),nativePatronIdles=[];
const avatarFiles=import.meta.glob('./assets/cantina/avatars/*.glb',{eager:true,query:'?url',import:'default'});
const $=s=>document.querySelector(s),asset=p=>new URL(`./assets/${p}`,import.meta.url).href;
const resourceHud=mountCantinaResourceHud({host:document.body,iconFactory:gameIcon});
import {mountQuestToasts} from './quest-toast.js';
import './quest-toast.css';
mountQuestToasts();
import {mountAccountsDashboard} from './accounts-dashboard.js';
import './accounts-dashboard.css';
import './native-ui-fonts.css';
mountAccountsDashboard({dialog:document.querySelector('#accountdialog')});
const canvas=$('#scene'),renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:false});
let maxPixelRatio=menuPixelRatio(innerWidth,innerHeight,devicePixelRatio);renderer.setPixelRatio(maxPixelRatio);renderer.setSize(innerWidth,innerHeight);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.shadowMap.enabled=false;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
const scene=new THREE.Scene();scene.matrixAutoUpdate=false;scene.background=new THREE.Color('#171a1d');scene.fog=new THREE.Fog('#171a1d',35,75);
const cantinaRoot=new THREE.Group(),avatarRoot=new THREE.Group();scene.add(cantinaRoot,avatarRoot);let cantinaFocus=new THREE.Vector3(0,1,0),cantinaSpan=24,cantinaDepth=18;
const camera=new THREE.PerspectiveCamera(innerWidth<750?75:36,innerWidth/innerHeight,.1,120);camera.position.set(10,7,13);camera.lookAt(0,.7,0);
const cameraView={theta:0,phi:0,zoom:1,panX:0,panZ:0},cameraPointers=new Map();let cameraDragging=false;
function cameraBase(){const target=mode==='menu'?cantinaFocus.clone():new THREE.Vector3(0,.6,0),radius=mode==='menu'?Math.max(26,Math.min(32,cantinaSpan*.55)):15,position=mode==='menu'?target.clone().add(new THREE.Vector3(radius*.15,radius*.20,-radius*.97)):new THREE.Vector3(8.4,6.5,12);return {target,spherical:new THREE.Spherical().setFromVector3(position.sub(target))};}
function panCamera(dx,dy){cameraActiveUntil=performance.now()+1000;const {spherical}=cameraBase(),theta=spherical.theta+cameraView.theta,scale=spherical.radius*cameraView.zoom/Math.max(1,innerHeight)*1.8;cameraView.panX-=dx*Math.cos(theta)*scale+dy*Math.sin(theta)*scale;cameraView.panZ+=dx*Math.sin(theta)*scale-dy*Math.cos(theta)*scale;cameraView.panX=THREE.MathUtils.clamp(cameraView.panX,-24,24);cameraView.panZ=THREE.MathUtils.clamp(cameraView.panZ,-24,24);}
function cameraPointerDown(e){cameraActiveUntil=performance.now()+1000;if(e.button!==0&&e.button!==1&&e.button!==2)return;e.preventDefault();canvas.setPointerCapture(e.pointerId);cameraPointers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan:e.button!==0||e.shiftKey});cameraDragging=true;document.body.classList.add('camera-dragging');}
function cameraPointerMove(e){cameraActiveUntil=performance.now()+1000;const previous=cameraPointers.get(e.pointerId);if(!previous)return;e.preventDefault();if(cameraPointers.size>1){const before=[...cameraPointers.values()],oldMid={x:before.reduce((s,p)=>s+p.x,0)/before.length,y:before.reduce((s,p)=>s+p.y,0)/before.length},oldDistance=Math.hypot(before[0].x-before[1].x,before[0].y-before[1].y);cameraPointers.set(e.pointerId,{...previous,x:e.clientX,y:e.clientY});const after=[...cameraPointers.values()],newMid={x:after.reduce((s,p)=>s+p.x,0)/after.length,y:after.reduce((s,p)=>s+p.y,0)/after.length},newDistance=Math.hypot(after[0].x-after[1].x,after[0].y-after[1].y);if(oldDistance>0&&newDistance>0)cameraView.zoom=THREE.MathUtils.clamp(cameraView.zoom*oldDistance/newDistance,.45,2.5);panCamera(newMid.x-oldMid.x,newMid.y-oldMid.y);return;}cameraPointers.set(e.pointerId,{...previous,x:e.clientX,y:e.clientY});const dx=e.clientX-previous.x,dy=e.clientY-previous.y;if(previous.pan)panCamera(dx,dy);else{cameraView.theta-=dx*.006;cameraView.phi=THREE.MathUtils.clamp(cameraView.phi+dy*.004,-.8,.8);}}
function cameraPointerUp(e){cameraPointers.delete(e.pointerId);if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);if(!cameraPointers.size){cameraDragging=false;document.body.classList.remove('camera-dragging');}}
function resetCamera(){cameraActiveUntil=performance.now()+1500;cameraView.theta=0;cameraView.phi=0;cameraView.zoom=1;cameraView.panX=0;cameraView.panZ=0;}
canvas.addEventListener('pointerdown',cameraPointerDown);canvas.addEventListener('pointermove',cameraPointerMove);canvas.addEventListener('pointerup',cameraPointerUp);canvas.addEventListener('pointercancel',cameraPointerUp);canvas.addEventListener('contextmenu',e=>e.preventDefault());canvas.addEventListener('wheel',e=>{cameraActiveUntil=performance.now()+1000;e.preventDefault();cameraView.zoom=THREE.MathUtils.clamp(cameraView.zoom*Math.exp(e.deltaY*.001),.45,2.5);},{passive:false});canvas.addEventListener('dblclick',resetCamera);
scene.add(new THREE.HemisphereLight('#ffe7c5','#73503b',2.5));const sun=new THREE.DirectionalLight('#ffebd0',3);sun.position.set(-8,14,6);sun.castShadow=false;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-15,right:15,top:15,bottom:-15,near:1,far:50});sun.shadow.bias=-.0003;scene.add(sun);
const fill=new THREE.DirectionalLight('#9dc5ed',1.2);fill.position.set(5,4,-6);scene.add(fill);
const loader=new THREE.TextureLoader(),gltfLoader=new GLTFLoader(),textures=new Map(),models=new Map(),units=new Map(),avatarTemplates=new Map(),avatarResources=new Map();
let battle=null,mode='menu',selectedMission=0,targetIndex=0,auto=false,paused=false,busy=false,speed=1,timeline=0,action=null,last=performance.now(),sound=(()=>{try{return localStorage.getItem('swgoh-sound-enabled')!=='false';}catch{return true;}})(),ac=null,shake=0;
let cantinaEffects=null,cameraActiveUntil=performance.now()+3000,graphicsFrameMean=0,graphicsSamples=0,graphicsLastScale=0;
let cantinaRoster=[],cantinaLabels=[],cantinaExtraLabels=[],avatarModelKeys=new Set(),cantinaRosterVersion=0,cantinaReady=false,cantinaObstacles=[],cantinaPlacements=[],cantinaIdles=[],lastMenuFrame=0,lastMenuRendered=0,cantinaBuiltKey='',cantinaBuildingKey='';
const CANTINA_ROSTER='swgoh-cantina-alt-roster-v1';
const cantinaLabelSizes=new WeakMap(),cantinaLabelObserver=new ResizeObserver(entries=>{for(const entry of entries){const box=entry.borderBoxSize?.[0];if(box?.inlineSize>0&&box.blockSize>0)cantinaLabelSizes.set(entry.target,{width:box.inlineSize,height:box.blockSize});}});
let cantinaLabelLayout={},cantinaReserved=[],cantinaReservedAt=-Infinity,cantinaReservedSignature='';
function modelForAccount(account){return cantinaModelForAccount(account,rosterModelCatalogue);}
function cantinaHead(anchor){let head=null;anchor.traverse(node=>{if(!head&&node.userData.nativeBoneName==='headJNT')head=node;});return head;}
function cantinaLabelRecord(element,anchor){
 const line=document.createElement('span');line.className='cantinaanchorline';line.hidden=true;$('#labels').append(line);cantinaLabelObserver.observe(element);
 return {element,anchor,head:cantinaHead(anchor),line};
}
function layoutCantinaCaptions(now){
 if(now-cantinaReservedAt>250){cantinaReservedAt=now;cantinaReserved=[...document.querySelectorAll('body>header,#menu,.cantina-resource-hud,#cantinarunstatus,#cantinaquesttoasts,.cantina-audio-panel')].filter(node=>!node.hidden&&node.getClientRects().length).map(node=>node.getBoundingClientRect()).filter(rect=>rect.width>0&&rect.height>0);const signature=JSON.stringify(cantinaReserved.map(r=>[r.left|0,r.top|0,r.width|0,r.height|0]));if(signature!==cantinaReservedSignature){cantinaReservedSignature=signature;cantinaLabelLayout={};}}
 const items=[...cantinaLabels,...cantinaExtraLabels],requests=items.map(item=>{
  const account=item.element.dataset.cantinaAccount,p=(item.head||item.anchor).getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0,item.head ? .3 : 1.95,0)).project(camera),size=cantinaLabelSizes.get(item.element)||{width:account?180:120,height:account?64:18};
  return {id:account?'account:'+account:'extra:'+item.anchor.userData.allyCode+':'+item.anchor.userData.actorId,accountId:account||undefined,role:account?'account':'owned-extra',x:(p.x*.5+.5)*innerWidth,y:(-p.y*.5+.5)*innerHeight,width:size.width,height:size.height+(account?28:0),actualHeight:size.height,offscreen:p.z< -1||p.z>1||Math.abs(p.x)>1||Math.abs(p.y)>1};
 });
 const next=layoutCantinaLabels(requests,{width:innerWidth,height:innerHeight,reserved:cantinaReserved,previous:cantinaLabelLayout});cantinaLabelLayout=next;
 for(let i=0;i<items.length;i++){
  const item=items[i],request=requests[i],placed=next[request.id],hidden=!placed||placed.hidden;
  if(item.element.hidden!==hidden)item.element.hidden=hidden;
  if(hidden){item.line.hidden=true;continue;}
  const x=Math.round(placed.x)+'px',y=Math.round(placed.y)+'px';if(item.element.style.left!==x)item.element.style.left=x;if(item.element.style.top!==y)item.element.style.top=y;
  const sx=THREE.MathUtils.clamp(request.x,placed.x-request.width/2,placed.x+request.width/2),sy=THREE.MathUtils.clamp(request.y,placed.y-request.actualHeight,placed.y),dx=request.x-sx,dy=request.y-sy,length=Math.hypot(dx,dy);
  item.line.hidden=length<10;if(!item.line.hidden){item.line.style.left=sx+'px';item.line.style.top=sy+'px';item.line.style.width=length+'px';item.line.style.transform=`rotate(${Math.atan2(dy,dx)}rad)`;}
 }
}
function savedCantinaRoster(){try{const rows=JSON.parse(localStorage.getItem(CANTINA_ROSTER)||'[]');return Array.isArray(rows)?rows:[];}catch{return [];}}
function makeCantinaLabel(account,anchor){
 const button=document.createElement('button');button.type='button';button.className='cantinalabel';button.setAttribute('aria-label',`Inspect ${account.name}`);button.title=`Inspect ${account.name}`;
 const portrait=account.portraitId?gameIcon(`playerportrait:${account.portraitId}`):account.fallbackPortrait?gameIcon(`portrait:${account.fallbackPortrait}`):null;
 if(portrait){portrait.className='cantinaportrait';portrait.alt='';button.append(portrait);}const identity=document.createElement('span');identity.className='cantinaidentity';const name=document.createElement('strong');name.textContent=account.name;const detail=document.createElement('small');detail.textContent=`Level ${account.level||'—'} · GP ${Number(account.highestGalacticPower||0).toLocaleString('en-GB')}`;identity.append(name,detail);button.append(identity);
 button.dataset.cantinaAccount=String(account.allyCode||'').replace(/\D/g,'');button.addEventListener('click',()=>window.dispatchEvent(new CustomEvent('swgoh:inspect-account',{detail:{allyCode:account.allyCode}})));$('#labels').append(button);cantinaLabels.push(cantinaLabelRecord(button,anchor));
}
const dynamicAvatarFiles=new Map(),dynamicAnimationFiles=new Map();let avatarManifestPromise=null,lastAvatarManifestRead=-Infinity;
async function refreshAvatarManifest(){
 if(avatarManifestPromise)return avatarManifestPromise;if(performance.now()-lastAvatarManifestRead<15000)return;
 lastAvatarManifestRead=performance.now();const url=new URL('./character-models/manifest.json',document.baseURI);
 avatarManifestPromise=fetch(url,{cache:'no-store'}).then(response=>response.ok?response.json():null).then(manifest=>{
  for(const [key,value] of publishedModelUrls(manifest,url)){dynamicAvatarFiles.set(key,value);avatarModelKeys.add(key);}
  for(const [key,value] of publishedAnimationUrls(manifest,url))dynamicAnimationFiles.set(key,value);
 }).catch(()=>{}).finally(()=>{avatarManifestPromise=null;});return avatarManifestPromise;
}
let rosterModelViewer=null;
function disposeAvatarClone(root){const skeletons=new Set();root?.traverse(node=>{if(node.isSkinnedMesh)skeletons.add(node.skeleton);});for(const skeleton of skeletons)skeleton.dispose();}
function trimAvatarTemplates(){
 const retained=new Set([...cantinaRoster.map(modelForAccount),...selectWanderingPatrons(cantinaRoster).map(row=>row.modelKey)]);if(rosterModelViewer?.host)retained.add(rosterModelViewer.key);
 for(const [key] of avatarTemplates){
  if(avatarTemplates.size<=16)break;if(retained.has(key.replace(/^static:/,'')))continue;
  const resources=avatarResources.get(key);avatarTemplates.delete(key);avatarResources.delete(key);
  if(resources){for(const geometry of resources.geometries)geometry.dispose();for(const material of resources.materials)material.dispose();for(const texture of resources.textures)texture.dispose();}
 }
}
async function attachNativeAnimation(root,key,staticOnly=false){
 const url=(!staticOnly&&dynamicAnimationFiles.get(key))||idleFiles[`./assets/cantina/animations/${key}.json`];if(!url||root.userData.nativeAnimationUrl===url)return;
 try{const response=await fetch(url);if(!response.ok)throw Error('Native animation unavailable');const data=await response.json();
  root.userData.nativeAnimation=data;root.userData.nativeAnimationUrl=url;
 }catch(error){console.warn(`Could not load native idle for ${key}`,error);}
}
async function loadAvatarTemplate(key,{staticOnly=false}={}){
 await refreshAvatarManifest();
 const cacheKey=staticOnly?'static:'+key:key;
 if(avatarTemplates.has(cacheKey)){const root=avatarTemplates.get(cacheKey);avatarTemplates.delete(cacheKey);avatarTemplates.set(cacheKey,root);await attachNativeAnimation(root,key,staticOnly);return root;}
 const url=(!staticOnly&&dynamicAvatarFiles.get(key))||avatarFiles[`./assets/cantina/avatars/${key}.glb`];if(!url)throw Error(`No cached model for ${key}`);
 const gltf=await gltfLoader.loadAsync(url),root=gltf.scene;await prepareNativeAvatarRender(gltf);root.updateMatrixWorld(true);
 const bounds=new THREE.Box3().setFromObject(root),height=Math.max(.1,bounds.max.y-bounds.min.y);root.scale.setScalar(1.75/height);root.position.y-=bounds.min.y*root.scale.y;root.updateMatrixWorld(true);
 const resources={geometries:new Set(),materials:new Set(),textures:new Set()};
 for(const resource of gltf.parser.associations.keys()){if(resource.isTexture)resources.textures.add(resource);if(resource.isMaterial)resources.materials.add(resource);}
 root.traverse(node=>{if(node.isMesh){node.castShadow=false;node.receiveShadow=false;node.frustumCulled=true;resources.geometries.add(node.geometry);for(const material of [node.material].flat())resources.materials.add(material);}});
 await attachNativeAnimation(root,key,staticOnly);avatarResources.set(cacheKey,resources);avatarTemplates.set(cacheKey,root);trimAvatarTemplates();return root;
}
const ownedMotionLibrary=createOwnedMotionLibrary({loader:gltfLoader,prepareAvatarRender:prepareNativeAvatarRender});
const representativeMotionLibrary=createRepresentativeMotionLibrary({loader:gltfLoader,prepareAvatarRender:prepareNativeAvatarRender});
async function loadPatronMotion(patron){
 if(patron.role==='account'&&representativeMotionLibrary.supports({...patron,portraitId:patron.account?.portraitId}))return representativeMotionLibrary.load(patron);
 if(patron.account?.rosterConfirmed!==true||!patron.account.ownedDefinitions?.includes(patron.definition)||WALK_ROSTER_MODELS[patron.definition]!==patron.modelKey)return null;
 if(ownedMotionLibrary.supports(patron.definition))return ownedMotionLibrary.load(patron);
 const url=walkFiles[`./assets/cantina/locomotion/${patron.modelKey}.json`];if(!url)return null;
 if(!walkData.has(patron.modelKey)){const response=await fetch(url);if(!response.ok)return null;walkData.set(patron.modelKey,await response.json());}
 const template=await loadAvatarTemplate(patron.modelKey,{staticOnly:true}),poses=await loadStandingPoses(patron.modelKey);
 return {template,walkData:walkData.get(patron.modelKey),poses,radius:.55};
}

function renderRosterUnitModel(host,unit){
 const key=rosterModelForUnit(unit,rosterModelCatalogue);
 if(!key){host.textContent='No 3D model is available for this character.';return ()=>host.replaceChildren();}
 if(!rosterModelViewer){
  const viewScene=new THREE.Scene();viewScene.background=new THREE.Color('#0b1c2a');
  viewScene.add(new THREE.HemisphereLight('#d9efff','#31404a',2.1));
  const keyLight=new THREE.DirectionalLight('#fff0d5',2.6);keyLight.position.set(-3,5,5);viewScene.add(keyLight);
  const rimLight=new THREE.DirectionalLight('#65cfff',1.35);rimLight.position.set(3,2,-4);viewScene.add(rimLight);
  const viewRenderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});viewRenderer.setPixelRatio(Math.min(devicePixelRatio||1,1.25));viewRenderer.outputColorSpace=THREE.SRGBColorSpace;viewRenderer.setClearColor('#0b1c2a',1);
  rosterModelViewer={scene:viewScene,camera:new THREE.PerspectiveCamera(32,1,.1,40),renderer:viewRenderer,host:null,root:null,observer:null,token:0};
  const controls=new OrbitControls(rosterModelViewer.camera,viewRenderer.domElement);controls.minDistance=.6;controls.maxDistance=25;controls.enableDamping=false;rosterModelViewer.controls=controls;
  controls.addEventListener('change',()=>rosterModelViewer.draw?.());viewRenderer.domElement.addEventListener('dblclick',()=>rosterModelViewer.fit?.());viewRenderer.domElement.tabIndex=0;viewRenderer.domElement.title='Drag to rotate · Scroll or pinch to zoom · Right-drag to pan · Double-click to reset';
 }
 const viewer=rosterModelViewer;viewer.animation?.dispose();viewer.animation=null;cancelAnimationFrame(viewer.frame);viewer.token++;const token=viewer.token;viewer.observer?.disconnect();if(viewer.root){viewer.scene.remove(viewer.root);disposeAvatarClone(viewer.root);}viewer.root=null;viewer.key=key;viewer.host=host;host.replaceChildren(viewer.renderer.domElement);viewer.pauseTime=null;viewer.paused=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const tools=document.createElement('div');tools.className='modelviewtools';
 const reset=document.createElement('button');reset.type='button';reset.textContent='↺';reset.title='Reset model view';reset.setAttribute('aria-label',reset.title);reset.onclick=()=>viewer.fit?.();
 const pause=document.createElement('button');pause.type='button';pause.textContent=viewer.paused?'▶':'Ⅱ';pause.title='Pause or play character animation';pause.setAttribute('aria-label',pause.title);pause.setAttribute('aria-pressed',String(viewer.paused));pause.onclick=()=>{viewer.paused=!viewer.paused;pause.textContent=viewer.paused?'▶':'Ⅱ';pause.setAttribute('aria-pressed',String(viewer.paused));};tools.append(pause,reset);host.append(tools);
 viewer.renderer.domElement.setAttribute('aria-label',`${unit.name} 3D model`);
 const draw=()=>{if(viewer.host!==host||!host.isConnected||document.hidden)return;const width=Math.max(1,host.clientWidth),height=Math.max(1,host.clientHeight);if(viewer.width!==width||viewer.height!==height){viewer.width=width;viewer.height=height;viewer.renderer.setSize(width,height,false);viewer.camera.aspect=width/height;viewer.camera.updateProjectionMatrix();}viewer.renderer.render(viewer.scene,viewer.camera);};
 const fit=()=>{if(!viewer.root)return;const bounds=new THREE.Box3().setFromObject(viewer.root),size=bounds.getSize(new THREE.Vector3()),center=bounds.getCenter(new THREE.Vector3()),aspect=Math.max(1,host.clientWidth)/Math.max(1,host.clientHeight),distance=Math.max(size.y,size.x/aspect)*.56/Math.tan(THREE.MathUtils.degToRad(viewer.camera.fov/2))+size.z/2;viewer.camera.position.set(center.x,center.y,center.z+distance);viewer.controls.target.copy(center);viewer.controls.update();draw();};viewer.draw=draw;viewer.fit=fit;
 viewer.observer=new ResizeObserver(draw);viewer.observer.observe(host);draw();
 loadAvatarTemplate(key).then(template=>{if(viewer.token!==token||viewer.host!==host||!host.isConnected)return;const root=cloneSkeleton(template);if(root.userData.nativeAnimation){viewer.animation=createNativeIdle(root,root.userData.nativeAnimation);host.dataset.animation=viewer.animation.name;}else delete host.dataset.animation;root.updateMatrixWorld(true);const bounds=new THREE.Box3().setFromObject(root),center=bounds.getCenter(new THREE.Vector3());root.position.x-=center.x;root.position.z-=center.z;root.rotation.y=Math.PI;root.updateMatrixWorld(true);viewer.root=root;viewer.scene.add(root);fit();
  let lastDraw=0;const animate=now=>{if(viewer.token!==token||viewer.host!==host||!host.isConnected)return;viewer.frame=requestAnimationFrame(animate);if(document.hidden||now-lastDraw<1000/30)return;
   const rect=host.getBoundingClientRect();if(rect.width<=0||rect.height<=0||rect.bottom<0||rect.top>innerHeight)return;
   lastDraw=now;if(viewer.animation&&!viewer.paused){viewer.animation.sample(now/1000);draw();}
  };if(viewer.animation)viewer.frame=requestAnimationFrame(animate);
 }).catch(error=>{if(viewer.token!==token||viewer.host!==host)return;console.warn(`Could not render roster portrait model ${key}`,error);viewer.observer?.disconnect();viewer.observer=null;viewer.host=null;host.textContent=avatarModelKeys.has(key)?'The character model could not be loaded.':'This character’s 3D model is not ready yet.';});
 return ()=>{if(viewer.token!==token||viewer.host!==host)return;viewer.token++;cancelAnimationFrame(viewer.frame);viewer.animation?.dispose();viewer.animation=null;viewer.observer?.disconnect();viewer.observer=null;if(viewer.root){viewer.scene.remove(viewer.root);disposeAvatarClone(viewer.root);}viewer.root=null;viewer.host=null;viewer.key=null;viewer.draw=null;viewer.fit=null;trimAvatarTemplates();host.replaceChildren();};
}
window.__swgohRenderRosterUnitModel=renderRosterUnitModel;
async function loadNativePatrons(){
 for(const [index,actor] of nativePatrons.actors.entries()){
  try{
   const gltf=await gltfLoader.loadAsync(patronFiles[`./assets/cantina/patrons/${actor.model}`]);await prepareNativeAvatarRender(gltf);
   const response=await fetch(patronFiles[`./assets/cantina/patrons/${actor.animation}`]);if(!response.ok)throw Error('Native patron idle unavailable');let data=await response.json();
   const cups=attachNativeCups(gltf.scene,gltf.parser),drinkUrl=nativeDrinkFiles[`./assets/cantina/poses/${actor.key}-drink.json`];let drink=null;
   if(cups&&drinkUrl){const response=await fetch(drinkUrl);if(response.ok)drink=await response.json();}
   data=nativePatronActions(data,{cups,drink});
   const placement=new THREE.Group();placement.name=actor.name;placement.matrix.fromArray(actor.matrix);placement.matrixAutoUpdate=false;placement.add(gltf.scene);cantinaRoot.add(placement);placement.updateMatrixWorld(true);
   const idleSeed=cups?index*(data.alternates?.length||1):index;
   const idle=createNativeIdle(gltf.scene,data,idleSeed);idle.actorName=actor.name;nativePatronIdles.push(idle);placement.userData.nativeIdle=idle.name;
   const bounds=new THREE.Box3().setFromObject(gltf.scene);idle.bounds=bounds.getBoundingSphere(new THREE.Sphere());idle.bounds.radius*=1.1;cantinaObstacles.push({minX:bounds.min.x,maxX:bounds.max.x,minZ:bounds.min.z,maxZ:bounds.max.z,name:actor.name});
   gltf.scene.traverse(node=>{if(node.isMesh){node.castShadow=false;node.receiveShadow=false;node.frustumCulled=true;}});
  }catch(error){console.warn(`Could not load native Cantina patron ${actor.name}`,error);}
 }
}
function makeCantinaStand(account,index,total,template=null,patron=null){
 if(template?.userData.nativeAnimation&&!template.userData.cantinaIdleBoundsReady){const sample=createNativeIdle(template,template.userData.nativeAnimation);sample.sample(0);template.updateMatrixWorld(true);template.traverse(node=>{if(node.isSkinnedMesh){node.skeleton.update();node.computeBoundingBox();}});sample.dispose();template.userData.cantinaIdleBoundsReady=true;}
 const bounds=template?new THREE.Box3().setFromObject(template):null,size=bounds?.getSize(new THREE.Vector3());
 const radius=Math.max(Number(patron?.radius)||.55,size?Math.hypot(size.x,size.z)/2+.15:0);
 if(patron)patron={...patron,radius};
 const spot=chooseCantinaSpot(index,{halfX:size?size.x/2:.55,halfZ:size?size.z/2:.55},cantinaObstacles,cantinaPlacements,point=>cantinaNavigation?.isWalkable(point,radius)&&cantinaPlacements.every(other=>Math.hypot(point.x-(other.minX+other.maxX)/2,point.z-(other.minZ+other.maxZ)/2)>radius+(other.radius||.55)+.15));
 if(!spot)return false;
 spot.bounds.radius=radius;cantinaPlacements.push(spot.bounds);
 const stand=new THREE.Group(),ring=new THREE.Mesh(new THREE.RingGeometry(.55,.59,32),new THREE.MeshBasicMaterial({color:template?'#ffd28b':'#72dcff',transparent:true,opacity:.55,side:THREE.DoubleSide,depthWrite:false}));
 ring.name='cantina-alt-ring';ring.rotation.x=-Math.PI/2;ring.position.y=.025;stand.position.set(spot.x,0,spot.z);stand.rotation.y=spot.yaw;stand.userData={location:spot.name,allyCode:account.allyCode,footprint:spot.bounds,modelKey:patron?.modelKey||modelForAccount(account),definition:patron?.definition||'',role:patron?.role||'account',actorId:patron?.id||'account-avatar',identitySource:patron?.selectionReason||'',modelMissing:!template};
 const model=template?cloneSkeleton(template):null;if(model)stand.add(model);stand.add(ring);avatarRoot.add(stand);stand.updateMatrix();stand.matrixAutoUpdate=false;stand.updateMatrixWorld(true);
 if(model){
  const onUnsafe=({reason}={})=>{const actor=wanderingActors.get(`${account.allyCode}:${patron.id}`);if(actor){actor.descriptor.walkClip=null;actor.descriptor.contexts=[];cantinaWander?.setActors([...wanderingActors.values()].map(a=>a.descriptor));}stand.userData.motionBlocked=reason||'Verified sole contact could not be retained';};
  const motion=patron?.walk&&model.userData.nativeAnimation?(patron.createMotion?patron.createMotion(model,index,{floorY:()=>avatarRoot.position.y-.04,onUnsafe}):createNativeMotion(model,model.userData.nativeAnimation,patron.walk,index,patron.poses||[])):null;
  cantinaIdles.push(motion||(model.userData.nativeAnimation?createNativeIdle(model,model.userData.nativeAnimation,index):createCantinaIdle(model,index)));
  if(motion){stand.userData.selectionReason=patron.selectionReason;wanderingActors.set(`${account.allyCode}:${patron.id}`,{stand,motion,descriptor:{id:patron.id,accountId:account.allyCode,modelKey:patron.modelKey,role:patron.role,confirmedRoster:patron.account?.rosterConfirmed===true&&patron.account.ownedDefinitions?.includes(patron.definition),verifiedAppearance:patron.role==='account'&&patron.source==='selected-account-portrait'&&representativeMotionLibrary.supports({...patron,portraitId:account.portraitId}),x:spot.x,z:spot.z,yaw:spot.yaw,radius:patron.radius,speed:.7,idleClip:model.userData.nativeAnimation.name,walkClip:{name:patron.walk.name,verified:true},contexts:(patron.poses||[]).map(clip=>({key:'relaxed-standing',verified:true,contactFree:true,pose:'standing',clip:clip.name,duration:clip.duration}))}});}
 }
 if(!patron||patron.role==='account'){makeCantinaLabel(account,stand);const label=cantinaLabels.at(-1).element;label.dataset.character=patron?.definition||'';const character=rosterCatalogue.units[patron?.definition]?.name||patron?.modelKey||'Portrait only';label.title=`${account.name}: ${character} · ${patron?.selectionReason||'account avatar'}`;if(!template||patron?.source==='confirmed-owned-roster-fallback'){const note=document.createElement('span');note.className='cantinamodelnote';note.textContent=!template?'Portrait only · exact model unavailable':`${character} · owned roster avatar`;label.append(note);}}
 else {const label=document.createElement('span');label.className='cantinaownedlabel';label.textContent=rosterCatalogue.units[patron.definition]?.name||patron.definition;label.title=`${account.name} · ${label.textContent} · ${patron.selectionReason}`;$('#labels').append(label);cantinaExtraLabels.push(cantinaLabelRecord(label,stand));}
 return true;
}
function clearCantinaRoster(){
 cantinaWander?.dispose();cantinaWander=null;wanderingActors.clear();wanderFrame=0;
 for(const label of [...cantinaLabels,...cantinaExtraLabels]){cantinaLabelObserver.unobserve(label.element);label.element.remove();label.line.remove();}cantinaLabelLayout={};cantinaReservedAt=-Infinity;cantinaLabels=[];cantinaExtraLabels=[];cantinaPlacements=[];for(const idle of cantinaIdles)idle.dispose?.();cantinaIdles=[];
 for(const stand of avatarRoot.children){const ring=stand.getObjectByName('cantina-alt-ring');if(ring){ring.geometry.dispose();ring.material.dispose();}stand.traverse(node=>{if(node.isSkinnedMesh)node.skeleton.dispose();});}
 avatarRoot.clear();
}
async function renderCantinaRoster(accounts){
 accounts=Array.isArray(accounts)?accounts.slice(0,8):[];registerPrivateAccounts(accounts);cantinaRoster=accounts;if(!cantinaReady)return;await refreshAvatarManifest();
 const modelKey=cantinaModelKey(accounts,modelForAccount)+'|'+JSON.stringify(accounts.map(a=>[a.allyCode,a.ownedDefinitions?.filter(id=>Object.hasOwn(WALK_ROSTER_MODELS,id)),a.cantinaUnlockHistory?.events]))+'|'+accounts.map(account=>Number(avatarModelKeys.has(modelForAccount(account)))).join('');
 if(modelKey===cantinaBuildingKey)return;
 if(modelKey===cantinaBuiltKey){
  for(let i=0;i<accounts.length;i++){
   const account=accounts[i],record=cantinaLabels.find(item=>item.element.dataset.cantinaAccount===String(account.allyCode));if(!record)continue;const button=record.element,name=button.querySelector('strong'),detail=button.querySelector('small');record.anchor.userData.identitySource=accountActorIdentity(account,rosterModelCatalogue).selectionReason;
   const text=`Level ${account.level||'—'} · GP ${Number(account.highestGalacticPower||0).toLocaleString('en-GB')}`;
   if(name.textContent!==account.name)name.textContent=account.name;if(detail.textContent!==text)detail.textContent=text;
   button.title=`Inspect ${account.name} · ${rosterCatalogue.units[record.anchor.userData.definition]?.name||record.anchor.userData.modelKey||'Portrait only'} · ${record.anchor.userData.identitySource}`;button.setAttribute('aria-label',button.title);
  }
  return;
 }
 const version=++cantinaRosterVersion;cantinaBuildingKey=modelKey;clearCantinaRoster();cantinaBuiltKey='';const status=$('#cantina-roster-status');status.textContent=cantinaRoster.length?`${cantinaRoster.length} saved accounts · select a player to inspect that account`:'Link a game account to bring your roster into the Cantina.';if(!cantinaRoster.length){cantinaBuiltKey=modelKey;cantinaBuildingKey='';return;}
 let missingModels=0;const excluded=new Map(),representedModels=new Set();
 for(let i=0;i<cantinaRoster.length;i++){if(version!==cantinaRosterVersion)return;const account=cantinaRoster[i],identity={...accountActorIdentity(account,rosterModelCatalogue),account},key=identity.modelKey;if(!key||!avatarModelKeys.has(key)){makeCantinaStand(account,i,cantinaRoster.length,null,identity);missingModels++;continue;}
  try{const prepared=await loadPatronMotion(identity),template=prepared?.template||await loadAvatarTemplate(key);if(version!==cantinaRosterVersion)return;const placed=makeCantinaStand(account,i,cantinaRoster.length,template,prepared?{...identity,...prepared,walk:prepared.walkData}:identity);
   let represented=placed;if(!represented&&prepared){represented=makeCantinaStand(account,i,cantinaRoster.length,template,{...identity,selectionReason:identity.selectionReason+' · exact native idle; walking footprint unavailable'});}
   if(!represented){represented=makeCantinaStand(account,i,cantinaRoster.length,null,{...identity,selectionReason:identity.selectionReason+' · no clear placement for exact model'});missingModels++;}
   if(represented){excluded.set(String(account.allyCode),new Set(identity.definition?[identity.definition]:[]));representedModels.add(key);}
  }catch(error){console.warn(`Could not load Cantina model ${key}`,error);if(version!==cantinaRosterVersion)return;makeCantinaStand(account,i,cantinaRoster.length,null,identity);missingModels++;}
 }
 for(const patron of selectWanderingPatrons(accounts,{excludeByAccount:excluded,usedModels:representedModels})){
  if(version!==cantinaRosterVersion)return;
  try{const prepared=await loadPatronMotion(patron);if(version!==cantinaRosterVersion)return;if(!prepared)continue;
   makeCantinaStand(patron.account,cantinaPlacements.length,accounts.length,prepared.template,{...patron,...prepared,walk:prepared.walkData});
  }catch(error){console.warn('Cantina roster patron unavailable',error);}
 }
 if(wanderingActors.size){
  const stationary=avatarRoot.children.filter(stand=>![...wanderingActors.values()].some(actor=>actor.stand===stand)).map(stand=>stand.userData.footprint);
  const navigation=createCantinaNavigation({floorRegions:[{minX:-19,maxX:12,minZ:-14,maxZ:6.5}],obstacles:[...cantinaObstacles,...stationary],floorContains:(point,radius)=>cantinaNavigation.floor.contains(point,radius),cellSize:.65,maxNodes:4096});
  // Sparse named areas can all be reserved. Additional standing destinations
  // come only from collision-tested native floor, never seat/contact guesses.
  const floorTargets=[];for(let i=1;i<=96;i++){const x=-18+29*((i*.618033988749895)%1),z=-13+17*((i*.414213562373095)%1),focus=CANTINA_SPOTS.reduce((a,b)=>Math.hypot(b.x-x,b.z-z)<Math.hypot(a.x-x,a.z-z)?b:a);floorTargets.push({x,z,lookX:focus.lookX,lookZ:focus.lookZ});}
  const targets=navigation.safeTargets([...CANTINA_SPOTS,...floorTargets],.55);
  cantinaWander=createCantinaWander({navigation,targets:targets.map(spot=>({...spot,contextKey:'relaxed-standing',verifiedAnchor:true,pose:'standing'})),maxMoving:2,maxActors:12,onTransition:(state,change)=>wanderingActors.get(state.key)?.motion.play(change.to,change.duration)});
  cantinaWander.setActors([...wanderingActors.values()].map(actor=>actor.descriptor));
 }
 if(missingModels)status.textContent=`${cantinaRoster.length} saved accounts · ${missingModels} shown by portrait; matching 3D models are not in this cache`;
 if(wanderingActors.size)status.textContent+=' · '+(selectWanderingPatrons(accounts).some(row=>row.selectionReason.startsWith('Owned-roster'))?'Owned-roster fallback; recent supported unlock evidence unavailable':'Confirmed recent owned additions');
 if(version===cantinaRosterVersion){cantinaBuiltKey=modelKey;cantinaBuildingKey='';}
}
window.addEventListener('swgoh:alt-roster',event=>renderCantinaRoster(event.detail?.accounts||[]));
cantinaRoster=savedCantinaRoster();
let progress;try{progress=JSON.parse(localStorage.getItem('swgoh-opening-v1'))||[0,0,0];}catch{progress=[0,0,0];}if(!Array.isArray(progress))progress=[0,0,0];
function tex(name){if(!textures.has(name)){const t=loader.load(asset(name));t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=renderer.capabilities.getMaxAnisotropy();textures.set(name,t);}return textures.get(name);}
const flat=a=>a.flat(),v3=new THREE.Vector3();
function geometry(d,skin=false){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(flat(d.position),3));if(d.normal.length)g.setAttribute('normal',new THREE.Float32BufferAttribute(flat(d.normal),3));else g.computeVertexNormals();if(d.uv.length)g.setAttribute('uv',new THREE.Float32BufferAttribute(flat(d.uv),2));g.setIndex(d.index);if(skin){g.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(flat(d.skinIndex),4));g.setAttribute('skinWeight',new THREE.Float32BufferAttribute(flat(d.skinWeight),4));}g.computeBoundingSphere();return g;}
function material(d){return new THREE.MeshStandardMaterial({map:tex(d.texture),roughness:.9,metalness:.03,side:THREE.DoubleSide});}
class Character {
  constructor(kind){
    this.kind=kind;this.data=models.get(kind);const d=this.data;
    this.group=new THREE.Group();this.mirror=new THREE.Group();this.mirror.scale.z=-1;this.group.add(this.mirror);
    this.nodes=d.nodes.map(n=>{const b=new THREE.Bone();b.name=n.name;b.position.fromArray(n.position);b.quaternion.fromArray(n.rotation);b.scale.fromArray(n.scale);return b;});
    d.nodes.forEach((n,i)=>{if(n.parent>=0)this.nodes[n.parent].add(this.nodes[i]);else this.mirror.add(this.nodes[i]);});
    this.mesh=new THREE.SkinnedMesh(geometry(d,true),material(d));this.mesh.castShadow=true;this.mesh.receiveShadow=true;this.mesh.frustumCulled=false;
    this.mirror.add(this.mesh);this.mirror.updateMatrixWorld(true);
    const skeleton=new THREE.Skeleton(d.bones.map(i=>this.nodes[i]),d.bindPose.map(m=>new THREE.Matrix4().fromArray(m)));this.mesh.bind(skeleton,new THREE.Matrix4());this.mesh.normalizeSkinWeights();
    this.clips=Object.keys(d.clips);this.idle=this.clips[0];this.play(this.idle);this.group.position.y=.03;this.base=new THREE.Vector3();scene.add(this.group);
    this.ring=new THREE.Mesh(new THREE.RingGeometry(.55,.6,48),new THREE.MeshBasicMaterial({color:'#6bd2ff',transparent:true,opacity:.65,side:THREE.DoubleSide,depthWrite:false}));this.ring.rotation.x=-Math.PI/2;this.ring.position.y=.025;this.group.add(this.ring);
    this.label=document.createElement('div');this.label.className='unitlabel';$('#labels').append(this.label);
    this.animCache=new Map();
  }
  play(name,loop=true){this.clipName=name in this.data.clips?name:this.idle;this.animTime=0;this.loop=loop;}
  sample(dt){
    const c=this.data.clips[this.clipName];if(!c)return;
    this.animTime+=dt;const t=this.loop?this.animTime%c.duration:Math.min(this.animTime,c.duration-.0001);
    let prepared=this.animCache.get(this.clipName);
    if(!prepared){const curves=Array.from({length:c.streamCount},()=>[]);for(const [time,ks] of c.streamed)for(const [i,a,b,cc,v] of ks)if(curves[i])curves[i].push({time,a,b,c:cc,v});prepared=curves;this.animCache.set(this.clipName,prepared);}
    const dense=c.dense,dc=dense.m_CurveCount,frame=Math.max(0,Math.min(dense.m_FrameCount-1,(t-dense.m_BeginTime)*dense.m_SampleRate)),f0=Math.floor(frame),f1=Math.min(f0+1,dense.m_FrameCount-1),mix=frame-f0;
    const value=i=>{if(i<c.streamCount){const ks=prepared[i];if(!ks.length)return 0;let k=ks[0];for(let j=1;j<ks.length&&ks[j].time<=t;j++)k=ks[j];const delta=Math.max(0,t-k.time);return ((k.a*delta+k.b)*delta+k.c)*delta+k.v;}i-=c.streamCount;if(i<dc)return THREE.MathUtils.lerp(dense.m_SampleArray[f0*dc+i],dense.m_SampleArray[f1*dc+i],mix);return c.constant.data[i-dc];};
    for(const b of c.bindings){if(b.node<0)continue;const n=this.nodes[b.node];if(b.attribute===1){n.position.set(value(b.start),value(b.start+1),value(b.start+2));}else if(b.attribute===2){n.quaternion.set(value(b.start),value(b.start+1),value(b.start+2),value(b.start+3)).normalize();}else if(b.attribute===3){n.scale.set(value(b.start),value(b.start+1),value(b.start+2));}}
  }
  dispose(){scene.remove(this.group);this.label.remove();this.mesh.geometry.dispose();this.mesh.material.dispose();this.ring.geometry.dispose();this.ring.material.dispose();}
}
function clearUnits(){for(const u of units.values())u.dispose();units.clear();}
function demo(){clearUnits();[['anakin',1.6,1.1,Math.PI*.85],['ahsoka',3.7,-.5,Math.PI*.9],['b1',-2,-2,0],['droideka',-4.5,-1,0]].forEach(([k,x,z,r],i)=>{const u=new Character(k);u.group.position.set(x,0,z);u.group.rotation.y=r;u.label.hidden=true;u.ring.visible=false;units.set('demo'+i,u);});}
function setupBattleModels(){clearUnits();const positions={ally:[[-3.1,1.5],[-3.4,-1.3]],enemy:[[3.1,-1.9],[3.7,.6],[2.5,2.7]]};
 for(const side of ['ally','enemy'])battle[side==='ally'?'allies':'enemies'].forEach((u,i)=>{if(u.hp<=0)return;const m=new Character(u.kind);m.base.set(...[positions[side][i][0],0,positions[side][i][1]]);m.group.position.copy(m.base);m.group.rotation.y=side==='ally'?Math.PI/2:-Math.PI/2;m.unit=u;m.label.classList.add(side);m.label.innerHTML=`<div class="unitname">${u.name}</div><div class="hp"><i></i></div><div class="tm"><i></i></div>`;m.label.addEventListener('click',()=>{if(side==='enemy'&&mode==='battle'&&!paused){targetIndex=battle.alive('enemy').findIndex(t=>t.id===u.id);updateHud();}});units.set(u.id,m);});
}
function updateMenu(){const count=cantinaRoster.length;$('#cantina-roster-status').textContent=count?`${count} saved accounts · select a player to inspect that account`:'Link a game account to bring your roster into the Cantina.';}
function showMenu(){resourceHud.setVisible(true);battle=null;mode='menu';window.dispatchEvent(new Event('swgoh:cantina-mode'));action=null;busy=false;paused=false;document.body.classList.remove('menu');$('#menu').hidden=false;$('#battlehud').hidden=true;$('#overlay').hidden=true;clearUnits();renderCantinaRoster(cantinaRoster);updateMenu();}
function startMission(i){if(mode==='menu'||i>0&&!progress[i-1])return;resumeAudio();selectedMission=i;battle=new Battle(i);mode='battle';resourceHud.setVisible(false);window.dispatchEvent(new Event('swgoh:cantina-mode'));paused=false;auto=false;busy=false;action=null;targetIndex=0;document.body.classList.remove('menu');$('#menu').hidden=true;$('#battlehud').hidden=false;$('#overlay').hidden=true;setupBattleModels();log('Select a target, then choose an ability.');nextTurn();}
function nextTurn(){if(!battle||mode!=='battle')return;const oldWave=battle.wave;const actor=battle.next();if(battle.result){finish();return;}if(oldWave!==battle.wave){setupBattleModels();targetIndex=0;log(`Wave ${battle.wave+1}: reinforcements incoming.`);}targetIndex=Math.max(0,Math.min(targetIndex,battle.alive('enemy').length-1));busy=false;updateHud();if(actor.side==='enemy'||auto)timeline=.6;}
function abilityDescription(kind){return kind==='anakin'?['Deft Bladework','Overpowering Assault','Damage all enemies']:['Energetic Slash','Protective Maneuver','Attack + heal your team'];}
function updateHud(){if(!battle)return;const a=battle.actor;$('#location').textContent=MISSIONS[battle.mission].place;$('#missiontitle').textContent=MISSIONS[battle.mission].name;$('#wave').textContent=`WAVE ${Math.min(battle.wave+1,2)} / 2`;$('#auto').textContent=auto?'Auto on':'Auto off';$('#speed').textContent=speed+'×';const t=battle.alive('enemy')[targetIndex];
 if(a){$('#actor').innerHTML=`<img src="${portrait(a.kind)}" alt=""><div><h3>${a.name}</h3><p>${a.side==='ally'?'Your turn':'Enemy turn'} · ${a.hp} / ${a.maxHp} HP</p></div>`;const names=abilityDescription(a.kind);$('#basic').innerHTML=`<img src="${icon(a.kind,false)}" alt=""><span><span class="key">A</span>${names[0]}<small>Basic attack · one target</small></span>`;$('#special').innerHTML=`<img src="${icon(a.kind,true)}" alt=""><span><span class="key">X</span>${names[1]}<small>${a.cooldown?`Ready in ${a.cooldown} turn${a.cooldown===1?'':'s'}`:names[2]}</small></span>`;}
 const can=a?.side==='ally'&&!busy&&!paused;$('#basic').disabled=!can;$('#special').disabled=!can||a?.cooldown>0;$('#prompt').textContent=busy?'Resolving attack…':a?.side==='enemy'?'Separatist turn':t?`Target: ${t.name}`:'';
 for(const [id,m] of units){const u=m.unit;if(!u)continue;m.label.classList.toggle('target',id===t?.id&&u.hp>0);m.label.classList.toggle('active',id===a?.id);m.label.querySelector('.hp i').style.width=(u.hp/u.maxHp*100)+'%';m.label.querySelector('.tm i').style.width=(u.meter/10)+'%';m.ring.visible=u.hp>0;m.ring.material.color.set(id===a?.id?'#f7d27a':u.side==='ally'?'#73cafa':'#d46757');}
}
function portrait(k){return asset('tex.charui_'+({anakin:'anakinknight',ahsoka:'ahsoka',ventress:'ventress',b1:'b1',droideka:'b1'}[k])+'_embedded.png');}
function icon(k,s){return asset(`tex.ability_${k==='ahsoka'?'ahsokatanopadawan':'anakinknight'}_${s?'special01':'basic'}_embedded.png`);}
function log(t){$('#log').textContent=t;}
function choose(delta){if(mode==='menu')return;if(!battle||busy||paused)return;const n=battle.alive('enemy').length;if(n)targetIndex=(targetIndex+delta+n)%n;updateHud();}
function perform(special=false){if(!battle?.actor||busy||paused||mode!=='battle')return;const a=battle.actor;if(special&&a.cooldown)return;const targets=battle.alive(a.side==='ally'?'enemy':'ally');const t=targets[a.side==='ally'?Math.min(targetIndex,targets.length-1):battle.turn%targets.length];if(!t)return;const actorId=a.id,kind=a.kind;let result;try{result=battle.act(t.id,special);}catch{return;}busy=true;const m=units.get(actorId),victim=units.get(t.id);if(!m||!victim)return;
 const clip=m.clips[special&&m.clips.length>4?2:1];m.play(clip,false);const duration=m.data.clips[m.clipName].duration;
 action={result,actorId,kind,from:m.base.clone(),to:victim.base.clone(),elapsed:0,duration:Math.max(1.1,duration),hit:false};log(`${a.name} uses ${a.side==='ally'?abilityDescription(kind)[special?1:0]:special?'a special attack':'a basic attack'}.`);updateHud();
}
function damageLabel(id,damage){const m=units.get(id);if(!m)return;const p=m.group.position.clone().add(new THREE.Vector3(0,1.6,0)).project(camera);const el=document.createElement('div');el.className='damage';el.textContent=damage;el.style.left=((p.x*.5+.5)*innerWidth)+'px';el.style.top=((-p.y*.5+.5)*innerHeight)+'px';$('#labels').append(el);setTimeout(()=>el.remove(),1100);}
function soundFx(kind,special){if(!sound||!ac)return;const now=ac.currentTime;const osc=ac.createOscillator(),gain=ac.createGain();osc.type=kind==='b1'||kind==='droideka'?'sawtooth':'triangle';osc.frequency.setValueAtTime(special?360:220,now);osc.frequency.exponentialRampToValueAtTime(55,now+.3);gain.gain.setValueAtTime(.065,now);gain.gain.exponentialRampToValueAtTime(.001,now+.35);osc.connect(gain).connect(ac.destination);osc.start();osc.stop(now+.36);}
function resumeAudio(){if(!ac){try{ac=new AudioContext();}catch{}}ac?.resume();}
function tickAction(dt){if(!action)return;const a=action;a.elapsed+=dt;const m=units.get(a.actorId),f=a.elapsed/a.duration;
 if(a.kind!=='b1'&&a.kind!=='droideka'&&m){const lunge=Math.sin(Math.min(1,f*1.25)*Math.PI);const destination=a.to.clone().sub(a.from).normalize().multiplyScalar(a.from.distanceTo(a.to)-1.2);m.group.position.copy(a.from).addScaledVector(destination,Math.max(0,lunge));}
 if(!a.hit&&f>.43){a.hit=true;soundFx(a.kind,a.result.special);shake=.1;for(const hit of a.result.hits){damageLabel(hit.id,hit.damage);const v=units.get(hit.id);if(v){v.play(hit.dead?v.clips.find(k=>/death|dth/.test(k)):v.clips.find(k=>/hit/.test(k)),false);if(hit.dead){v.ring.visible=false;v.label.hidden=true;}}}updateHud();}
 if(f>=1){if(m){m.group.position.copy(m.base);m.play(m.idle);}for(const v of units.values())if(v.unit?.hp>0)v.play(v.idle);action=null;nextTurn();}
}
function finish(){mode='result';busy=false;action=null;const win=battle.result==='victory';if(win){progress[battle.mission]=Math.max(progress[battle.mission]||0,battle.stars());try{localStorage.setItem('swgoh-opening-v1',JSON.stringify(progress));}catch{}}$('#overlay').hidden=false;$('#resulttag').textContent=`MISSION 0${battle.mission+1}`;$('#resulttitle').textContent=win?'Victory':'Defeat';$('#stars').textContent=win?'★'.repeat(battle.stars())+'☆'.repeat(3-battle.stars()):'';$('#resulttext').textContent=win?(battle.mission===2?'All three opening missions cleared. The holotable is yours.':'Mission complete. Your progress is saved on this browser.'):'The Separatists held their ground. Try your special abilities and Ahsoka’s team heal.';$('#continue').textContent=win&&battle.mission<2?'Next mission':'Mission selection';$('#retry').hidden=false;$('#continue').className='primary';}
function togglePause(){if(mode==='result')return;if(mode==='menu')return;paused=!paused;mode=paused?'pause':'battle';$('#overlay').hidden=!paused;if(paused){$('#resulttag').textContent='HOLOTABLE PAUSED';$('#resulttitle').textContent='Take a breath.';$('#stars').textContent='';$('#resulttext').textContent='The battle will wait for you.';$('#continue').textContent='Resume';$('#retry').hidden=false;$('#continue').className='primary';}updateHud();}
function advance(){if(mode==='menu')$('#account').click();else if(mode==='pause')togglePause();else if(mode==='result'){const i=battle.mission;if(battle.result==='victory'&&i<2)startMission(i+1);else showMenu();}else perform(false);}
$('#basic').onclick=()=>{resumeAudio();perform(false);};$('#special').onclick=()=>{resumeAudio();perform(true);};$('#home').onclick=e=>{e.preventDefault();$('#account').click();};$('#cantina-account').onclick=()=>$('#account').click();$('#cantina-camera-reset').onclick=resetCamera;$('#back').onclick=showMenu;$('#continue').onclick=advance;$('#retry').onclick=()=>startMission(battle.mission);$('#pause').onclick=togglePause;$('#auto').onclick=()=>{auto=!auto;if(auto)timeline=.4;updateHud();};$('#speed').onclick=()=>{speed=speed===1?2:1;updateHud();};$('#sound').onclick=()=>{resumeAudio();sound=!sound;try{localStorage.setItem('swgoh-sound-enabled',String(sound));}catch{}$('#sound').textContent=sound?'Sound on':'Sound off';updateSoundEnabled();};$('#fullscreen').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen?.();else document.documentElement.requestFullscreen?.();};
addEventListener('keydown',e=>{if($('#accountdialog').open)return;if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' ','Enter','Escape','1','2','q','Q'].includes(e.key))e.preventDefault();if(e.repeat)return;resumeAudio();if(e.key==='ArrowLeft'||e.key==='ArrowUp')choose(-1);else if(e.key==='ArrowRight'||e.key==='ArrowDown')choose(1);else if(['Enter',' ','1'].includes(e.key))advance();else if(e.key==='2')perform(true);else if(e.key==='Escape')togglePause();else if(e.key.toLowerCase()==='q'){auto=!auto;timeline=.4;updateHud();}});
const previousButtons=new Map();let axisHeld=false;
function gamepad(){if($('#accountdialog').open)return;const p=Array.from(navigator.getGamepads?.()||[]).find(Boolean);if(!p){if($('#pad').textContent!=='Keyboard / mouse')$('#pad').textContent='Keyboard / mouse';previousButtons.clear();return;}$('#pad').textContent=p.id.replace(/\(.*$/,'').slice(0,32);const down=i=>p.buttons[i]?.pressed;const edge=i=>down(i)&&!previousButtons.get(i);
 if(edge(0)){resumeAudio();advance();}if(edge(2)){resumeAudio();perform(true);}if(edge(3)&&battle&&mode==='battle'){auto=!auto;timeline=.4;updateHud();}if(edge(9)||edge(1)&&mode==='pause')togglePause();if(edge(4)||edge(14)||edge(12))choose(-1);if(edge(5)||edge(15)||edge(13))choose(1);const ax=Math.abs(p.axes[0]||0)>.55?p.axes[0]:p.axes[1]||0;if(Math.abs(ax)>.55&&!axisHeld)choose(ax>0?1:-1);axisHeld=Math.abs(ax)>.55;p.buttons.forEach((b,i)=>previousButtons.set(i,b.pressed));}
function render(now){requestAnimationFrame(render);const modal=$('#accountdialog').open;if(document.hidden||modal){last=now;lastMenuFrame=0;lastMenuRendered=0;wanderFrame=0;graphicsFrameMean=0;graphicsSamples=0;return;}if(mode==='menu'){
 const target=menuInterval(cameraDragging||now<cameraActiveUntil),clock=advanceMenuClock(now,lastMenuFrame,target);if(clock===null)return;
 const gap=lastMenuRendered?now-lastMenuRendered:target;lastMenuFrame=clock;lastMenuRendered=now;graphicsFrameMean=graphicsFrameMean?graphicsFrameMean*.9+gap*.1:gap;graphicsSamples++;
 if(graphicsSamples>30&&now-graphicsLastScale>2000){const ratio=nextPixelRatio(renderer.getPixelRatio(),maxPixelRatio,graphicsFrameMean,target);if(ratio!==renderer.getPixelRatio())renderer.setPixelRatio(ratio);graphicsLastScale=now;}
 if(cantinaWander){const step=wanderFrame?Math.min(.1,(now-wanderFrame)/1000):0;cantinaWander.update(step);for(const state of cantinaWander.getStates()){const stand=wanderingActors.get(state.key)?.stand;if(stand){stand.position.x=state.x;stand.position.z=state.z;stand.rotation.y=state.yaw;stand.userData.phase=state.phase;stand.updateMatrix();stand.updateMatrixWorld(true);}}}wanderFrame=now;
 nativePatronFrustum.setFromProjectionMatrix(nativePatronProjection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));for(const idle of nativePatronIdles)if(nativePatronFrustum.intersectsSphere(idle.bounds))idle.sample(now/1000);for(const idle of cantinaIdles)idle.sample(now/1000);cantinaEffects?.sample(now/1000);
 }const dt=Math.min(.05,(now-last)/1000);last=now;
 if(renderer.shadowMap.enabled!==(mode==='battle')){renderer.shadowMap.enabled=mode==='battle';sun.castShadow=mode==='battle';}gamepad();const scale=paused?0:dt*(mode==='battle'?speed:1);
 if(mode==='battle'&&!paused&&!modal){if(action)tickAction(scale);else if(battle?.actor&&(battle.actor.side==='enemy'||auto)){timeline-=scale;if(timeline<=0)perform(battle.actor.cooldown===0&&battle.turn%3===0);}}
 for(const m of units.values()){m.sample(scale);if(m.unit){m.label.hidden=m.unit.hp<=0;const p=m.group.position.clone().add(new THREE.Vector3(0,m.kind==='droideka'?1.7:2.25,0)).project(camera);m.label.style.left=((p.x*.5+.5)*innerWidth)+'px';m.label.style.top=((-p.y*.5+.5)*innerHeight)+'px';}}
 if(mode==='menu')layoutCantinaCaptions(now);
 const base=cameraBase(),target=base.target.add(new THREE.Vector3(cameraView.panX,0,cameraView.panZ));base.spherical.theta+=cameraView.theta;base.spherical.phi=THREE.MathUtils.clamp(base.spherical.phi+cameraView.phi,.2,Math.PI-.2);base.spherical.radius=THREE.MathUtils.clamp(base.spherical.radius*cameraView.zoom,5,42);const desired=target.clone().add(new THREE.Vector3().setFromSpherical(base.spherical));camera.position.lerp(desired,Math.min(1,dt*(cameraDragging?18:3)));camera.lookAt(target);if(shake>0){shake-=dt;camera.position.x+=(Math.random()-.5)*shake;}renderer.render(scene,camera);
}
addEventListener('resize',()=>{maxPixelRatio=menuPixelRatio(innerWidth,innerHeight,devicePixelRatio);renderer.setPixelRatio(Math.min(renderer.getPixelRatio(),maxPixelRatio));graphicsFrameMean=0;graphicsSamples=0;renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.fov=innerWidth<750?70:43;camera.updateProjectionMatrix();});
async function init(){try{
 avatarModelKeys=new Set(avatarManifest.models||[]);
 const room=await gltfLoader.loadAsync(cantinaUrl);cantinaRoot.add(room.scene);room.scene.traverse(node=>{if(node.isMesh){node.castShadow=false;node.receiveShadow=false;node.frustumCulled=true;}});cantinaRoot.scale.setScalar(.72);cantinaRoot.updateMatrixWorld(true);const bounds=new THREE.Box3().setFromObject(cantinaRoot),center=bounds.getCenter(new THREE.Vector3()),size=bounds.getSize(new THREE.Vector3());cantinaRoot.position.set(-center.x,-bounds.min.y,-center.z);cantinaRoot.updateMatrixWorld(true);let floorY=Infinity;room.scene.traverse(node=>{if(node.isMesh&&node.name.toLowerCase().includes('cantina_floor_mesh')){const floor=new THREE.Box3().setFromObject(node);if(!floor.isEmpty())floorY=Math.min(floorY,floor.max.y);}});avatarRoot.position.y=Number.isFinite(floorY)?floorY+.04:0;avatarRoot.updateMatrix();avatarRoot.matrixAutoUpdate=false;avatarRoot.updateMatrixWorld(true);cantinaObstacles=[];room.scene.traverse(node=>{if(!node.isMesh||!furnitureCollider(node.name))return;const box=new THREE.Box3().setFromObject(node);if(box.max.y<avatarRoot.position.y+.12||box.min.y>avatarRoot.position.y+2.35)return;cantinaObstacles.push({minX:box.min.x,maxX:box.max.x,minZ:box.min.z,maxZ:box.max.z,name:node.name});});cantinaEffects=await prepareCantinaRender(room,scene);cantinaRoot.updateMatrix();cantinaRoot.matrixAutoUpdate=false;cantinaRoot.updateMatrixWorld(true);
 const nativeSun=cantinaEffects.nativeLights.find(light=>light.type===1);if(nativeSun){sun.color.fromArray(nativeSun.color);sun.intensity=nativeSun.intensity;sun.position.fromArray(nativeSun.position).applyMatrix4(cantinaRoot.matrixWorld);sun.target.position.copy(sun.position).add(new THREE.Vector3().fromArray(nativeSun.direction).transformDirection(cantinaRoot.matrixWorld));scene.add(sun.target);}
 await loadNativePatrons();
 const triangles=[],v=new THREE.Vector3();room.scene.traverse(node=>{if(!node.isMesh||!node.name.toLowerCase().includes('cantina_floor_mesh'))return;const position=node.geometry.attributes.position,index=node.geometry.index;for(let i=0;i<(index?.count||position.count);i+=3){const triangle=[];for(let j=0;j<3;j++){v.fromBufferAttribute(position,index?index.getX(i+j):i+j).applyMatrix4(node.matrixWorld);triangle.push(v.toArray());}triangles.push(triangle);}});
 const floor=createCantinaFloor(triangles);cantinaNavigation=createCantinaNavigation({floorRegions:[{minX:-19,maxX:12,minZ:-14,maxZ:6.5}],obstacles:cantinaObstacles,floorContains:(point,radius)=>floor.contains(point,radius)});cantinaNavigation.floor=floor;
 cantinaReady=true;const bartender=cantinaRoot.children.find(node=>node.name==='unit.char_bartender_pre');if(bartender){bartender.getWorldPosition(cantinaFocus);cantinaFocus.add(new THREE.Vector3(0,1.6,-3.8));}else cantinaFocus.set(-3,2.4,2);cantinaSpan=Math.min(50,Math.max(size.x,size.z));cantinaDepth=size.z;camera.fov=innerWidth<750?70:43;camera.updateProjectionMatrix();
 cameraActiveUntil=performance.now()+2500;$('#loading').hidden=true;showMenu();const initialView=cameraBase();camera.position.copy(initialView.target).add(new THREE.Vector3().setFromSpherical(initialView.spherical));camera.lookAt(initialView.target);requestAnimationFrame(render);
 }catch(e){console.error(e);$('#loadstatus').textContent=`Unable to load Cantina: ${e.message}. Please reload.`;$('#loading .spinner').hidden=true;}}
window.__game={get battle(){return battle;},get mode(){return mode;},get units(){return units;},get renderer(){return renderer;},get camera(){return camera;},get scene(){return scene;},get cantinaRoster(){return cantinaRoster;},get cantinaPlacements(){return avatarRoot.children.map(stand=>({...stand.userData,position:stand.position.toArray()}));},get cantinaNativeActions(){return nativePatronIdles.map(idle=>({actor:idle.actorName,clip:idle.currentClip}));},get cantinaObstacles(){return cantinaObstacles;},get cantinaWander(){return cantinaWander?.getStates().map(({key,x,z,yaw,phase,clip})=>({key,x,z,yaw,phase,clip}))||[];},get rosterPreview(){const v=rosterModelViewer;return v?.host?{key:v.key,animation:v.animation?.name,time:v.animation?.mixer.time||0,paused:v.paused,camera:v.camera.position.toArray(),target:v.controls.target.toArray()}:null;},get graphics(){return {pixelRatio:renderer.getPixelRatio(),drawCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,frameMeanMs:graphicsFrameMean,staticBatches:cantinaEffects?.batches,lightmappedMeshes:cantinaEffects?.lightmappedMeshes,nativePatrons:nativePatronIdles.length};},startMission,perform,advance,choose,showMenu,get progress(){return progress;}};
init();

$('#sound').textContent=sound?'Sound on':'Sound off';initNativeSounds();mountQuestToastAudio({getContext:nativeEffectsContext,enabled:nativeEffectsEnabled,volume:nativeEffectsVolume});void initCantinaAudio({isActive:()=>mode==='menu'});


