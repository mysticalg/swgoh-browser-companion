import * as THREE from 'three';
import {createNativeIdleStore, createNativeIdlePlayer} from '../assets/roster-room-animated-idles/player.mjs';
import {createSkinRecoveryStore,createRecoveredIdleStore,createRecoveredIdlePlayer} from '../assets/roster-room-skin-recovery/recovery.mjs';
import {installRecoveredNativeSkins} from './native-idle-skin-recovery.js';
import {createBindingStore,createOwnedIdleCycleStore,createOwnedIdlePlayer} from '../assets/roster-room-owned-idle-bindings/bindings.mjs';
import {classifySourceLoop,createSourceLoopClock} from '../assets/roster-room-loop-playback/policy.mjs';
import {prepareOwnedBindingInputs} from './native-owned-idle-bindings.js';
import {restoreWeightedSourceSkin} from './original-skin.js';
import {createLiveSkeletonUpdateGuard} from './live-skeleton-updates.js';

export const NATIVE_IDLE_CATALOGUE_SHA256 = '6488ee6e1c84dd23e3b3ee4975e1b7da1ef9bd835f33bb73ea64006eeb0adfae';
export const NATIVE_SKIN_RECOVERY_CATALOGUE_SHA256='dc71c9e5451af73757e37413325103fe461ebfa8b93ccde460ae33ecbc66097a';
export const OWNED_IDLE_BINDINGS_CATALOGUE_SHA256='91a6a1e7414a1571c22673436f351b3476a4f46ccd7088be4f5892fd20bd5607';
export const SOURCE_LOOP_POLICY_CATALOGUE_SHA256='4f8d1d987412e048450d4686739593d147a665a51609dd0d80270e612bd98023';
const HASH = /^[a-f0-9]{64}$/;
const get = ['getX','getY','getZ','getW'];
const fail = code => {const error=new Error(code);error.code=code;throw error;};
const mat = values => {
  if(!Array.isArray(values)||values.length!==16||!values.every(Number.isFinite))fail('native-idle-source-matrix-invalid');
  return new THREE.Matrix4().fromArray(values);
};
const difference=(a,b)=>Math.max(...a.map((v,i)=>Math.abs(v-b[i])));
const abort=signal=>signal?.throwIfAborted();
const arrays=box=>({min:box.min.toArray(),max:box.max.toArray()});
const corners=(box,fn)=>{for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z])fn(new THREE.Vector3(x,y,z));};

function nodesFor(gltf,metadata) {
  const nodes=new Map();
  for(const [object,a]of gltf.parser.associations)if(a.nodes!==undefined){
    object.userData.nativeIdleNodeIndex=a.nodes;
    if(!nodes.has(a.nodes))nodes.set(a.nodes,[]);nodes.get(a.nodes).push(object);
  }
  for(const b of metadata.exportNodeBindings){
    const candidates=(nodes.get(b.nodeIndex)||[]).filter(o=>o.userData.nativeBoneName===b.bone);
    if(candidates.length!==1)fail('native-idle-exact-export-node-unavailable');
  }
  return nodes;
}
function cloneNodes(root) {
  const nodes=new Map();root.traverse(o=>{const i=o.userData.nativeIdleNodeIndex;if(i!==undefined){if(!nodes.has(i))nodes.set(i,[]);nodes.get(i).push(o);}});return nodes;
}
function nodeIndex(object){for(;object;object=object.parent)if(object.userData.nativeIdleNodeIndex!==undefined)return object.userData.nativeIdleNodeIndex;return null;}

/** Exact source IDs, not name retargeting. The normalization prefix is composed
 * once at the original source root; the supplied native columns stay intact. */
export function createNativeIdleMatrixAdapter({object,metadata,hasCompetingMixer=()=>false,updateSkeletons=true}) {
  if(typeof updateSkeletons!=='boolean')throw TypeError('Explicit native skeleton update policy required');
  const roots=new Set(metadata.verifiedForestRootIds||[metadata.basis.rootTransformId]);
  const nodes=cloneNodes(object),targets=new Map(),prefix=mat(metadata.basis.exportNormalizationMatrix).multiply(mat(metadata.basis.nativeRootWorldMatrix).invert());
  for(const b of metadata.exportNodeBindings){
    const found=(nodes.get(b.nodeIndex)||[]).filter(n=>n.userData.nativeBoneName===b.bone);
    if(found.length!==1)fail('native-idle-clone-node-identity-mismatch');
    if(!targets.has(b.transformPathId))targets.set(b.transformPathId,[]);targets.get(b.transformPathId).push(found[0]);
  }
  const all=new Set([...targets.values()].flat()), renderTargets=new Map();
  for(const c of metadata.sourceRendererStates?.channels||[]){
    const found=nodes.get(c.exportNodeIndex)||[];
    if(found.length!==1||c.property!=='m_Enabled')fail('native-idle-renderer-state-target-unavailable');
    renderTargets.set(c.sourceRendererId,found[0]);all.add(found[0]);
  }
  return {ownershipKey:object,hasCompetingMixer,
    applyRestPose(){for(const [id,list]of targets){const columns=metadata.restLocalMatrices[id];if(!columns)fail('native-idle-source-rest-local-unavailable');for(const node of list){node.matrix.copy(mat(columns));if(roots.has(id))node.matrix.premultiply(prefix);node.matrixAutoUpdate=false;node.matrixWorldNeedsUpdate=true;}}object.updateMatrixWorld(true);if(updateSkeletons)object.traverse(n=>n.skeleton?.update());},
    captureSourcePose:()=>[...all].map(node=>({node,matrix:node.matrix.clone(),auto:node.matrixAutoUpdate,visible:node.visible})),
    restoreSourcePose(token){for(const r of token){r.node.matrix.copy(r.matrix);r.node.matrixAutoUpdate=r.auto;r.node.visible=r.visible;r.node.matrixWorldNeedsUpdate=true;}object.updateMatrixWorld(true);},
    applySourceLocalMatrices({sourceTransformIds,matrices,rootTransformId,space,prefixOwner}){
      if(space!=='original-unity-prefab-local'||prefixOwner!=='parent'||rootTransformId!==metadata.basis.rootTransformId||matrices.length!==sourceTransformIds.length*16)fail('native-idle-source-frame-contract-mismatch');
      for(let i=0;i<sourceTransformIds.length;i++)for(const node of targets.get(sourceTransformIds[i])||[]){
        node.matrix.fromArray(matrices,i*16);if(roots.has(sourceTransformIds[i]))node.matrix.premultiply(prefix);
        node.matrixAutoUpdate=false;node.matrixWorldNeedsUpdate=true;
      }
      object.updateMatrixWorld(true);if(updateSkeletons)object.traverse(n=>n.skeleton?.update());
    },
    applySourceRendererStates({channels,enabled}){for(let i=0;i<channels.length;i++){const target=renderTargets.get(channels[i].sourceRendererId);if(!target)fail('native-idle-renderer-state-unbound');target.visible=enabled[i];}},
  };
}

function frameApplier(metadata,data,adapter){
  const scratch=new Float32Array(metadata.matrices.constantValues),columns=metadata.matrices.variableColumns;
  return frame=>{for(let i=0;i<columns.length;i++)scratch[columns[i]]=data[frame*columns.length+i];
    if(metadata.sourceRendererStates)adapter.applySourceRendererStates({channels:metadata.sourceRendererStates.channels,enabled:metadata.sourceRendererStates.frames[frame],frame});
    adapter.applySourceLocalMatrices({sourceTransformIds:metadata.sourceTransformIds,matrices:scratch,rootTransformId:metadata.basis.rootTransformId,space:'original-unity-prefab-local',prefixOwner:'parent'});
  };
}

/** Positive weighted affine combinations lie inside the union of their bone
 * envelopes. Test every EMITTED source frame, not just five reference poses.
 * This is conservative mathematical display clearance, not native collision. */
export function measureNativeIdleEnvelope(root,metadata,data,adapter) {
  const meshes=[],p=new THREE.Vector3();root.updateMatrixWorld(true);
  root.traverse(mesh=>{
    if(!mesh.isMesh||!mesh.geometry?.attributes.position)return;
    const position=mesh.geometry.attributes.position;
    if(!mesh.isSkinnedMesh){mesh.geometry.computeBoundingBox();meshes.push({mesh,staticBox:mesh.geometry.boundingBox.clone(),worldBounds:new THREE.Box3(),initialWorld:mesh.matrixWorld.clone(),worldChanges:false});return;}
    const weights=mesh.geometry.attributes.skinWeight,joints=mesh.geometry.attributes.skinIndex,bounds=new Map();let minSum=Infinity,maxSum=0;
    for(let i=0;i<position.count;i++){
      p.fromBufferAttribute(position,i).applyMatrix4(mesh.bindMatrix);let sum=0;
      for(let k=0;k<4;k++){const w=weights[get[k]](i);if(!w)continue;const j=joints[get[k]](i);if(w<0||!mesh.skeleton.bones[j])fail('native-idle-envelope-weight-invalid');sum+=w;if(!bounds.has(j))bounds.set(j,new THREE.Box3());bounds.get(j).expandByPoint(p);}
      minSum=Math.min(minSum,sum);maxSum=Math.max(maxSum,sum);
    }
    meshes.push({mesh,bounds,minSum,maxSum,worldBounds:new THREE.Box3(),initialWorld:mesh.matrixWorld.clone(),worldChanges:false});
  });
  const saved=adapter.captureSourcePose(),apply=frameApplier(metadata,data,adapter),envelope=new THREE.Box3(),body=new THREE.Box3(),boneMatrix=new THREE.Matrix4(),post=new THREE.Matrix4();
  try{
    for(let frame=0;frame<metadata.sourceTime.frames;frame++){
      apply(frame);
      for(const row of meshes){const {mesh}=row;if(difference(mesh.matrixWorld.elements,row.initialWorld.elements)>1e-8)row.worldChanges=true;if(!mesh.visible)continue;
        if(row.staticBox){corners(row.staticBox,v=>{v.applyMatrix4(mesh.matrixWorld);envelope.expandByPoint(v);row.worldBounds.expandByPoint(v);if(mesh.userData.rosterBodyRole!=='verified-prop')body.expandByPoint(v);});continue;}
        const weighted=new THREE.Box3();
        for(const [index,box]of row.bounds){boneMatrix.multiplyMatrices(mesh.skeleton.bones[index].matrixWorld,mesh.skeleton.boneInverses[index]);corners(box,v=>weighted.expandByPoint(v.applyMatrix4(boneMatrix)));}
        for(let axis=0;axis<3;axis++){const low=weighted.min.getComponent(axis),high=weighted.max.getComponent(axis),values=[low*row.minSum,low*row.maxSum,high*row.minSum,high*row.maxSum];weighted.min.setComponent(axis,Math.min(...values));weighted.max.setComponent(axis,Math.max(...values));}
        post.multiplyMatrices(mesh.matrixWorld,mesh.bindMatrixInverse);corners(weighted,v=>{v.applyMatrix4(post);envelope.expandByPoint(v);row.worldBounds.expandByPoint(v);if(mesh.userData.rosterBodyRole!=='verified-prop')body.expandByPoint(v);});
      }
    }
  }finally{adapter.restoreSourcePose(saved);}
  if(envelope.isEmpty()||![...envelope.min.toArray(),...envelope.max.toArray()].every(Number.isFinite))fail('native-idle-envelope-unavailable');
  for(const row of meshes){if(row.worldBounds.isEmpty())continue;if(row.worldChanges){row.mesh.frustumCulled=false;continue;}
    const local=row.worldBounds.clone().expandByScalar(.0001).applyMatrix4(row.mesh.matrixWorld.clone().invert());row.mesh.boundingBox=local;row.mesh.boundingSphere=local.getBoundingSphere(new THREE.Sphere());}
  envelope.expandByScalar(.0001);if(body.isEmpty())fail('native-idle-body-envelope-unavailable');body.expandByScalar(.0001);
  return {...arrays(envelope),body:arrays(body),space:'export-local',coverage:'conservative-positive-weight-envelope-at-every-emitted-source-frame',frames:metadata.sourceTime.frames,continuousAnimatorClaim:false};
}

function restoreSkin(gltf,metadata,basis){
  if(metadata.modelSha256!==basis.modelSha256||metadata.sourceBundleSha256!==basis.sourceBundleSha256
    ||difference(metadata.basis.exportNormalizationMatrix,basis.exportNormalizationMatrix)>1e-9||difference(metadata.basis.nativeRootWorldMatrix,basis.nativeRootWorldMatrix)>1e-9)fail('native-idle-basis-substitution-refused');
  const nodes=nodesFor(gltf,metadata),byNode=new Map(metadata.exportNodeBindings.map(b=>[b.nodeIndex,b])),proofs=new Map(metadata.skinRestorationProof.map(p=>[p.nodeIndex,p]));
  let restoredVertices=0,rigidVertices=0,maxRoundTripError=0;const N=mat(basis.exportNormalizationMatrix);
  gltf.scene.traverse(mesh=>{
    if(!mesh.isMesh)return;const proof=proofs.get(nodeIndex(mesh));if(!proof||!mesh.isSkinnedMesh)fail('native-idle-unproved-renderer-skin');
    const weights=mesh.geometry.attributes.skinWeight,joints=mesh.geometry.attributes.skinIndex;
    if(proof.kind==='recovered-original-single-index'){rigidVertices+=weights.count;return;}
    if(proof.kind==='weighted-original'){
      const rows=metadata.originalSkinInputs.filter(r=>r.renderer===proof.renderer&&(!proof.originalPositionsSha256||r.originalPositionsSha256===proof.originalPositionsSha256));if(rows.length!==1)fail('native-idle-original-renderer-ambiguous');
      const input=rows[0],palette=mesh.skeleton.bones.map(bone=>{const binding=byNode.get(nodeIndex(bone));const found=input.bones.filter(b=>b.transformPathId===binding?.transformPathId);if(found.length>1)fail('native-idle-positive-bone-ambiguous');return found[0]||null;});
      const audit=restoreWeightedSourceSkin({mesh,input,normalization:N,palette,sourceProofMaxError:proof.rawPositionMaxError});
      restoredVertices+=audit.restoredVertices;maxRoundTripError=Math.max(maxRoundTripError,audit.maxRoundTripError);
      mesh.geometry.computeVertexNormals();
    }else if(proof.kind==='original-rigid'){
      for(let i=0;i<weights.count;i++){const active=[];for(let k=0;k<4;k++)if(weights[get[k]](i)>0)active.push([joints[get[k]](i),weights[get[k]](i)]);
        if(active.length!==1||active[0][1]!==1||byNode.get(nodeIndex(mesh.skeleton.bones[active[0][0]]))?.transformPathId!==proof.transformPathId)fail('native-idle-rigid-attachment-mismatch');}
      rigidVertices+=weights.count;
    }else fail('native-idle-original-skin-kind-unavailable');
  });
  return {restoredVertices,rigidVertices,maxRoundTripError};
}

function snapshotModel(root,associations){
 const rows=[];root.traverse(node=>rows.push({node,parent:node.parent,children:[...node.children],matrix:node.matrix.clone(),position:node.position.clone(),quaternion:node.quaternion.clone(),scale:node.scale.clone(),auto:node.matrixAutoUpdate,visible:node.visible,geometry:node.geometry,boundingBox:node.boundingBox?.clone(),boundingSphere:node.boundingSphere?.clone(),frustumCulled:node.frustumCulled,inverses:node.skeleton?.boneInverses.map(m=>m.clone())}));
 const originalAssociations=associations?new Map(associations):null;const original=new Set(rows.map(r=>r.node)),geometry=new Set(rows.map(r=>r.geometry)),skeleton=new Set(rows.map(r=>r.node.skeleton));
 return ()=>{if(originalAssociations){associations.clear();for(const [node,value]of originalAssociations)associations.set(node,value);}const added=[];root.traverse(n=>{if(!original.has(n))added.push(n);});for(const node of added){if(node.geometry&&!geometry.has(node.geometry))node.geometry.dispose();if(node.skeleton&&!skeleton.has(node.skeleton))node.skeleton.dispose();node.removeFromParent();}
 for(const r of rows){if(r.parent&&r.node.parent!==r.parent)r.parent.add(r.node);if(r.node.geometry&&r.node.geometry!==r.geometry)r.node.geometry.dispose();r.node.geometry=r.geometry;if(r.node.isMesh){r.node.boundingBox=r.boundingBox;r.node.boundingSphere=r.boundingSphere;r.node.frustumCulled=r.frustumCulled;}r.node.matrix.copy(r.matrix);r.node.position.copy(r.position);r.node.quaternion.copy(r.quaternion);r.node.scale.copy(r.scale);r.node.matrixAutoUpdate=r.auto;r.node.visible=r.visible;if(r.inverses)r.node.skeleton.boneInverses=r.inverses;}
 for(const r of rows)r.node.children=[...r.children];root.updateMatrixWorld(true);};
}
function measureSourceLoopSeam(root,metadata,data,adapter){const apply=frameApplier(metadata,data,adapter),conversion=mat(metadata.basis.nativeRootWorldMatrix).multiply(mat(metadata.basis.exportNormalizationMatrix).invert()),points=[];const meshes=[];root.traverse(m=>{if(m.isMesh)meshes.push(m);});let maximum=0;apply(0);for(const mesh of meshes)for(let i=0;i<mesh.geometry.attributes.position.count;i++)points.push(mesh.getVertexPosition(i,new THREE.Vector3()).applyMatrix4(mesh.matrixWorld).applyMatrix4(conversion));apply(metadata.sourceTime.frames-1);let n=0;for(const mesh of meshes)for(let i=0;i<mesh.geometry.attributes.position.count;i++){const p=mesh.getVertexPosition(i,new THREE.Vector3()).applyMatrix4(mesh.matrixWorld).applyMatrix4(conversion);maximum=Math.max(maximum,p.distanceTo(points[n++]));}apply(0);return maximum;}

export async function createRosterNativeIdleRuntime({catalogueBytes,resolveAsset,fetcher=fetch,crypto=globalThis.crypto,maxBytes=128*1024**2,allowLoopSeams=false,recoveryCatalogueBytes,resolveRecoveryAsset,ownedCatalogueBytes,resolveOwnedAsset,allowNativeSourceRepeat=false,loopCatalogue,deferLiveSkeletonUpdates=false}={}){
  if(typeof deferLiveSkeletonUpdates!=='boolean')throw TypeError('Explicit live native skeleton update policy required');
  const bytes=catalogueBytes instanceof ArrayBuffer?catalogueBytes:catalogueBytes?.buffer?.slice(catalogueBytes.byteOffset,catalogueBytes.byteOffset+catalogueBytes.byteLength);
  const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
  if(hash!==NATIVE_IDLE_CATALOGUE_SHA256)fail('native-idle-catalogue-fingerprint-mismatch');
  if(typeof allowLoopSeams!=='boolean'||typeof allowNativeSourceRepeat!=='boolean')throw TypeError('Explicit source repeat policy required');if(allowLoopSeams&&!allowNativeSourceRepeat)throw TypeError('Blanket seam bypass removed; use hash-guarded allowNativeSourceRepeat');
  let ownedCatalogue=null,ownedProofs=null,ownedCycles=null;const ownedBudget=ownedCatalogueBytes?Math.max(1,Math.floor(maxBytes/32)):0;
  if(ownedCatalogueBytes){const b=ownedCatalogueBytes instanceof ArrayBuffer?ownedCatalogueBytes:ownedCatalogueBytes.buffer.slice(ownedCatalogueBytes.byteOffset,ownedCatalogueBytes.byteOffset+ownedCatalogueBytes.byteLength);const h=[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');if(h!==OWNED_IDLE_BINDINGS_CATALOGUE_SHA256)fail('native-idle-owned-catalogue-fingerprint-mismatch');ownedCatalogue=JSON.parse(new TextDecoder().decode(b));ownedProofs=createBindingStore({catalogue:ownedCatalogue,resolveAsset:resolveOwnedAsset,fetcher});ownedCycles=createOwnedIdleCycleStore({catalogue:ownedCatalogue,createNativeIdleStore,resolveAsset:resolveOwnedAsset,fetcher,maxBytes:ownedBudget});}
  let recoveryCatalogue=null,recoveryStore=null,recoveryCycles=null;
  if(recoveryCatalogueBytes){const b=recoveryCatalogueBytes instanceof ArrayBuffer?recoveryCatalogueBytes:recoveryCatalogueBytes.buffer.slice(recoveryCatalogueBytes.byteOffset,recoveryCatalogueBytes.byteOffset+recoveryCatalogueBytes.byteLength);const h=[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');if(h!==NATIVE_SKIN_RECOVERY_CATALOGUE_SHA256)fail('native-idle-recovery-catalogue-fingerprint-mismatch');recoveryCatalogue=JSON.parse(new TextDecoder().decode(b));const skinBudget=Math.max(1,Math.floor(maxBytes/16)),cycleBudget=Math.max(1,Math.floor(maxBytes/4));recoveryStore=createSkinRecoveryStore({catalogue:recoveryCatalogue,resolveAsset:resolveRecoveryAsset,fetcher,maxBytes:skinBudget});recoveryCycles=createRecoveredIdleStore({catalogue:recoveryCatalogue,resolveAsset:resolveRecoveryAsset,fetcher,maxBytes:cycleBudget});}
  const catalogue=JSON.parse(new TextDecoder().decode(bytes)),store=createNativeIdleStore({catalogue,resolveAsset,fetcher,maxBytes:recoveryCatalogue?Math.max(1,maxBytes-ownedBudget-Math.max(1,Math.floor(maxBytes/16))-Math.max(1,Math.floor(maxBytes/4))):Math.max(1,maxBytes-ownedBudget)});let dead=false;const preparationTimings=[];
  const unsupported=(reason)=>({available:false,reason});
  async function prepare({entry,record,gltf,basis,signal}){
    const owned=Boolean(ownedCatalogue?.models[record.modelKey]),recovered=!owned&&Boolean(recoveryCatalogue?.models[record.modelKey]),row=(owned?ownedCatalogue:recovered?recoveryCatalogue:catalogue).models[record.modelKey],selectedStore=owned?ownedCycles:recovered?recoveryCycles:store;
    if(dead)fail('native-idle-runtime-disposed');
    if(row?.status!=='source-cycle-ready')return unsupported(row?.reason||'native-idle-source-cycle-unavailable');
    if(row.modelSha256!==record.modelSha256||!row.definitions.includes(entry.definition))return unsupported('native-idle-exact-model-cycle-unavailable');
    let held,recoveryHeld,ownedProof,ownedInputs,installed,rollback,repeatReceipt;const timing={modelKey:record.modelKey,recovered,cycleMs:0,skinAcquireMs:0,restoreMs:0,seamMs:0,envelopeMs:0,totalMs:0};const started=performance.now();let stage=started;
    try{
      held=await selectedStore.acquire(record.modelKey,{signal});timing.cycleMs=performance.now()-stage;abort(signal);let metadata=held.metadata;const variant=metadata.variants.find(v=>v.modelSha256===record.modelSha256&&v.receiptSha256===basis.receiptSha256&&v.priorSourcePoseSha256===basis.poseEvidence.sha256);
      if(!variant)return unsupported('native-idle-original-skin-receipt-unavailable');
      if(!allowNativeSourceRepeat&&metadata.proof.wrapSeamMaxVertexDisplacement>.01)return unsupported('native-idle-source-repeat-not-enabled');
      rollback=snapshotModel(gltf.scene,gltf.parser.associations);stage=performance.now();if(owned){ownedProof=await ownedProofs.acquire(record.modelKey,{modelSha256:record.modelSha256,signal});ownedInputs=prepareOwnedBindingInputs({gltf,metadata,proofLease:ownedProof});metadata=ownedInputs.metadata;}if(recovered){recoveryHeld=await recoveryStore.acquire(record.modelKey,{modelSha256:record.modelSha256,signal});timing.skinAcquireMs=performance.now()-stage;stage=performance.now();abort(signal);installed=installRecoveredNativeSkins({gltf,metadata,recovery:recoveryHeld,basis});metadata=installed.metadata;}
      const skinAudit=restoreSkin(gltf,metadata,basis),adapter=createNativeIdleMatrixAdapter({object:gltf.scene,metadata});
      adapter.applyRestPose();const apply=frameApplier(metadata,held.data,adapter);apply(0);timing.restoreMs=performance.now()-stage;stage=performance.now();
      const loopSeam=(recovered||owned)?measureSourceLoopSeam(gltf.scene,metadata,held.data,adapter):metadata.proof.wrapSeamMaxVertexDisplacement;timing.seamMs=performance.now()-stage;stage=performance.now();if(loopSeam>.01){if(!allowNativeSourceRepeat)fail('native-idle-source-repeat-not-enabled');const receipt=classifySourceLoop({catalogue:loopCatalogue,modelKey:record.modelKey,sourceMetadataSha256:row.sha256,modelSha256:record.modelSha256,clipTreeSha256:metadata.clipTreeSha256,mode:'raw-source-repeat'});const state=receipt.states.find(s=>s.default)||receipt.states[0];const check=createSourceLoopClock({receipt,state:{machine:state.machine,index:state.index},parameterPolicy:'serialized-controller-defaults'});check.dispose();repeatReceipt=Object.freeze({receipt,parameterPolicy:'serialized-controller-defaults',state:{machine:state.machine,index:state.index},playbackClock:'unchanged-parent-source-grid-clock',appAuthoredSourceRepeat:true,nativeLoopCorrectionApplied:false});}
      const envelope=measureNativeIdleEnvelope(gltf.scene,metadata,held.data,adapter);timing.envelopeMs=performance.now()-stage;apply(0);abort(signal);
      const skinReceipt={mode:variant.skinMode,originalWeightedSkinRestored:true,basisReceiptSha256:variant.receiptSha256,priorSourcePoseSha256:variant.priorSourcePoseSha256,sourceBundleSha256:metadata.sourceBundleSha256,...(recovered?{recoveryOverlaySha256:recoveryHeld.recoveryOverlaySha256,recoveredSkinsInstalled:true}:{}),...(owned?{bindingProofSha256:ownedProof.proofSha256,bindingInputsInstalled:true,registeredSourceTransformIds:ownedInputs.registeredSourceTransformIds}:{})};
      installed?.commit();let released=false;const templateLease=held,templateProof=ownedProof;held=null;ownedProof=null;
      return {available:true,envelope,skinAudit,packingSource:{modelSha256:record.modelSha256,sourceCycleSha256:row.sha256,sourceMatricesRawSha256:metadata.matrices.rawSha256,sourceBundleSha256:metadata.sourceBundleSha256,basisReceiptSha256:variant.receiptSha256,priorSourcePoseSha256:variant.priorSourcePoseSha256,recoveryOverlaySha256:recovered?row.skinReceiptSha256:null,frames:metadata.sourceTime.frames},semanticAliases:installed?.semanticAliases,
        nativePose:{verified:true,applied:true,modelSha256:record.modelSha256,legacyPoseSha256:record.poseSha256,sha256:row.sha256,time:metadata.sourceTime.start,clipStart:metadata.sourceTime.start,clipStop:metadata.sourceTime.stop,
          source:/homescr|detail/i.test(metadata.clipName)?'native-home':'native-standing',name:metadata.clipName,binding:'original-source-native-idle-cycle',baked:false,limitations:metadata.limitations},
        async createAnimation({object,phaseSeed,signal,hasCompetingMixer}){
          if(released||dead)fail('native-idle-template-released');
          const skeletonGuard=deferLiveSkeletonUpdates?createLiveSkeletonUpdateGuard(object):null;
          let player,adapter;try{adapter=createNativeIdleMatrixAdapter({object,metadata,hasCompetingMixer,updateSkeletons:!deferLiveSkeletonUpdates});player=await (owned?createOwnedIdlePlayer:recovered?createRecoveredIdlePlayer:createNativeIdlePlayer)({catalogue:owned?ownedCatalogue:recoveryCatalogue,proofLease:templateProof,sourceIdentity:ownedInputs?.sourceIdentity,createNativeIdlePlayer,store:selectedStore,modelKey:record.modelKey,modelSha256:record.modelSha256,skinReceipt,adapter,signal,phaseSeed});skeletonGuard?.synchronize();}catch(error){try{skeletonGuard?.synchronize();}finally{skeletonGuard?.dispose();}throw error;}
          const sourceReceipt=Object.freeze({schema:'roster-native-idle-lease/1',verified:true,modelSha256:record.modelSha256,sourceCycleSha256:row.sha256,catalogueSha256:NATIVE_IDLE_CATALOGUE_SHA256,basisReceiptSha256:variant.receiptSha256,priorSourcePoseSha256:variant.priorSourcePoseSha256,sourceBundleSha256:metadata.sourceBundleSha256,originalWeightedSkinRestored:true,matrixSpace:'original-unity-prefab-local',binding:'exact-source-transform-ids',...(owned?{ownedBindingCatalogueSha256:OWNED_IDLE_BINDINGS_CATALOGUE_SHA256,bindingProofSha256:row.proofSha256,bindingInputsInstalled:true}:{}),...(repeatReceipt?{sourceRepeatPolicy:repeatReceipt,sourceRepeatPolicyCatalogueSha256:SOURCE_LOOP_POLICY_CATALOGUE_SHA256}:{}),...(recovered?{recoveryCatalogueSha256:NATIVE_SKIN_RECOVERY_CATALOGUE_SHA256,recoveryOverlaySha256:row.skinReceiptSha256,recoveredSkinsInstalled:true}:{})});
          let reduced=false;return {verified:true,sourceReceipt,update:dt=>player.update(dt),seek:t=>player.seek(t),setPaused:v=>player.setPaused(v),setVisible:v=>player.setVisible(v),setReducedMotion:v=>{if(Boolean(v)!==reduced){reduced=Boolean(v);player.setReducedMotion(reduced);}},
            captureRestPose(){const saved=adapter.captureSourcePose();try{adapter.applyRestPose();return adapter.captureSourcePose();}finally{adapter.restoreSourcePose(saved);}},
            getDiagnostics:()=>({...player.getDiagnostics(),originalWeightedSkinRestored:true,envelope,wrapSeamMaxVertexDisplacement:loopSeam,sourceRepeatPolicy:repeatReceipt||null,ownedBindingQualification:ownedInputs?{absentBindings:ownedInputs.absentBindings,detachedSourceTransforms:ownedInputs.detachedSourceTransforms}:null,normals:'regenerated-from-restored-source-positions',...(skeletonGuard?{liveSkeletonUpdates:skeletonGuard.diagnostics()}:{})}),dispose(){try{player.dispose();skeletonGuard?.synchronize();}finally{skeletonGuard?.dispose();}}};
        },
        release(){if(released)return;released=true;templateLease.release();templateProof?.release();}};
    }catch(error){timing.failure=String(error.code||error.message||error.name).slice(0,200);rollback?.();if(signal?.aborted)throw error;return unsupported(error.code||'native-idle-source-restoration-failed');}
    finally{held?.release();recoveryHeld?.release();ownedProof?.release();timing.totalMs=performance.now()-started;if(preparationTimings.length>=512)preparationTimings.shift();preparationTimings.push(timing);}
  }
  return {prepare,admissionFor({definition,modelKey,modelSha256}){const r=(ownedCatalogue?.models[modelKey]?ownedCatalogue:recoveryCatalogue?.models[modelKey]?recoveryCatalogue:catalogue).models[modelKey];return r?.status==='source-cycle-ready'&&r.modelSha256===modelSha256&&r.definitions.includes(definition);},coverage:()=>Object.entries({...catalogue.models,...recoveryCatalogue?.models,...ownedCatalogue?.models}).map(([modelKey,r])=>({modelKey,...r})),diagnostics:()=>{const b=store.getDiagnostics(),r=recoveryCycles?.getDiagnostics(),s=recoveryStore?.getDiagnostics(),o=ownedCycles?.getDiagnostics(),p=ownedProofs?.diagnostics();return {...b,bytes:b.bytes+(r?.bytes||0)+(s?.bytes||0)+(o?.bytes||0),activeLeases:b.activeLeases+(r?.activeLeases||0)+(s?.leases||0)+(o?.activeLeases||0)+(p?.leases||0),maxBytes,preparationTimings:preparationTimings.map(t=>({...t})),recoveredCycles:r,recoveredSkins:s,ownedCycles:o,ownedProofs:p,destroyed:dead,allowLoopSeams,allowNativeSourceRepeat};},dispose(){if(dead)return;dead=true;store.dispose();recoveryCycles?.dispose();recoveryStore?.dispose();ownedCycles?.dispose();ownedProofs?.dispose();}};
}
