import {validateFog} from '../cantina-modern-engine-globals/inputs.mjs';
export const BASE_COMMIT='ea0b689364f9008b530dc419dd5b2be094bdd311';
export const CATALOGUE_PATH='assets/cantina-modern-home-state/catalogue.json';
export const CATALOGUE_SHA256='399460e1fe78b6ca948458f4ffdd739cda5b808ef4c020d461796cd2524947e5';
const f=Math.fround,copy=x=>structuredClone(x);
export async function loadModernHomeCatalogue({resolveAsset,fetcher=globalThis.fetch,signal}={}){
 if(typeof resolveAsset!=='function'||typeof fetcher!=='function')throw new TypeError('Inject resolver and fetch-compatible fetcher');
 signal?.throwIfAborted();const r=await fetcher(resolveAsset(CATALOGUE_PATH),{signal,credentials:'same-origin'});
 if(!r.ok)throw new Error('Home catalogue HTTP '+r.status);const bytes=await r.arrayBuffer();signal?.throwIfAborted();
 const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');signal?.throwIfAborted();
 if(hash!==CATALOGUE_SHA256)throw new Error('Home catalogue hash mismatch');return JSON.parse(new TextDecoder().decode(bytes));
}
function guard(c){if(c?.schema!==1||c.baseCommit!==BASE_COMMIT||c.constructorDefaults.HomeBaseEnvironment.literal.value!=='scene.home_scene'||c.constructorDefaults.HomeBaseTableLayout.literal.value!=='prefab.rotation_camera_rig'||c.environmentPolicy.sceneHandleClass!=='RC.SceneResourceHandle')throw new Error('Unsupported source identity; re-audit required');}
function aspect(v){if(!v||![v.width,v.height].every(x=>Number.isFinite(x)&&x>0))throw new TypeError('Positive finite viewport width/height required');return v.width/v.height;}
function records(c){const r=c.rig.records;return {r,byId:new Map(r.map(x=>[x.id,x])),gos:new Map(r.filter(x=>x.type==='GameObject').map(x=>[x.id,x])),trs:r.filter(x=>x.type==='Transform')};}
function cameraDescriptor(c,T,viewport,name,yaw=null){
 if(!T?.Matrix4||!T?.Quaternion)throw new TypeError('Inject the parent THREE namespace');
 const {r,byId,gos,trs}=records(c),arc=r.find(x=>x.script==='EnvironmentArcCameraController');
 const camera=r.find(x=>x.type==='Camera'),vcam=r.find(x=>x.script==='CinemachineVirtualCamera'&&gos.get(x.data.m_GameObject.m_PathID).data.m_Name===name);
 const target=vcam||camera;if(!vcam&&name!=='Main Camera')throw new RangeError('Unknown source camera');
 const tr=trs.find(t=>t.data.m_GameObject.m_PathID===target.data.m_GameObject.m_PathID),rootTr=byId.get(arc.data._rotationRoot.m_PathID);
 let rotation;
 if(yaw!==null){
  const q=rootTr.data.m_LocalRotation,initial=new T.Vector3(0,0,1).applyQuaternion(new T.Quaternion(q.x,q.y,q.z,q.w).normalize());initial.y=0;initial.normalize();
  const forward=initial.applyAxisAngle(new T.Vector3(0,1,0),yaw*Math.PI/180),right=new T.Vector3(0,1,0).cross(forward).normalize(),up=forward.clone().cross(right).normalize();
  rotation=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(right,up,forward));
 }
 function world(t){const d=t.data,p=d.m_LocalPosition,q=d.m_LocalRotation,s=d.m_LocalScale;
  const mat=new T.Matrix4().compose(new T.Vector3(p.x,p.y,p.z),t.id===rootTr.id&&rotation?rotation:new T.Quaternion(q.x,q.y,q.z,q.w),new T.Vector3(s.x,s.y,s.z));
  const parent=byId.get(d.m_Father.m_PathID);return parent?world(parent).multiply(mat):mat;
 }
 const native=world(tr),C=new T.Matrix4().makeScale(1,1,-1),room=C.clone().multiply(native).multiply(C),p=new T.Vector3(),q=new T.Quaternion(),s=new T.Vector3();native.decompose(p,q,s);
 const lens=vcam?vcam.data.m_Lens:{FieldOfView:camera.data['field of view'],NearClipPlane:camera.data['near clip plane'],FarClipPlane:camera.data['far clip plane'],OrthographicSize:camera.data['orthographic size']};
 return {sourceName:name,sourceComponentId:target.id,sourceTransformId:tr.id,coordinateSpace:'Unity source-native authored UI/room frame; parent mounting is additional',
  nativeWorldMatrix:native.toArray(),roomLocalMatrix:room.toArray(),positionNative:p.toArray(),quaternionNative:q.toArray(),forwardNative:new T.Vector3(0,0,1).applyQuaternion(q).normalize().toArray(),
  lookAt:vcam?copy(vcam.data.m_LookAt):null,follow:vcam?copy(vcam.data.m_Follow):null,orbitControlsTarget:null,
  lens:{verticalFieldOfView: lens.FieldOfView,near:lens.NearClipPlane,far:lens.FarClipPlane,aspect:aspect(viewport),orthographic:camera.data.orthographic,dutch:lens.Dutch??0,modeOverride:lens.ModeOverride??null},
  allowHDRAuthored:camera.data.m_HDR,targetTextureAuthored:copy(camera.data.m_TargetTexture),cameraSeek:null,liveVerified:false};
}

/** Authored transform inspection, deliberately does not select a home state/fog. */
export function describeAuthoredHomeCamera(catalogue,{THREE,viewport,name='Main Camera'}={}){
 guard(catalogue);return {...cameraDescriptor(catalogue,THREE,viewport,name),claim:'authored source transform only; no active-home selection'};
}

/** Original float32 RotateCamera endpoint; no smoothing/time/seek is invented. */
export function nativeYawFromScroll(scroll,min=-35,max=35){
 if(!Number.isFinite(scroll)||!Number.isFinite(f(scroll)))throw new TypeError('Finite native scroll required');
 const value=f(f(f(1-f(scroll))*f(min))+f(f(scroll)*f(max)));return Math.max(min,Math.min(max,value));
}

/** Conditional source selection, not attestation of a running client. */
export function resolveModernHomeState(catalogue,{THREE,viewport,state,cameraStack,sceneContext,gameConstants,scrollBarValue}={}){
 guard(catalogue);
 if(!['constructor-default-entry','confirmed-settled-home'].includes(state))throw new RangeError('Unknown/unproved native home state');
 if(cameraStack?.scope!=='pinned-rig-only'||cameraStack.soloCamera!==null||cameraStack.brainOverride!==false||cameraStack.timelineOverride!==false)throw new Error('Unknown camera stack; external/solo/brain/timeline selection requires original parent state');
 if(cameraStack.priorities?.VCam_ArcMain!==50||cameraStack.priorities?.VCam_CloseUp!==10)throw new Error('Unknown/changed native virtual-camera priorities');
 if(sceneContext?.resourceHandleClass!=='RC.SceneResourceHandle'||sceneContext.requestedSceneName!=='scene.home_scene'||sceneContext.renderSettingsSceneKey!=='main')throw new Error('Unknown resource/RenderSettings scope; original parent scene context required');
 const expected={HomeBaseEnvironment:'scene.home_scene',HomeBaseTableLayout:'prefab.rotation_camera_rig'};
 if(state==='confirmed-settled-home'&&(!gameConstants||scrollBarValue===undefined))throw new Error('Confirmed GameConstants and retained HomeBaseView._scrollBarValue required');
 if(gameConstants&&Object.keys(expected).some(k=>gameConstants[k]!==expected[k]))throw new Error('Substituted home environment/rig is unsupported');
 if(state==='constructor-default-entry'&&scrollBarValue!==undefined&&scrollBarValue!==.5)throw new Error('Constructor default scroll is exactly 0.5; use confirmed-settled-home for retained state');
 const scroll=scrollBarValue??catalogue.homeEntry.scrollInitialValue,yaw=nativeYawFromScroll(scroll),{r,gos}=records(catalogue);
 const vcams=r.filter(x=>x.script==='CinemachineVirtualCamera'&&x.data.m_Enabled&&gos.get(x.data.m_GameObject.m_PathID).data.m_IsActive);
 vcams.sort((a,b)=>b.data.m_Priority-a.data.m_Priority);
 if(vcams.length!==2||vcams[0].data.m_Priority!==50||vcams[1].data.m_Priority!==10)throw new Error('Native default priorities changed; runtime activation/tie inputs required');
 const name=gos.get(vcams[0].data.m_GameObject.m_PathID).data.m_Name;
 if(name!=='VCam_ArcMain')throw new Error('Unsupported original camera selection');
 const camera={...cameraDescriptor(catalogue,THREE,viewport,name,yaw),claim:'code-backed conditional source home entry/settled endpoint; not live/current-state proof',targetYaw:yaw,normalizedScroll:scroll};
 const fog=validateFog(catalogue.environmentPolicy.profiles['scene-authored']);
 return {camera,nativeGlobals:{lightmapDecodeMultiplier:5,fog},engineInputSelection:{runtimeCommit:catalogue.runtimeCommit,fogProfile:'scene-authored'},
  environment:{resourceHandleClass:'RC.SceneResourceHandle',sceneName:'scene.home_scene',destinationScene:'main',fogProfile:'scene-authored',
   operation:'SceneUtil.TransferToMainGlobalSettings copies scene fog/ambient into main, then restores caller active scene',componentFogApplied:false,ambientLightSource:copy(catalogue.environmentPolicy.ambientLightSceneAuthored)},
  selection:{state,configurationAuthority:state==='constructor-default-entry'?'original GameConstants constructor defaults':'explicit parent-confirmed values',scope:'pinned rig without external/solo/brain/timeline overrides',liveVerified:false},
  limitations:copy(catalogue.unknowns)};
}

/** Source curve inspection only. Does not claim to execute AutoRotate's coroutine. */
export function sampleAuthoredHomeEase(catalogue,t){
 guard(catalogue);if(!Number.isFinite(t))throw new TypeError('Finite curve parameter required');const k=catalogue.sourceEase.m_Curve;
 if(t<=k[0].time)return k[0].value;if(t>=k.at(-1).time)return k.at(-1).value;
 const i=k.findIndex((v,j)=>j&&v.time>=t),a=k[i-1],b=k[i],span=b.time-a.time,x=(t-a.time)/span;
 if(a.weightedMode||b.weightedMode)throw new Error('Unsupported weighted source ease');
 return (2*x*x*x-3*x*x+1)*a.value+(x*x*x-2*x*x+x)*span*a.outSlope+(-2*x*x*x+3*x*x)*b.value+(x*x*x-x*x)*span*b.inSlope;
}
