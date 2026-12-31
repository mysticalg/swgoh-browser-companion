import {sourceFootprint,polygonsSeparated,boxPolygon,polygonCoveredByTriangles,expandSourcePolygon} from './modern-source-footprint.js';
import {initNativeSounds,updateSoundEnabled,setSoundEnabled,nativeSoundPreferences,nativeEffectsContext,nativeEffectsEnabled,nativeEffectsVolume,unlockNativeEffects} from './ui-sfx.js';
import {syncSoundPreferences} from './sound-preferences.js';
import {mountQuestToastAudio} from './quest-toast-audio.js';
import {initCantinaAudio} from './cantina-audio.js';
import './ui-audio.css';
import {prepareCantinaRender,menuInterval,menuPixelRatio,nextPixelRatio,cantinaModelKey,prepareNativeAvatarRender,advanceMenuClock,applyCantinaTextureFiltering} from './cantina-render.js';
import {mountCantinaDisplay} from './cantina-display.js';
import {mountCantinaEventTables} from './cantina-event-tables.js';
let cantinaEventTables=null;
import './cantina-display.css';
import {CANTINA_SPOTS,chooseCantinaSpot,furnitureCollider,avatarFootprint} from './cantina-layout.js';
import {createCantinaIdle} from './cantina-idle.js';
import {createNativeIdle,createNativeMotion,nativeAnimationClip} from './native-animation.js';
import {createCantinaFloor} from './cantina-floor.js';
import {createCantinaNavigation} from './cantina-navigation.js';
import {createCantinaWander,sweptActorClear,fixedActorsClear} from './cantina-wander.js';
import {selectWanderingPatrons,WALK_ROSTER_MODELS} from './cantina-roster-patrons.js';
import {accountActorIdentity} from './cantina-identity.js';
import {createCantinaHoverLabels,placeCantinaHeadLabel} from './cantina-custom-interactions/hover-labels.js';
import {skipInactiveCantinaCaption,projectCantinaCaption,applyCantinaCaptionPlacement} from './cantina-caption-projection.js';
import {mountCantinaManualBattles} from './cantina-manual-entry.js';
import {createHoloboardGathering,deriveCantinaHoloboard,holoboardLookTarget} from './cantina-holoboard-gathering.js';
import {cantinaRunView} from './cantina-run-status.js';
import {mountCantinaSocial,updateCantinaIdentity} from './cantina-social.js';
import {createCompanionSceneViews} from './companion-scene-views.js';
import {createRosterNativeInspector} from './roster-native-inspector.js';
import {rosterRoomInput} from './roster-room-feed.js';
import {createOwnedMotionLibrary} from './cantina-owned-motion-runtime.js';
import {createRepresentativeMotionLibrary} from './cantina-representative-motion-runtime.js';
import {createNativeScaleContract,assertNativeSourceNormalization,assertNativeScalePlacement,assertNativeScaleReference} from './cantina-native-scale.js';
import {RIG_NATIVE_AXES,verifyNativeAxesRig,nativeAxesDecision,nativeAxesClipURL,bindNativeAxesClip,sha256 as nativeAssetHash} from './assets/cantina/rig-native-axes/loader.js';
import {MANDALORIAN_LOCOMOTION,verifyMandalorian,createMandalorianLocomotion,worldEnvelope as mandalorianEnvelope} from './assets/cantina/mandalorian-locomotion/player.js';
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
const walkData=new Map();let cantinaNavigation=null,cantinaWander=null,wanderingActors=new Map(),cantinaPassiveActors=[],wanderFrame=0,cantinaGathering=null,cantinaHoloboard=null,cantinaRunStates=new Map(),cantinaGatheringCommands={};
// This is an authored actor-CENTER zone, not an edge of the enormous native
// floor mesh. Full model radius still checks real floor triangles and props.
const CANTINA_ACTOR_ZONE=Object.freeze({minX:-19,maxX:12,minZ:-14,maxZ:6.5});
const CANTINA_FLOOR_COVERAGE=Object.freeze({minX:-25,maxX:18,minZ:-20,maxZ:12.5});
const cantinaCenterAllowed=p=>p.x>=CANTINA_ACTOR_ZONE.minX&&p.x<=CANTINA_ACTOR_ZONE.maxX&&p.z>=CANTINA_ACTOR_ZONE.minZ&&p.z<=CANTINA_ACTOR_ZONE.maxZ;
import {registerPrivateAccounts,privacyEnabled} from './privacy-mode.js';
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
const exactMotionFiles=import.meta.glob(['./assets/cantina/owned-poses-v2/*.glb','./assets/cantina/mandalorian-locomotion/*.{json,glb}'],{eager:true,query:'?url',import:'default'});
const $=s=>document.querySelector(s),asset=p=>new URL(`./assets/${p}`,import.meta.url).href;
const resourceHud=mountCantinaResourceHud({host:document.body,iconFactory:gameIcon});
import {mountQuestToasts} from './quest-toast.js';
import './quest-toast.css';
mountQuestToasts();
import {mountAccountsDashboard} from './accounts-dashboard.js';
import './accounts-dashboard.css';
import './native-ui-fonts.css';
import {mountAccountChecklist} from './account-checklist.js';
mountAccountChecklist(mountAccountsDashboard({dialog:document.querySelector('#accountdialog')}));
import {mountDailyResetSync} from './daily-reset-sync-ui.js';
mountDailyResetSync({dialog:document.querySelector('#accountdialog')});
const canvas=$('#scene'),renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:false});
mountCantinaSocial();
const displayControls=mountCantinaDisplay({host:document.querySelector('.topactions'),onChange:()=>{maxPixelRatio=menuPixelRatio(innerWidth,innerHeight,devicePixelRatio,displayControls.mode);renderer.setPixelRatio(maxPixelRatio);textureFilteringDirty=true;graphicsFrameMean=0;graphicsSamples=0;}});
let textureFilteringDirty=true,textureFilteringScene=null;
let maxPixelRatio=menuPixelRatio(innerWidth,innerHeight,devicePixelRatio,displayControls.mode);renderer.setPixelRatio(maxPixelRatio);renderer.setSize(innerWidth,innerHeight);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.shadowMap.enabled=false;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
const scene=new THREE.Scene();scene.matrixAutoUpdate=false;scene.background=new THREE.Color('#171a1d');scene.fog=new THREE.Fog('#171a1d',35,75);
const cantinaRoot=new THREE.Group(),avatarRoot=new THREE.Group();scene.add(cantinaRoot,avatarRoot);let cantinaFocus=new THREE.Vector3(0,1,0),cantinaSpan=24,cantinaDepth=18;
const camera=new THREE.PerspectiveCamera(innerWidth<750?75:36,innerWidth/innerHeight,.1,120);camera.position.set(10,7,13);camera.lookAt(0,.7,0);
const cameraView={theta:0,phi:0,zoom:1,panX:0,panZ:0},cameraPointers=new Map();let cameraDragging=false;
function cameraBase(){const target=mode==='menu'?cantinaFocus.clone():new THREE.Vector3(0,.6,0),radius=mode==='menu'?Math.max(26,Math.min(32,cantinaSpan*.55)):15,position=mode==='menu'?target.clone().add(new THREE.Vector3(radius*.15,radius*.20,-radius*.97)):new THREE.Vector3(8.4,6.5,12);return {target,spherical:new THREE.Spherical().setFromVector3(position.sub(target))};}
function panCamera(dx,dy){cameraActiveUntil=performance.now()+1000;const {spherical}=cameraBase(),theta=spherical.theta+cameraView.theta,scale=spherical.radius*cameraView.zoom/Math.max(1,innerHeight)*1.8;cameraView.panX-=dx*Math.cos(theta)*scale+dy*Math.sin(theta)*scale;cameraView.panZ+=dx*Math.sin(theta)*scale-dy*Math.cos(theta)*scale;cameraView.panX=THREE.MathUtils.clamp(cameraView.panX,-24,24);cameraView.panZ=THREE.MathUtils.clamp(cameraView.panZ,-24,24);}
function cameraPointerDown(e){if(sceneViews&&!sceneViews.isClassic())return;cameraActiveUntil=performance.now()+1000;if(e.button!==0&&e.button!==1&&e.button!==2)return;e.preventDefault();canvas.setPointerCapture(e.pointerId);cameraPointers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan:e.button!==0||e.shiftKey});cameraDragging=true;document.body.classList.add('camera-dragging');}
function cameraPointerMove(e){if(sceneViews&&!sceneViews.isClassic())return;cameraActiveUntil=performance.now()+1000;const previous=cameraPointers.get(e.pointerId);if(!previous)return;e.preventDefault();if(cameraPointers.size>1){const before=[...cameraPointers.values()],oldMid={x:before.reduce((s,p)=>s+p.x,0)/before.length,y:before.reduce((s,p)=>s+p.y,0)/before.length},oldDistance=Math.hypot(before[0].x-before[1].x,before[0].y-before[1].y);cameraPointers.set(e.pointerId,{...previous,x:e.clientX,y:e.clientY});const after=[...cameraPointers.values()],newMid={x:after.reduce((s,p)=>s+p.x,0)/after.length,y:after.reduce((s,p)=>s+p.y,0)/after.length},newDistance=Math.hypot(after[0].x-after[1].x,after[0].y-after[1].y);if(oldDistance>0&&newDistance>0)cameraView.zoom=THREE.MathUtils.clamp(cameraView.zoom*oldDistance/newDistance,.45,2.5);panCamera(newMid.x-oldMid.x,newMid.y-oldMid.y);return;}cameraPointers.set(e.pointerId,{...previous,x:e.clientX,y:e.clientY});const dx=e.clientX-previous.x,dy=e.clientY-previous.y;if(previous.pan)panCamera(dx,dy);else{cameraView.theta-=dx*.006;cameraView.phi=THREE.MathUtils.clamp(cameraView.phi+dy*.004,-.8,.8);}}
function cameraPointerUp(e){cameraPointers.delete(e.pointerId);if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);if(!cameraPointers.size){cameraDragging=false;document.body.classList.remove('camera-dragging');}}
function resetCamera(){if(sceneViews&&!sceneViews.isClassic()){sceneViews.resetCamera();return;}cameraActiveUntil=performance.now()+1500;cameraView.theta=0;cameraView.phi=0;cameraView.zoom=1;cameraView.panX=0;cameraView.panZ=0;}
canvas.addEventListener('pointerdown',cameraPointerDown);canvas.addEventListener('pointermove',cameraPointerMove);canvas.addEventListener('pointerup',cameraPointerUp);canvas.addEventListener('pointercancel',cameraPointerUp);canvas.addEventListener('contextmenu',e=>e.preventDefault());canvas.addEventListener('wheel',e=>{if(sceneViews&&!sceneViews.isClassic())return;cameraActiveUntil=performance.now()+1000;e.preventDefault();cameraView.zoom=THREE.MathUtils.clamp(cameraView.zoom*Math.exp(e.deltaY*.001),.45,2.5);},{passive:false});canvas.addEventListener('dblclick',resetCamera);
scene.add(new THREE.HemisphereLight('#ffe7c5','#73503b',2.5));const sun=new THREE.DirectionalLight('#ffebd0',3);sun.position.set(-8,14,6);sun.castShadow=false;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-15,right:15,top:15,bottom:-15,near:1,far:50});sun.shadow.bias=-.0003;scene.add(sun);
const fill=new THREE.DirectionalLight('#9dc5ed',1.2);fill.position.set(5,4,-6);scene.add(fill);
const loader=new THREE.TextureLoader(),gltfLoader=new GLTFLoader(),textures=new Map(),models=new Map(),units=new Map(),avatarTemplates=new Map(),avatarResources=new Map();
let battle=null,mode='menu',selectedMission=0,targetIndex=0,auto=false,paused=false,busy=false,speed=1,timeline=0,action=null,last=performance.now(),sound=(()=>{try{return localStorage.getItem('swgoh-sound-enabled')!=='false';}catch{return true;}})(),ac=null,shake=0;
function syncSoundPreference(){return syncSoundPreferences({button:$('#sound'),preferences:nativeSoundPreferences(),onEnabled:value=>{sound=value;}});}
addEventListener('swgoh:sound-settings',syncSoundPreference);
let cantinaEffects=null,cameraActiveUntil=performance.now()+3000,graphicsFrameMean=0,graphicsSamples=0,graphicsLastScale=0;
let cantinaRoster=[],cantinaLabels=[],cantinaExtraLabels=[],avatarModelKeys=new Set(),cantinaRosterVersion=0,cantinaReady=false,cantinaObstacles=[],cantinaPlacements=[],cantinaIdles=[],lastMenuFrame=0,lastMenuRendered=0,cantinaBuiltKey='',cantinaBuildingKey='',manualBattleActive=false,sceneViews=null,latestSceneStatus=null,classicPreparation=null,startupPresented=false,cantinaLabelKind=null,modernLabelKey='',classicLabels=[],classicExtraLabels=[],modernLabels=[],modernExtraLabels=[],classicActorWork=null,classicActorLoading=false,classicActorRequestKey='',classicActorGeneration=0,classicActorsDisposed=false;
const CANTINA_ROSTER='swgoh-cantina-alt-roster-v1';
const cantinaHoverLabels=createCantinaHoverLabels({records:()=>[...cantinaLabels,...cantinaExtraLabels],deferExtraReveal:true});
const cantinaHoverRay=new THREE.Raycaster();
function clearCantinaHover(){cantinaHoverLabels.clear();}
canvas.addEventListener('pointermove',event=>{
 if(!sceneViews||sceneViews.getSelection().view!=='cantina'||privacyEnabled()||$('#accountdialog').open||manualBattleActive||event.buttons){clearCantinaHover();return;}
 const rect=canvas.getBoundingClientRect();if(!rect.width||!rect.height)return;
 cantinaHoverRay.setFromCamera(new THREE.Vector2((event.clientX-rect.left)/rect.width*2-1,-(event.clientY-rect.top)/rect.height*2+1),sceneViews.getCamera()||camera);
 const roots=new Map(sceneViews.getInteractionHandles().map(h=>[h.root,h]));
 const hit=cantinaHoverRay.intersectObjects([...roots.keys()],true)[0];let node=hit?.object;while(node&&!roots.has(node))node=node.parent;
 const handle=roots.get(node);if(handle)cantinaHoverLabels.setHovered({anchor:{userData:{allyCode:handle.accountKey,actorId:handle.instanceId}}});else clearCantinaHover();
});
canvas.addEventListener('pointerleave',clearCantinaHover);
window.addEventListener('swgoh:privacy-mode',clearCantinaHover);
document.addEventListener('visibilitychange',clearCantinaHover);
const cantinaLabelSizes=new WeakMap(),cantinaLabelObserver=new ResizeObserver(entries=>{for(const entry of entries){const box=entry.borderBoxSize?.[0];if(box?.inlineSize>0&&box.blockSize>0)cantinaLabelSizes.set(entry.target,{width:box.inlineSize,height:box.blockSize});}});
let cantinaLabelLayout={},cantinaReserved=[],cantinaReservedAt=-Infinity,cantinaReservedSignature='';
function modelForAccount(account){return cantinaModelForAccount(account,rosterModelCatalogue);}
function cantinaHead(anchor){let head=null;anchor.traverse(node=>{if(!head&&node.userData.nativeBoneName==='headJNT')head=node;});return head;}
function cantinaLabelRecord(element,anchor,mounted=true){
 element.hidden=true;
 const line=document.createElement('span');line.className='cantinaanchorline';line.hidden=true;if(mounted){$('#labels').append(line);cantinaLabelObserver.observe(element);}
 return {element,anchor,head:cantinaHead(anchor),line};
}
function layoutCantinaCaptions(now,modernWorldCurrent=false){
 if(privacyEnabled()||$('#accountdialog').open||manualBattleActive||sceneViews?.getSelection().view!=='cantina')clearCantinaHover();
 if(now-cantinaReservedAt>250){cantinaReservedAt=now;cantinaReserved=[...document.querySelectorAll('body>header,#menu,.cantina-resource-hud,#cantinarunstatus,#cantinaquesttoasts,.cantina-audio-panel')].filter(node=>!node.hidden&&node.getClientRects().length).map(node=>node.getBoundingClientRect()).filter(rect=>rect.width>0&&rect.height>0);const signature=JSON.stringify(cantinaReserved.map(r=>[r.left|0,r.top|0,r.width|0,r.height|0]));if(signature!==cantinaReservedSignature){cantinaReservedSignature=signature;cantinaLabelLayout={};}}
 const modern=sceneViews&&!sceneViews.isClassic(),presentationCamera=sceneViews?.getCamera()||camera;
 for(const item of [...cantinaLabels,...cantinaExtraLabels]){
  if(skipInactiveCantinaCaption(item,cantinaHoverLabels))continue;
  const context=modern?sceneViews.getAnchor(item.anchor.userData.allyCode,item.anchor.userData.actorId):item,account=item.element.dataset.cantinaAccount,p=projectCantinaCaption(context,presentationCamera,Boolean(modern&&modernWorldCurrent)),size=cantinaLabelSizes.get(item.element)||{width:account?180:120,height:account?64:18};
  const request={id:account?'account:'+account:'extra:'+item.anchor.userData.allyCode+':'+item.anchor.userData.actorId,accountId:account||undefined,role:account?'account':'owned-extra',x:(p.x*.5+.5)*innerWidth,y:(-p.y*.5+.5)*innerHeight,width:size.width,height:size.height+(account?28:0),actualHeight:size.height,offscreen:p.z< -1||p.z>1||Math.abs(p.x)>1||Math.abs(p.y)>1};
  const placed=placeCantinaHeadLabel(request,{width:innerWidth,height:innerHeight});
  for(const note of item.element.querySelectorAll('.cantinamotionnote,.cantinamodelnote'))note.hidden=Boolean(modern)||note.classList.contains('cantinamotionnote')||!item.anchor.userData.modelMissing;
  let modernNote=item.element.querySelector('.cantinamodernnote');if(modern){const record=context;if(!modernNote){modernNote=document.createElement('span');modernNote.className='cantinamodernnote';Object.assign(modernNote.style,{display:'block',fontSize:'10px',opacity:'.8'});(item.element.querySelector('.cantinaidentity')||item.element).append(modernNote);}modernNote.hidden=!record?.anchor.userData.modelMissing;const state=record?.motion?.motionState,active=state?.active,diagnostic=record?.anchor.userData.modelMissing?'Exact selected portrait model unavailable':state?(active?.startsWith('enter_')||active==='exit'?'Local run transition':active==='native_run'?'Native run':'Native idle')+' · slow walk unavailable':'Native source pose · roaming unavailable';modernNote.textContent='Portrait only';item.element.dataset.motionDetail=diagnostic;if(state)item.element.dataset.nativeMotion=active||'idle';}else if(modernNote)modernNote.hidden=true;
  const actor=!modern&&wanderingActors.get(`${item.anchor.userData.allyCode}:${item.anchor.userData.actorId}`);if(actor){const active=actor.motion.currentClip||cantinaWander?.getStates().find(s=>s.key===actor.descriptor.accountId+':'+actor.descriptor.id)?.clip||actor.motion.name;item.anchor.userData.motionActive=active;item.element.dataset.nativeMotion=active;const note=item.element.querySelector('.cantinamotionnote'),state=active===actor.motion.name?'Native idle':actor.motion.nativeRun?(active.startsWith('enter_')||active==='exit'?'Local run transition':'Native run'):'Native fidget',text=item.anchor.userData.yawLocked?state+' | fixed safe position':state+' · slow walk unavailable';item.element.dataset.motionDetail=text;if(note&&note.textContent!==text)note.textContent=text;}
  applyCantinaCaptionPlacement(item,placed);
 }
}
function savedCantinaRoster(){try{const rows=JSON.parse(localStorage.getItem(CANTINA_ROSTER)||'[]');return Array.isArray(rows)?rows:[];}catch{return [];}}
function makeCantinaLabel(account,anchor,records=cantinaLabels,mounted=true){
 const button=document.createElement('div');button.className='cantinalabel';button.setAttribute('role','group');const inspect=document.createElement('button');inspect.type='button';inspect.className='cantinainspect';inspect.setAttribute('aria-label',`Inspect ${account.name}`);inspect.title=`Inspect ${account.name}`;
 const portrait=account.portraitId?gameIcon(`playerportrait:${account.portraitId}`):account.fallbackPortrait?gameIcon(`portrait:${account.fallbackPortrait}`):null;
 if(portrait){portrait.className='cantinaportrait';portrait.alt='';inspect.append(portrait);}const identity=document.createElement('span');identity.className='cantinaidentity';identity.append(document.createElement('strong'),document.createElement('small'));inspect.append(identity);button.append(inspect);updateCantinaIdentity(button,account);
 button.dataset.cantinaAccount=String(account.allyCode||'').replace(/\D/g,'');inspect.addEventListener('click',()=>window.dispatchEvent(new CustomEvent('swgoh:inspect-account',{detail:{allyCode:account.allyCode}})));
 const tools=document.createElement('span');tools.className='cantinasocialtools';for(const [kind,title] of [['ally','Ally'],['guild','Guild']]){const action=document.createElement('button');action.type='button';action.textContent=title;action.setAttribute('aria-label',`${title} actions for ${account.name}`);action.onclick=event=>{event.stopPropagation();window.dispatchEvent(new CustomEvent('swgoh:cantina-social',{detail:{allyCode:account.allyCode,kind}}));};tools.append(action);}button.append(tools);if(mounted)$('#labels').append(button);records.push(cantinaLabelRecord(button,anchor,mounted));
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
 const response=await fetch(url);if(!response.ok)throw Error('Exact avatar model unavailable');const bytes=await response.arrayBuffer(),gltf=await gltfLoader.parseAsync(bytes,new URL('.',new URL(url,document.baseURI)).href),root=gltf.scene;await prepareNativeAvatarRender(gltf);root.updateMatrixWorld(true);
 // Keep original normalized inner rig/handedness untouched. Cantina placement
 // restores native source units at a separate, positively scaled outer stand.
 root.userData.loadedModelSha256=await nativeAssetHash(bytes);
 const resources={geometries:new Set(),materials:new Set(),textures:new Set()};
 for(const resource of gltf.parser.associations.keys()){if(resource.isTexture)resources.textures.add(resource);if(resource.isMaterial)resources.materials.add(resource);}
 root.traverse(node=>{if(node.isMesh){node.castShadow=false;node.receiveShadow=false;node.frustumCulled=true;resources.geometries.add(node.geometry);for(const material of [node.material].flat())resources.materials.add(material);}});
 await attachNativeAnimation(root,key,staticOnly);avatarResources.set(cacheKey,resources);avatarTemplates.set(cacheKey,root);trimAvatarTemplates();return root;
}
const ownedMotionLibrary=createOwnedMotionLibrary({loader:gltfLoader,prepareAvatarRender:prepareNativeAvatarRender});
const representativeMotionLibrary=createRepresentativeMotionLibrary({loader:gltfLoader,prepareAvatarRender:prepareNativeAvatarRender});
// Exact reviewed source-unit references, not a humanoid-height heuristic. A new
// species/model/repacked rig needs its own measured reference before placement.
const cantinaScaleEvidence={
 vader:['VADER','8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b',.9000682593734044],
 jediconsular:['JEDIKNIGHTCONSULAR','cc847ab1f861a8313f3525dd08d97e2e90ee5a6bf0029bd4c154688f0540d2f6',.9482727605572506],
 ahsoka:['AHSOKATANO','ab235338257dbbb88e118a02e45099f76afc4e14b290076d52bd672640a2854b',1.1990106286050244],
 mandalorian_beskar:['THEMANDALORIANBESKARARMOR','813769b51aa12cb9d32a1dc82195640f96679bde008560e01bd7766381b87b6c',.9606044659044306],
 mandalorian:['THEMANDALORIAN','9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20',.9583063303619814],
 luke_ep4:['LUKESKYWALKER','933caef9d5674a698ed29003d049de78ab90283c2fa17f144ee6b9f6c80c1d59',.9482315587383587],
 leia_princess:['PRINCESSLEIA','687d1c7042c354e1e5bd274f981e836cc982f093f09b209f8eafe4f9ee6dfa06',.9928006933371026],
 han:['HANSOLO','85015e46c94054ff689a1e8a1853c08a5a6ace0af3ad2d00dc7cdbfab259345e',.9354265395547363],
 obiwanep4:['OLDBENKENOBI','a2c1669e541acb053915b0181f3637fa466051f9a43ad15e9b5cdde3d069319c',.9446923520576735],
 macewindu:['MACEWINDU','4568e71b04c343a83f632ca2bbc4158df9735e84dd20dbca32d13ccf0c3e1a6b',.9525372304952368],
 reyjakku:['REY','debd10402b5fc4c9e4c8c086f93213002ac6bf5bbc2e9d51e4d304d4b44fa26b',.9853775161213728],
 visas_marr:['VISASMARR','3c9953fc0b926701fd001c97dcc3b33085d023a9735bab9d9142fa7d84e4ebb8',1.0262913683770847],
};
function cantinaScaleContract(template,patron){
 const key=patron?.modelKey,row=cantinaScaleEvidence[key],identity=template.userData.ownedMotionIdentity||template.userData.representativeMotionIdentity,hash=template.userData.loadedModelSha256||identity?.modelSha256;
 if(!row||hash!==row[1]||patron.definition&&patron.definition!==row[0])throw Error('Exact native unit basis unavailable for '+(key||'unknown model'));
 let source=null;template.traverse(n=>{if(n.userData.nativeBoneName==='unit.char_'+key+'_pre'){if(source)throw Error('Ambiguous native normalization root');source=n;}});
 if(!source||source.scale.distanceTo(new THREE.Vector3(-row[2],row[2],row[2]))>1e-7)throw Error('Original native normalization changed');
 const reference=nativePatrons.actors.find(a=>a.key.startsWith('bartender_'));
 const contract=createNativeScaleContract({source:{verified:true,normalized:true,definition:row[0],modelKey:key,modelSha256:hash,nodeName:source.name,scale:source.scale.toArray(),sourceRef:'docs/cantina-world-scale-audit.md#'+key,reflection:{verified:true,axis:'x',policy:'preserve-inner-export',sourceRef:'Exact exported GLB '+hash}},reference:{verified:true,unitBasisVerified:true,forDefinition:row[0],forModelSha256:hash,nativeActorId:reference.key,nativeActorMatrix:reference.matrix,roomScale:cantinaRoot.scale.y,sourceRef:'Reviewed exact '+key+' source rig units and native room actor matrix'}});
 assertNativeSourceNormalization(source,contract,{modelSha256:hash});const native=cantinaRoot.children.find(n=>n.name===reference.name);if(!native)throw Error('Native room reference not loaded');assertNativeScaleReference({roomWorldMatrix:cantinaRoot.matrixWorld,nativeActorWorldMatrix:native.matrixWorld},contract);return contract;
}
const exactMotionRecords=new Map();
async function exactMotionRecord(key){
 if(exactMotionRecords.has(key))return exactMotionRecords.get(key);
 const promise=(async()=>{
  const row=RIG_NATIVE_AXES.rigs[key],definition=row.definition,modelFile=row.modelFile,url=exactMotionFiles['./'+modelFile]||avatarFiles['./'+modelFile];
  if(!url)throw Error('Exact native model URL missing');const response=await fetch(url);if(!response.ok)throw Error('Exact native model unavailable');const bytes=await response.arrayBuffer(),avatarSha256=row.avatarSha256;
  const receipt=await verifyNativeAxesRig(bytes,{definition,modelKey:key,avatarSha256});
  const gltf=await gltfLoader.parseAsync(bytes,new URL('.',new URL(url,document.baseURI)).href),template=gltf.scene;await prepareNativeAvatarRender(gltf);template.userData.loadedModelSha256=await nativeAssetHash(bytes);
  const clips={},clearances={};
  for(const kind of ['idle','lookleft','shoulder']){
   const decision=nativeAxesDecision({receipt,definition,owned:true,kind});if(!decision.enabled)continue;
   const r=await fetch(nativeAxesClipURL(key,kind));if(!r.ok)throw Error('Native pose unavailable');const b=await r.arrayBuffer();clips[kind]={bytes:b,data:JSON.parse(new TextDecoder().decode(b))};clearances[kind]={radius:row.clips[kind].measurement.radius,bounds:row.clips[kind].measurement.fullSweptBounds};
  }
  if(!clips.idle){const idleUrl=idleFiles[`./assets/cantina/animations/${key}.json`],r=await fetch(idleUrl);if(!r.ok)throw Error('Original target native idle unavailable');template.userData.nativeAnimation=await r.json();}
  else template.userData.nativeAnimation=clips.idle.data;
  return {key,definition,template,receipt,row,clips,clearances};
 })();exactMotionRecords.set(key,promise);promise.catch(()=>exactMotionRecords.delete(key));return promise;
}
async function loadExactNativeMotion(patron){
 const record=await exactMotionRecord(patron.modelKey),owned=patron.account?.rosterConfirmed===true&&patron.account.ownedDefinitions?.includes(record.definition),kinds=owned?Object.keys(record.clips):[],rows=kinds.map(k=>record.clearances[k]),radius=Math.max(.55,...rows.map(r=>r.radius)),bounds=rows.length?{min:[0,0,0],max:[0,0,0]}:null;
 if(bounds)for(const r of rows)for(let i=0;i<3;i++){bounds.min[i]=Math.min(bounds.min[i],r.bounds.min[i]);bounds.max[i]=Math.max(bounds.max[i],r.bounds.max[i]);}
 const reason=record.row.clips.walk.blocker;
 return {template:record.template,idleData:record.template.userData.nativeAnimation,walkData:null,poses:kinds.filter(k=>k!=='idle').map(k=>record.clips[k].data),radius,sourceBounds:bounds,motionBlocked:reason,nativeSource:'exact-target-axes',createMotion:owned&&record.clips.idle?(root,seed,options)=>createExactNativeMotion(record,root,seed,options):null};
}
async function createExactNativeMotion(record,root,seed,{contract,reserveClearance,floorY,onUnsafe}={}){
 const clips=new Map();for(const [kind,source] of Object.entries(record.clips)){
  const options={receipt:record.receipt,definition:record.definition,owned:true,kind,presentationScale:contract.outerScale,eligible:true,reserveClearance};
  const clip=await bindNativeAxesClip(root,source.bytes,options);clips.set(kind,clip);
 }
 const mixer=new THREE.AnimationMixer(root),actions=new Map([...clips].map(([kind,clip])=>{const action=mixer.clipAction(clip);action.setLoop(kind==='idle'?THREE.LoopRepeat:THREE.LoopOnce,kind==='idle'?Infinity:1);action.clampWhenFinished=kind!=='idle';return [clip.name,action];})),idle=actions.get(clips.get('idle').name),probes=[];
 root.traverse(mesh=>{if(!mesh.isSkinnedMesh||/^(swd_|rfl_|pst_|stf_|fx_)/i.test(mesh.name))return;const w=mesh.geometry.getAttribute('skinWeight'),j=mesh.geometry.getAttribute('skinIndex'),get=['getX','getY','getZ','getW'],vertices=[];for(let i=0;i<w.count;i++){let foot=0;for(let c=0;c<4;c++)if(/ankle|ballJNT|toe|foot/i.test(mesh.skeleton.bones[j[get[c]](i)].userData.nativeBoneName||''))foot+=w[get[c]](i);if(foot>.2)vertices.push(i);}if(vertices.length)probes.push({mesh,vertices});});
 let active=idle,previous=null,dead=false,disabled=false;idle.play();idle.time=(seed*.371)%clips.get('idle').duration;mixer.update(0);const point=new THREE.Vector3();
 function play(name,duration=.25){const next=actions.get(name);if(dead||disabled||!next||next===active)return false;next.reset().setEffectiveWeight(1).play();active.crossFadeTo(next,Math.min(.25,Math.max(0,duration)),false);active=next;return true;}
 const finished=e=>{if(e.action===active&&active!==idle)play(idle.getClip().name);};mixer.addEventListener('finished',finished);
 return {name:idle.getClip().name,mixer,play,get currentClip(){return active.getClip().name;},get disabled(){return disabled;},sample(seconds){if(dead)return;const dt=previous===null?0:Math.max(0,Math.min(.1,seconds-previous));previous=seconds;mixer.update(dt);root.updateWorldMatrix(true,true);root.updateMatrixWorld(true);let sole=Infinity;for(const {mesh,vertices} of probes){mesh.skeleton.update();for(const i of vertices){mesh.getVertexPosition(i,point);point.applyMatrix4(mesh.matrixWorld);sole=Math.min(sole,point.y);}}const delta=(sole-floorY())/contract.outerScale;if(!disabled&&(!Number.isFinite(delta)||delta<-.008||delta>.012)){disabled=true;mixer.stopAllAction();idle.reset().play();active=idle;mixer.update(0);onUnsafe?.({reason:'Native local blend contact gate rejected; verified idle retained'});}},dispose(){if(dead)return;dead=true;mixer.removeEventListener('finished',finished);mixer.stopAllAction();mixer.uncacheRoot(root);}};
}
let mandalorianRecordPromise;
async function loadMandalorianMotion(patron){
 const owned=patron.definition==='THEMANDALORIAN'&&patron.account?.rosterConfirmed===true&&patron.account.ownedDefinitions?.includes('THEMANDALORIAN');
 if(!owned)throw Error('Original Mandalorian run requires confirmed owned THEMANDALORIAN; portrait proxies are distinct');
 if(!mandalorianRecordPromise)mandalorianRecordPromise=(async()=>{
  const pkg=MANDALORIAN_LOCOMOTION,url=exactMotionFiles['./assets/cantina/mandalorian-locomotion/'+pkg.model.file],response=await fetch(url);if(!response.ok)throw Error('Original-skin Mandalorian unavailable');const modelBytes=await response.arrayBuffer(),receipt=await verifyMandalorian(modelBytes,{definition:'THEMANDALORIAN',modelKey:'mandalorian',avatarSha256:pkg.source.avatarSha256}),gltf=await gltfLoader.parseAsync(modelBytes,new URL('.',new URL(url,document.baseURI)).href);await prepareNativeAvatarRender(gltf);const template=gltf.scene;template.userData.loadedModelSha256=await nativeAssetHash(modelBytes);
  const clipBytes={};for(const [kind,row] of Object.entries(pkg.clips)){if(!row.enabled)continue;const r=await fetch(exactMotionFiles['./assets/cantina/mandalorian-locomotion/'+row.file]);if(!r.ok)throw Error('Original Mandalorian trace unavailable');clipBytes[kind]=await r.arrayBuffer();}
  const idleData=JSON.parse(new TextDecoder().decode(clipBytes.idle)),runData=JSON.parse(new TextDecoder().decode(clipBytes.native_run));template.userData.nativeAnimation=idleData;return {template,receipt,clipBytes,idleData,runData};
 })().catch(error=>{mandalorianRecordPromise=null;throw error;});
 const record=await mandalorianRecordPromise,envelope=mandalorianEnvelope(1);
 return {template:record.template,idleData:record.idleData,walkData:record.runData,poses:[],radius:envelope.radius,sourceBounds:envelope.bounds,nativeSource:'original-run-mandalorian',motionBlocked:'Slow walk unavailable · original native run enabled; original toe extent retained',createMotion:async(root,seed,{contract,reserveClearance}={})=>{
  const player=await createMandalorianLocomotion({root,receipt:record.receipt,clipBytes:record.clipBytes,outerScale:contract.outerScale}),request={owned:true,eligible:true,reserveClearance:envelope=>reserveClearance(envelope)?{release(){}}:false};if(!player.setMode('idle',request)){player.dispose();throw Error('Original run full sweep cannot be reserved');}
  for(let phase=(Math.abs(seed)*1.713)%record.idleData.duration;phase>1e-8;){const step=Math.min(1,phase);player.update(step,{eligible:true});phase-=step;}
  let previous=null;const idleName=record.idleData.name,runName=record.runData.name;
  return {name:idleName,mixer:player.mixer,nativeRun:true,get currentClip(){const s=player.state();return s.active==='native_run'?runName:s.active==='idle'?idleName:s.active||idleName;},get canAdvance(){const s=player.state();return s.active==='native_run'&&!s.pending;},get motionState(){return player.state();},play(name){return player.setMode(name===runName?'run':'idle',request);},sample(seconds){const dt=previous===null?0:Math.max(0,Math.min(.1,seconds-previous));previous=seconds;player.update(dt,{eligible:true});},dispose(){player.dispose();}};
 }};
}
async function loadPatronMotion(patron){
 if(patron.modelKey==='mandalorian')return loadMandalorianMotion(patron);
 if(Object.hasOwn(RIG_NATIVE_AXES.rigs,patron.modelKey))return loadExactNativeMotion(patron);
 if(patron.role==='account'&&representativeMotionLibrary.supports({...patron,portraitId:patron.account?.portraitId}))return representativeMotionLibrary.load(patron);
 if(patron.account?.rosterConfirmed!==true||!patron.account.ownedDefinitions?.includes(patron.definition)||WALK_ROSTER_MODELS[patron.definition]!==patron.modelKey)return null;
 if(ownedMotionLibrary.supports(patron.definition))return ownedMotionLibrary.load(patron);
 const url=walkFiles[`./assets/cantina/locomotion/${patron.modelKey}.json`];if(!url)return null;
 if(!walkData.has(patron.modelKey)){const response=await fetch(url);if(!response.ok)return null;walkData.set(patron.modelKey,await response.json());}
 const template=await loadAvatarTemplate(patron.modelKey,{staticOnly:true}),poses=await loadStandingPoses(patron.modelKey);
 return {template,walkData:walkData.get(patron.modelKey),poses,radius:.55};
}

function renderRosterUnitModel(host,unit){
 if(!rosterModelViewer)rosterModelViewer=createRosterNativeInspector({catalogue:rosterCatalogue,bindings:rosterModelCatalogue,getInput:()=>rosterRoomInput(latestSceneStatus||{}),portraitFactory:u=>u.portrait?gameIcon(`portrait:${u.portrait}`):null});
 return rosterModelViewer.show(host,unit);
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
const cantinaEnvelopeCache=new WeakMap(),cantinaEnvelopeClipIds=new WeakMap();let cantinaEnvelopeClipSerial=0;
function cantinaSourceEnvelope(template,patron){
 if(patron?.sourceBounds)return new THREE.Box3(new THREE.Vector3(...patron.sourceBounds.min),new THREE.Vector3(...patron.sourceBounds.max));
 const clips=[template.userData.nativeAnimation,patron?.walk,...(patron?.poses||[])].filter(Boolean),cacheKey=clips.map(data=>{if(!cantinaEnvelopeClipIds.has(data))cantinaEnvelopeClipIds.set(data,++cantinaEnvelopeClipSerial);return cantinaEnvelopeClipIds.get(data);}).join(':'),cache=cantinaEnvelopeCache.get(template)||new Map();
 if(cache.has(cacheKey))return cache.get(cacheKey).clone();
 const root=cloneSkeleton(template),mixer=new THREE.AnimationMixer(root),bounds=new THREE.Box3();
 try{for(const data of clips){mixer.stopAllAction();const clip=nativeAnimationClip(root,data),action=mixer.clipAction(clip);action.setLoop(THREE.LoopOnce,1);action.clampWhenFinished=true;action.play();const times=[...new Set([0,data.duration,...data.tracks.flatMap(t=>t.times.filter(v=>v>=0&&v<=data.duration))])].sort((a,b)=>a-b);for(const time of times){action.time=time;mixer.update(0);root.updateMatrixWorld(true);root.traverse(n=>{if(n.isSkinnedMesh){n.skeleton.update();n.computeBoundingBox();}});bounds.union(new THREE.Box3().setFromObject(root));}mixer.uncacheAction(clip,root);}if(bounds.isEmpty())bounds.setFromObject(root);}
 finally{mixer.stopAllAction();mixer.uncacheRoot(root);disposeAvatarClone(root);}
 cache.set(cacheKey,bounds.clone());cantinaEnvelopeCache.set(template,cache);return bounds;
}
async function makeCantinaStand(account,index,total,template=null,patron=null){
 const preferFixed=Boolean(template&&(!patron?.walk||patron?.role==='owned-extra'));
 const version=cantinaRosterVersion,contract=template?cantinaScaleContract(template,patron):null,k=contract?.outerScale||1,bounds=template?cantinaSourceEnvelope(template,preferFixed?{...patron,walk:null}:patron):null;
 const halfX=bounds?Math.max(Math.abs(bounds.min.x),Math.abs(bounds.max.x))*k:.55,halfZ=bounds?Math.max(Math.abs(bounds.min.z),Math.abs(bounds.max.z))*k:.55,radius=Math.max((Number(patron?.radius)||.55)*k,bounds?Math.max(...[bounds.min.x,bounds.max.x].flatMap(x=>[bounds.min.z,bounds.max.z].map(z=>Math.hypot(x,z))))*k+.15*k:0);
 if(patron)patron={...patron,radius};
 const footprint={halfX:halfX+Math.max(0,(k-1)*.15),halfZ:halfZ+Math.max(0,(k-1)*.15)};
 const placementActor=box=>({x:(box.minX+box.maxX)/2,z:(box.minZ+box.maxZ)/2,radius:box.radius||.55,presentationScale:box.presentationScale||1,fixedFootprint:box.fixedFootprint});
 const fixedAt=point=>({x:point.x,z:point.z,presentationScale:k,fixedFootprint:{minX:-halfX-.15*k,maxX:halfX+.15*k,minZ:-halfZ-.15*k,maxZ:halfZ+.15*k,yaw:Math.atan2(point.x-point.lookX,point.z-point.lookZ)}});
 let yawLocked=false,spot=preferFixed?null:chooseCantinaSpot(index,footprint,cantinaObstacles,[],point=>cantinaNavigation?.isWalkable(point,radius)&&cantinaPlacements.every(box=>sweptActorClear({...point,presentationScale:k},point,placementActor(box),radius)));
 // A fixed, collision-tested standing envelope can fit where its full yaw
 // circle cannot. Lock that outer yaw and disable travel there; never shrink
 // the actor/weapon, or treat this placement as a traversable route.
 if(!spot){yawLocked=true;spot=chooseCantinaSpot(index,footprint,cantinaObstacles,[],point=>{const box=avatarFootprint(point,footprint.halfX,footprint.halfZ),fixed=fixedAt(point);for(const x of [box.minX,(box.minX+box.maxX)/2,box.maxX])for(const z of [box.minZ,(box.minZ+box.maxZ)/2,box.maxZ])if(!cantinaNavigation.floor.contains({x,z},.02))return false;return cantinaPlacements.every(other=>{const actor=placementActor(other);return actor.fixedFootprint?fixedActorsClear(fixed,actor):sweptActorClear(actor,actor,fixed,actor.radius);});});}
 if(!spot)return false;
 spot.bounds.radius=radius;spot.bounds.yawLocked=yawLocked;spot.bounds.presentationScale=k;spot.bounds.fixedFootprint=template&&yawLocked?fixedAt(spot).fixedFootprint:null;cantinaPlacements.push(spot.bounds);
 const stand=new THREE.Group(),ring=new THREE.Mesh(new THREE.RingGeometry(.55,.59,32),new THREE.MeshBasicMaterial({color:template?'#ffd28b':'#72dcff',transparent:true,opacity:.55,side:THREE.DoubleSide,depthWrite:false}));
 ring.name='cantina-alt-ring';ring.rotation.x=-Math.PI/2;ring.position.y=.025;stand.position.set(spot.x,0,spot.z);stand.rotation.y=spot.yaw;stand.scale.setScalar(k);stand.userData={location:spot.name,allyCode:account.allyCode,footprint:spot.bounds,modelKey:patron?.modelKey||modelForAccount(account),definition:patron?.definition||'',role:patron?.role||'account',actorId:patron?.id||'account-avatar',identitySource:patron?.selectionReason||'',modelMissing:!template,nativeScale:contract?.metadata||null,modelSha256:contract?.modelSha256||null,motionBlocked:patron?.motionBlocked||null,motionSource:patron?.nativeSource||'existing-native-idle'};
 const model=template?cloneSkeleton(template):null;if(model)stand.add(model);stand.add(ring);avatarRoot.add(stand);stand.updateMatrix();stand.matrixAutoUpdate=false;stand.updateMatrixWorld(true);
 stand.userData.yawLocked=yawLocked;stand.userData.fixedFootprint=spot.bounds.fixedFootprint;if(yawLocked)stand.userData.navigationBlocked=preferFixed?'Fixed native pose by prop; travelling representatives retain open floor':'Fixed standing placement; full yaw/run clearance unavailable';
 if(model){
  model.userData.nativeScaleContract=contract;assertNativeScalePlacement(stand,contract);
  const onUnsafe=({reason}={})=>{const actor=wanderingActors.get(`${account.allyCode}:${patron.id}`);if(actor){actor.descriptor.walkClip=null;actor.descriptor.contexts=[];cantinaWander?.setActors([...wanderingActors.values()].map(a=>a.descriptor));}stand.userData.motionBlocked=reason||'Verified sole contact could not be retained';};
  const reserveClearance=clearance=>Number.isFinite(clearance?.radius)&&clearance.radius<=radius+.001;
  let motion;try{motion=patron?.createMotion?await patron.createMotion(model,index,{contract,reserveClearance,floorY:()=>avatarRoot.position.y,onUnsafe}):patron?.walk&&model.userData.nativeAnimation?createNativeMotion(model,model.userData.nativeAnimation,patron.walk,index,patron.poses||[]):null;}
  catch(error){stand.removeFromParent();disposeAvatarClone(model);ring.geometry.dispose();ring.material.dispose();const placed=cantinaPlacements.indexOf(spot.bounds);if(placed>=0)cantinaPlacements.splice(placed,1);throw error;}
  if(version!==cantinaRosterVersion){motion?.dispose();stand.removeFromParent();disposeAvatarClone(model);ring.geometry.dispose();ring.material.dispose();return false;}
  cantinaIdles.push(motion||(model.userData.nativeAnimation?createNativeIdle(model,model.userData.nativeAnimation,index):createCantinaIdle(model,index)));
  if(motion){stand.userData.selectionReason=patron.selectionReason;stand.userData.motionActive=motion.currentClip||motion.name;wanderingActors.set(`${account.allyCode}:${patron.id}`,{stand,motion,descriptor:{id:patron.id,accountId:account.allyCode,modelKey:patron.modelKey,role:patron.role,confirmedRoster:patron.account?.rosterConfirmed===true&&patron.account.ownedDefinitions?.includes(patron.definition),verifiedAppearance:patron.role==='account'&&patron.source==='selected-account-portrait'&&representativeMotionLibrary.supports({...patron,portraitId:account.portraitId}),x:spot.x,z:spot.z,yaw:spot.yaw,radius:patron.radius,presentationScale:k,yawLocked,fixedFootprint:stand.userData.fixedFootprint,canAdvance:motion.nativeRun?()=>motion.canAdvance:null,speed:contract.toWorldSpeed(.7),idleClip:model.userData.nativeAnimation.name,walkClip:patron.walk&&!yawLocked?{name:patron.walk.name,verified:true}:null,contexts:(patron.poses||[]).map(clip=>({key:'relaxed-standing',verified:true,contactFree:true,pose:'standing',clip:clip.name,duration:clip.duration}))}});}
 }
 if(!patron||patron.role==='account'){makeCantinaLabel(account,stand,classicLabels,cantinaLabelKind==='classic'&&avatarRoot.visible);const label=classicLabels.at(-1).element;label.dataset.character=patron?.definition||'';const character=rosterCatalogue.units[patron?.definition]?.name||patron?.modelKey||'Portrait only';label.title=`${account.name}: ${character} · ${patron?.selectionReason||'account avatar'}`;if(!template||patron?.source==='confirmed-owned-roster-fallback'){const note=document.createElement('span');note.className='cantinamodelnote';note.textContent=!template?(patron?.missingBasis?'Portrait only | native scale unverified':patron?.missingPlacement?'Portrait only · no clear placement':'Portrait only · exact model unavailable'):`${character} · owned roster avatar`;label.append(note);}}
 else {const label=document.createElement('span');label.className='cantinaownedlabel';label.textContent=rosterCatalogue.units[patron.definition]?.name||patron.definition;label.title=`${account.name} · ${label.textContent} · ${patron.selectionReason}`;if(cantinaLabelKind==='classic'&&avatarRoot.visible)$('#labels').append(label);classicExtraLabels.push(cantinaLabelRecord(label,stand,cantinaLabelKind==='classic'&&avatarRoot.visible));}
 const label=(patron?.role==='account'?classicLabels:classicExtraLabels).at(-1)?.element;if(label&&template&&(patron?.motionBlocked||yawLocked)){label.dataset.motion='native-idle';label.title+=' · '+(stand.userData.navigationBlocked||patron.motionBlocked);const note=document.createElement('span');note.className='cantinamotionnote';note.textContent=yawLocked?'Native idle · fixed safe position':'Native idle · slow walk unavailable';Object.assign(note.style,{display:'block',fontSize:'10px',opacity:'.8'});(label.querySelector('.cantinaidentity')||label).append(note);}
 return true;
}
function restoreCantinaGaze(){for(const record of cantinaLabels)if(record.headLookBase){record.head.quaternion.copy(record.headLookBase);record.head.updateMatrix();record.headLookBase=null;}}
function sampleCantinaGathering(step){
 if(!cantinaGathering||!cantinaWander)return;
 const rows=cantinaWander.getStates().map(state=>{const descriptor=wanderingActors.get(state.key)?.descriptor;return {...descriptor,...state,walkClip:descriptor?.walkClip};});
 cantinaGatheringCommands=cantinaGathering.update(step,{actors:rows.filter(a=>a.role==='account'),otherActors:[...rows.filter(a=>a.role!=='account'),...cantinaPassiveActors],runs:cantinaRunStates});
 const accepted=cantinaWander.applyCommands(cantinaGatheringCommands);for(const [key,value] of Object.entries(accepted))cantinaGathering.acknowledgeRoute?.(key,value);
 for(const command of Object.values(cantinaGatheringCommands)){const stand=wanderingActors.get(command.actorKey)?.stand;if(stand)stand.userData.gathering={phase:command.phase,target:command.target,reason:command.reason};}
}
function applyCantinaGaze(){
 for(const record of cantinaLabels){
  const key=`${record.anchor.userData.allyCode}:${record.anchor.userData.actorId}`,command=cantinaGatheringCommands[record.anchor.userData.allyCode],state=cantinaWander?.getStates().find(s=>s.key===key);
  if(!record.head||record.anchor.userData.motionSource==='original-run-mandalorian'||command?.phase!=='gathered'||state?.phase!=='idle'||!cantinaHoloboard)continue;
  const head=record.head.getWorldPosition(new THREE.Vector3()),look=holoboardLookTarget(cantinaHoloboard,{...state,head},{maxPitch:.16});if(!look||!Number.isFinite(look.pitch))continue;
  record.headLookBase=record.head.quaternion.clone();const world=record.head.getWorldQuaternion(new THREE.Quaternion()),right=new THREE.Vector3(1,0,0).applyAxisAngle(new THREE.Vector3(0,1,0),state.yaw),parent=record.head.parent.getWorldQuaternion(new THREE.Quaternion());
  world.premultiply(new THREE.Quaternion().setFromAxisAngle(right,look.pitch));record.head.quaternion.copy(parent.invert().multiply(world));record.head.updateMatrix();record.head.updateWorldMatrix(false,true);
 }
}
function detachCantinaLabels(records){
 for(const record of records){
  record.noticeTimes??=new WeakMap();for(const node of record.element.querySelectorAll('.cantinaaccountgain')){const animation=node.getAnimations?.()[0],elapsed=Number(animation?.currentTime),delay=Number(animation?.effect?.getTiming().delay);if(Number.isFinite(elapsed)&&Number.isFinite(delay))record.noticeTimes.set(node,{at:performance.now(),elapsed:Math.max(0,elapsed-delay)});}
  cantinaLabelObserver.unobserve(record.element);record.element.remove();record.line.remove();
 }
}
function activateCantinaLabels(kind){
 const labels=kind==='classic'?classicLabels:modernLabels,extras=kind==='classic'?classicExtraLabels:modernExtraLabels;
 if(cantinaLabelKind===kind&&cantinaLabels===labels&&cantinaExtraLabels===extras&&[...labels,...extras].every(row=>row.element.isConnected&&row.line.isConnected))return;
 if(cantinaLabelKind==='classic')restoreCantinaGaze();detachCantinaLabels([...cantinaLabels,...cantinaExtraLabels]);cantinaLabels=labels;cantinaExtraLabels=extras;cantinaLabelKind=kind;cantinaLabelLayout={};cantinaReservedAt=-Infinity;
 for(const record of [...labels,...extras]){for(const node of record.element.querySelectorAll('.cantinaaccountgain')){const saved=record.noticeTimes?.get(node);if(saved)node.style.animationDelay=`-${Math.max(0,saved.elapsed+performance.now()-saved.at)}ms`;}$('#labels').append(record.element,record.line);cantinaLabelObserver.observe(record.element);}
}
function discardCantinaLabels(kind){
 const records=kind==='classic'?[...classicLabels,...classicExtraLabels]:[...modernLabels,...modernExtraLabels];detachCantinaLabels(records);
 if(kind==='classic'){classicLabels=[];classicExtraLabels=[];}else{modernLabels=[];modernExtraLabels=[];modernLabelKey='';}
 if(cantinaLabelKind===kind){cantinaLabels=kind==='classic'?classicLabels:modernLabels;cantinaExtraLabels=kind==='classic'?classicExtraLabels:modernExtraLabels;cantinaLabelLayout={};cantinaReservedAt=-Infinity;}
}
function renderConfirmedCantinaLabels(kind,rows){
 textureFilteringDirty=true;
 const targetLabels=kind==='classic'?classicLabels:modernLabels,targetExtras=kind==='classic'?classicExtraLabels:modernExtraLabels,wanted=new Map(rows.map(row=>[row.handle.id+':'+row.anchor.uuid,row]));
 for(const list of [targetLabels,targetExtras])for(let i=list.length-1;i>=0;i--)if(!wanted.has(list[i].confirmedActorKey)||(wanted.get(list[i].confirmedActorKey).entry.role==='account')!==(list===targetLabels)){detachCantinaLabels([list[i]]);list.splice(i,1);}
 const mounted=cantinaLabelKind===kind;
 for(const [identity,row] of wanted){const list=row.entry.role==='account'?targetLabels:targetExtras;if(list.some(record=>record.confirmedActorKey===identity))continue;const account=cantinaRoster.find(a=>String(a.allyCode)===row.handle.accountKey)||{allyCode:row.handle.accountKey,name:'Saved account'},anchor=kind==='classic'?row.anchor:new THREE.Object3D();if(kind==='modern')anchor.userData={...row.anchor.userData};
  if(row.entry.role==='account'){makeCantinaLabel(account,anchor,targetLabels,mounted);targetLabels.at(-1).element.dataset.character=row.handle.definition;}
  else{const label=document.createElement('span');label.className='cantinaownedlabel';label.textContent=rosterCatalogue.units[row.handle.definition]?.name||row.handle.definition;if(mounted)$('#labels').append(label);targetExtras.push(cantinaLabelRecord(label,anchor,mounted));}list.at(-1).confirmedActorKey=identity;
 }
 if(sceneViews?.isClassic()===Boolean(kind==='classic')&&sceneViews?.getSelection().view==='cantina')activateCantinaLabels(kind);
 for(const account of cantinaRoster){const label=targetLabels.find(row=>row.element.dataset.cantinaAccount===String(account.allyCode))?.element;if(label)updateCantinaIdentity(label,account);}
 if(sceneViews?.getSelection().view==='cantina'&&sceneViews.isClassic()===Boolean(kind==='classic'))$('#cantina-roster-status').textContent=cantinaRoster.length?`${cantinaRoster.length} saved accounts · ${rows.length}/${sceneViews.getCohort().length} NPCs · limit ${sceneViews.getPopulationLimit()}`:'Waiting for complete confirmed saved-account rosters.';
}
function renderModernCantinaLabels(){renderConfirmedCantinaLabels('modern',sceneViews?.getCantinaActors('modern')||[]);}
function clearCantinaRoster(){
 restoreCantinaGaze();cantinaGathering?.dispose();cantinaGathering=null;cantinaGatheringCommands={};cantinaWander?.dispose();cantinaWander=null;wanderingActors.clear();cantinaPassiveActors=[];wanderFrame=0;
 discardCantinaLabels('classic');cantinaPlacements=[];for(const idle of cantinaIdles)idle.dispose?.();cantinaIdles=[];
 for(const stand of avatarRoot.children){const ring=stand.getObjectByName('cantina-alt-ring');if(ring){ring.geometry.dispose();ring.material.dispose();}stand.traverse(node=>{if(node.isSkinnedMesh)node.skeleton.dispose();});}
 avatarRoot.clear();
}
function classicPopulationKey(accounts){return cantinaModelKey(accounts,modelForAccount)+'|'+JSON.stringify(accounts.map(a=>[a.allyCode,a.rosterConfirmed===true,a.ownedDefinitions?.filter(id=>Object.hasOwn(WALK_ROSTER_MODELS,id)),a.cantinaUnlockHistory?.events]))+'|'+accounts.map(account=>Number(avatarModelKeys.has(modelForAccount(account)))).join('');}
function renderCantinaRoster(accounts){if(classicActorsDisposed)return Promise.resolve();cantinaRoster=Array.isArray(accounts)?accounts.slice(0,8):[];registerPrivateAccounts(cantinaRoster);if(sceneViews?.usesConfirmedCohorts){const kind=sceneViews.isClassic()?'classic':'modern';renderConfirmedCantinaLabels(kind,sceneViews.getCantinaActors(kind));}return Promise.resolve();}
async function prepareClassicSelection({signal}={}){await prepareClassicCantina();signal?.throwIfAborted();}
function classicConfirmedContext(){
 const reserved=[];const choose=({radius,height,index,footprint})=>{const halfX=Math.max(Math.abs(footprint.minX),Math.abs(footprint.maxX)),halfZ=Math.max(Math.abs(footprint.minZ),Math.abs(footprint.maxZ));
 const spot=chooseCantinaSpot(index,{halfX,halfZ},[],[],point=>{if(!cantinaCenterAllowed(point))return false;const yaw=Math.atan2(point.x-point.lookX,point.z-point.lookZ),poly=expandSourcePolygon(sourceFootprint({...point,yaw,footprint}),.06);if(cantinaObstacles.some(box=>!polygonsSeparated(poly,boxPolygon(box),.04))||reserved.some(other=>!polygonsSeparated(poly,other,.04))||!polygonCoveredByTriangles(poly,cantinaNavigation.floorTriangles))return false;return true;});if(!spot)return null;const poly=expandSourcePolygon(sourceFootprint({...spot,footprint}),.06);reserved.push(poly);return {x:spot.x,y:0,z:spot.z,yaw:spot.yaw,radius,height,footprint,sourceFloor:'classic-source-floor'};};choose.reset=()=>{reserved.length=0;};return {root:avatarRoot,scene,camera,choose};
}
async function whenClassicActorsSettled(){let observed;do{observed=classicActorWork;await observed;}while(!classicActorsDisposed&&observed!==classicActorWork);}
function disposeClassicActors(){if(classicActorsDisposed)return;classicActorsDisposed=true;++classicActorGeneration;++cantinaRosterVersion;cantinaBuildingKey='';cantinaBuiltKey='';clearCantinaRoster();discardCantinaLabels('modern');cantinaLabels=[];cantinaExtraLabels=[];cantinaLabelKind=null;}
async function buildClassicCantinaRoster(accounts){
 await refreshAvatarManifest();
 const modelKey=classicPopulationKey(accounts);
 if(modelKey===cantinaBuildingKey)return;
 if(modelKey===cantinaBuiltKey){
  avatarRoot.visible=true;if(cantinaLabelKind==='classic')activateCantinaLabels('classic');
  for(let i=0;i<accounts.length;i++){
   const account=accounts[i],record=classicLabels.find(item=>item.element.dataset.cantinaAccount===String(account.allyCode));if(!record)continue;const button=record.element,name=button.querySelector('strong'),detail=button.querySelector('small');record.anchor.userData.identitySource=accountActorIdentity(account,rosterModelCatalogue).selectionReason;
   const text=`Level ${account.level||'—'} · GP ${Number(account.highestGalacticPower||0).toLocaleString('en-GB')}`;
   if(name.textContent!==account.name)name.textContent=account.name;if(detail.textContent!==text)detail.textContent=text;
   updateCantinaIdentity(button,account);
   button.title=`Inspect ${account.name} · ${rosterCatalogue.units[record.anchor.userData.definition]?.name||record.anchor.userData.modelKey||'Portrait only'} · ${record.anchor.userData.identitySource}`;button.setAttribute('aria-label',button.title);
  }
  return;
 }
 const version=++cantinaRosterVersion;cantinaBuildingKey=modelKey;clearCantinaRoster();cantinaBuiltKey='';const status=$('#cantina-roster-status');status.textContent=accounts.length?`${accounts.length} saved accounts · select a player to inspect that account`:'Link a game account to bring your roster into the Cantina.';if(!accounts.length){cantinaBuiltKey=modelKey;cantinaBuildingKey='';return;}
 let missingModels=0;const excluded=new Map(),representedModels=new Set();
 for(let i=0;i<accounts.length;i++){if(version!==cantinaRosterVersion)return;const account=accounts[i],identity={...accountActorIdentity(account,rosterModelCatalogue),account},key=identity.modelKey;if(!key||!avatarModelKeys.has(key)){await makeCantinaStand(account,i,accounts.length,null,identity);missingModels++;continue;}
  try{const prepared=await loadPatronMotion(identity),template=prepared?.template||await loadAvatarTemplate(key);if(version!==cantinaRosterVersion)return;const placed=await makeCantinaStand(account,i,accounts.length,template,prepared?{...identity,...prepared,walk:prepared.walkData}:identity);
   let represented=placed;if(!represented&&prepared){represented=await makeCantinaStand(account,i,accounts.length,template,{...identity,selectionReason:identity.selectionReason+' · exact native idle; walking footprint unavailable'});}
   if(!represented){represented=await makeCantinaStand(account,i,accounts.length,null,{...identity,missingPlacement:true,selectionReason:identity.selectionReason+' · no clear placement for exact model'});missingModels++;}
   if(represented){excluded.set(String(account.allyCode),new Set(identity.definition?[identity.definition]:[]));representedModels.add(key);}
  }catch(error){const missingBasis=/unit basis|normalization/i.test(error.message);if(!missingBasis)console.warn(`Could not load Cantina model ${key}`,error);if(version!==cantinaRosterVersion)return;await makeCantinaStand(account,i,accounts.length,null,{...identity,missingBasis,motionBlocked:error.message,selectionReason:identity.selectionReason+' · '+error.message});missingModels++;}
 }
 for(const patron of selectWanderingPatrons(accounts,{excludeByAccount:excluded,usedModels:representedModels})){
  if(version!==cantinaRosterVersion)return;
  try{const prepared=await loadPatronMotion(patron);if(version!==cantinaRosterVersion)return;if(!prepared)continue;
   await makeCantinaStand(patron.account,cantinaPlacements.length,accounts.length,prepared.template,{...patron,...prepared,walk:prepared.walkData});
  }catch(error){console.warn('Cantina roster patron unavailable',error);}
 }
 if(wanderingActors.size){
  const stationary=avatarRoot.children.filter(stand=>![...wanderingActors.values()].some(actor=>actor.stand===stand)).map(stand=>({key:'fixed:'+stand.uuid,x:stand.position.x,z:stand.position.z,radius:stand.userData.footprint.radius,presentationScale:stand.userData.nativeScale?.outerScale||1,fixedFootprint:stand.userData.fixedFootprint}));
  cantinaPassiveActors=stationary;
  // Added stationary actors retain their same complete source-circle radius.
  // A rotated AABB adds empty corners outside that circle and can falsely
  // invalidate an otherwise safe neighbour's initial position.
  const navigation=createCantinaNavigation({floorRegions:[CANTINA_FLOOR_COVERAGE],obstacles:cantinaObstacles,floorContains:(point,radius)=>cantinaCenterAllowed(point)&&cantinaNavigation.floor.contains(point,radius),cellSize:.65,maxNodes:4096});
  // Sparse named areas can all be reserved. Additional standing destinations
  // come only from collision-tested native floor, never seat/contact guesses.
  const floorTargets=[];for(let i=1;i<=1024;i++){const x=-18+29*((i*.618033988749895)%1),z=-13+17*((i*.414213562373095)%1),focus=CANTINA_SPOTS.reduce((a,b)=>Math.hypot(b.x-x,b.z-z)<Math.hypot(a.x-x,a.z-z)?b:a);floorTargets.push({x,z,lookX:focus.lookX,lookZ:focus.lookZ});}
  const targets=navigation.safeTargets([...CANTINA_SPOTS,...floorTargets],.55);
  cantinaWander=createCantinaWander({navigation,staticActors:stationary,targets:targets.map(spot=>({...spot,contextKey:'relaxed-standing',verifiedAnchor:true,pose:'standing'})),maxMoving:2,maxActors:12,onTransition:(state,change)=>wanderingActors.get(state.key)?.motion.play(change.to,change.duration)});
  cantinaWander.setActors([...wanderingActors.values()].map(actor=>actor.descriptor));
  cantinaGathering=createHoloboardGathering({board:cantinaHoloboard,navigation,maxMoving:2});
 }
 if(missingModels)status.textContent=`${accounts.length} saved accounts · ${missingModels} shown by portrait; exact model, native basis or clear placement unavailable`;
 if(wanderingActors.size)status.textContent+=' · '+(selectWanderingPatrons(accounts).some(row=>row.selectionReason.startsWith('Owned-roster'))?'Owned-roster fallback; recent supported unlock evidence unavailable':'Confirmed recent owned additions');
 if(version===cantinaRosterVersion){cantinaBuiltKey=modelKey;cantinaBuildingKey='';avatarRoot.visible=true;if(cantinaLabelKind==='classic')activateCantinaLabels('classic');}
}
window.addEventListener('swgoh:alt-roster',event=>{renderCantinaRoster(event.detail?.accounts||[]);sceneViews?.setAccounts(event.detail?.accounts||[]);});
window.addEventListener('swgoh:resource-status',event=>{latestSceneStatus=event.detail;cantinaRunStates=new Map([...cantinaRunView(event.detail?.status||{}).accounts].map(([key,row])=>[key,row.state==='complete'?'completed':row.state]));});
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
function resumeAudio(){if(!sound)return;const shared=nativeEffectsContext();if(shared)ac=shared;else if(!ac&&mode!=='menu'){try{ac=new AudioContext();}catch{}}if(ac)void ac.resume().catch(()=>{});}
function tickAction(dt){if(!action)return;const a=action;a.elapsed+=dt;const m=units.get(a.actorId),f=a.elapsed/a.duration;
 if(a.kind!=='b1'&&a.kind!=='droideka'&&m){const lunge=Math.sin(Math.min(1,f*1.25)*Math.PI);const destination=a.to.clone().sub(a.from).normalize().multiplyScalar(a.from.distanceTo(a.to)-1.2);m.group.position.copy(a.from).addScaledVector(destination,Math.max(0,lunge));}
 if(!a.hit&&f>.43){a.hit=true;soundFx(a.kind,a.result.special);shake=.1;for(const hit of a.result.hits){damageLabel(hit.id,hit.damage);const v=units.get(hit.id);if(v){v.play(hit.dead?v.clips.find(k=>/death|dth/.test(k)):v.clips.find(k=>/hit/.test(k)),false);if(hit.dead){v.ring.visible=false;v.label.hidden=true;}}}updateHud();}
 if(f>=1){if(m){m.group.position.copy(m.base);m.play(m.idle);}for(const v of units.values())if(v.unit?.hp>0)v.play(v.idle);action=null;nextTurn();}
}
function finish(){mode='result';busy=false;action=null;const win=battle.result==='victory';if(win){progress[battle.mission]=Math.max(progress[battle.mission]||0,battle.stars());try{localStorage.setItem('swgoh-opening-v1',JSON.stringify(progress));}catch{}}$('#overlay').hidden=false;$('#resulttag').textContent=`MISSION 0${battle.mission+1}`;$('#resulttitle').textContent=win?'Victory':'Defeat';$('#stars').textContent=win?'★'.repeat(battle.stars())+'☆'.repeat(3-battle.stars()):'';$('#resulttext').textContent=win?(battle.mission===2?'All three opening missions cleared. The holotable is yours.':'Mission complete. Your progress is saved on this browser.'):'The Separatists held their ground. Try your special abilities and Ahsoka’s team heal.';$('#continue').textContent=win&&battle.mission<2?'Next mission':'Mission selection';$('#retry').hidden=false;$('#continue').className='primary';}
function togglePause(){if(mode==='result')return;if(mode==='menu')return;paused=!paused;mode=paused?'pause':'battle';$('#overlay').hidden=!paused;if(paused){$('#resulttag').textContent='HOLOTABLE PAUSED';$('#resulttitle').textContent='Take a breath.';$('#stars').textContent='';$('#resulttext').textContent='The battle will wait for you.';$('#continue').textContent='Resume';$('#retry').hidden=false;$('#continue').className='primary';}updateHud();}
function advance(){if(mode==='menu')$('#account').click();else if(mode==='pause')togglePause();else if(mode==='result'){const i=battle.mission;if(battle.result==='victory'&&i<2)startMission(i+1);else showMenu();}else perform(false);}
$('#basic').onclick=()=>{resumeAudio();perform(false);};$('#special').onclick=()=>{resumeAudio();perform(true);};$('#home').onclick=e=>{e.preventDefault();$('#account').click();};$('#cantina-account').onclick=()=>$('#account').click();$('#cantina-camera-reset').onclick=resetCamera;$('#back').onclick=showMenu;$('#continue').onclick=advance;$('#retry').onclick=()=>startMission(battle.mission);$('#pause').onclick=togglePause;$('#auto').onclick=()=>{auto=!auto;if(auto)timeline=.4;updateHud();};$('#speed').onclick=()=>{speed=speed===1?2:1;updateHud();};$('#sound').onclick=async event=>{setSoundEnabled(!syncSoundPreference().enabled);if(sound){await unlockNativeEffects(event);ac=nativeEffectsContext()||ac;}};$('#fullscreen').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen?.();else document.documentElement.requestFullscreen?.();};
addEventListener('keydown',e=>{if(document.querySelector('dialog[open]')||manualBattleActive||mode==='menu'&&sceneViews?.getSelection().view!=='cantina')return;if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' ','Enter','Escape','1','2','q','Q'].includes(e.key))e.preventDefault();if(e.repeat)return;resumeAudio();if(e.key==='ArrowLeft'||e.key==='ArrowUp')choose(-1);else if(e.key==='ArrowRight'||e.key==='ArrowDown')choose(1);else if(['Enter',' ','1'].includes(e.key))advance();else if(e.key==='2')perform(true);else if(e.key==='Escape')togglePause();else if(e.key.toLowerCase()==='q'){auto=!auto;timeline=.4;updateHud();}});
const previousButtons=new Map();let axisHeld=false;
function gamepad(){if(document.querySelector('dialog[open]')||manualBattleActive)return;const p=Array.from(navigator.getGamepads?.()||[]).find(Boolean);if(!p){if($('#pad').textContent!=='Keyboard / mouse')$('#pad').textContent='Keyboard / mouse';previousButtons.clear();return;}$('#pad').textContent=p.id.replace(/\(.*$/,'').slice(0,32);const down=i=>p.buttons[i]?.pressed;const edge=i=>down(i)&&!previousButtons.get(i);
 if(edge(0)){resumeAudio();advance();}if(edge(2)){resumeAudio();perform(true);}if(edge(3)&&battle&&mode==='battle'){auto=!auto;timeline=.4;updateHud();}if(edge(9)||edge(1)&&mode==='pause')togglePause();if(edge(4)||edge(14)||edge(12))choose(-1);if(edge(5)||edge(15)||edge(13))choose(1);const ax=Math.abs(p.axes[0]||0)>.55?p.axes[0]:p.axes[1]||0;if(Math.abs(ax)>.55&&!axisHeld)choose(ax>0?1:-1);axisHeld=Math.abs(ax)>.55;p.buttons.forEach((b,i)=>previousButtons.set(i,b.pressed));}
function render(now){requestAnimationFrame(render);sceneViews?.interactionFrame(now);const modal=Boolean(document.querySelector('dialog[open]'))||manualBattleActive;if(document.hidden||modal){cantinaEventTables?.frame(now);sceneViews?.pause();last=now;lastMenuFrame=0;lastMenuRendered=0;wanderFrame=0;graphicsFrameMean=0;graphicsSamples=0;return;}if(mode==='menu'&&sceneViews?.renderCantinaBattle?.(now)){last=now;wanderFrame=0;return;}if(mode==='menu'&&sceneViews?.isRoster()){sceneViews.pause();last=now;wanderFrame=0;return;}if(mode==='menu'){
 const target=menuInterval(cameraDragging||now<cameraActiveUntil,displayControls.mode),clock=advanceMenuClock(now,lastMenuFrame,target);if(clock===null)return;
 const gap=lastMenuRendered?now-lastMenuRendered:target;lastMenuFrame=clock;lastMenuRendered=now;graphicsFrameMean=graphicsFrameMean?graphicsFrameMean*.9+gap*.1:gap;graphicsSamples++;
 if(graphicsSamples>30&&now-graphicsLastScale>2000){const ratio=nextPixelRatio(renderer.getPixelRatio(),maxPixelRatio,graphicsFrameMean,target,displayControls.mode);if(ratio!==renderer.getPixelRatio())renderer.setPixelRatio(ratio);graphicsLastScale=now;displayControls.update(graphicsFrameMean);}
 const visibleScene=sceneViews?.getScene()||scene;if(textureFilteringDirty||textureFilteringScene!==visibleScene.uuid){applyCantinaTextureFiltering(visibleScene,renderer,displayControls.mode);textureFilteringDirty=false;textureFilteringScene=visibleScene.uuid;}
 if(sceneViews&&!sceneViews.isClassic()){const rendered=sceneViews.frame(now);layoutCantinaCaptions(now,rendered===true&&sceneViews.getSelection().view==='cantina');cantinaEventTables?.frame(now);last=now;wanderFrame=0;return;}
 sceneViews?.frameClassic(now);if(cantinaWander){const step=wanderFrame?Math.min(.1,(now-wanderFrame)/1000):0;sampleCantinaGathering(step);cantinaWander.update(step);for(const state of cantinaWander.getStates()){const stand=wanderingActors.get(state.key)?.stand;if(stand){stand.position.x=state.x;stand.position.z=state.z;stand.rotation.y=state.yaw;stand.userData.phase=state.phase;stand.updateMatrix();stand.updateMatrixWorld(true);}}}wanderFrame=now;
 restoreCantinaGaze();nativePatronFrustum.setFromProjectionMatrix(nativePatronProjection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));for(const idle of nativePatronIdles)if(nativePatronFrustum.intersectsSphere(idle.bounds))idle.sample(now/1000);for(const idle of cantinaIdles)idle.sample(now/1000);applyCantinaGaze();cantinaEffects?.sample(now/1000);
 }const dt=Math.min(.05,(now-last)/1000);last=now;
 if(renderer.shadowMap.enabled!==(mode==='battle')){renderer.shadowMap.enabled=mode==='battle';sun.castShadow=mode==='battle';}gamepad();const scale=paused?0:dt*(mode==='battle'?speed:1);
 if(mode==='battle'&&!paused&&!modal){if(action)tickAction(scale);else if(battle?.actor&&(battle.actor.side==='enemy'||auto)){timeline-=scale;if(timeline<=0)perform(battle.actor.cooldown===0&&battle.turn%3===0);}}
 for(const m of units.values()){m.sample(scale);if(m.unit){m.label.hidden=m.unit.hp<=0;const p=m.group.position.clone().add(new THREE.Vector3(0,m.kind==='droideka'?1.7:2.25,0)).project(camera);m.label.style.left=((p.x*.5+.5)*innerWidth)+'px';m.label.style.top=((-p.y*.5+.5)*innerHeight)+'px';}}
 if(mode==='menu')layoutCantinaCaptions(now);
 if(mode==='menu')cantinaEventTables?.frame(now);
 const base=cameraBase(),target=base.target.add(new THREE.Vector3(cameraView.panX,0,cameraView.panZ));base.spherical.theta+=cameraView.theta;base.spherical.phi=THREE.MathUtils.clamp(base.spherical.phi+cameraView.phi,.2,Math.PI-.2);base.spherical.radius=THREE.MathUtils.clamp(base.spherical.radius*cameraView.zoom,5,42);const desired=target.clone().add(new THREE.Vector3().setFromSpherical(base.spherical));camera.position.lerp(desired,Math.min(1,dt*(cameraDragging?18:3)));camera.lookAt(target);if(shake>0){shake-=dt;camera.position.x+=(Math.random()-.5)*shake;}renderer.render(scene,camera);
}
addEventListener('resize',()=>{maxPixelRatio=menuPixelRatio(innerWidth,innerHeight,devicePixelRatio,displayControls.mode);renderer.setPixelRatio(maxPixelRatio);graphicsFrameMean=0;graphicsSamples=0;renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.fov=innerWidth<750?70:43;camera.updateProjectionMatrix();});
async function prepareClassicCantina(){
 if(classicPreparation)return classicPreparation;
 classicPreparation=(async()=>{
 const room=await gltfLoader.loadAsync(cantinaUrl);cantinaRoot.add(room.scene);room.scene.traverse(node=>{if(node.isMesh){node.castShadow=false;node.receiveShadow=false;node.frustumCulled=true;}});cantinaRoot.scale.setScalar(.72);cantinaRoot.updateMatrixWorld(true);const bounds=new THREE.Box3().setFromObject(cantinaRoot),center=bounds.getCenter(new THREE.Vector3()),size=bounds.getSize(new THREE.Vector3());cantinaRoot.position.set(-center.x,-bounds.min.y,-center.z);cantinaRoot.updateMatrixWorld(true);let floorY=Infinity;room.scene.traverse(node=>{if(node.isMesh&&node.name.toLowerCase().includes('cantina_floor_mesh')){const floor=new THREE.Box3().setFromObject(node);if(!floor.isEmpty())floorY=Math.min(floorY,floor.max.y);}});avatarRoot.position.y=Number.isFinite(floorY)?floorY:0;avatarRoot.updateMatrix();avatarRoot.matrixAutoUpdate=false;avatarRoot.updateMatrixWorld(true);cantinaObstacles=[];room.scene.traverse(node=>{if(!node.isMesh||!furnitureCollider(node.name))return;const box=new THREE.Box3().setFromObject(node);if(box.max.y<avatarRoot.position.y+.12||box.min.y>avatarRoot.position.y+2.35)return;cantinaObstacles.push({minX:box.min.x,maxX:box.max.x,minZ:box.min.z,maxZ:box.max.z,name:node.name});});const boardMeshes=[];room.scene.traverse(node=>{if(node.isMesh&&['holotable_base_low_mesh','holotable_surface_low_mesh'].includes(node.name))boardMeshes.push({name:node.name,bounds:new THREE.Box3().setFromObject(node)});});cantinaHoloboard=deriveCantinaHoloboard(boardMeshes);cantinaEffects=await prepareCantinaRender(room,scene);cantinaRoot.updateMatrix();cantinaRoot.matrixAutoUpdate=false;cantinaRoot.updateMatrixWorld(true);
 const nativeSun=cantinaEffects.nativeLights.find(light=>light.type===1);if(nativeSun){sun.color.fromArray(nativeSun.color);sun.intensity=nativeSun.intensity;sun.position.fromArray(nativeSun.position).applyMatrix4(cantinaRoot.matrixWorld);sun.target.position.copy(sun.position).add(new THREE.Vector3().fromArray(nativeSun.direction).transformDirection(cantinaRoot.matrixWorld));scene.add(sun.target);}
 await loadNativePatrons();
 const triangles=[],v=new THREE.Vector3();room.scene.traverse(node=>{if(!node.isMesh||!node.name.toLowerCase().includes('cantina_floor_mesh'))return;const position=node.geometry.attributes.position,index=node.geometry.index;for(let i=0;i<(index?.count||position.count);i+=3){const triangle=[];for(let j=0;j<3;j++){v.fromBufferAttribute(position,index?index.getX(i+j):i+j).applyMatrix4(node.matrixWorld);triangle.push(v.toArray());}triangles.push(triangle);}});
 const floor=createCantinaFloor(triangles);cantinaNavigation=createCantinaNavigation({floorRegions:[CANTINA_FLOOR_COVERAGE],obstacles:cantinaObstacles,floorContains:(point,radius)=>cantinaCenterAllowed(point)&&floor.contains(point,radius)});cantinaNavigation.floor=floor;cantinaNavigation.floorTriangles=triangles.filter(t=>t.every(p=>Math.abs(p[1]-floor.floorY)<.08)).map(t=>t.map(([x,,z])=>({x,z})));
 cantinaReady=true;const bartender=cantinaRoot.children.find(node=>node.name==='unit.char_bartender_pre');if(bartender){bartender.getWorldPosition(cantinaFocus);cantinaFocus.add(new THREE.Vector3(0,1.6,-3.8));}else cantinaFocus.set(-3,2.4,2);cantinaSpan=Math.min(50,Math.max(size.x,size.z));cantinaDepth=size.z;camera.fov=innerWidth<750?70:43;camera.updateProjectionMatrix();
 const initialView=cameraBase();camera.position.copy(initialView.target).add(new THREE.Vector3().setFromSpherical(initialView.spherical));camera.lookAt(initialView.target);
 })();return classicPreparation;
}
function presentStartup(){
 if(startupPresented)return;startupPresented=true;displayControls.compact();showMenu();const view=sceneViews.getSelection().view;resourceHud.setVisible(view==='cantina');$('#menu').inert=view!=='cantina';$('#loading').hidden=true;last=performance.now();requestAnimationFrame(render);
}
async function init(){try{
 avatarModelKeys=new Set(avatarManifest.models||[]);$('#loadstatus').textContent='Loading your selected view…';
sceneViews=await createCompanionSceneViews({renderer,canvas,controlHost:document.querySelector('.topactions'),initialAccounts:cantinaRoster,initialStatus:latestSceneStatus,prepareClassic:prepareClassicSelection,getClassicContext:classicConfirmedContext,nativeEffectsContext,nativeEffectsEnabled:()=>nativeEffectsEnabled()&&nativeEffectsVolume()>0,nativeEffectsVolume,nativeEffectsUnlock:unlockNativeEffects,isModal:()=>Boolean(document.querySelector('dialog[open]'))||manualBattleActive,onActorsChanged:({variant,actors})=>{if(sceneViews)renderConfirmedCantinaLabels(variant,actors);},whenClassicSettled:whenClassicActorsSettled,disposeClassic:disposeClassicActors,prepareNativeMotion:loadPatronMotion,onActiveChange:({view,variant})=>{resourceHud.setVisible(view==='cantina');$('#menu').inert=view!=='cantina';cantinaLabelLayout={};wanderFrame=0;cameraActiveUntil=performance.now()+2500;if(view==='cantina'&&variant==='classic')activateCantinaLabels('classic');void renderCantinaRoster(cantinaRoster);window.dispatchEvent(new Event('swgoh:cantina-mode'));if(sceneViews)presentStartup();}});sceneViews.setAccounts(cantinaRoster);if(latestSceneStatus)sceneViews.observeStatus(latestSceneStatus);
 cantinaEventTables=mountCantinaEventTables({THREE,canvas,getScene:()=>sceneViews.getScene()||scene,getCamera:()=>sceneViews.getCamera()||camera,getSelection:()=>sceneViews.getSelection(),isVisible:()=>mode==='menu'&&!manualBattleActive&&sceneViews.getSelection().ready&&!document.querySelector('dialog[open]'),buttonHost:document.querySelector('.cantina-actions')});
 if(latestSceneStatus?.status)cantinaEventTables.observe(latestSceneStatus.status);
 updateSoundEnabled(); // Private preference restoration completed inside scene setup.
 await sceneViews.ready;renderCantinaRoster(cantinaRoster);presentStartup();
 }catch(e){console.error(e);$('#loadstatus').textContent=`Unable to load the selected view: ${e.message}. Choose another view or reload.`;$('#loading .spinner').hidden=true;}}

window.__game={get battle(){return battle;},get mode(){return mode;},get units(){return units;},get renderer(){return renderer;},get camera(){return sceneViews?.getCamera()||camera;},get scene(){return sceneViews?.getScene()||scene;},get scenes(){return sceneViews?.getState()||null;},get sceneControls(){return sceneViews?.controls||null;},get sceneViews(){return sceneViews;},get cantinaRoster(){return cantinaRoster;},get cantinaBuildState(){return {building:Boolean(cantinaBuildingKey)||classicActorLoading,ready:cantinaReady,accounts:cantinaRoster.length,actorCount:avatarRoot.children.length,cachedLabelRecords:classicLabels.length+classicExtraLabels.length+modernLabels.length+modernExtraLabels.length,disposed:classicActorsDisposed};},get cantinaPlacements(){return avatarRoot.children.map(stand=>({...stand.userData,position:stand.position.toArray()}));},get cantinaModelDiagnostics(){return avatarRoot.children.map(stand=>{const key=stand.userData.allyCode+':'+stand.userData.actorId,actor=wanderingActors.get(key),head=cantinaHead(stand);return {...stand.userData,position:stand.getWorldPosition(new THREE.Vector3()).toArray(),outerWorldScale:stand.getWorldScale(new THREE.Vector3()).toArray(),headWorld:head?.getWorldPosition(new THREE.Vector3()).toArray()||null,motionActive:actor?.motion.currentClip||cantinaWander?.getStates().find(s=>s.key===key)?.clip||actor?.motion.name||stand.userData.motionActive||null,motionState:actor?.motion.motionState||null};});},get cantinaNativeActions(){return nativePatronIdles.map(idle=>({actor:idle.actorName,clip:idle.currentClip}));},get cantinaObstacles(){return cantinaObstacles;},get cantinaHoloboard(){return cantinaHoloboard;},get cantinaGathering(){return cantinaGatheringCommands;},get cantinaCrowdDiagnostics(){return {reducedMotion:matchMedia('(prefers-reduced-motion: reduce)').matches,modal:document.querySelector('#accountdialog').open,planner:cantinaWander?.getDiagnostics()||null};},get cantinaWander(){return cantinaWander?.getStates().map(({key,x,z,yaw,phase,clip,externalControlled})=>({key,x,z,yaw,phase,clip,externalControlled}))||[];},get rosterPreview(){const state=rosterModelViewer?.getState();return state?.shown?state:null;},get nativeRosterInspector(){return rosterModelViewer;},get graphics(){return {pixelRatio:renderer.getPixelRatio(),drawCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,frameMeanMs:graphicsFrameMean,staticBatches:cantinaEffects?.batches,lightmappedMeshes:cantinaEffects?.lightmappedMeshes,nativePatrons:nativePatronIdles.length};},startMission,perform,advance,choose,showMenu,get progress(){return progress;}};
init();

syncSoundPreference();initNativeSounds();mountQuestToastAudio({getContext:nativeEffectsContext,enabled:nativeEffectsEnabled,volume:nativeEffectsVolume});void initCantinaAudio({isActive:()=>mode==='menu'&&!manualBattleActive&&!sceneViews?.isRoster()});
mountCantinaManualBattles({buttonHost:document.querySelector('.cantina-actions'),onActiveChange:value=>{manualBattleActive=value;window.dispatchEvent(new Event('swgoh:cantina-mode'));}});


