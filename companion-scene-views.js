import {createRosterNativeWeaponsRuntime} from './roster-room/native-weapons-runtime.js';
import {sceneViewport} from './scene-viewport.js';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {createModernCantinaRoom} from './modern-cantina-cached-room.js';
import {loadEngineInputCatalogue,createModernEngineInputs,RUNTIME_COMMIT} from './assets/cantina-modern-engine-globals/inputs.mjs';
import {createSceneViewControls} from './scene-view-controls.js';
import {createRosterRoom} from './roster-room/index.js';
import {createRosterRoomSourceProvider} from './roster-room-source-provider.js';
import {createRosterRoomFeed} from './roster-room-feed.js';
import {createModernPlacementEvidence,fitModernOverview} from './modern-cantina-placement.js';
import {prepareModernMandalorian} from './modern-cantina-motion.js';
import {createModernSourceWander} from './modern-source-wander.js';
import {attachModernNativeNpcPlayback} from './assets/cantina-modern-npc-playback/playback.mjs';
import {loadModernHomeCatalogue,resolveModernHomeState} from './assets/cantina-modern-home-state/home-state.mjs';
import {createCantinaSocialActorProvider} from './cantina-social-actor-provider.js';
import {createOwnedSocialRuntime,selectOwnedStandingPair,confirmedSocialOwnership} from './cantina-owned-social-runtime.js';
import {accountActorIdentity} from './cantina-identity.js';
import {selectWanderingPatrons} from './cantina-roster-patrons.js';
import catalogue from './assets/roster/catalogue.json';
import bindings from './assets/cantina/roster-models.json';
import {privacyEnabled,setPrivacyMode} from './privacy-mode.js';
import {restorePrivateBrowserPreferences} from './private-browser-preferences.js';
import {createScenePreferenceClient} from './scene-preference-client.js';
import './scene-view-controls.css';
import './companion-scene-views.css';

const aborted=()=>new DOMException('Scene preparation cancelled','AbortError');
const keyFor=entry=>entry.account.allyCode+':'+entry.id;
const check=signal=>{if(signal?.aborted)throw aborted();};
function entriesFor(accounts){
 const representatives=accounts.map(account=>({...accountActorIdentity(account,bindings),account})),excluded=new Map(representatives.map(e=>[e.account.allyCode,new Set(e.definition?[e.definition]:[])])),used=new Set(representatives.map(e=>e.modelKey));
 return [...representatives,...selectWanderingPatrons(accounts,{excludeByAccount:excluded,usedModels:used})];
}

/** Actual renderer/view owner. Static assets and the existing status events are
 * its only inputs. Classic remains mounted and paused while another view runs. */
export async function createCompanionSceneViews({renderer,canvas,controlHost,initialAccounts=[],initialStatus=null,savePreference,prepareNativeMotion,onActiveChange=()=>{},resolveAsset=p=>new URL(p,document.baseURI).href}={}){
 if(!renderer?.render||!canvas||!controlHost?.ownerDocument)throw TypeError('Existing renderer, canvas and left control host required');
 await restorePrivateBrowserPreferences();
 const document=controlHost.ownerDocument,outer=document.createElement('section'),host=document.createElement('div'),note=document.createElement('aside'),rosterNotice=document.createElement('p');
 outer.className='companion-roster-room';outer.hidden=true;outer.setAttribute('aria-label','Confirmed character Roster Room');host.style.height='100%';rosterNotice.className='companion-roster-message';rosterNotice.hidden=true;rosterNotice.setAttribute('role','status');outer.append(host,rosterNotice);document.body.append(outer);
 note.className='companion-scene-note';note.hidden=true;note.setAttribute('role','status');document.body.append(note);
 const controlsHost=document.createElement('div');controlsHost.className='companion-scene-controls';controlHost.append(controlsHost);
 let dead=false,active={view:'cantina',variant:'classic'},accounts=initialAccounts,modern=null,roster=null,providerPromise=null,provider=null,rosterProviderPromise=null,rosterProvider=null,rosterWeapons=null,socialProviderPromise=null,socialProvider=null,publishedCharacterSource=null,rosterInput=null,lastClock=null,elapsed=0,preparationError=null,rosterMissingReason=null;
 const lifetime=new AbortController();let modernGeneration=0;
 const preferences=createScenePreferenceClient({initialStatus:initialStatus?.status});
 function getProvider(){
  if(!providerPromise){providerPromise=(async()=>{const baseURL=new URL('character-models/manifest.json',document.baseURI),response=await fetch(baseURL,{signal:lifetime.signal});if(!response.ok)throw Error('Native character catalogue unavailable');const manifest=await response.json();publishedCharacterSource={baseURL,manifest};check(lifetime.signal);provider=await createRosterRoomSourceProvider({catalogue,bindings,manifest,baseURL,evidenceBaseURL:new URL('assets/roster-room-source-evidence/',document.baseURI),maxTemplates:8,maxTextureSize:256});if(dead){provider.destroy();throw aborted();}return provider;})().catch(error=>{providerPromise=null;throw error;});}
  return providerPromise;
 }
 async function getAnimatedRosterProvider(){
  if(!rosterProviderPromise)rosterProviderPromise=(async()=>{await getProvider();check(lifetime.signal);rosterProvider=await createRosterRoomSourceProvider({...publishedCharacterSource,catalogue,bindings,evidenceBaseURL:new URL('assets/roster-room-source-evidence/',document.baseURI),animateNativeIdles:true,maxTemplates:8,maxTextureSize:256});if(dead){rosterProvider.destroy();throw aborted();}return rosterProvider;})().catch(error=>{rosterProviderPromise=null;throw error;});
  return rosterProviderPromise;
 }
 async function getSocialProvider(){if(!socialProviderPromise)socialProviderPromise=(async()=>{await getProvider();check(lifetime.signal);socialProvider=await createCantinaSocialActorProvider({...publishedCharacterSource,maxActors:2,fetcher:(url,options={})=>fetch(url,{...options,signal:options.signal||lifetime.signal})});if(dead){socialProvider.dispose();throw aborted();}return socialProvider;})().catch(error=>{socialProviderPromise=null;throw error;});return socialProviderPromise;}
 function destroyModern(value){if(!value)return;value.actorController?.abort();value.social?.dispose();value.wander?.dispose();for(const row of value.actors.values())row.lease?.release();value.actors.clear();value.orbit.dispose();value.npcPlayback?.dispose();value.room.dispose();value.scene.clear();}
 function currentBodyKey(){return JSON.stringify(entriesFor(accounts).map(e=>[e.account.allyCode,e.id,e.definition,e.modelKey,confirmedSocialOwnership(e,feed.getInput(),catalogue)?.instanceId||null]));}
 async function updateModernActors(value){
  const bodyKey=currentBodyKey();if(value.bodyKey===bodyKey)return;value.bodyKey=bodyKey;value.actorController?.abort();const controller=new AbortController(),generation=++modernGeneration;value.actorController=controller;
  value.actorInput={accounts:accounts.length,generation,expected:null,stop:null};
  value.social?.dispose();value.social=null;value.wander?.dispose();value.wander=null;for(const row of value.actors.values())row.lease?.release();value.actors.clear();value.actorRoot.clear();value.placement.reset();value.pending=[];
  value.actorError=null;const expected=entriesFor(accounts).sort((a,b)=>Number(b.modelKey==='mandalorian')-Number(a.modelKey==='mandalorian')),source=await getProvider();value.actorInput.expected=expected.length;
  let socialPrepared=false;for(let index=0;index<expected.length;index++){
   value.actorInput.index=index;value.actorInput.stage='before-prepare';
   if(dead||controller.signal.aborted||modern!==value||generation!==modernGeneration){value.actorInput.stop={dead,aborted:controller.signal.aborted,wrongRoom:modern!==value,generation,currentGeneration:modernGeneration};return;}
   const entry=expected[index];let dynamic=null;
   if(!socialPrepared&&entry.modelKey!=='mandalorian'){socialPrepared=true;if(selectOwnedStandingPair(expected,feed.getInput(),catalogue).length===2){const owner=await getSocialProvider();check(controller.signal);if(modern!==value||generation!==modernGeneration)return;value.social=await createOwnedSocialRuntime({provider:owner,entries:expected,input:()=>feed.getInput(),catalogue,placement:value.placement,actorRoot:value.actorRoot,camera:value.camera,generation,isCurrent:g=>!dead&&modern===value&&g===modernGeneration,signal:controller.signal,onReleased:(keys,reason)=>{for(const key of keys)if(value.actors.get(key)?.socialActor)value.actors.delete(key);if(!['dispose','scene-abort'].includes(reason)&&modern===value&&generation===modernGeneration)value.bodyKey=null;}});for(const row of value.social.rows)value.actors.set(keyFor(row.entry),row);if(!value.social.ready)value.socialUnavailable=value.social.reason;}}
   if(value.actors.has(keyFor(entry)))continue;
   if(entry.modelKey==='mandalorian'&&typeof prepareNativeMotion==='function'){
    const record=source.coverage().find(r=>r.definition===entry.definition);if(record)try{dynamic=await prepareModernMandalorian({entry,prepareNativeMotion,sourceReceipt:source.sourceReceipt({...record,definition:entry.definition}),roomMatrix:value.room.root.matrixWorld.toArray()});}catch(error){value.pending.push({key:keyFor(entry),definition:entry.definition,reason:String(error.message).slice(0,160)});}
   }
   const lease=dynamic|| (entry.definition?await source.acquire({definition:entry.definition},{signal:controller.signal,generation}):{pending:true,reason:'exact-selected-character-identity-unavailable'});
   value.actorInput.stage='after-acquire';if(dead||controller.signal.aborted||modern!==value||generation!==modernGeneration){value.actorInput.stop={stage:'after-acquire',dead,aborted:controller.signal.aborted,wrongRoom:modern!==value,generation,currentGeneration:modernGeneration};lease?.release?.();return;}
   let model=dynamic|| (lease?.exact===true&&lease.definition===entry.definition&&lease.sourceValidated&&lease.pose?.baked&&lease.scaleContract?.definition===entry.definition?lease:null);
   if(!model&&lease?.release)lease.release();
   const contract=dynamic?.contract||model?.scaleContract,radius=dynamic?.radius||(model?contract.toWorldLength(model.radius):.28),height=dynamic?.height||(model?contract.toWorldLength(new THREE.Box3().setFromObject(model.object).max.y-model.anatomy.soleY):.5);let spot=dynamic?value.placement.choose({radius,height,index,travel:true,footprint:dynamic.footprint}):null;const travelling=Boolean(spot);if(!spot)spot=value.placement.choose({radius,height,index,footprint:dynamic?.footprint});
   value.actorInput.stage='after-placement';if(!spot){model?.release();value.pending.push({key:keyFor(entry),definition:entry.definition,reason:'no-clear-source-floor-placement'});continue;}
   const stand=new THREE.Group();let head=new THREE.Object3D(),motion=null,motionBinding=null;stand.name='modern-account:'+keyFor(entry);stand.position.set(spot.x,spot.y-(model&&!dynamic?model.anatomy.soleY*contract.outerScale:0),spot.z);stand.rotation.y=spot.yaw+(dynamic?0:model?.facing.yaw||0);value.actorRoot.add(stand);
   if(dynamic){try{motionBinding=await dynamic.mount(stand,index,spot.y);}catch(error){dynamic.release();stand.removeFromParent();value.pending.push({key:keyFor(entry),definition:entry.definition,reason:'exact-native-motion-bind-failed: '+String(error.message).slice(0,120)});continue;}if(dead||controller.signal.aborted||modern!==value||generation!==modernGeneration){dynamic.release();stand.removeFromParent();return;}head=motionBinding.head;motion=motionBinding.motion;}
   else if(model){stand.scale.setScalar(contract.outerScale);stand.add(model.object);head.position.fromArray(model.anatomy.headAnchor);}
   else{head.position.y=.65;value.pending.push({key:keyFor(entry),definition:entry.definition,reason:lease?.reason||'exact-native-standing-pose-unavailable'});}
   if(!dynamic)stand.add(head);stand.userData={allyCode:entry.account.allyCode,actorId:entry.id,definition:entry.definition,modelKey:entry.modelKey,modelSha256:model?.modelSha256||null,modelMissing:!model,role:entry.role,nativeScale:contract?.metadata||null,motionSource:dynamic?'original-run-mandalorian':'original-native-static-source-pose',navigationBlocked:travelling?null:'No verified walk or full source clearance at this position',sourceFloor:spot.sourceFloor,sourceFloorY:spot.y,radius,height,footprint:dynamic?.footprint||null,anatomicalSoleLocal:!dynamic&&model?model.anatomy.soleY:null,soleDatumOffset:!dynamic&&model?-model.anatomy.soleY*contract.outerScale:0};
   stand.updateMatrixWorld(true);value.actors.set(keyFor(entry),{anchor:stand,head,lease:model,entry,spot,motion,motionBinding,travelling});
  }
  if(modern===value&&generation===modernGeneration&&!controller.signal.aborted){
   const movers=[...value.actors.values()].filter(a=>a.motion);
   if(movers.length){const targets=[];for(let i=1;i<=1024;i++)targets.push({x:-9+15.5*((i*.618033988749895)%1),z:-10.5+23*((i*.414213562373095)%1)});const passive=[...value.actors.values()].filter(a=>!a.motion).map(a=>({x:a.spot.x,z:a.spot.z,radius:a.spot.radius,footprint:a.spot.footprint,yaw:a.spot.yaw,presentationScale:a.anchor.scale.y}));
    value.wander=createModernSourceWander({sourceClear:value.placement.sourceSweepClear,passive,targets,maxMoving:2,onTransition:(state,change)=>value.actors.get(state.key)?.motion.play(change.to,change.duration),actors:movers.map(a=>({id:a.entry.id,accountId:a.entry.account.allyCode,modelKey:a.entry.modelKey,role:a.entry.role,confirmedRoster:true,sourceValidated:true,x:a.spot.x,y:a.spot.y,z:a.spot.z,yaw:a.anchor.rotation.y,radius:a.spot.radius,footprint:a.lease.footprint,height:a.spot.height,sourceFloor:a.spot.sourceFloor,routeTargets:a.spot.routeTarget?[a.spot.routeTarget]:[],presentationScale:a.anchor.scale.y,canTurn:()=>a.motion.motionState.active==='idle'&&!a.motion.motionState.pending,canAdvance:()=>a.motion.canAdvance,idleClip:a.motionBinding.idleClip,walkClip:a.travelling?a.motionBinding.walkClip:null,speed:a.lease.contract.toWorldSpeed(.7)}))});}
   note.textContent=`Modern${value.pending.length?' · '+value.pending.length+' models pending':''}`;note.title='Conditional source constructor-entry camera and scene-resource fog; authored collision-safe main-floor routes. No live camera stack, native NavMesh, arrival marker or controller/social parity. Some shaders/effects and final output transfer remain unverified.';}
 }
 function scheduleActors(value){if(value.bodyKey===currentBodyKey())return value.actorWork;value.loadingActors=true;const work=updateModernActors(value);value.actorWork=work;work.catch(error=>{value.actorError={name:error?.name||'Error',message:String(error?.message||'Native actor preparation failed').slice(0,220)};if(modern===value)note.textContent='Modern room active · account models unavailable';}).finally(()=>{if(value.actorWork===work)value.loadingActors=false;});return work;}
 function resetModernOverview(value){const bounds=value.placement.overviewBounds.clone();for(const row of value.actors.values())if(row.lease)bounds.union(new THREE.Box3().setFromObject(row.anchor));const {width,height}=sceneViewport(canvas,renderer),left=width>1050?264:width>680?234:0;value.camera.aspect=width/height;value.camera.setViewOffset(width,height,-left/2,0,width,height);const target=fitModernOverview(value.camera,bounds,{quaternion:value.overviewQuaternion});value.orbit.maxDistance=Math.max(22,value.camera.position.distanceTo(target)*2);value.orbit.target.copy(target);value.orbit.update();value.orbit.saveState();value.overview={bounds:{min:bounds.min.toArray(),max:bounds.max.toArray()},position:value.camera.position.toArray(),quaternion:value.camera.quaternion.toArray(),sourceQuaternion:value.overviewQuaternion.toArray(),target:target.toArray(),view:value.camera.view};value.cameraTouched=false;}
 function resetModernHome(value){const descriptor=value.home.camera;new THREE.Matrix4().fromArray(descriptor.roomLocalMatrix).decompose(value.camera.position,value.camera.quaternion,value.camera.scale);value.camera.fov=descriptor.lens.verticalFieldOfView;value.camera.near=descriptor.lens.near;value.camera.far=descriptor.lens.far;value.camera.aspect=sceneViewport(canvas,renderer).width/sceneViewport(canvas,renderer).height;value.camera.clearViewOffset();value.camera.updateProjectionMatrix();const direction=value.camera.getWorldDirection(new THREE.Vector3());value.orbit.target.copy(value.camera.position).addScaledVector(direction,8);value.orbit.maxDistance=100;value.orbit.update();value.orbit.saveState();value.cameraTouched=false;value.overview=null;}
 async function prepareModern(signal){
  const input=await loadEngineInputCatalogue({resolveAsset,signal}),originalEngine=createModernEngineInputs(input,{runtimeCommit:RUNTIME_COMMIT}),homeCatalogue=await loadModernHomeCatalogue({resolveAsset,signal}),home=resolveModernHomeState(homeCatalogue,{THREE,viewport:sceneViewport(canvas,renderer),state:'constructor-default-entry',cameraStack:{scope:'pinned-rig-only',soloCamera:null,brainOverride:false,timelineOverride:false,priorities:{VCam_ArcMain:50,VCam_CloseUp:10}},sceneContext:{resourceHandleClass:'RC.SceneResourceHandle',requestedSceneName:'scene.home_scene',renderSettingsSceneKey:'main'}}),engine={...originalEngine,nativeGlobals:{...originalEngine.nativeGlobals,...home.nativeGlobals},home:{selection:home.selection,environment:home.environment}};
  const room=await createModernCantinaRoom({THREE,resolveAsset,signal,nativeGlobals:engine.nativeGlobals,holograms:true,getHologramFrame:()=>({width:canvas.width,height:canvas.height,projectionSign:1})});let orbit,npcPlayback;
  try{check(signal);const scene=new THREE.Scene();scene.background=new THREE.Color('#313e55');scene.add(room.root,new THREE.HemisphereLight('#fff3df','#536078',2.3));const light=new THREE.DirectionalLight('#fff3df',2.5);light.position.set(3,7,4);scene.add(light);
   const camera=room.getCameras().find(c=>c.id==='authored')?.camera;if(!camera)throw Error('Original Modern camera unavailable');const direction=camera.getWorldDirection(new THREE.Vector3());orbit=new OrbitControls(camera,canvas);orbit.target.copy(camera.position).addScaledVector(direction,8);orbit.minDistance=2;orbit.maxDistance=22;orbit.minPolarAngle=.25;orbit.maxPolarAngle=Math.PI*.49;orbit.enableDamping=false;orbit.enabled=false;orbit.update();orbit.saveState();
   npcPlayback=await attachModernNativeNpcPlayback({room,THREE,resolveAsset,signal});check(signal);
   const actorRoot=new THREE.Group();scene.add(actorRoot);const value={room,npcPlayback,scene,camera,orbit,actorRoot,actors:new Map(),pending:[],placement:createModernPlacementEvidence(room),engine,home,bodyKey:null,overviewQuaternion:camera.quaternion.clone(),cameraTouched:false};resetModernHome(value);orbit.addEventListener('start',()=>{value.cameraTouched=true;});return value;
  }catch(error){orbit?.dispose();npcPlayback?.dispose();room.dispose();throw error;}
 }
 function ensureRoster(source){if(!rosterWeapons)rosterWeapons=createRosterNativeWeaponsRuntime({THREE,resolveAsset,unitsToWorldForLease:({lease})=>lease.scaleContract.roomScale});if(!roster)roster=createRosterRoom({host,catalogue,nativeWeapons:rosterWeapons,modelProvider:source,privacy:privacyEnabled(),onPrivacyChange:setPrivacyMode,maxConcurrent:2,maxResident:512,maxCache:0,maxLabels:24,retainOnHide:true,onExit:async()=>(await controls.selectView('cantina')).ok===true});return roster;}
 async function activate({view,variant,signal}){
  check(signal);let prepared=null,phase='start';
  try{
   if(view==='cantina'&&variant==='modern'&&!modern){phase='prepare-modern';prepared=await prepareModern(signal);}
   if(view==='roster-room'){phase='prepare-roster';const source=await getAnimatedRosterProvider();check(signal);const input=feed.getInput();if(!input.ready)throw Error('Confirmed account scope unavailable');await ensureRoster(source).show({...input,privacy:privacyEnabled()});check(signal);}
   check(signal);phase='commit-view';const old=modern;
   if(view==='cantina'&&variant==='modern')modern=prepared||modern;
   if(view!=='roster-room')roster?.hide();outer.hidden=view!=='roster-room';canvas.hidden=view==='roster-room';
   active={view,variant};document.body.dataset.sceneView=view;document.body.dataset.cantinaVariant=variant;note.hidden=!(view==='cantina'&&variant==='modern');lastClock=null;
   if(old&&old!==modern)destroyModern(old);if(modern){modern.orbit.enabled=view==='cantina'&&variant==='modern';if(modern.orbit.enabled)void scheduleActors(modern);else modern.social?.pause('view-hidden');}preparationError=null;
   onActiveChange({...active});return {...active};
  }catch(error){preparationError={name:error.name,message:String(error.message),phase,target:{view,variant},previous:{...active}};if(prepared)destroyModern(prepared);if(view==='roster-room'&&active.view!=='roster-room'){roster?.hide();outer.hidden=true;}throw error;}
 }
 const feed=createRosterRoomFeed({onInput(input){rosterInput=input;rosterMissingReason=null;rosterNotice.hidden=true;if(modern){modern.social?.sync();void scheduleActors(modern);}if(active.view==='roster-room')void roster?.show({...input,privacy:privacyEnabled()});},onUnavailable(reason){rosterInput=null;rosterMissingReason=reason;modern?.social?.sync();if(active.view==='roster-room'){roster?.hide({release:true});rosterNotice.hidden=false;rosterNotice.textContent='Waiting for a complete confirmed roster. Choose a saved account or All alts.';rosterNotice.title=reason;}}});if(initialStatus)feed.update(initialStatus);
 const controls=createSceneViewControls({host:controlsHost,initial:active,capabilities:{views:{cantina:'ready','roster-room':'ready'},variants:{classic:'ready',modern:'ready'}},activate,savePreference:savePreference||preferences.savePreference});
 // Global form persistence must not create a second, generated-ID preference.
 for(const select of controls.element.querySelectorAll('select'))select.dataset.persist='false';
 const privacyChange=()=>{if(roster)void roster.update({privacy:privacyEnabled()});};window.addEventListener('swgoh:privacy-mode',privacyChange);
 function frame(now){if(dead||active.view!=='cantina'||active.variant!=='modern'||!modern){lastClock=null;return false;}const step=lastClock===null?0:Math.max(0,Math.min(.1,(now-lastClock)/1000));lastClock=now;elapsed+=step;modern.room.update(elapsed);modern.npcPlayback.update(elapsed);modern.wander?.update(step);for(const state of modern.wander?.getStates()||[]){const a=modern.actors.get(state.key);if(a){a.anchor.position.x=state.x;a.anchor.position.z=state.z;a.anchor.rotation.y=state.yaw;a.anchor.updateMatrixWorld(true);}}for(const a of modern.actors.values())a.motion?.sample(elapsed);modern.social?.update(step,{reducedMotion:matchMedia('(prefers-reduced-motion: reduce)').matches});modern.camera.aspect=sceneViewport(canvas,renderer).width/sceneViewport(canvas,renderer).height;modern.camera.updateProjectionMatrix();modern.orbit.update();renderer.render(modern.scene,modern.camera);return true;}
 return {controls,getState:()=>({...active,preparationError,warmModernCached:Boolean(modern),modern:active.view==='cantina'&&active.variant==='modern'&&modern?{room:modern.room.getDiagnostics(),overview:modern.overview,currentCamera:{position:modern.camera.position.toArray(),quaternion:modern.camera.quaternion.toArray(),target:modern.orbit.target.toArray()},npcPlayback:modern.npcPlayback.getDiagnostics(),engine:modern.engine,social:modern.social?.getState?.()||null,socialUnavailable:modern.socialUnavailable||null,placement:modern.placement.diagnostics(),crowd:modern.wander?.getDiagnostics()||null,actors:[...modern.actors.values()].map(row=>({...row.anchor.userData,uuid:row.anchor.uuid,position:row.anchor.position.toArray(),outerScale:row.anchor.scale.toArray(),head:row.head.getWorldPosition(new THREE.Vector3()).toArray(),motionActive:row.motion?.currentClip||row.lease?.pose?.name||null,motionState:row.motion?.motionState||null})),inputAccounts:accounts.length,actorInput:modern.actorInput||null,loadingActors:Boolean(modern.loadingActors),actorError:modern.actorError||null,pending:modern.pending}:null,roster:roster?.getState()||null,rosterWeapons:rosterWeapons?.diagnostics()||null,rosterProvider:rosterProvider?.diagnostics()||null,rosterMissingReason,provider:provider?.diagnostics()||null,scope:rosterInput?.scope||null}),
  getCamera:()=>active.view==='roster-room'?roster?.camera:active.variant==='modern'?modern?.camera:null,getScene:()=>active.view==='roster-room'?roster?.scene:active.variant==='modern'?modern?.scene:null,
  getModernGeometry:()=>modern?.placement.sourceGeometry()||null,getSocialMeasurements:()=>modern?.social?.measure?.()||[],
  observeStatus(detail){if(dead)return;feed.update(detail);preferences.observeStatus(detail?.status);},
  getAnchor:(account,id)=>modern?.actors.get(String(account)+':'+id)||null,isClassic:()=>active.view==='cantina'&&active.variant==='classic',isRoster:()=>active.view==='roster-room',
  frame,pause(){lastClock=null;modern?.social?.pause();},resetCamera(){if(modern)resetModernHome(modern);},showOverview(){if(modern)resetModernOverview(modern);},
  setAccounts(next){accounts=Array.isArray(next)?next:[];if(modern)void scheduleActors(modern);},
  async whenSettled(){await controls.whenSettled();if(modern)await modern.actorWork;if(roster&&active.view==='roster-room')await roster.whenSettled();return this.getState();},
  destroy(){if(dead)return;dead=true;lifetime.abort();feed.destroy();controls.destroy();preferences.destroy();window.removeEventListener('swgoh:privacy-mode',privacyChange);destroyModern(modern);modern=null;roster?.destroy();rosterWeapons?.dispose();rosterProvider?.destroy();provider?.destroy();socialProvider?.dispose();outer.remove();note.remove();controlsHost.remove();canvas.hidden=false;delete document.body.dataset.sceneView;delete document.body.dataset.cantinaVariant;}};
}
