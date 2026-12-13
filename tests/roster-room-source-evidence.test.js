import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash,webcrypto} from 'node:crypto';
import * as THREE from 'three';
import {createRosterSourceEvidence,validateReceipt,BASIS,CATALOGUE_SHA256} from '../assets/roster-room-source-evidence/provider-evidence.js';
import {createNativeScaleContract} from '../cantina-native-scale.js';
const root=new URL('../',import.meta.url), read=path=>readFile(new URL(path,root)), json=async path=>JSON.parse(await read(path));
const bytes=await read('assets/roster-room-source-evidence/catalogue.json'), catalogue=JSON.parse(bytes), identities=await json('assets/roster-room-source-evidence/source/primary-identities.json');
const published=await json('dist/character-models/manifest.json');
const parent={verified:true,basisId:BASIS,roomMatrix:new THREE.Matrix4().toArray(),sourceRef:'Test authored native-unit display stage; no original room claim'};
const make=()=>createRosterSourceEvidence({catalogueBytes:bytes,parent,crypto:webcrypto});
const scope=r=>({definition:r.definitions[0],modelKey:r.modelKey,modelSha256:r.modelSha256});
const sha=b=>createHash('sha256').update(b).digest('hex');

test('all 351 pinned primary bytes, normalization roots and provider contracts preserve original species units',async()=>{
  assert.equal(sha(bytes),CATALOGUE_SHA256);assert.equal(identities.length,351);
  const adapter=await make();let exceptional=0;
  for (const identity of identities) {
    const row=catalogue.models[identity.modelKey], s=scope(row);
    assert.equal(row.modelSha256,identity.modelSha256);assert.equal(row.primaryPoseSha256,identity.poseSha256);
    const model=await read('dist/character-models/'+published.models[row.modelKey].file);
    await adapter.verifyModelBytes(s,model);
    const doc=JSON.parse(model.subarray(20,20+model.readUInt32LE(12)).toString());
    const node=doc.nodes.find(n=>n.extras?.nativeBoneName?.toLowerCase()===`unit.char_${row.modelKey}_pre`.toLowerCase());assert.ok(node);
    const matrix=new THREE.Matrix4().fromArray(node.matrix),scale=new THREE.Vector3();matrix.decompose(new THREE.Vector3(),new THREE.Quaternion(),scale);
    const reflection=scale.toArray().some(v=>v<0)?{verified:true,axis:['x','y','z'][scale.toArray().findIndex(v=>v<0)],policy:'preserve-inner-export',sourceRef:'pinned original exporter'}:undefined;
    const contract=createNativeScaleContract({source:{verified:true,normalized:true,...s,nodeName:node.name,scale:scale.toArray(),matrix:node.matrix,sourceRef:'exact GLB',reflection},reference:adapter.referenceFor(s)});
    assert.ok(Math.abs(contract.outerScale-row.nativeActorScale/row.exporterNormalizationScale)<1e-10);
    assert.ok(Math.abs(contract.toWorldLength(row.anatomy.height/contract.outerScale)-row.anatomy.height)<1e-10);
    if (row.nativeActorScale!==1) {exceptional++;assert.equal(row.modelKey,'malak');}
    const pose=await read(`assets/roster-room-source-evidence/${row.poseEvidence.file}`);assert.equal(sha(pose),row.poseEvidence.sha256);
    assert.equal(sha(await read('dist/character-models/'+published.models[row.modelKey].animation.file)),identity.poseSha256);
  }
  assert.equal(exceptional,1);adapter.dispose();
});
test('reject substituted identities, sources, Avatars, transforms, parents and post-disposal use',async()=>{
  const a=await make(),r=catalogue.models.vader,s=scope(r);
  for (const changed of [{modelSha256:'0'.repeat(64)},{definition:'HANSOLO'},{sourceBundleSha256:'0'.repeat(64)},{avatarTreeSha256:'0'.repeat(64)},{modelKey:'mandalorian_beskar'}]) assert.throws(()=>a.referenceFor({...s,...changed}));
  await assert.rejects(a.verifyModelBytes(s,new Uint8Array([1,2,3])));
  for (const field of ['nativeRootWorldMatrix','exportNormalizationMatrix','modelToNativeMatrix']) {const bad=structuredClone(r);bad[field][0]*=1.2;assert.throws(()=>validateReceipt(bad));}
  const bad=structuredClone(r);bad.modelToNativeMatrix[13]=NaN;assert.throws(()=>validateReceipt(bad));
  await assert.rejects(createRosterSourceEvidence({catalogueBytes:new Uint8Array([1]),parent,crypto:webcrypto}));
  await assert.rejects(createRosterSourceEvidence({catalogueBytes:bytes,crypto:webcrypto}));
  await assert.rejects(createRosterSourceEvidence({catalogueBytes:bytes,parent:{...parent,roomMatrix:[...parent.roomMatrix].fill(0)},crypto:webcrypto}));
  const ref=a.referenceFor(s);ref.roomMatrix[0]=10;assert.equal(a.referenceFor(s).roomMatrix[0],1);
  a.dispose();a.dispose();assert.throws(()=>a.referenceFor(s));
});
test('source-derived renderer probes match every original geometry without mesh-name guessing',async()=>{
  const a=await make();let parts=0;
  for (const r of Object.values(catalogue.models)) for (const semantic of r.semanticRenderers) {
    const sig=semantic.signature,values=new Float32Array(sig.count*3);sig.indices.forEach((i,n)=>values.set(sig.values.slice(n*3,n*3+3),i*3));
    const mesh={geometry:{attributes:{position:new THREE.BufferAttribute(values,3)}}};
    // An identical sampled signature must either uniquely identify a renderer
    // or reject; never silently choose the first overlapping part.
    const run=()=>a.semanticFor({entry:{definition:r.definitions[0]},record:r,mesh});
    const result=run();assert.equal(result.role,semantic.role);assert.deepEqual([...result.soleVertices],semantic.soleVertices);
    parts++;
  }
  assert.ok(parts>351);a.dispose();
});
test('pose coverage is explicitly independent of unit basis and dynamic-skin certification',()=>{
  const rows=Object.values(catalogue.models),count=key=>rows.filter(r=>r.poseEvidence[key]).length;
  assert.equal(rows.length,351);assert.equal(count('staticPrefabReferenceVerified'),351);
  assert.equal(count('ownControllerOrigin'),347);assert.equal(count('nativeSingleStateEvaluation'),344);assert.equal(count('completeDirectBindings'),274);assert.equal(count('legacyDynamicSkinCertified'),0);
  assert.equal(rows.filter(r=>r.primaryLegacyHumanoid).length,218);
  for (const key of ['calkestisscrapper','ig11_nurse','jabba_gl','palpatine_gl_pre']) {assert.equal(catalogue.models[key].verified,true);assert.equal(catalogue.models[key].poseEvidence.ownControllerOrigin,false);}
});
