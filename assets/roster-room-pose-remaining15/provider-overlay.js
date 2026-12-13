import {float32Hex,replayNativeLocal} from './native-replay.js';
export const CATALOGUE_SHA256='946754a178ed34582faa8a950379877c7ff8f086fbfcbc07955f574f7d33b60a';
export const INPUT_SHA256='adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37';
export const MATH_SHA256='518a4bcc4cc19c9e8e308dfdb7618a1dbc4d354203152be3834b5eb8db52a85a';
export const BASE_SHA256='c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0';
const fail=m=>{throw new TypeError(m);};
const digest=async(b,c)=>[...new Uint8Array(await c.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');
const freeze=v=>{if(v&&typeof v==='object'){Object.values(v).forEach(freeze);Object.freeze(v);}return v;};
/** Structural verification follows exact byte pins; it is not a provenance substitute. */
export function validateNativeReceipt(p,proof){
 if(p.schema!=='roster-room-pose-math/v1'||p.presentationHoldTime!==0||!Number.isFinite(p.sourceTime))fail('source-matrix-schema-invalid');
 const ids=new Map(p.hierarchy.map(n=>[n.transformPathId,n]));if(ids.size!==p.hierarchy.length)fail('duplicate-source-transform-id');
 const seen=new Set();
 for(const m of p.localMatrices){if(!ids.has(m.transformPathId)||seen.has(m.transformPathId)||ids.get(m.transformPathId).path!==m.sourcePath)fail('source-matrix-path-invalid');seen.add(m.transformPathId);
  if(float32Hex([...m.rawPosition,...m.rawQuaternion,...m.rawScale])!==m.rawTrsFloat32Hex)fail('source-input-drift');const actual=replayNativeLocal(m.rawPosition,m.rawQuaternion,m.rawScale,proof);
  if(float32Hex(actual.nativeStoredQuaternion)!==float32Hex(m.nativeStoredQuaternion)||float32Hex(actual.nativeLocalMatrix)!==float32Hex(m.nativeLocalMatrix))fail('native-matrix-replay-mismatch');
  if(m.sourceEuler){const e=m.sourceEuler;if(e.rotationOrder!==4||e.degreesToRadiansConstant!==proof.degreesConstant||!e.bdaIcallAgreementBitExact||float32Hex(e.quaternion)!==float32Hex(m.rawQuaternion)||float32Hex(e.degrees.map(x=>Math.fround(Math.fround(x)*proof.degreesConstant)))!==float32Hex(e.radians))fail('source-euler-proof-invalid');}
 }
 for(const b of p.exportNodeBindings)if(!ids.has(b.transformPathId)||b.referenceWorldMaxError>1e-7||!Number.isInteger(b.nodeIndex))fail('source-export-binding-invalid');
 for(const alias of p.pathAliases)for(const c of alias.candidates){if(!p.exportNodeBindings.some(b=>b.nodeIndex===c.nativeBoneNodeIndex&&b.transformPathId===c.sourceTransformPathId&&b.sourcePath===c.sourcePath))fail('alias-source-id-mismatch');for(const step of c.sourcePathTraversal){if(!step.orderedChildTransformPathIds.includes(step.uniqueMatchedTransformPathId))fail('original-path-traversal-invalid');}}
 return true;
}
/** No fetches, mixers, account state, bone edits or shared-resource disposal. */
export async function createRemainingPoseEvidence({catalogueBytes,baseCatalogueBytes,inputBytes,nativeProofBytes,crypto=globalThis.crypto}={}){
 if(!crypto?.subtle||await digest(catalogueBytes,crypto)!==CATALOGUE_SHA256||await digest(baseCatalogueBytes,crypto)!==BASE_SHA256||await digest(inputBytes,crypto)!==INPUT_SHA256||await digest(nativeProofBytes,crypto)!==MATH_SHA256)fail('native-matrix-evidence-fingerprint-mismatch');
 const decode=b=>JSON.parse(new TextDecoder().decode(b)),catalogue=freeze(decode(catalogueBytes)),base=decode(baseCatalogueBytes),proof=freeze(decode(nativeProofBytes)),trusted=new WeakSet();let dead=false;
 function receiptFor(scope){if(dead)fail('native-matrix-overlay-disposed');const r=catalogue.records[scope?.definition];if(!r||r.modelKey!==scope.modelKey||r.modelSha256!==scope.modelSha256||r.sourceTime!==scope.sourceTime)fail('exact-model-or-source-time-mismatch');for(const k of ['legacyPoseSha256','sourcePoseReceiptSha256','sourceBundleSha256','avatarTreeSha256','controllerTreeSha256','clipTreeSha256'])if(scope[k]!==undefined&&scope[k]!==r[k])fail('native-source-substitution');if(!base.models[r.modelKey]?.definitions.includes(scope.definition)||base.models[r.modelKey].modelSha256!==r.modelSha256)fail('base-unit-binding-mismatch');return r;}
 function checked(scope,p){receiptFor(scope);if(!trusted.has(p)||p.definition!==scope.definition||p.modelSha256!==scope.modelSha256)fail('decoded-native-source-pose-required');}
 return Object.freeze({receiptFor,coverage:catalogue.coverage,
  async decodePose(scope,bytes){const r=receiptFor(scope);if(await digest(bytes,crypto)!==r.sha256)fail('native-pose-receipt-bytes-mismatch');if(dead)fail('native-matrix-overlay-disposed');const p=decode(bytes);for(const k of ['definition','modelKey','modelSha256','legacyPoseSha256','sourcePoseReceiptSha256','sourceBundleSha256','avatarTreeSha256','controllerTreeSha256','clipTreeSha256','sourceTime'])if(p[k]!==({...r,definition:scope.definition})[k])fail('native-pose-scope-mismatch');validateNativeReceipt(p,proof);freeze(p);trusted.add(p);return p;},
  matrixFor(scope,p,transformPathId,input){checked(scope,p);const m=p.localMatrices.find(v=>v.transformPathId===transformPathId);if(!m)fail('native-matrix-slot-unavailable');if(!input||float32Hex(input.position)!==float32Hex(m.rawPosition)||float32Hex(input.scale)!==float32Hex(m.rawScale))fail('original-source-trs-drift');if(m.sourceEuler){if(input.rotationOrder!==4||input.units!=='degrees'||float32Hex(input.eulerDegrees)!==float32Hex(m.sourceEuler.degrees))fail('original-euler-order-or-unit-drift');if(input.quaternion!==undefined&&float32Hex(input.quaternion)!==float32Hex(m.rawQuaternion))fail('original-euler-quaternion-drift');}else if(float32Hex(input.quaternion)!==float32Hex(m.rawQuaternion))fail('original-raw-quaternion-drift');return m.nativeLocalMatrix;},
  boneTargetsFor(scope,p,transformPathId){checked(scope,p);return p.exportNodeBindings.filter(b=>b.transformPathId===transformPathId);},
  async verifyModelBytes(scope,bytes){const r=receiptFor(scope);if(await digest(bytes,crypto)!==r.modelSha256)fail('native-model-bytes-mismatch');if(dead)fail('native-matrix-overlay-disposed');return r;},
  dispose(){dead=true;}
 });
}
