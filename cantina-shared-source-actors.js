import * as THREE from 'three';
import {createSharedActorLibrary,createSharedActorPlayer} from './assets/cantina/shared-humanoid-actors/player.mjs';
import {createLukeCarrySource,createLukeCarryPlayer} from './assets/cantina/luke-shared-walk-carry/player.mjs';

export const SHARED_SOURCE_ACTORS=Object.freeze({
  AHSOKATANO:Object.freeze({definition:'AHSOKATANO',modelKey:'ahsoka',mode:'shared'}),
  VADER:Object.freeze({definition:'VADER',modelKey:'vader',mode:'shared'}),
  LUKESKYWALKER:Object.freeze({definition:'LUKESKYWALKER',modelKey:'luke_ep4',mode:'carry'})
});
const fail=(ok,msg)=>{if(!ok)throw Error(msg);};
const canonical=definition=>SHARED_SOURCE_ACTORS[definition]||null;
const abortError=()=>Object.assign(Error('Shared source actor preparation aborted/stale'),{name:'AbortError'});
const readJSON=bytes=>JSON.parse(new TextDecoder().decode(bytes));
const ownEntry=e=>{const c=canonical(e?.definition);return !!c&&e.modelKey===c.modelKey&&e.account?.rosterConfirmed===true&&e.account.ownedDefinitions?.includes(c.definition);};

/** Shared exact source-byte cache. It never chooses a model from a portrait or
 * fetches account state; the parent supplies the same-origin resolver. */
export function createCantinaSharedSourceActorAssets({resolveAsset,fetcher,baseURL}={}){
  fail(typeof resolveAsset==='function'&&typeof fetcher==='function','Injected static source resolver required');
  const base=new URL(baseURL);fail(base.pathname.startsWith('/starwars/')&&['http:','https:'].includes(base.protocol),'Private /starwars/ asset base required');
  let dead=false,promise=null,result=null,loads=0;
  const get=async path=>{const u=new URL(resolveAsset(path),base);fail(u.origin===base.origin&&u.pathname.startsWith('/starwars/')&&!u.username&&!u.password,'Source actor asset escaped private resolver');const r=await fetcher(u.href,{method:'GET'});fail(r.ok,'Source actor asset unavailable '+path);return r.arrayBuffer();};
  async function build(){
    const catalogueBytes=await get('assets/cantina/shared-humanoid-actors/catalogue.json'),cat=readJSON(catalogueBytes),shared=new Map();
    const lukeCatalogueBytes=await get('assets/cantina/luke-shared-walk-carry/catalogue.json'),lukeCat=readJSON(lukeCatalogueBytes);
    for(const spec of Object.values(SHARED_SOURCE_ACTORS)){
      const root=spec.mode==='shared'?'assets/cantina/shared-humanoid-actors/':'assets/cantina/luke-shared-walk-carry/';
      const row=spec.mode==='shared'?cat.records[spec.modelKey]:lukeCat.records[spec.modelKey];fail(row?.definition===spec.definition&&row.enabled!==false,'Completed source actor is not enabled '+spec.definition);
      const receiptBytes=await get(root+row.file),receipt=readJSON(receiptBytes),modelBytes=await get(receipt.modelFile),skinBytes=await get(receipt.sourceSkinReceiptFile),clips={};
      for(const [kind,c] of Object.entries(receipt.clips)){const path=c.path||((spec.mode==='shared'?root:'assets/cantina/luke-shared-walk-carry/')+c.file);clips[kind]=await get(path);}
      if(spec.mode==='shared')shared.set(spec.definition,{spec,targetInput:{catalogueBytes,receiptBytes,modelBytes,skinReceiptBytes:skinBytes,clips}});
      else shared.set(spec.definition,{spec,targetInput:{catalogueBytes:lukeCatalogueBytes,receiptBytes,modelBytes,skinReceiptBytes:skinBytes,clips}});
    }
    const library=await createSharedActorLibrary({catalogueBytes});
    const targets=new Map();for(const [definition,v] of shared)if(v.spec.mode==='shared')targets.set(definition,await library.add(v.spec.modelKey,v.targetInput));
    const lukeInput=shared.get('LUKESKYWALKER').targetInput,lukeSource=await createLukeCarrySource(lukeInput);
    return {catalogue:cat,targets,lukeSource,library,raw:shared};
  }
  return {async load(){fail(!dead,'Disposed source actor assets');if(!promise)promise=build().then(v=>{result=v;loads++;return v;});return promise;},diagnostics:()=>({loads,cached:!!promise,disposed:dead}),dispose(){if(dead)return;dead=true;result?.library?.dispose?.();result?.lukeSource?.dispose?.();result=null;promise=null;}};
}

function scaleFootprint(value,c){const out={};for(const k of ['minX','maxX','minZ','maxZ'])if(Number.isFinite(value?.[k]))out[k]=value[k]*c;out.radius=(value.radius||0)*c;return out;}
function worldEnvelope(envelope,c){return {...envelope,bounds:{min:envelope.bounds.min.map(v=>v*c),max:envelope.bounds.max.map(v=>v*c)},margin:envelope.margin*c,maxRootSupport:envelope.maxRootSupport*c,radius:envelope.radius*c};}
function makeTargetIdentity(receipt,lease){
  const r=lease.sourceReceipt||lease.animation?.sourceReceipt||lease.pose?.sourceReceipt||{};
  const sourceSkinReceiptSha256=r.sourceSkinReceiptSha256||r.priorSourcePoseSha256;
  for(const [key,value] of [['modelSha256',r.modelSha256],['sourceBundleSha256',r.sourceBundleSha256],['sourceSkinReceiptSha256',sourceSkinReceiptSha256]])fail(value===receipt[key],`Current provider receipt mismatch ${key}`);
  return {definition:receipt.definition,modelSha256:receipt.modelSha256,avatarTreeSha256:receipt.avatarTreeSha256,sourceBundleSha256:receipt.sourceBundleSha256,sourceSkinReceiptSha256:receipt.sourceSkinReceiptSha256,originalSkinVerified:true};
}

/**
 * Bind one completed source walk/carry target to a current provider lease. The
 * source sampler runs at outerScale=1 in native stage units; accepted parent
 * movement and support are converted exactly once by the provider contract C.
 */
export async function prepareModernSharedSourceActor({entry,assets,acquireSourceLease,sourceMetadataFor,createNativeIdleMatrixAdapter,isCurrent=()=>true,generation,signal,reserveClearance,sampleFloor}={}){
  const spec=canonical(entry?.definition);if(!spec||!ownEntry(entry))return null;
  fail(typeof acquireSourceLease==='function'&&typeof sourceMetadataFor==='function'&&typeof createNativeIdleMatrixAdapter==='function','Current provider, source metadata and native matrix adapter hooks required');
  const current=()=>!signal?.aborted&&isCurrent(generation)===true&&ownEntry(entry);if(!current())throw abortError();
  const loaded=await assets.load();if(!current())throw abortError();const source=spec.mode==='shared'?loaded.targets.get(spec.definition):loaded.lukeSource;fail(source,'Completed source actor target unavailable');
  const lease=await acquireSourceLease(entry,{signal});if(!current()){lease?.release?.();throw abortError();}
  fail(lease?.exact===true&&lease.sourceValidated===true&&(lease.originalWeightedSkinRestored===true||lease.sourceReceipt?.originalWeightedSkinRestored===true)&&lease.object?.isObject3D,'Current exact restored provider lease required');
  const C=lease.scaleContract?.outerScale;fail(Number.isFinite(C)&&C>0,'Provider scale contract required');
  const receipt=source.receipt,identity=makeTargetIdentity(receipt,lease),metadata=await sourceMetadataFor({entry,lease,definition:spec.definition,modelKey:spec.modelKey,modelSha256:receipt.modelSha256});
  fail(metadata?.basis?.rootTransformId&&Array.isArray(metadata.sourceTransformIds),'Current exact native-idle matrix metadata required');
  const sourceIds=receipt.hierarchy.map(n=>n.transformPathId),sourceIndex=new Map(sourceIds.map((id,i)=>[id,i]));fail(metadata.sourceTransformIds.every(id=>sourceIndex.has(id)),'Source/provider transform ID binding mismatch');
  const adapter=createNativeIdleMatrixAdapter({object:lease.object,metadata});
  const originalScale=lease.object.parent?.scale?.clone?.()||new THREE.Vector3(1,1,1),snapshot=adapter.captureSourcePose();let dead=false,mounting=false,stand=null,supportRoot=null,player=null,oldPaused=false;
  const oldAnimation=lease.animation;oldAnimation?.setPaused?.(true);oldPaused=true;
  const restoreLease=()=>{if(!oldPaused)return;try{if(lease.valid?.()!==false)adapter.restoreSourcePose(snapshot);}finally{oldAnimation?.setPaused?.(false);oldPaused=false;lease.release?.();}};
  const specData=source.receipt;
  const baseEnvelope=source.receipt.envelope;const nativeEnvelope=spec.mode==='shared'?{bounds:{min:baseEnvelope.min.map(v=>v),max:baseEnvelope.max.map(v=>v)},margin:baseEnvelope.margin,maxRootSupport:baseEnvelope.maxSupport+.002,radius:Math.max(...[baseEnvelope.min[0],baseEnvelope.max[0]].flatMap(x=>[baseEnvelope.min[2],baseEnvelope.max[2]].map(z=>Math.hypot(x,z))))+baseEnvelope.margin}:{bounds:{min:baseEnvelope.min.map(v=>v),max:baseEnvelope.max.map(v=>v)},margin:baseEnvelope.margin,maxRootSupport:baseEnvelope.maxSupport+.002,radius:Math.max(...[baseEnvelope.min[0],baseEnvelope.max[0]].flatMap(x=>[baseEnvelope.min[2],baseEnvelope.max[2]].map(z=>Math.hypot(x,z))))+baseEnvelope.margin};
  const footprint=scaleFootprint({minX:nativeEnvelope.bounds.min[0],maxX:nativeEnvelope.bounds.max[0],minZ:nativeEnvelope.bounds.min[2],maxZ:nativeEnvelope.bounds.max[2],radius:nativeEnvelope.radius},C),height=(nativeEnvelope.bounds.max[1]-Math.min(0,nativeEnvelope.bounds.min[1]))*C;
  function release(){if(dead)return;dead=true;try{player?.dispose?.();}finally{supportRoot?.removeFromParent();if(stand&&stand.scale.distanceTo(new THREE.Vector3(C,C,C))<1e-6)stand.scale.copy(originalScale);restoreLease();}}
  const facade={definition:spec.definition,modelKey:spec.modelKey,modelSha256:receipt.modelSha256,contract:lease.scaleContract,radius:footprint.radius,footprint,height,motionSource:'original-shared-source-walk',sourceCapability:spec.mode==='carry'?'original-shared-walk-app-carry':'original-shared-humanoid-walk',model:lease.object,head:null,
    async mount(targetStand,seed=0,floorY){fail(!dead&&!mounting&&!stand,'One source actor mount required');if(!current())throw abortError();mounting=true;stand=targetStand;try{fail(stand?.isObject3D&&Number.isFinite(floorY),'Actual parent stand/floor required');stand.scale.setScalar(C);supportRoot=new THREE.Group();supportRoot.name='APP:shared-source-actor-support';supportRoot.add(lease.object);stand.add(supportRoot);stand.updateMatrixWorld(true);const worldBase=stand.getWorldPosition(new THREE.Vector3()).y;fail(Math.abs(worldBase-floorY)<1e-5,'Parent stand must already be on floor');
      const parentIndexes=metadata.sourceTransformIds.map(id=>sourceIndex.get(id));
      const poseLease={valid:()=>!dead&&current()&&lease.valid?.()!==false,apply(frame){const columns=new Float32Array(parentIndexes.length*16);for(let i=0;i<parentIndexes.length;i++)columns.set(frame.localMatrices.slice(parentIndexes[i]*16,parentIndexes[i]*16+16),i*16);adapter.applySourceLocalMatrices({sourceTransformIds:metadata.sourceTransformIds,matrices:columns,rootTransformId:metadata.basis.rootTransformId,space:'original-unity-prefab-local',prefixOwner:'parent'});},restore(){adapter.restoreSourcePose(snapshot);},setRootSupport(info){const ws=stand.getWorldScale(new THREE.Vector3());supportRoot.position.y=(info.worldLift||0)/ws.y;supportRoot.updateMatrix();},release(){}};
      const reserve=e=>reserveClearance({entry,lease,stand,envelope:worldEnvelope(e,C),footprint,radius:footprint.radius,height,floorY});const ground=e=>sampleFloor({entry,lease,stand,envelope:worldEnvelope(e,C),footprint,height,floorY});
      const common={identity,lease:poseLease,reserveClearance:reserve,ground,outerScale:1,generation,eligible:()=>current(),signal};player=spec.mode==='shared'?createSharedActorPlayer({target:source, ...common}):createLukeCarryPlayer({source, ...common});
      let head=null;lease.object.traverse(n=>{if(!head&&/headJNT|head$/i.test(n.userData.nativeBoneName||''))head=n;});facade.head=head;fail(head,'Exact source head binding required');if(Number.isFinite(seed)&&seed)player.inspect('idle',Math.abs(seed)%source.receipt.clips.idle.duration);return {motion:createMotionFacade({player,stand,C,source,facade,current}),head,idleClip:source.receipt.clips.idle.file,walkClip:source.receipt.clips.walk.file,nativeSharedWalk:true};
    }catch(e){release();throw e;}finally{mounting=false;}},release};
  return facade;
}

function createMotionFacade({player,stand,C,source,facade,current}){let dead=false,clock=0,lastWall=null,lastPosition=stand.getWorldPosition(new THREE.Vector3()),distance=0,desired='idle',frozen=false,policy={visible:true,modal:false,privacy:false,reducedMotion:false},reset=null,lastRoute=null,hold=null;
  const pos=()=>stand.getWorldPosition(new THREE.Vector3()),blocked=p=>!p.visible||p.modal||p.privacy||p.reducedMotion,budget=()=>dead||frozen||!current()?0:player.state().navDistanceBudget*C;
  function cancelToIdle(reason='blocked-stop'){if(dead)return;player.inspect('idle',0);desired='idle';reset=reason;lastRoute=null;lastPosition=pos();player.update({now:clock,distance:distance/C});}
  function setPolicy(next,now){if(dead)return;const p={...policy,...next},freeze=blocked(p);if(p.reducedMotion&&!policy.reducedMotion)cancelToIdle('reduced-motion');if(freeze!==frozen){player.pause(freeze);frozen=freeze;lastPosition=pos();lastWall=Number.isFinite(now)?now:null;if(!freeze)player.update({now:clock,distance:distance/C});}policy=p;}
  function sample(now){if(dead)return;if(!current()){dispose();return;}const p=pos(),accepted=Math.hypot(p.x-lastPosition.x,p.z-lastPosition.z);if(frozen){lastPosition=p;lastWall=now;return;}const dt=lastWall===null?0:Math.max(0,Math.min(.1,now-lastWall));lastWall=now;fail(Math.abs(p.y-lastPosition.y)<1e-5,'Parent floor moved during source walk');fail(accepted<=budget()+1e-6,'Accepted movement exceeded source source budget');distance+=accepted;clock+=dt;lastPosition=p;try{player.update({now:clock,distance:distance/C,currentGeneration:undefined,eligible:true});}catch(e){dispose();throw e;}}
  function planTravel({from,to}){const dx=to.x-from.x,dz=to.z-from.z,len=Math.hypot(dx,dz),stride=source.receipt.cadence.stridePerCycle*C,first=(1-.25/source.receipt.clips.walk.duration)*stride;if(!Number.isFinite(len)||len<first)return null;const n=Math.floor((len-first+1e-9)/stride),accepted=Math.min(len,first+Math.max(0,n)*stride);lastRoute={requested:{x:to.x,z:to.z},acceptedLength:accepted,requestedLength:len,stride,firstBoundary:first,unitPolicy:'source-native sampler; world conversion C exactly once'};return {...from,x:from.x+dx*accepted/len,z:from.z+dz*accepted/len};}
  function holdConversation(reason='pair-idle'){if(dead||player.state().active!=='idle'||player.state().pending)return null;if(hold)return hold;player.pause(true);hold={reason,release(){if(!hold)return;hold=null;player.pause(false);}};return hold;}
  function dispose(){if(dead)return;dead=true;player.dispose();}
  return {name:facade.definition,nativeSharedWalk:true,nativeSource:facade.sourceCapability,ownsMixer:false,idleClip:source.receipt.clips.idle.file,walkClip:source.receipt.clips.walk.file,get currentClip(){const a=player.state().active;return source.receipt.clips[a]?.file||('APP '+a);},get canAdvance(){return budget()>1e-8;},get canTurn(){const s=player.state();return !dead&&!frozen&&current()&&s.active==='idle'&&!s.pending;},get recommendedSpeed(){return source.receipt.cadence.speed*C;},get motionState(){return {...player.state(),nativeSharedWalk:true,nativeSource:facade.sourceCapability,acceptedDistance:distance,desiredMode:desired,policy:{...policy},lastRoute};},play(name){const walk=name===source.receipt.clips.walk.file||name==='walk',idle=name===source.receipt.clips.idle.file||name==='idle';if(policy.reducedMotion&&walk)return false;fail(walk||idle,'Unsupported source actor clip');desired=walk?'walk':'idle';return player.setMode(desired);},getAdvanceBudget:()=>budget(),consumeNavigationReset(){const r=reset;reset=null;return r;},cancelToIdle,setPolicy,sample,planTravel,holdConversation,conversationHold:holdConversation,dispose};
}

export function sourceActorDefinitions(){return Object.values(SHARED_SOURCE_ACTORS).map(v=>({...v}));}
