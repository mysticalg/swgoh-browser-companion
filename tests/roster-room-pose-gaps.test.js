import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import {webcrypto} from 'node:crypto';
import {createRosterPoseGapOverlay,validatePoseStructure} from '../assets/roster-room-pose-gaps/provider-overlay.js';
const root=new URL('../',import.meta.url),read=p=>readFile(new URL(p,root));
const catalogueBytes=await read('assets/roster-room-pose-gaps/catalogue.json'),baseCatalogueBytes=await read('assets/roster-room-source-evidence/catalogue.json'),gapsBytes=await read('assets/roster-room-pose-gaps/source/primary-input-scope.json');
const published=JSON.parse(await read('dist/character-models/manifest.json'));
const catalogue=JSON.parse(catalogueBytes),gaps=JSON.parse(gapsBytes),make=()=>createRosterPoseGapOverlay({catalogueBytes,baseCatalogueBytes,gapsBytes,crypto:webcrypto});
const scope=g=>({definition:g.definition,modelKey:g.modelKey,modelSha256:g.modelSha256,legacyPoseSha256:g.legacyPoseSha256});
test('all exact 43 identities decode, retain source times, and carry per-model restored-skin evidence',async()=>{
 const a=await make();let bound=0,unbound=0;
 for(const gap of gaps.records){const rec=a.receiptFor(scope(gap)),p=await a.decodePose(scope(gap),await read('assets/roster-room-pose-gaps/'+rec.file));await a.verifyModelBytes(scope(gap),await read('dist/character-models/'+published.models[gap.modelKey].file));
  assert.equal(p.priorSourceReceiptSha256,gap.sourcePoseReceiptSha256);assert.equal(p.sourceBundleSha256,gap.sourceBundleSha256);
  if(gap.clipTreeSha256)assert.equal(p.clipTreeSha256,gap.clipTreeSha256);
  assert.equal(p.presentationTime,0);assert.equal(p.sourceSample.unresolvedDirect.length,0);assert.equal(p.sourceSample.muscles.length,95);assert.equal(p.geometryProof.renderers.reduce((n,r)=>n+r.vertices,0),p.geometryProof.vertices);assert.ok(p.geometryProof.maxSourceReplayError<2e-6);
  for(const b of p.gapResolutions){if(b.resolution.status==='bound')bound++;else{unbound++;assert.equal(b.resolution.affectsExportedSkin,false);assert.equal(b.resolution.transformPathId,null);}}
  if(['ENFYSNEST','NIGHTSISTERZOMBIE'].includes(gap.definition)){assert.equal(p.sourceTime,p.clipStop);assert.ok(p.sourceTime>0);assert.ok(p.sampling.streamed.every(x=>x.policy==='exact-authored-key'||x.coefficients.slice(0,3).every(v=>v===0)));}else assert.equal(p.sourceTime,0);
  assert.equal(p.nativeEvaluation.fullAnimatorParity,false);
 }
 assert.equal(bound,16);assert.equal(unbound,757);assert.equal(a.coverage.geometrySourceReplayVerified,43);a.dispose();
});
test('model, legacy, Avatar, clip, catalogue and CRC substitutions fail closed; disposal owns no shared resources',async()=>{
 const a=await make(),g=gaps.records[0],s=scope(g),rec=a.receiptFor(s),bytes=await read('assets/roster-room-pose-gaps/'+rec.file),p=JSON.parse(bytes);
 for(const changed of [{modelSha256:'0'.repeat(64)},{modelKey:'han'},{definition:'HANSOLO'},{legacyPoseSha256:'0'.repeat(64)},{avatarTreeSha256:'0'.repeat(64)},{clipTreeSha256:'0'.repeat(64)}])assert.throws(()=>a.receiptFor({...s,...changed}));
 await assert.rejects(a.decodePose(s,new TextEncoder().encode(JSON.stringify({...p,clipTreeSha256:'0'.repeat(64)}))));
 await assert.rejects(a.verifyModelBytes(s,new Uint8Array([1,2,3])));
 await assert.rejects(createRosterPoseGapOverlay({catalogueBytes:new Uint8Array([1]),baseCatalogueBytes,gapsBytes,crypto:webcrypto}));
 const bad=structuredClone(p);bad.sourceSample.unboundDirect[0].pathCrc=bad.avatarSkeletonIds[0];assert.throws(()=>validatePoseStructure(bad));
 const bad2=structuredClone(p);bad2.hierarchy[0].localMatrix[0]=NaN;assert.throws(()=>validatePoseStructure(bad2));
 const bad3=structuredClone(p);bad3.sourceSample.direct[0].pathCrc=1;assert.throws(()=>validatePoseStructure(bad3));
 a.dispose();a.dispose();assert.throws(()=>a.receiptFor(s));await assert.rejects(a.decodePose(s,bytes));
});
test('weighted Euler and rigid attachments remain explicit and source-selected new own idles differ from legacy',async()=>{
 const a=await make();
 for(const definition of ['CALKESTIS','IG11']){const g=gaps.records.find(g=>g.definition===definition),rec=a.receiptFor(scope(g)),p=await a.decodePose(scope(g),await read('assets/roster-room-pose-gaps/'+rec.file));assert.equal(p.states[0].name,'Homescreen Idle');assert.equal(p.states[0].cycleOffset,0);assert.match(p.clipSelection,/new exact own/);assert.equal(p.legacyPoseSha256,g.legacyPoseSha256);}
 const gap=gaps.records.find(g=>g.definition==='DARTHTALON'),rec=a.receiptFor(scope(gap)),p=await a.decodePose(scope(gap),await read('assets/roster-room-pose-gaps/'+rec.file));const e=p.sourceSample.direct.find(c=>c.attribute===4);assert.equal(e.role,'weighted-skin-bone');assert.equal(e.nativeEulerConversion.rotationOrder,4);assert.equal(e.nativeEulerConversion.icallRva,'0xB37D0');assert.ok(p.exportNodeBindings.some(n=>n.transformPathId===e.transformPathId));a.dispose();
});
