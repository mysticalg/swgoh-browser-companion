import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';
import {webcrypto,createHash} from 'node:crypto';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createRosterRoomSourceProvider} from '../roster-room-source-provider.js';
import {NATIVE_IDLE_CATALOGUE_SHA256,createRosterNativeIdleRuntime,createNativeIdleMatrixAdapter} from '../roster-room/native-idle-runtime.js';
import {measureNativeReferencePackingBounds} from '../roster-room/native-packing-reference.js';
import {projectConfirmedRosterScope} from '../roster-room/projection.js';

const root=fileURLToPath(new URL('../',import.meta.url)),read=p=>fs.readFile(path.join(root,p));
const catalogue=JSON.parse(await read('assets/roster/catalogue.json')),bindings=JSON.parse(await read('assets/cantina/roster-models.json')),
 manifest=JSON.parse(await read('dist/character-models/manifest.json')),sourceBytes=await read('assets/roster-room-source-evidence/catalogue.json'),sources=JSON.parse(sourceBytes),
 idleBytes=await read('assets/roster-room-animated-idles/catalogue.json'),idle=JSON.parse(idleBytes);
function textureFreeGlb(bytes){
 const v=new DataView(bytes),size=v.getUint32(12,true),doc=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,size)));
 doc.images=[];doc.textures=[];doc.materials=(doc.materials||[]).map(m=>({name:m.name,doubleSided:m.doubleSided,pbrMetallicRoughness:{baseColorFactor:m.pbrMetallicRoughness?.baseColorFactor,metallicFactor:0,roughnessFactor:1}}));
 let text=JSON.stringify(doc);text+=' '.repeat((4-text.length%4)%4);const body=new TextEncoder().encode(text),tail=new Uint8Array(bytes,20+size),out=new Uint8Array(20+body.length+tail.length),h=new DataView(out.buffer);
 h.setUint32(0,0x46546c67,true);h.setUint32(4,2,true);h.setUint32(8,out.length,true);h.setUint32(12,body.length,true);h.setUint32(16,0x4e4f534a,true);out.set(body,20);out.set(tail,20+body.length);return out.buffer;
}
async function fixture(options={}){
 const {fixtureFetchHook,...providerOptions}=options;const loader=new GLTFLoader(),requests=[];
 const provider=await createRosterRoomSourceProvider({catalogue,bindings,manifest,catalogueBytes:sourceBytes,nativeIdleCatalogueBytes:idleBytes,
  baseURL:'http://fixture.invalid/starwars/character-models/manifest.json',evidenceBaseURL:'http://fixture.invalid/starwars/assets/roster-room-source-evidence/',
  crypto:webcrypto,maxTemplates:0,animateNativeIdles:true,...providerOptions,
  loader:{parseAsync:(bytes,base)=>loader.parseAsync(textureFreeGlb(bytes),base)},
  async fetcher(url,{signal}={}){signal?.throwIfAborted();const u=new URL(url);assert.equal(u.origin,'http://fixture.invalid');assert(u.pathname.startsWith('/starwars/'));const p=u.pathname.slice('/starwars/'.length),file=p.startsWith('character-models/')?'dist/'+p:p;assert(file.startsWith('dist/character-models/')||file.startsWith('assets/roster-room-'));requests.push(file);const raw=await read(file);await fixtureFetchHook?.({file,signal});signal?.throwIfAborted();return new Response(raw);}});
 return {provider,requests};
}
function originalSourceProbePoints(lease,metadata){
 const meshes=[];lease.object.traverse(m=>{if(m.isMesh)meshes.push(m);});meshes.sort((a,b)=>a.userData.nativeIdleNodeIndex-b.userData.nativeIdleNodeIndex);
 const conversion=new THREE.Matrix4().fromArray(metadata.basis.nativeRootWorldMatrix).multiply(new THREE.Matrix4().fromArray(metadata.basis.exportNormalizationMatrix).invert()),all=[];
 lease.object.updateMatrixWorld(true);for(const mesh of meshes){mesh.skeleton?.update();for(let i=0;i<mesh.geometry.attributes.position.count;i++)all.push(mesh.getVertexPosition(i,new THREE.Vector3()).applyMatrix4(mesh.matrixWorld).applyMatrix4(conversion).toArray());}
 return metadata.proof.probeVertexIndices.map(i=>all[i]);
}
function points(lease){
 lease.object.updateMatrixWorld(true);const out=[];lease.object.traverse(m=>{if(!m.isMesh)return;m.skeleton?.update();for(let i=0;i<m.geometry.attributes.position.count;i+=Math.max(1,Math.floor(m.geometry.attributes.position.count/32))){const p=m.getVertexPosition(i,new THREE.Vector3()).applyMatrix4(m.matrixWorld);out.push(p.toArray());}});return out;
}
const motion=(a,b)=>Math.max(...a.flatMap((p,i)=>p.map((v,j)=>Math.abs(v-b[i][j]))));

test('pinned original idle catalogue and diverse original GPU skins really move without changing native scale', {timeout:120000},async()=>{
 assert.equal(createHash('sha256').update(idleBytes).digest('hex'),NATIVE_IDLE_CATALOGUE_SHA256);
 const {provider}=await fixture(),result=[];
 for(const key of ['han','bb8','mandalorian','b1_battledroid']){
  const row=sources.models[key],lease=await provider.acquire({definition:row.definitions[0]});
  assert.equal(lease.pending,undefined,key+': '+lease.reason);assert(lease.animation,key+': '+JSON.stringify(lease.animationUnavailable));assert.equal(lease.pose.baked,false);assert.equal(lease.packingBounds,undefined);assert.equal(lease.animation.verified,true);assert.equal(lease.animation.sourceReceipt.modelSha256,lease.modelSha256);assert.equal(lease.animation.sourceReceipt.sourceCycleSha256,lease.pose.sha256);assert.equal(lease.animation.sourceReceipt.catalogueSha256,NATIVE_IDLE_CATALOGUE_SHA256);assert(Object.isFrozen(lease.animation.sourceReceipt));
  assert.equal(lease.animation.getDiagnostics().originalWeightedSkinRestored,true);assert.equal(lease.scaleContract.roomScale,1);
  assert(lease.bodyBounds.verified);assert.equal(lease.bodyBounds.space,'export-local');assert(lease.animationEnvelope.frames>30);
  const metadata=JSON.parse(await read('assets/roster-room-animated-idles/'+idle.models[key].file));let maxNativeError=0;
  const phase=lease.animation.getDiagnostics().phase,duration=metadata.sourceTime.duration;
  for(const sample of metadata.proof.samples.slice(0,4)){
   const elapsed=((sample.frame/metadata.sourceTime.rate-phase*duration)%duration+duration)%duration+1e-8;
   lease.animation.seek(elapsed);assert.equal(lease.animation.getDiagnostics().sourceFrame,sample.frame);
   const actual=originalSourceProbePoints(lease,metadata);for(let i=0;i<actual.length;i++)for(let j=0;j<3;j++)maxNativeError=Math.max(maxNativeError,Math.abs(actual[i][j]-sample.probeVertices[i][j]));
  }
  assert(maxNativeError<.00003,key+' original native source replay '+maxNativeError);
  const before=points(lease);lease.animation.seek((lease.pose.clipStop-lease.pose.clipStart)*.37);const after=points(lease),moved=motion(before,after);assert(moved>1e-5,key+' real weighted vertices did not move');
  for(const p of after)for(let axis=0;axis<3;axis++)assert(p[axis]>=lease.animationEnvelope.min[axis]-.00001&&p[axis]<=lease.animationEnvelope.max[axis]+.00001,key+' escaped full frame envelope');
  result.push({key,moved,maxNativeError,height:lease.scaleContract.toWorldLength(lease.anatomy.soleToHead),envelope:lease.animationEnvelope});lease.release();
 }
 assert.equal(provider.diagnostics().retainedBytes,0);assert.equal(provider.diagnostics().idlePayload.activeLeases,0);provider.destroy();assert.equal(provider.diagnostics().idlePayload.bytes,0);
 await fs.mkdir(path.join(root,'work/roster-room-idle-integration'),{recursive:true});await fs.writeFile(path.join(root,'work/roster-room-idle-integration/deformation.json'),JSON.stringify({passed:true,result},null,2));
});

test('idle lifecycle is per-clone, paused/reduced/hidden time holds, source leases clean up on release', {timeout:60000},async()=>{
 const {provider}=await fixture(),definition=sources.models.mandalorian.definitions[0];
 const a=await provider.acquire({definition,animationIdentity:'account-a:exact-instance'}),b=await provider.acquire({definition,animationIdentity:'account-b:exact-instance'});
 assert(a.animation&&b.animation);const askins=[],bskins=[];a.object.traverse(n=>{if(n.skeleton)askins.push(n.skeleton);});b.object.traverse(n=>{if(n.skeleton)bskins.push(n.skeleton);});assert(askins.every(s=>!bskins.includes(s)));
 a.animation.setPaused(true);const pause=points(a);a.animation.update(1);assert.deepEqual(points(a),pause);
 a.animation.setPaused(false);a.animation.setVisible(false);a.animation.update(1);assert.deepEqual(points(a),pause);
 a.animation.setVisible(true);a.animation.setReducedMotion(true);const reduced=points(a);a.animation.update(1);assert.deepEqual(points(a),reduced);
 a.animation.setReducedMotion(false);a.animation.update(.5);assert(motion(reduced,points(a))>1e-5);
 const bbefore=points(b);a.release();a.release();assert.deepEqual(points(b),bbefore);assert.equal(provider.diagnostics().activeLeases,1);b.release();provider.destroy();assert.equal(provider.diagnostics().retainedBytes,0);assert.equal(provider.diagnostics().idlePayload.activeLeases,0);assert.equal(provider.diagnostics().idlePayload.bytes,0);
});

test('unsupported skin evidence and unresolved loop correction keep honest static native poses', {timeout:60000},async()=>{
 const {provider}=await fixture({ownedIdleBindings:false});
 const blocked=Object.entries(idle.models).find(([k,r])=>k==='anakinknight'&&r.status!=='source-cycle-ready'&&sources.models[k]&&r.definitions?.length);
 assert(blocked);const [key]=blocked,lease=await provider.acquire({definition:sources.models[key].definitions[0]});assert.equal(lease.pending,undefined,key+': '+lease.reason);assert.equal(lease.animation,undefined);assert(lease.animationUnavailable.reason);assert.equal(lease.pose.baked,true);lease.release();
 const seam=Object.entries(idle.models).find(([k,r])=>r.status==='source-cycle-ready'&&k==='batcher');assert(seam);const s=await provider.acquire({definition:sources.models.batcher.definitions[0]});assert.equal(s.pending,undefined,s.reason);assert.equal(s.animation,undefined);assert.equal(s.animationUnavailable.reason,'native-idle-source-repeat-not-enabled');s.release();provider.destroy();
});

test('explicit held collection maps every confirmed character to animated or honest static coverage', {timeout:240000},async t=>{
 if(!process.env.ROSTER_ROOM_IDLE_CACHED_STATUS){t.skip('Explicit held confirmed roster fixture required');return;}
 const file=path.resolve(process.env.ROSTER_ROOM_IDLE_CACHED_STATUS);assert.equal(path.basename(file),'handoff-final-idle-status.json');
 const raw=await fs.readFile(file),saved=JSON.parse(raw.toString('utf8').replace(/^\uFEFF/,'')),fields=['instanceId','definition','definitionId','type','loaned','borrowed','preview','temporary','npc','isNpc','owned','isOwned'];
 const frames=saved.accountBalances.accounts.map(p=>({source:'confirmed-snapshot',confirmed:true,profile:{allyCode:p.allyCode,snapshotRevision:p.snapshotRevision,syncedAt:p.syncedAt,rosterCount:p.rosterCount,roster:p.roster.map(r=>Object.fromEntries(fields.filter(k=>k in r).map(k=>[k,r[k]])))}}));
 const projection=projectConfirmedRosterScope(frames,{mode:'union',accounts:frames.map(f=>f.profile.allyCode)},catalogue);assert(projection.completeScope);assert.equal(projection.entries.length,214);
 const {provider}=await fixture({maxTemplates:8,allowNativeSourceRepeat:process.env.ROSTER_ROOM_SOURCE_REPEAT==='1',exactBodyPacking:process.env.ROSTER_ROOM_EXACT_BODY_PACKING==='1'}),animated=[],staticRows=[],pending=[],held=[];let next=0;
 async function worker(){while(next<projection.entries.length){const entry=projection.entries[next++],lease=await provider.acquire(entry);if(lease.pending)pending.push({definition:entry.definition,reason:lease.reason});else if(lease.animation){if(process.env.ROSTER_ROOM_EXACT_BODY_PACKING==='1'&&lease.animation.sourceReceipt.ownedBindingCatalogueSha256===undefined&&lease.animation.sourceReceipt.sourceRepeatPolicy===undefined){assert.equal(lease.packingBounds?.schema,'native-roster-exact-cycle-body-packing/1',entry.definition);assert.equal(lease.packingBounds.sourceReceipt.modelSha256,lease.modelSha256);}lease.animation.update(.1);animated.push({definition:entry.definition,modelSha256:lease.modelSha256,frame:lease.animation.getDiagnostics().sourceFrame});held.push(lease);}else{staticRows.push({definition:entry.definition,reason:lease.animationUnavailable?.reason});held.push(lease);}}}
 await Promise.all([worker(),worker()]);assert.equal(provider.diagnostics().activeLeases,held.length);const heldDiagnostics=provider.diagnostics();for(const lease of held){lease.animation?.setVisible(false);lease.animation?.setPaused(true);}for(const lease of held){lease.animation?.setVisible(true);lease.animation?.setPaused(false);lease.animation?.update(.1);}for(const lease of held)lease.release();
 provider.destroy();assert.equal(provider.diagnostics().retainedBytes,0);assert.equal(provider.diagnostics().idlePayload.bytes,0);
 const report={fixtureSha256:createHash('sha256').update(raw).digest('hex'),confirmedUniqueCharacters:projection.entries.length,animatedCount:animated.length,staticCount:staticRows.length,pendingCount:pending.length,concurrentLoaders:2,exactBodyPacking:process.env.ROSTER_ROOM_EXACT_BODY_PACKING==='1',allowNativeSourceRepeat:process.env.ROSTER_ROOM_SOURCE_REPEAT==='1',heldDiagnostics,animated,static:staticRows,pending,diagnostics:provider.diagnostics(),claim:'Exact held collection only; static/native-source gaps remain visible, no fabricated animation'};
 await fs.mkdir(path.join(root,'work/roster-room-idle-integration'),{recursive:true});await fs.writeFile(path.join(root,'work/roster-room-idle-integration/'+(animated.length===198?'collection-coverage.json':process.env.ROSTER_ROOM_SOURCE_REPEAT==='1'?'collection-coverage-expanded.json':'collection-coverage-bindings-default.json')),JSON.stringify(report,null,2));assert.equal(pending.length,0);assert.equal(animated.length+staticRows.length,214);assert(animated.length>100);
});


test('catalogue substitution is rejected, cancellation does not retain skin or CPU leases, bounded CPU failure stays static', {timeout:90000},async()=>{
 const changed=Uint8Array.from(idleBytes);changed[20]^=1;
 await assert.rejects(createRosterNativeIdleRuntime({catalogueBytes:changed,crypto:webcrypto,resolveAsset:p=>p}),/native-idle-catalogue-fingerprint-mismatch/);
 const aborter=new AbortController();let payloadReached=false;
 const {provider}=await fixture({fixtureFetchHook:({file})=>{if(file.startsWith('assets/roster-room-animated-idles/')&&file.endsWith('.gz')){payloadReached=true;aborter.abort();}}});
 const lease=await provider.acquire({definition:'HANSOLO'},{signal:aborter.signal});assert(payloadReached);assert(lease.pending);assert.equal(provider.diagnostics().activeLeases,0);assert.equal(provider.diagnostics().acquiring,0);assert.equal(provider.diagnostics().retainedBytes,0);assert.equal(provider.diagnostics().idlePayload.activeLeases,0);provider.destroy();assert.equal(provider.diagnostics().idlePayload.bytes,0);
 const limited=await fixture({nativeIdleMaxBytes:1}),fallback=await limited.provider.acquire({definition:'HANSOLO'});assert.equal(fallback.pending,undefined,fallback.reason);assert.equal(fallback.animation,undefined);assert.equal(fallback.pose.baked,true);assert(fallback.animationUnavailable.reason);fallback.release();limited.provider.destroy();assert.equal(limited.provider.diagnostics().idlePayload.bytes,0);
});

test('source semantic body envelope excludes proven props without deleting original weapons', {timeout:60000},async()=>{
 const {provider}=await fixture();const lease=await provider.acquire({definition:'HANSOLO'});assert(lease.animation);
 const meshes=[];lease.object.traverse(m=>{if(m.isMesh)meshes.push(m);});
 const props=meshes.filter(m=>m.userData.rosterBodyRole==='verified-prop');assert(props.length>0,'original rifle/pistol prop must remain rendered');assert(props.every(m=>m.geometry.attributes.position.count>0));assert(lease.bodyBounds.excludedPropRenderers.length>0);
 assert(meshes.every(m=>['verified-prop','verified-anatomy','ambiguous-included'].includes(m.userData.rosterBodyRole)));assert(lease.bodyBounds.min.every(Number.isFinite)&&lease.bodyBounds.max.every(Number.isFinite));
 for(let axis=0;axis<3;axis++){assert(lease.bodyBounds.min[axis]>=lease.animationEnvelope.min[axis]);assert(lease.bodyBounds.max[axis]<=lease.animationEnvelope.max[axis]);}
 lease.release();provider.destroy();
});


test('recovered single-index skins deform exact original meshes, retain renderer states and extra native nodes', {timeout:120000},async()=>{
 const recovered=JSON.parse(await read('assets/roster-room-skin-recovery/catalogue.json')),{provider}=await fixture(),result=[];
 for(const key of ['captainrex','bobafett','seventhsister','raccoon']){
  const row=recovered.models[key],lease=await provider.acquire({definition:row.definitions[0]});assert.equal(lease.pending,undefined,key+': '+lease.reason);assert(lease.animation,key+': '+JSON.stringify(lease.animationUnavailable));
  assert.equal(lease.animation.sourceReceipt.recoveryOverlaySha256,row.skinReceiptSha256);assert.equal(lease.animation.sourceReceipt.recoveredSkinsInstalled,true);
  const metadata=JSON.parse(await read('assets/roster-room-skin-recovery/'+row.file)),parts=[];lease.object.traverse(m=>{if(m.userData.recoveredOriginalSkin)parts.push(m);});assert(parts.length>0);assert(parts.every(m=>m.isSkinnedMesh&&m.userData.recoveredOriginalSkin.overlaySha256===row.skinReceiptSha256));
  // Producer probe order retains the source GLB renderer order; only the exact
  // newly recovered original nodes are added, not replacement character rigs.
  let maxNativeError=0;const phase=lease.animation.getDiagnostics().phase,duration=metadata.sourceTime.duration;
  for(const sample of metadata.proof.samples.slice(0,4)){const elapsed=((sample.frame/metadata.sourceTime.rate-phase*duration)%duration+duration)%duration+1e-8;lease.animation.seek(elapsed);const actual=originalSourceProbePoints(lease,metadata);for(let i=0;i<actual.length;i++)for(let j=0;j<3;j++)maxNativeError=Math.max(maxNativeError,Math.abs(actual[i][j]-sample.probeVertices[i][j]));}
  assert(maxNativeError<.00003,key+' native recovered replay '+maxNativeError);const a=points(lease);lease.animation.seek(duration*.37);const moved=motion(a,points(lease));assert(moved>1e-5);result.push({key,recoveredParts:parts.length,maxNativeError,moved,sourceSeam:lease.animation.getDiagnostics().wrapSeamMaxVertexDisplacement});lease.release();
 }
 provider.destroy();assert.equal(provider.diagnostics().idlePayload.bytes,0);assert.equal(provider.diagnostics().retainedBytes,0);await fs.writeFile(path.join(root,'work/roster-room-idle-integration/recovered-deformation.json'),JSON.stringify({passed:true,result},null,2));
});


test('exact original reference geometry offers opt-in narrower body packing without altering source or motion envelopes', {timeout:120000},async()=>{
 const {provider}=await fixture({referenceBodyPacking:true}),rows=[];
 for(const key of ['han','vader','bb8','b1_battledroid','mandalorian','yodagrandmaster','raccoon']){
  const row=sources.models[key],lease=await provider.acquire({definition:row.definitions[0]});assert.equal(lease.pending,undefined,key+': '+lease.reason);assert(lease.animation,key+': '+JSON.stringify(lease.animationUnavailable));
  // Provider captures exact original reference frame before deterministic actor
  // phase begins; all current animated geometry remains untouched by metadata.
  const before=points(lease),full=JSON.stringify(lease.animationEnvelope),packing=lease.packingBounds;assert(packing);assert.equal(packing.sourceTime,lease.pose.clipStart);assert.equal(packing.method,'exact-visible-source-body-vertices-at-reference-pose');
  assert.equal(packing.modelSha256,lease.modelSha256);assert.equal(packing.poseSha256,lease.pose.sha256);assert.equal(packing.collisionSafeForAnimatedCycle,false);assert.equal(packing.geometryUnchanged,true);assert(packing.vertices>0);assert.deepEqual(points(lease),before);assert.equal(JSON.stringify(lease.animationEnvelope),full);
  const width=packing.max[0]-packing.min[0],safeWidth=lease.bodyBounds.max[0]-lease.bodyBounds.min[0];assert(width<=safeWidth+.0001,key+' exact pose exceeds cycle body envelope');rows.push({key,referenceBodyWidth:width,cycleBodyWidth:safeWidth,reduction:1-width/safeWidth,propsPreserved:packing.excludedProps.length,ambiguousIncluded:packing.ambiguousRenderers.length});lease.release();
 }
 assert(rows.filter(r=>r.reduction>.1).length>=3);provider.destroy();await fs.writeFile(path.join(root,'work/roster-room-idle-integration/packing-reference-audit.json'),JSON.stringify({rows,qualification:'Exact current source-reference whole-body span, NOT shoulder-only anatomy nor safe complete animated collision footprint; parent owns layout'},null,2));
});


test('reference packing handles honest static source poses and conservatively includes ambiguous geometry', {timeout:60000},async()=>{
 const {provider}=await fixture({referenceBodyPacking:true}),lease=await provider.acquire({definition:sources.models.batcher.definitions[0]});assert.equal(lease.pending,undefined,lease.reason);assert.equal(lease.animation,undefined);assert(lease.packingBounds);assert.equal(lease.packingBounds.poseSha256,lease.pose.sha256);assert.equal(lease.packingBounds.geometryUnchanged,true);lease.release();provider.destroy();
 const object=new THREE.Group(),body=new THREE.Mesh(new THREE.BoxGeometry(2,1,1),new THREE.MeshBasicMaterial()),weapon=new THREE.Mesh(new THREE.BoxGeometry(20,1,1),new THREE.MeshBasicMaterial());object.add(body,weapon);weapon.userData.rosterBodyRole='verified-prop';
 const pose={verified:true,modelSha256:'1'.repeat(64),sha256:'2'.repeat(64),time:0,source:'native-standing'},packing=measureNativeReferencePackingBounds({object,record:{modelSha256:pose.modelSha256},pose,sourceRef:'synthetic ambiguity-only fixture'});assert.equal(packing.max[0]-packing.min[0],2);assert.equal(packing.ambiguousRenderers.length,1);assert.equal(packing.excludedProps.length,1);assert.equal(object.children.length,2);object.traverse(n=>{n.geometry?.dispose();n.material?.dispose();});
});


test('seven exact native cycles compare every emitted frame body X extrema without geometry or clock changes', {timeout:120000},async()=>{
 const {provider}=await fixture({referenceBodyPacking:true}),recovered=JSON.parse(await read('assets/roster-room-skin-recovery/catalogue.json')),rows=[];
 for(const key of ['han','vader','bb8','b1_battledroid','mandalorian','yodagrandmaster','raccoon']){
  const row=sources.models[key],lease=await provider.acquire({definition:row.definitions[0]});assert(lease.animation);lease.animation.setPaused(true);const before=points(lease),source=recovered.models[key]||idle.models[key],prefix=recovered.models[key]?'assets/roster-room-skin-recovery/':'assets/roster-room-animated-idles/',metadata=JSON.parse(await read(prefix+source.file));
  // Additional source nodes were installed only from their exact original IDs;
  // preserve those IDs in this offline adapter, not a leaf-name retarget.
  const extra=[];lease.object.traverse(n=>{if(n.userData.originalSourceTransformId)extra.push({nodeIndex:n.userData.nativeIdleNodeIndex,transformPathId:n.userData.originalSourceTransformId,bone:n.userData.nativeBoneName});});metadata.exportNodeBindings.push(...extra);
  const adapter=createNativeIdleMatrixAdapter({object:lease.object,metadata}),prior=adapter.captureSourcePose(),raw=gunzipSync(await read(prefix+metadata.matrices.file));assert.equal(createHash('sha256').update(raw).digest('hex'),metadata.matrices.rawSha256);const data=new Float32Array(raw.buffer,raw.byteOffset,raw.byteLength/4),scratch=new Float32Array(metadata.matrices.constantValues),columns=metadata.matrices.variableColumns,meshes=[];lease.object.traverse(m=>{if(m.isMesh&&m.userData.rosterBodyRole!=='verified-prop')meshes.push(m);});
  let minX=Infinity,maxX=-Infinity,vertices=0;const p=new THREE.Vector3(),started=performance.now();
  try{for(let frame=0;frame<metadata.sourceTime.frames;frame++){
   for(let i=0;i<columns.length;i++)scratch[columns[i]]=data[frame*columns.length+i];if(metadata.sourceRendererStates)adapter.applySourceRendererStates({channels:metadata.sourceRendererStates.channels,enabled:metadata.sourceRendererStates.frames[frame]});adapter.applySourceLocalMatrices({sourceTransformIds:metadata.sourceTransformIds,matrices:scratch,rootTransformId:metadata.basis.rootTransformId,space:'original-unity-prefab-local',prefixOwner:'parent'});
   for(const mesh of meshes){let visible=true;for(let n=mesh;n;n=n.parent)if(!n.visible){visible=false;break;}if(!visible)continue;mesh.skeleton?.update();for(let i=0;i<mesh.geometry.attributes.position.count;i++){mesh.getVertexPosition(i,p).applyMatrix4(mesh.matrixWorld);minX=Math.min(minX,p.x);maxX=Math.max(maxX,p.x);vertices++;}}
  }}finally{adapter.restoreSourcePose(prior);}const elapsedMs=performance.now()-started;
  assert.deepEqual(points(lease),before);const actualWidth=maxX-minX,safeWidth=lease.bodyBounds.max[0]-lease.bodyBounds.min[0],referenceWidth=lease.packingBounds.max[0]-lease.packingBounds.min[0];assert(minX>=lease.bodyBounds.min[0]-.0001&&maxX<=lease.bodyBounds.max[0]+.0001);assert(actualWidth>=referenceWidth-.0001);rows.push({key,modelSha256:lease.modelSha256,sourceCycleSha256:lease.pose.sha256,sourceMatricesRawSha256:metadata.matrices.rawSha256,basisReceiptSha256:lease.animation.sourceReceipt.basisReceiptSha256,recoveryOverlaySha256:lease.animation.sourceReceipt.recoveryOverlaySha256||null,bodyRolePolicy:'source-verified-props-excluded-ambiguous-included-v1',frames:metadata.sourceTime.frames,vertices,elapsedMs,actualCycleMinX:minX,actualCycleMaxX:maxX,actualCycleWidth:actualWidth,referenceWidth,conservativeWidth:safeWidth,cycleReduction:1-actualWidth/safeWidth,referenceUnsafeCycleOverhang:Math.max(0,lease.packingBounds.min[0]-minX,maxX-lease.packingBounds.max[0])});lease.release();
 }
 provider.destroy();await fs.writeFile(path.join(root,'work/roster-room-idle-integration/exact-cycle-body-span-audit.json'),JSON.stringify({rows,qualification:'Exact source-weighted visible body vertices at EVERY emitted playback frame, export-local X only; no claim between emitted frames or unsupported shader displacement; all props remain rendered'},null,2));
});


test('exact BODY-X provider option uses precomputed spans without replacing full body/prop bounds or geometry', {timeout:60000},async()=>{
 const {provider}=await fixture({exactBodyPacking:true});for(const key of ['vader','bb8','mandalorian','bobafett','captainrex']){const lease=await provider.acquire({definition:sources.models[key].definitions[0]});assert.equal(lease.pending,undefined,lease.reason);assert(lease.animation);const p=lease.packingBounds;assert.equal(p.schema,'native-roster-exact-cycle-body-packing/1');assert.equal(p.sourceReceipt.modelSha256,lease.modelSha256);assert.equal(p.poseSha256,lease.pose.sha256);assert.equal(p.min[1],lease.bodyBounds.min[1]);assert.equal(p.max[2],lease.bodyBounds.max[2]);assert(p.min[0]>=lease.bodyBounds.min[0]-1e-7&&p.max[0]<=lease.bodyBounds.max[0]+1e-7);assert(p.max[0]-p.min[0]<lease.bodyBounds.max[0]-lease.bodyBounds.min[0]);assert.equal(p.geometryUnchanged,true);lease.animation.update(.2);lease.release();}
 const outOfScope=await provider.acquire({definition:sources.models.han.definitions[0]});assert(outOfScope.animation);assert.equal(outOfScope.packingBounds.schema,'native-roster-reference-packing/1');outOfScope.release();
 const staticLease=await provider.acquire({definition:sources.models.batcher.definitions[0]});assert.equal(staticLease.animation,undefined);assert.equal(staticLease.packingBounds.schema,'native-roster-reference-packing/1');staticLease.release();provider.destroy();assert.equal(provider.diagnostics().retainedBytes,0);assert.equal(provider.diagnostics().idlePayload.bytes,0);
});


test('two exact owned bindings restore original weighted skins, source forest and independent clocks', {timeout:60000},async()=>{
 const {provider}=await fixture({exactBodyPacking:true});const out=[];
 for(const key of ['anakinknight','leia_princess']){const row=sources.models[key],lease=await provider.acquire({definition:row.definitions[0]});assert.equal(lease.pending,undefined,key+': '+lease.reason);assert(lease.animation,key+': '+JSON.stringify({unavailable:lease.animationUnavailable,timings:provider.diagnostics().idlePayload.preparationTimings}));assert.equal(lease.animation.sourceReceipt.bindingInputsInstalled,true);assert(lease.animation.sourceReceipt.bindingProofSha256);const metadata=JSON.parse(await read('assets/roster-room-owned-idle-bindings/models/'+key+'.json')),phase=lease.animation.getDiagnostics().phase,duration=metadata.sourceTime.duration;let error=0;
 for(const sample of metadata.proof.samples.slice(0,4)){const elapsed=((sample.frame/metadata.sourceTime.rate-phase*duration)%duration+duration)%duration+1e-8;lease.animation.seek(elapsed);const actual=originalSourceProbePoints(lease,metadata);for(let i=0;i<actual.length;i++)for(let j=0;j<3;j++)error=Math.max(error,Math.abs(actual[i][j]-sample.probeVertices[i][j]));}assert(error<.00003,key+' original probes '+error);const a=points(lease);lease.animation.update(.4);assert(motion(a,points(lease))>1e-5);assert.equal(lease.packingBounds.schema,'native-roster-reference-packing/1');out.push({key,error,qualification:lease.animation.getDiagnostics().ownedBindingQualification});lease.release();}
 provider.destroy();assert.equal(provider.diagnostics().idlePayload.activeLeases,0);assert.equal(provider.diagnostics().idlePayload.bytes,0);await fs.writeFile(path.join(root,'work/roster-room-idle-integration/two-owned-bindings.json'),JSON.stringify({passed:true,out},null,2));
});

test('source repetition is opt-in hash-qualified unchanged sample playback with explicit controller-default policy', {timeout:60000},async()=>{
 const a=await fixture(),b=await fixture({allowNativeSourceRepeat:true});for(const key of ['geonosian_soldier','bossk','jangofett']){const definition=sources.models[key].definitions[0],before=await a.provider.acquire({definition});assert.equal(before.animation,undefined);before.release();const after=await b.provider.acquire({definition});assert.equal(after.pending,undefined,key+': '+after.reason);assert(after.animation,key+': '+JSON.stringify(after.animationUnavailable));const policy=after.animation.sourceReceipt.sourceRepeatPolicy;assert.equal(policy.parameterPolicy,'serialized-controller-defaults');assert.equal(policy.appAuthoredSourceRepeat,true);assert.equal(policy.nativeLoopCorrectionApplied,false);assert.equal(policy.receipt.mode,'raw-source-repeat');assert.equal(policy.playbackClock,'unchanged-parent-source-grid-clock');const recoveredCatalogue=JSON.parse(await read('assets/roster-room-skin-recovery/catalogue.json')),r=recoveredCatalogue.models[key]||idle.models[key],prefix=recoveredCatalogue.models[key]?'assets/roster-room-skin-recovery/':'assets/roster-room-animated-idles/',metadata=JSON.parse(await read(prefix+r.file)),phase=after.animation.getDiagnostics().phase,duration=metadata.sourceTime.duration;let error=0;for(const sample of metadata.proof.samples.slice(0,4)){after.animation.seek(((sample.frame/metadata.sourceTime.rate-phase*duration)%duration+duration)%duration+1e-8);const actual=originalSourceProbePoints(after,metadata);for(let i=0;i<actual.length;i++)for(let j=0;j<3;j++)error=Math.max(error,Math.abs(actual[i][j]-sample.probeVertices[i][j]));}assert(error<.00003,key+' repeated original source probe '+error);const first=points(after);after.animation.update(.37);assert(motion(first,points(after))>1e-5);after.animation.seek(100);after.animation.update(.1);after.release();}a.provider.destroy();b.provider.destroy();assert.equal(b.provider.diagnostics().idlePayload.activeLeases,0);
});


test('repeat policy never changes existing admitted native matrices or clock selection', {timeout:60000},async()=>{
 const a=await fixture(),b=await fixture({allowNativeSourceRepeat:true});for(const key of ['vader','bb8','mandalorian','captainrex']){const definition=sources.models[key].definitions[0],old=await a.provider.acquire({definition}),next=await b.provider.acquire({definition});assert(old.animation&&next.animation);assert.equal(next.animation.sourceReceipt.sourceRepeatPolicy,undefined);for(const t of [0,.2,1.1,50.9]){old.animation.seek(t);next.animation.seek(t);assert.equal(old.animation.getDiagnostics().sourceFrame,next.animation.getDiagnostics().sourceFrame);assert.deepEqual(points(next),points(old));}old.release();next.release();}a.provider.destroy();b.provider.destroy();
});
