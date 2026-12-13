import * as T from 'three';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import {verifySharedWalk,createSharedWalk} from './assets/cantina/shared-humanoid-walk/player.mjs';
import {sha256} from './assets/cantina/mandalorian-locomotion/rig.js';

export const SHARED_MANDALORIAN_MODEL='9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20';
export const SHARED_WALK_SOURCE='original-shared-walk-mandalorian';
const MANIFEST='6516b2b1d9aa2fcfe3c0458dd99ebd968edc4ba5596a0b3ff8e15fd4f8c695cc',AVATAR='be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3';
const owners=new WeakMap(),standOwners=new WeakMap(),check=(ok,why)=>{if(!ok)throw Error(why);},owned=e=>e?.definition==='THEMANDALORIAN'&&e.modelKey==='mandalorian'&&e.account?.rosterConfirmed===true&&e.account.ownedDefinitions?.includes('THEMANDALORIAN');
const aborted=()=>Object.assign(Error('Shared walk preparation aborted/stale'),{name:'AbortError'});
function clonePrepared(template){
 // Borrow child references only while SkeletonUtils traverses; never reparent
 // or edit the template. Avoid JSON-cloning its 7MB nativeAnimation metadata.
 const proxy=new T.Group();proxy.name=template.name;proxy.position.copy(template.position);proxy.quaternion.copy(template.quaternion);proxy.scale.copy(template.scale);proxy.matrix.copy(template.matrix);proxy.matrixAutoUpdate=template.matrixAutoUpdate;proxy.visible=template.visible;
 const {nativeAnimation,...metadata}=template.userData;proxy.userData=metadata;proxy.children=template.children;const model=cloneSkeleton(proxy);proxy.children=[];if(nativeAnimation)model.userData.nativeAnimation=nativeAnimation;return model;
}

/** Inject the SAME static /starwars/ resolver used by the parent asset loader.
 * No fetch is performed unless load() is explicitly called. One cache per
 * owner loader; one actor abort does not cancel another actor's shared load. */
export function createModernSharedWalkAssets({resolveAsset,fetcher,baseURL}={}){
 check(typeof resolveAsset==='function'&&typeof fetcher==='function','Injected static asset resolver/fetcher required');const base=new URL(baseURL);check(['http:','https:'].includes(base.protocol)&&base.pathname.startsWith('/starwars/'),'Same-origin /starwars/ base URL required');
 let promise=null,dead=false,loads=0;const lifetime=new AbortController();
 async function bytes(path){const url=new URL(resolveAsset(path),base);check(url.origin===base.origin&&url.pathname.startsWith('/starwars/')&&!url.username&&!url.password,'Only same-origin private static /starwars/ assets');const response=await fetcher(url.href,{method:'GET',signal:lifetime.signal});check(response.ok,'Shared walk static asset unavailable: '+path);return response.arrayBuffer();}
 return {async load({signal}={}){if(dead||signal?.aborted)throw aborted();if(!promise)promise=(async()=>{loads++;const manifestBytes=await bytes('assets/cantina/shared-humanoid-walk/manifest.json');check(await sha256(manifestBytes)===MANIFEST,'Sealed shared-walk metadata drift');const manifest=JSON.parse(new TextDecoder().decode(manifestBytes)),modelBytes=await bytes(manifest.model.path),clipBytes={};for(const key of ['idle','walk','enter_0','enter_1','enter_2','enter_3','exit'])clipBytes[key]=await bytes(manifest.files[key].path);const receipt=await verifySharedWalk({manifestBytes,modelBytes,clipBytes,definition:'THEMANDALORIAN',avatarSha256:AVATAR});return {manifest,receipt,idleName:JSON.parse(new TextDecoder().decode(clipBytes.idle)).name,walkName:JSON.parse(new TextDecoder().decode(clipBytes.walk)).name};})().catch(e=>{promise=null;throw e;});const result=await promise;if(dead||signal?.aborted)throw aborted();return result;},diagnostics:()=>({loads,cached:!!promise,disposed:dead}),dispose(){if(dead)return;dead=true;lifetime.abort();promise=null;}};
}

/** Same prepared template/confirmed-ownership branch as the parent native-run
 * facade. The run createMotion() is deliberately NEVER called. Normalization,
 * source units and room factor come only from the injected parent contract. */
export async function prepareModernSharedMandalorian({entry,prepareNativeMotion,sourceReceipt,roomMatrix,modernMandalorianContract,assets,acquirePoseLease,reserveClearance,sampleFloor,isCurrent=()=>true,generation,signal}={}){
 if(!owned(entry))return null;
 check(typeof prepareNativeMotion==='function'&&typeof modernMandalorianContract==='function'&&assets?.load,'Existing prepared-template/scale-contract injection required');
 check(typeof acquirePoseLease==='function'&&typeof reserveClearance==='function'&&typeof sampleFloor==='function','Parent exclusive pose lease/full reservation/actual floor hooks required');
 const current=()=>!signal?.aborted&&isCurrent(generation)===true&&owned(entry);if(!current())throw aborted();
 const prepared=await prepareNativeMotion(entry);if(!current())throw aborted();if(!prepared?.template)return null;
 check(prepared.template.userData.loadedModelSha256===SHARED_MANDALORIAN_MODEL,'Exact prepared original 9b skin required; no rebaked/variant substitution');
 const data=await assets.load({signal});if(!current())throw aborted();const contract=modernMandalorianContract(prepared.template,sourceReceipt,roomMatrix);
 check(contract?.metadata?.modelSha256===SHARED_MANDALORIAN_MODEL&&contract.metadata.definition==='THEMANDALORIAN'&&Number.isFinite(contract.outerScale)&&contract.outerScale>0&&typeof contract.toWorldLength==='function','Validated original Modern Mandalorian contract required');
 const model=clonePrepared(prepared.template),supportRoot=new T.Group();supportRoot.name='APP:shared-walk-external-sole-support';supportRoot.add(model);model.userData.nativeScaleContract=contract;
 const m=data.manifest,bounds=m.envelope.supported,k=contract.outerScale,margin=.15,radius=contract.toWorldLength(m.envelope.radius+margin),footprint={minX:(bounds.min[0]-margin)*k,maxX:(bounds.max[0]+margin)*k,minZ:(bounds.min[2]-margin)*k,maxZ:(bounds.max[2]+margin)*k},height=contract.toWorldLength(bounds.max[1]+.002-Math.min(0,bounds.min[1]));
 let motion=null,dead=false,mounting=false,standRef=null,originalStandScale=null;const standToken={},skeletons=new Set();model.traverse(n=>{if(n.isSkinnedMesh)skeletons.add(n.skeleton);});
 const release=()=>{if(dead)return;dead=true;try{motion?.dispose();}finally{supportRoot.removeFromParent();model.removeFromParent();if(standOwners.get(standRef)===standToken){if(standRef.scale.distanceTo(new T.Vector3(k,k,k))<1e-6)standRef.scale.copy(originalStandScale);standOwners.delete(standRef);}for(const s of skeletons)s.dispose();skeletons.clear();}};
 return {model,contract,radius,footprint,height,definition:'THEMANDALORIAN',modelSha256:SHARED_MANDALORIAN_MODEL,motionSource:SHARED_WALK_SOURCE,sourceCapability:SHARED_WALK_SOURCE,
  async mount(stand,seed=0,floorY){
   check(!dead&&!mounting&&!standRef,'One live mount per prepared facade');if(!current())throw aborted();mounting=true;standRef=stand;
   let parentLease,player;
   try{
    check(stand?.isObject3D&&Number.isFinite(floorY)&&!standOwners.has(stand),'Actual exclusive nav stand/floor required');originalStandScale=stand.scale.clone();standOwners.set(stand,standToken);stand.scale.setScalar(k);stand.add(supportRoot);stand.updateMatrixWorld(true);check(Math.abs(stand.getWorldPosition(new T.Vector3()).y-floorY)<1e-6,'Nav stand must already be on the actual floor; support never relocates it');
    check(!owners.has(model),'Competing shared-walk pose owner');parentLease=acquirePoseLease({entry,model,stand,generation,contract});check(parentLease?.valid?.()&&parentLease.release,'Parent must suspend other pose writers before granting a lease');owners.set(model,parentLease);
    const lease={isCurrent:()=>!dead&&current()&&parentLease.valid(),setRootSupport(info){const scale=stand.getWorldScale(new T.Vector3());check(scale.distanceTo(new T.Vector3(k,k,k))<1e-6,'Uniform parent outer scale changed');supportRoot.position.y=info.worldLift/scale.y;supportRoot.updateMatrix();parentLease.onSupport?.(info);},release(){if(owners.get(model)===parentLease)owners.delete(model);parentLease.release();}};
    player=await createSharedWalk({root:model,receipt:data.receipt,outerScale:k,lease,reserveClearance:envelope=>reserveClearance({entry,model,stand,generation,contract,envelope,footprint,radius,height,floorY}),ground:envelope=>sampleFloor({entry,stand,generation,contract,envelope,footprint,height,floorY}),rootFrame:()=>({modelSha256:model.userData.loadedModelSha256,baseY:stand.getWorldPosition(new T.Vector3()).y})});
    if(!current()||dead){player.dispose();throw aborted();}
    if(Number.isFinite(seed)&&seed!==0)player.sampleReference('idle',(Math.abs(seed)*1.713)%m.measurements.idle.duration);
    let head=null;model.traverse(n=>{if(n.userData.nativeBoneName==='headJNT')head=n;});check(head,'Original head source bone required');
    motion=createFacadeMotion({player,stand,model,current,generation,data,contract,footprint,height});
    const onAbort=()=>motion.dispose();signal?.addEventListener('abort',onAbort,{once:true});const oldDispose=motion.dispose;motion.dispose=()=>{signal?.removeEventListener('abort',onAbort);oldDispose();};
    return {motion,head,idleClip:data.idleName,walkClip:data.walkName,nativeSharedWalk:true};
   }catch(e){try{if(player)player.dispose();else if(parentLease){if(owners.get(model)===parentLease)owners.delete(model);parentLease.release();}}finally{release();}throw e;}finally{mounting=false;}
  },release};
}

function createFacadeMotion({player,stand,model,current,generation,data,contract}){
 let dead=false,clock=0,distance=0,lastWall=null,lastPosition=stand.getWorldPosition(new T.Vector3()),policy={visible:true,modal:false,privacy:false,reducedMotion:false},frozen=false,desired='idle',reset=null,cancelReason=null,lastRoute=null;
 player.update({now:clock,distance});
 const position=()=>stand.getWorldPosition(new T.Vector3()),isFrozen=p=>!p.visible||p.modal||p.privacy||p.reducedMotion;
 const budget=()=>dead||frozen||!current()?0:player.state().navDistanceBudget;
 function cancelToIdle(reason='blocked-stop'){if(dead)return;player.sampleReference('idle',0);desired='idle';reset=reason;cancelReason=reason;lastPosition=position();player.update({now:clock,distance});}
 function setPolicy(next,seconds){if(dead)return;const p={...policy,...next},freeze=isFrozen(p);if(p.reducedMotion&&!policy.reducedMotion)cancelToIdle('reduced-motion');if(freeze!==frozen){player.pause(freeze);frozen=freeze;lastPosition=position();lastWall=Number.isFinite(seconds)?seconds:null;if(!freeze)player.update({now:clock,distance});}policy=p;}
 function sample(seconds){if(dead)return;if(!current()){dispose();return;}check(Number.isFinite(seconds),'Finite parent clock required');const p=position(),accepted=Math.hypot(p.x-lastPosition.x,p.z-lastPosition.z);if(frozen){lastPosition=p;lastWall=seconds;return;}
  try{const dt=lastWall===null?0:Math.max(0,Math.min(.1,seconds-lastWall));lastWall=seconds;check(Math.abs(p.y-lastPosition.y)<1e-6,'Shared walk requires unchanged horizontal source floor');check(accepted<=budget()+1e-6,'Parent accepted travel exceeded source gait budget');distance+=accepted;clock+=dt;lastPosition=p;
  player.update({now:clock,distance,eligible:current(),modelSha256:model.userData.loadedModelSha256});}catch(e){dispose();throw e;}
 }
 function dispose(){if(dead)return;dead=true;player.dispose();}
 return {name:data.idleName,nativeSharedWalk:true,nativeSource:SHARED_WALK_SOURCE,ownsMixer:false,
  get currentClip(){const s=player.state();return s.active==='walk'?data.walkName:s.active==='idle'?data.idleName:'APP shared-walk '+s.active;},
  get canAdvance(){return budget()>1e-8;},get canTurn(){const s=player.state();return !dead&&!frozen&&current()&&s.active==='idle'&&!s.pending;},get recommendedSpeed(){return data.manifest.cadence.recommendedNominalSpeed*contract.outerScale;},
  get motionState(){return {...player.state(),nativeSharedWalk:true,nativeSource:SHARED_WALK_SOURCE,acceptedDistance:distance,desiredMode:desired,policy:{...policy},generation,cancelReason,lastRoute};},
  play(name){if(dead)return false;const mode=name===data.walkName?'walk':name===data.idleName?'idle':null;check(mode,'Unsupported source clip; native Run is not a shared-walk alias');if(policy.reducedMotion&&mode==='walk')return false;desired=mode;return player.setMode(mode);},
  getAdvanceBudget(){return budget();},consumeNavigationReset(){const r=reset;reset=null;return r;},cancelToIdle,setPolicy,sample,dispose,
  planTravel({from,to}){if(dead||frozen||!current())return null;const dx=to.x-from.x,dz=to.z-from.z,length=Math.hypot(dx,dz),stride=data.manifest.cadence.stridePerCycle*contract.outerScale,entryPhase=.25/data.manifest.cadence.sourceDuration,first=(1-entryPhase)*stride;
   if(!Number.isFinite(length)||length<first-1e-7)return null;const cycles=Math.floor((length-first+1e-9)/stride),travel=Math.min(length,first+Math.max(0,cycles)*stride);lastRoute={requested:{x:to.x,z:to.z},acceptedLength:travel,requestedLength:length,stride,firstBoundary:first,policy:'APP truncate already-cleared straight route to source phase zero; no extension or reduced clearance'};return {x:from.x+dx*travel/length,z:from.z+dz*travel/length,...lastRoute};}
 };
}
