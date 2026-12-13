import {SOURCE_SHA256,AUDIT_SHA256,attachmentFor} from '../assets/roster-room-native-weapons-families/library.mjs';
import {createConstantBladePlayer} from '../assets/roster-room-native-weapons-families/constant-particles.mjs';

export const WEAPON_IDLE_CATALOGUE_SHA256='6488ee6e1c84dd23e3b3ee4975e1b7da1ef9bd835f33bb73ea64006eeb0adfae';
export const WEAPON_RECOVERY_CATALOGUE_SHA256='dc71c9e5451af73757e37413325103fe461ebfa8b93ccde460ae33ecbc66097a';
export const WEAPON_OWNED_BINDINGS_CATALOGUE_SHA256='91a6a1e7414a1571c22673436f351b3476a4f46ccd7088be4f5892fd20bd5607';
const HASH=/^[a-f0-9]{64}$/;
const fail=code=>{const e=new Error(code);e.code=code;throw e;};
const unavailable=(reason,detail={})=>({ready:false,available:false,reason,...detail,dispose(){}});
function abort(signal){if(signal?.aborted)fail('native-weapons-cancelled');}
function wait(promise,signal){
 if(!signal)return promise;abort(signal);
 return new Promise((resolve,reject)=>{const stop=()=>{const e=new Error('native-weapons-cancelled');e.code=e.message;reject(e);};signal.addEventListener('abort',stop,{once:true});promise.then(resolve,reject).finally(()=>signal.removeEventListener('abort',stop));});
}
function gate(limit){
 let active=0,dead=false,highWater=0;const queue=[];
 return {async enter(){if(dead)fail('native-weapons-disposed');if(active>=limit){await new Promise((resolve,reject)=>queue.push({resolve,reject}));if(dead)fail('native-weapons-disposed');return;}active++;highWater=Math.max(highWater,active);},leave(){const next=queue.shift();if(next&&!dead)next.resolve();else active--;},dispose(){dead=true;for(const q of queue.splice(0))q.reject(Object.assign(new Error('native-weapons-disposed'),{code:'native-weapons-disposed'}));},diagnostics:()=>({active,queued:queue.length,highWater})};
}

/** Parent-side bridge only: no actor loading, pose updates, renderer, timer,
 * polling, account selection or backend calls. Mount after original actor pose;
 * dispose this handle BEFORE releasing the existing provider lease. */
export function createRosterNativeWeaponsRuntime({THREE:T,resolveAsset,fetcher=globalThis.fetch,crypto=globalThis.crypto,
 unitsToWorldForLease, effectsRootForLease=({lease})=>lease.object,presentation='source-on-for-roster',
 imageDecoder=async bytes=>{if(typeof globalThis.createImageBitmap!=='function')fail('native-weapon-image-decoder-unavailable');return globalThis.createImageBitmap(new Blob([bytes]),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'});},
 maxMetadataBytes=16*1024**2,maxTextureBytes=8*1024**2,maxConcurrentFetches=2}={}){
 if(!T?.Matrix4||!T?.Texture||typeof resolveAsset!=='function'||typeof fetcher!=='function'||!crypto?.subtle||typeof unitsToWorldForLease!=='function')throw TypeError('Existing THREE, asset resolver/fetcher, crypto and explicit parent world-unit resolver required');
 for(const n of [maxMetadataBytes,maxTextureBytes,maxConcurrentFetches])if(!Number.isSafeInteger(n)||n<1)throw TypeError('Bounded native weapon asset budgets required');
 if(maxConcurrentFetches>4)throw TypeError('Native weapon fetch concurrency must be1–4');
 if(!['source-on-for-roster','native-autoplay'].includes(presentation))throw TypeError('Explicit native weapon presentation policy required');
 const controller=new AbortController(),fetchGate=gate(maxConcurrentFetches),metadata=new Map(),textures=new Map(),actors=new Map(),objects=new WeakMap(),reasons=new Map(),attempted=new Set();
 let dead=false,generation=0,metadataBytes=0,textureBytes=0,fetches=0,basePromise=null,recoveryPromise=null,ownedPromise=null,baseLeases=[];
 const digest=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');
 const assetKey=p=>{if(typeof p!=='string'||!/^assets\/roster-room-(native-weapons(?:-families)?|animated-idles|skin-recovery|owned-idle-bindings)\/[A-Za-z0-9_./-]+$/.test(p)||p.split('/').includes('..'))fail('native-weapon-asset-path-invalid');return p;};
 const jsonBytes=b=>{try{return JSON.parse(new TextDecoder().decode(b));}catch{fail('native-weapon-source-json-invalid');}};
 async function raw(path,sha){
  assetKey(path);if(!HASH.test(sha||''))fail('native-weapon-source-fingerprint-invalid');await fetchGate.enter();
  try{abort(controller.signal);const url=resolveAsset(path);if(typeof url!=='string')fail('native-weapon-asset-resolver-invalid');fetches++;const response=await fetcher(url,{signal:controller.signal});if(!response?.ok)fail('native-weapon-asset-unavailable');const bytes=await response.arrayBuffer();abort(controller.signal);if(await digest(bytes)!==sha)fail('native-weapon-source-fingerprint-mismatch');abort(controller.signal);return bytes;}finally{fetchGate.leave();}
 }
 function evictMetadata(needed,except){
  for(const [key,r]of [...metadata].sort((a,b)=>a[1].used-b[1].used)){if(metadataBytes+needed<=maxMetadataBytes)break;if(r!==except&&!r.loading&&!r.refs&&!r.waiters){metadata.delete(key);metadataBytes-=r.bytes;}}
  if(metadataBytes+needed>maxMetadataBytes)fail('native-weapon-metadata-budget-exceeded');
 }
 async function acquireMetadata(path,sha,kind,signal){
  abort(signal);if(dead)fail('native-weapons-disposed');const key=kind+':'+path+':'+sha;let row=metadata.get(key);
  if(!row){row={loading:true,refs:0,waiters:0,bytes:0,used:++generation};metadata.set(key,row);row.promise=(async()=>{try{const bytes=await raw(path,sha);if(dead)fail('native-weapons-disposed');evictMetadata(bytes.byteLength,row);row.value=kind==='json'?jsonBytes(bytes):bytes;row.bytes=bytes.byteLength;metadataBytes+=row.bytes;return row;}catch(e){if(metadata.get(key)===row)metadata.delete(key);throw e;}finally{row.loading=false;}})();}
  row.waiters++;try{await wait(row.promise,signal);abort(signal);if(dead)fail('native-weapons-disposed');row.refs++;row.used=++generation;let released=false;return {value:row.value,release(){if(released)return;released=true;row.refs--;}};}finally{row.waiters--;}
 }
 function destroyTexture(key,row){if(textures.get(key)!==row)return;textures.delete(key);textureBytes-=row.bytes;row.texture?.dispose();row.image?.close?.();row.texture=null;row.image=null;}
 function evictTextures(needed,except){
  for(const [key,r]of [...textures].sort((a,b)=>a[1].used-b[1].used)){if(textureBytes+needed<=maxTextureBytes)break;if(r!==except&&!r.loading&&!r.refs&&!r.waiters)destroyTexture(key,r);}
  if(textureBytes+needed>maxTextureBytes)fail('native-weapon-texture-budget-exceeded');
 }
 async function acquireTexture(meta,signal){
  abort(signal);if(dead)fail('native-weapons-disposed');const key=meta.image.sha256;let row=textures.get(key);
  if(!row){row={loading:true,refs:0,waiters:0,bytes:0,used:++generation};textures.set(key,row);row.promise=(async()=>{let held,image,texture;try{
   held=await acquireMetadata('assets/roster-room-native-weapons-families/'+meta.image.file,meta.image.sha256,'raw',controller.signal);abort(controller.signal);image=await imageDecoder(held.value);abort(controller.signal);if(dead)fail('native-weapons-disposed');if(!Number.isSafeInteger(image?.width)||!Number.isSafeInteger(image?.height)||image.width<1||image.height<1||image.width>4096||image.height>4096||image.width!==meta.tree.m_Width||image.height!==meta.tree.m_Height)fail('native-weapon-image-dimensions-invalid');const cost=held.value.byteLength+image.width*image.height*4;evictTextures(cost,row);
   texture=new T.Texture(image);texture.colorSpace=T.NoColorSpace;texture.flipY=false;texture.minFilter=texture.magFilter=T.LinearFilter;texture.wrapS=texture.wrapT=T.RepeatWrapping;texture.generateMipmaps=false;texture.anisotropy=meta.tree.m_TextureSettings.m_Aniso;texture.needsUpdate=true;row.texture=texture;row.image=image;row.bytes=cost;textureBytes+=cost;return row;
  }catch(e){texture?.dispose();image?.close?.();if(textures.get(key)===row)textures.delete(key);throw e;}finally{held?.release();row.loading=false;if(row.texture&&!row.refs&&!row.waiters)destroyTexture(key,row);}})();}
  row.waiters++;let stopped=false;try{await wait(row.promise,signal);abort(signal);if(dead)fail('native-weapons-disposed');row.refs++;row.used=++generation;let released=false;return {texture:row.texture,pngSha256:key,release(){if(released)return;released=true;row.refs--;}};}catch(e){stopped=true;throw e;}finally{row.waiters--;if(stopped&&!row.loading&&!row.refs&&!row.waiters)destroyTexture(key,row);}
 }
 async function base(){
  if(!basePromise)basePromise=(async()=>{const held=[];try{for(const[p,s]of [['assets/roster-room-native-weapons-families/source.json',SOURCE_SHA256],['assets/roster-room-native-weapons-families/audit.json',AUDIT_SHA256],['assets/roster-room-animated-idles/catalogue.json',WEAPON_IDLE_CATALOGUE_SHA256]])held.push(await acquireMetadata(p,s,'json',controller.signal));const [source,audit,idles]=held.map(r=>r.value);if(source.schema!=='native-roster-weapons/v1'||audit.schema!==source.schema||idles.schema!=='roster-native-idles/1')fail('native-weapon-source-schema-invalid');if(dead)fail('native-weapons-disposed');baseLeases=held;return {source,audit,idles};}catch(e){held.forEach(r=>r.release());throw e;}})();
  return basePromise;
 }
 async function recoveryBase(){
  if(!recoveryPromise)recoveryPromise=(async()=>{const held=await acquireMetadata('assets/roster-room-skin-recovery/catalogue.json',WEAPON_RECOVERY_CATALOGUE_SHA256,'json',controller.signal);if(held.value.schema!=='roster-native-skin-recovery/1'){held.release();fail('native-weapon-recovery-schema-invalid');}if(dead){held.release();fail('native-weapons-disposed');}baseLeases.push(held);return held.value;})();return recoveryPromise;
 }
 async function ownedBase(){
  if(!ownedPromise)ownedPromise=(async()=>{const held=await acquireMetadata('assets/roster-room-owned-idle-bindings/catalogue.json',WEAPON_OWNED_BINDINGS_CATALOGUE_SHA256,'json',controller.signal);if(held.value.schema!=='roster-owned-idle-bindings/1'){held.release();fail('native-weapon-owned-schema-invalid');}if(dead){held.release();fail('native-weapons-disposed');}baseLeases.push(held);return held.value;})();return ownedPromise;
 }
 function note(reason){reasons.set(reason,(reasons.get(reason)||0)+1);}
 function basic(lease,definition){
  if(!lease?.exact||!lease.object?.isObject3D||!HASH.test(lease.modelSha256||''))return 'native-weapon-exact-model-lease-required';
  if(typeof definition!=='string'||!definition||lease.definition!==definition)return 'native-weapon-definition-lease-mismatch';
  const receipt=lease.animation?.sourceReceipt;
  if(!lease.dynamic||!lease.animation?.verified||receipt?.verified!==true||receipt.originalWeightedSkinRestored!==true||receipt.binding!=='exact-source-transform-ids'||receipt.matrixSpace!=='original-unity-prefab-local'||receipt.modelSha256!==lease.modelSha256||receipt.catalogueSha256!==WEAPON_IDLE_CATALOGUE_SHA256)return 'native-weapon-exact-dynamic-source-attachment-unavailable';
  if(receipt.recoveryCatalogueSha256&&receipt.recoveryCatalogueSha256!==WEAPON_RECOVERY_CATALOGUE_SHA256)return 'native-weapon-recovery-catalogue-fingerprint-mismatch';
  if(receipt.ownedBindingCatalogueSha256&&(receipt.ownedBindingCatalogueSha256!==WEAPON_OWNED_BINDINGS_CATALOGUE_SHA256||receipt.bindingInputsInstalled!==true||!HASH.test(receipt.bindingProofSha256||'')||receipt.recoveryCatalogueSha256))return 'native-weapon-owned-binding-receipt-mismatch';
  return null;
 }
 async function prepareLease({lease,definition,signal}={}){
  if(dead)return unavailable('native-weapons-disposed');if(signal?.aborted)return unavailable('native-weapons-cancelled');const invalid=basic(lease,definition);if(invalid){note(invalid);return unavailable(invalid);}
  if(actors.has(lease)){const prior=actors.get(lease);return wait(prior.promise,signal).catch(e=>unavailable(e.code||'native-weapons-cancelled'));}
  if(objects.has(lease.object))return unavailable('native-weapon-actor-already-owned');
  const state={id:++generation,controller:new AbortController(),players:[],group:new T.Group(),metadata:null,closed:false};state.group.name='native-roster-weapons';actors.set(lease,state);objects.set(lease.object,state);
  const stop=()=>{if(state.closed)return;state.closed=true;state.controller.abort();signal?.removeEventListener('abort',stop);for(const p of state.players)p.dispose();state.players=[];state.group.removeFromParent();state.metadata?.release();state.recoveryMetadata?.release();state.ownedMetadata?.release();state.metadata=null;state.recoveryMetadata=null;state.ownedMetadata=null;if(actors.get(lease)===state)actors.delete(lease);if(objects.get(lease.object)===state)objects.delete(lease.object);};state.stop=stop;signal?.addEventListener('abort',stop,{once:true});
  state.promise=(async()=>{try{
   const {source,audit,idles}=await wait(base(),state.controller.signal);abort(state.controller.signal);const candidates=audit.models.filter(m=>m.modelSha256===lease.modelSha256);if(candidates.length!==1)fail('native-weapon-audit-model-identity-unavailable');const auditRow=candidates[0];attempted.add(auditRow.modelKey);if(lease.scaleContract?.modelKey&&lease.scaleContract.modelKey!==auditRow.modelKey)fail('native-weapon-source-model-key-mismatch');
   if(!auditRow.effects.length)fail('native-weapon-no-matching-effect-in-bounded-source-audit');const original=source.models.find(m=>m.modelKey===auditRow.modelKey&&m.modelSha256===lease.modelSha256);if(!original)fail('native-weapon-effect-family-source-not-recovered');const proof=lease.animation.sourceReceipt,owned=Boolean(proof.ownedBindingCatalogueSha256),recovered=Boolean(proof.recoveryCatalogueSha256),registry=owned?await wait(ownedBase(),state.controller.signal):recovered?await wait(recoveryBase(),state.controller.signal):idles,idle=registry.models[auditRow.modelKey],idlePrefix=owned?'assets/roster-room-owned-idle-bindings/':recovered?'assets/roster-room-skin-recovery/':'assets/roster-room-animated-idles/';
   if(idle?.status!=='source-cycle-ready'||idle.modelSha256!==lease.modelSha256||!idle.definitions.includes(definition)||idle.sha256!==proof.sourceCycleSha256)fail('native-weapon-idle-cycle-fingerprint-mismatch');
   state.metadata=await acquireMetadata(idlePrefix+idle.file,idle.sha256,'json',state.controller.signal);const m=state.metadata.value;
   if(m.schema!=='roster-native-idle-cycle/1'||m.modelSha256!==lease.modelSha256||m.modelKey!==auditRow.modelKey||m.sourceBundleSha256!==original.sourceBundleSha256||m.sourceAssetsFile!==original.sourceAssetsFile||!m.definitions.includes(definition)||!m.variants.some(v=>v.modelSha256===lease.modelSha256&&v.receiptSha256===proof.basisReceiptSha256&&v.priorSourcePoseSha256===proof.priorSourcePoseSha256))fail('native-weapon-source-binding-metadata-mismatch');
   if(owned){
    if(proof.bindingProofSha256!==idle.proofSha256)fail('native-weapon-owned-binding-receipt-mismatch');state.ownedMetadata=await acquireMetadata(idlePrefix+idle.proofFile,idle.proofSha256,'json',state.controller.signal);const r=state.ownedMetadata.value;
    if(r.schema!=='roster-owned-idle-binding-proof/1'||r.modelSha256!==lease.modelSha256||r.modelKey!==m.modelKey||!r.definitions.includes(definition)||['sourceBundleSha256','sourceAssetsFile','avatarTreeSha256','controllerTreeSha256','clipTreeSha256'].some(k=>r[k]!==m[k]))fail('native-weapon-owned-source-binding-mismatch');
   }
   const nodeMap=new Map();lease.object.traverse(n=>{const i=n.userData?.nativeIdleNodeIndex;if(i!==undefined){if(!nodeMap.has(i))nodeMap.set(i,[]);nodeMap.get(i).push(n);}});const bySource=new Map();for(const b of m.exportNodeBindings){const found=(nodeMap.get(b.nodeIndex)||[]).filter(o=>o.userData.nativeBoneName===b.bone);if(found.length===1){if(!bySource.has(b.transformPathId))bySource.set(b.transformPathId,[]);bySource.get(b.transformPathId).push(found[0]);}}
   if(recovered){
    if(proof.recoveredSkinsInstalled!==true||proof.recoveryOverlaySha256!==idle.skinReceiptSha256)fail('native-weapon-recovered-skin-receipt-mismatch');state.recoveryMetadata=await acquireMetadata(idlePrefix+idle.skinReceiptFile,idle.skinReceiptSha256,'json',state.controller.signal);const r=state.recoveryMetadata.value;
    if(r.schema!=='roster-native-recovered-skin/1'||r.modelSha256!==lease.modelSha256||r.modelKey!==original.modelKey||r.sourceBundleSha256!==original.sourceBundleSha256||r.sourceAssetsFile!==original.sourceAssetsFile||r.baseBasisReceiptSha256!==proof.basisReceiptSha256||r.avatarTreeSha256!==m.avatarTreeSha256||r.controllerTreeSha256!==m.controllerTreeSha256)fail('native-weapon-recovered-source-binding-mismatch');
    const baseIndices=new Set(m.exportNodeBindings.map(b=>b.nodeIndex));for(const b of r.additionalSourceTransforms){const found=[];lease.object.traverse(n=>{if(n.isBone&&n.userData.originalSourceTransformId===b.transformPathId&&n.userData.nativeBoneName===b.bone&&Number.isSafeInteger(n.userData.nativeIdleNodeIndex)&&!baseIndices.has(n.userData.nativeIdleNodeIndex))found.push(n);});if(found.length===1)bySource.set(b.transformPathId,found);else if(found.length>1)fail('native-weapon-recovered-source-node-ambiguous');}
   }
   const unitsToWorld=unitsToWorldForLease({lease,definition,model:original});if(!Number.isFinite(unitsToWorld)||unitsToWorld<=0)fail('native-weapon-explicit-world-units-required');const effects=[];
   for(const fx of original.effects){abort(state.controller.signal);const attachment=attachmentFor({source,audit},{modelKey:original.modelKey,modelSha256:lease.modelSha256,rootTransformPathId:fx.rootTransformPathId,exportedSourceTransformIds:[...bySource.keys()]});if(!attachment.ready){effects.push({rootTransformPathId:fx.rootTransformPathId,ready:false,reason:attachment.reason});continue;}
    const targets=bySource.get(attachment.ancestorTransformPathId);if(targets?.length!==1){effects.push({rootTransformPathId:fx.rootTransformPathId,ready:false,reason:'native-weapon-source-ancestor-ambiguous'});continue;}const ancestor=targets[0],chain=new T.Matrix4();for(const step of attachment.sourceLocalChain)chain.multiply(new T.Matrix4().fromArray(step.matrix));
    const player=await createConstantBladePlayer({THREE:T,source,modelKey:original.modelKey,modelSha256:lease.modelSha256,rootTransformPathId:fx.rootTransformPathId,unitsToWorld,signal:state.controller.signal,textureProvider:meta=>acquireTexture(meta,state.controller.signal),resolveEmitterMatrix:({node})=>ancestor.matrixWorld.clone().multiply(chain).multiply(new T.Matrix4().fromArray(node.matrix))});
    if(state.closed||dead){player.dispose?.();abort(state.controller.signal);fail('native-weapons-disposed');}const chosen=player.ready&&presentation==='source-on-for-roster'?player.playOn():null;effects.push({rootTransformPathId:fx.rootTransformPathId,ready:player.ready,reason:player.reason,ancestorTransformPathId:attachment.ancestorTransformPathId,presentation,sourceOnSelected:chosen?.ready===true,sourceOnReason:chosen?.reason});if(player.ready){state.players.push(player);state.group.add(player.object);}
   }
   abort(state.controller.signal);if(!state.players.length)fail(effects.find(e=>e.reason)?.reason||'native-weapon-no-supported-source-effects');const host=effectsRootForLease({lease,definition,model:original});if(!host?.isObject3D)fail('native-weapon-effects-host-unavailable');host.add(state.group);const complete=effects.every(e=>e.ready);
   const handle={ready:true,available:true,complete,object:state.group,modelKey:original.modelKey,effects,update(dt,camera){if(state.closed)return;lease.object.updateWorldMatrix(true,true);for(const p of state.players)p.update(dt,camera);},setPaused(v){for(const p of state.players)p.setPaused(v);},setVisible(v){state.group.visible=!!v;for(const p of state.players)p.setVisible(v);},setReducedMotion(v){for(const p of state.players)p.setReducedMotion(v);},diagnostics(){const players=state.players.map(p=>p.diagnostics());const bounds=new T.Box3();for(const p of players)if(p.last?.bounds)bounds.union(new T.Box3(new T.Vector3(...p.last.bounds.min),new T.Vector3(...p.last.bounds.max)));return {ready:!state.closed,modelKey:original.modelKey,modelSha256:lease.modelSha256,complete,effects,players,currentWorldGlowBounds:bounds.isEmpty()?null:{min:bounds.min.toArray(),max:bounds.max.toArray()},bodyBoundsModified:false,sourceQualification:'Source-derived constant-particle geometry and bit-tested original fragment program; no original CPU/trail parity'};},dispose:stop};state.handle=handle;return handle;
  }catch(e){const why=state.closed||signal?.aborted?'native-weapons-cancelled':e.code||'native-weapon-load-failed';stop();note(why);return unavailable(why);}})();return state.promise;
 }
 return {prepareLease,diagnostics(){return {destroyed:dead,activeActorLeases:[...actors.values()].filter(s=>s.handle&&!s.closed).length,preparing:[...actors.values()].filter(s=>!s.handle&&!s.closed).length,activeEffects:[...actors.values()].reduce((n,s)=>n+s.players.length,0),attemptedModels:attempted.size,unavailableReasons:Object.fromEntries(reasons),metadata:{entries:metadata.size,bytes:metadataBytes,maxBytes:maxMetadataBytes,refs:[...metadata.values()].reduce((n,r)=>n+r.refs,0)},textures:{entries:textures.size,bytes:textureBytes,maxBytes:maxTextureBytes,refs:[...textures.values()].reduce((n,r)=>n+r.refs,0)},fetches,fetchGate:fetchGate.diagnostics()};},dispose(){if(dead)return;dead=true;controller.abort();fetchGate.dispose();for(const s of [...actors.values()])s.stop();actors.clear();baseLeases.forEach(l=>l.release());baseLeases=[];for(const [key,r]of [...textures])if(!r.loading)destroyTexture(key,r);metadata.clear();metadataBytes=0;textureBytes=0;}};
}
