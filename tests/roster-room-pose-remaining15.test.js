import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import {webcrypto} from 'node:crypto';
import {createRemainingPoseEvidence,validateNativeReceipt} from '../assets/roster-room-pose-remaining15/provider-overlay.js';
import {replayNativeLocal,float32Hex} from '../assets/roster-room-pose-remaining15/native-replay.js';
const root=new URL('../',import.meta.url),read=p=>readFile(new URL(p,root)),json=async p=>JSON.parse(await read(p));
const catalogueBytes=await read('assets/roster-room-pose-remaining15/catalogue.json'),baseCatalogueBytes=await read('assets/roster-room-source-evidence/catalogue.json'),inputBytes=await read('assets/roster-room-pose-remaining15/source/primary-input-scope.json'),nativeProofBytes=await read('assets/roster-room-pose-remaining15/source/native-math.json');
const published=await json('dist/character-models/manifest.json');
const catalogue=JSON.parse(catalogueBytes),proof=JSON.parse(nativeProofBytes),make=()=>createRemainingPoseEvidence({catalogueBytes,baseCatalogueBytes,inputBytes,nativeProofBytes,crypto:webcrypto});
const scope=(definition,r)=>({definition,modelKey:r.modelKey,modelSha256:r.modelSha256,sourceTime:r.sourceTime,sourcePoseReceiptSha256:r.sourcePoseReceiptSha256});
const input=m=>({position:m.rawPosition,quaternion:m.rawQuaternion,scale:m.rawScale,...(m.sourceEuler?{eulerDegrees:m.sourceEuler.degrees,rotationOrder:4,units:'degrees'}:{})});
test('all 15 exact model/source poses and 445 native matrices replay bit-for-bit without norm-threshold admission',async()=>{
 const e=await make();let count=0,eulers=0,flagged=0;
 for(const [definition,r] of Object.entries(catalogue.records)){const s=scope(definition,r),p=await e.decodePose(s,await read('assets/roster-room-pose-remaining15/'+r.file));await e.verifyModelBytes(s,await read('dist/character-models/'+published.models[r.modelKey].file));
  assert.equal(p.sourceTime,0);assert.equal(p.presentationHoldTime,0);assert.ok(p.geometryProof.maxOriginalSourceReplayError<2e-6);
  if(['BAILORGANA','SERGEANTMELSHI'].includes(definition))assert.ok(p.sourceSample.direct.some(b=>b.property==='euler'&&b.affectsExportedSkin===true));
  for(const m of p.localMatrices){assert.equal(float32Hex(e.matrixFor(s,p,m.transformPathId,input(m))),float32Hex(m.nativeLocalMatrix));count++;if(m.sourceEuler)eulers++;}
  for(const v of p.validationChannels)if(v.channel.property==='quaternion'){const m=p.localMatrices.find(m=>m.transformPathId===v.transformPathId);assert.ok(Math.abs(m.rawQuaternionNorm-1)>.001);assert.ok(Math.max(...m.nativeLocalMatrix.map((v,i)=>Math.abs(v-m.rawTrsConstructorMatrix[i])))>.001);assert.throws(()=>e.matrixFor(s,p,m.transformPathId,{...input(m),quaternion:m.nativeStoredQuaternion}));flagged++;}
 }
 assert.equal(count,445);assert.equal(eulers,17);assert.equal(flagged,12);assert.equal(e.coverage.ready,15);e.dispose();
});
test('adversarial source arithmetic matches installed native goldens, including native tiny/zero behavior',()=>{
 for(const m of proof.adversarial){const v=replayNativeLocal(m.rawPosition,m.rawQuaternion,m.rawScale,proof);assert.equal(float32Hex(v.nativeStoredQuaternion),float32Hex(m.nativeStoredQuaternion));assert.equal(float32Hex(v.nativeLocalMatrix),float32Hex(m.nativeLocalMatrix));}
 assert.equal(proof.epsilon,Math.fround(1e-30));assert.notDeepEqual(proof.adversarial[3].nativeLocalMatrix,proof.adversarial[3].rawTrsConstructorMatrix);
});
test('reject wrong matrix/pose/model/clip/sample/order and stop after disposal without touching shared objects',async()=>{
 const e=await make(),r=catalogue.records.BAILORGANA,s=scope('BAILORGANA',r),bytes=await read('assets/roster-room-pose-remaining15/'+r.file),p=await e.decodePose(s,bytes),m=p.localMatrices.find(m=>m.sourceEuler&&m.sourceEuler.degrees.some(v=>v!==0));
 for(const changed of [{definition:'HANSOLO'},{modelSha256:'0'.repeat(64)},{sourceTime:1},{sourcePoseReceiptSha256:'0'.repeat(64)},{avatarTreeSha256:'0'.repeat(64)},{clipTreeSha256:'0'.repeat(64)},{sourceBundleSha256:'0'.repeat(64)}])assert.throws(()=>e.receiptFor({...s,...changed}));
 for(const changed of [{rotationOrder:0},{units:'radians'},{eulerDegrees:m.sourceEuler.radians},{position:[m.rawPosition[0]+.125,...m.rawPosition.slice(1)]}])assert.throws(()=>e.matrixFor(s,p,m.transformPathId,{...input(m),...changed}));
 const bad=structuredClone(p);bad.localMatrices[0].nativeLocalMatrix[0]+=.001;assert.throws(()=>validateNativeReceipt(bad,proof));await assert.rejects(e.decodePose(s,new TextEncoder().encode(JSON.stringify(bad))));
 await assert.rejects(e.verifyModelBytes(s,new Uint8Array([0])));await assert.rejects(createRemainingPoseEvidence({catalogueBytes,baseCatalogueBytes,inputBytes,nativeProofBytes:new Uint8Array([1]),crypto:webcrypto}));
 e.dispose();e.dispose();assert.throws(()=>e.matrixFor(s,p,m.transformPathId,input(m)));await assert.rejects(e.decodePose(s,bytes));
});
test('Iden exact weighted body and ID10 head paths remain distinct despite identical leaf names',async()=>{
 const e=await make(),r=catalogue.records.IDENVERSIOEMPIRE,s=scope('IDENVERSIOEMPIRE',r),p=await e.decodePose(s,await read('assets/roster-room-pose-remaining15/'+r.file)),a=p.pathAliases.find(a=>a.sharedExportLabel==='headJNT');assert.equal(a.candidates.length,2);
 const body=a.candidates.find(c=>c.sourceTransformPathId==='-2069399238036106088'),droid=a.candidates.find(c=>c.sourceTransformPathId==='-9165300880560250524');assert.ok(body&&droid);assert.equal(body.nativeBoneNodeIndex,17);assert.equal(droid.nativeBoneNodeIndex,0);assert.ok(body.skinConsumers.some(c=>c.positiveInfluences>0));assert.ok(droid.skinConsumers.some(c=>c.positiveInfluences>0));
 assert.equal(e.boneTargetsFor(s,p,body.sourceTransformPathId)[0].nodeIndex,17);assert.equal(e.boneTargetsFor(s,p,droid.sourceTransformPathId)[0].nodeIndex,0);
 const m=p.localMatrices.find(m=>m.transformPathId===body.sourceTransformPathId);assert.ok(m);assert.throws(()=>e.matrixFor(s,p,droid.sourceTransformPathId,input(m)));e.dispose();
});
