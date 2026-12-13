// Evidence-only overlay. No fetching, ownership, scale, scene or mixer state.
export const CATALOGUE_SHA256='5cbef08c8aff04a27dc0fa26e238010d0f203a38dd09669a47c860e999f99a2d';
export const INPUT_SHA256='91b6df75937cbdd6d13ea4e54c719fd7de65ddba9f6c85e8555aa7a66b17b9da';
export const BASE_SHA256='c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0';
const fail=message=>{throw new TypeError(message);};
const sha=async(bytes,crypto)=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
const freeze=value=>{if(value&&typeof value==='object'){Object.values(value).forEach(freeze);Object.freeze(value);}return value;};
function crc32(text){let crc=0xffffffff;for(const v of new TextEncoder().encode(text)){crc^=v;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}return (crc^0xffffffff)>>>0;}
function finite(v,width){return Array.isArray(v)&&v.length===width&&v.every(Number.isFinite);}
/** Structural checks supplement byte pins; this alone is not a trust anchor. */
export function validatePoseStructure(row){
 if(row?.schema!=='roster-room-pose-overlay/v1'||row.presentationTime!==0||!Number.isFinite(row.sourceTime)||row.sourceTime<row.clipStart||row.sourceTime>row.clipStop)fail('source-presentation-time-invalid');
 const hierarchy=new Map(row.hierarchy.map(n=>[n.transformPathId,n]));
 if(hierarchy.size!==row.hierarchy.length)fail('duplicate-source-transform');
 const weighted=new Set(row.weightedAncestorTransformIds),avatarIds=new Set(row.avatarSkeletonIds);
 for(const n of row.hierarchy){if(crc32(n.path)!==n.pathCrc||!finite(n.localMatrix,16)||!finite(n.referenceActorMatrix,16))fail('source-hierarchy-invalid');}
 const targetCrc=new Set(row.hierarchy.map(n=>n.pathCrc));
 for(const c of [...row.sourceSample.direct,...row.sourceSample.unboundDirect]){
  const width=c.attribute===2?4:3;if(!finite(c.value,width)||!Number.isInteger(c.pathCrc))fail('source-channel-invalid');
  if(c.status==='bound'){
   const n=hierarchy.get(c.transformPathId);if(!n||c.path!==n.path||c.bone!==n.bone||c.affectsExportedSkin!==weighted.has(c.transformPathId))fail('source-bound-target-invalid');
   if(c.proof==='exact-own-Animator-relative-hierarchy-CRC32'&&c.pathCrc!==n.pathCrc)fail('source-crc-substitution');
   if(c.proof==='exact-own-Avatar-path-and-unique-source-ancestor-chain'&&!avatarIds.has(c.pathCrc))fail('source-avatar-binding-invalid');
   if(c.attribute===4){const e=c.nativeEulerConversion;if(!e||JSON.stringify(e.degrees)!==JSON.stringify(c.value)||!finite(e.quaternion,4)||Math.abs(Math.hypot(...e.quaternion)-1)>1e-5||e.icallRva!=='0xB37D0')fail('original-euler-conversion-required');}
  }else if(c.status!=='unbound-original-channel'||c.affectsExportedSkin!==false||c.transformPathId!==null||targetCrc.has(c.pathCrc)||avatarIds.has(c.pathCrc))fail('unbound-channel-proof-invalid');
 }
 for(const b of row.exportNodeBindings)if(!hierarchy.has(b.transformPathId)||!Number.isInteger(b.nodeIndex)||b.referenceWorldMaxError>1e-7)fail('exact-export-binding-required');
 if(row.sourceSample.unresolvedDirect.length||!row.nativeEvaluation.completeDirectBindings||!row.geometryProof||!Number.isFinite(row.geometryProof.maxSourceReplayError))fail('source-replay-incomplete');
 return true;
}
export async function createRosterPoseGapOverlay({catalogueBytes,baseCatalogueBytes,gapsBytes,crypto=globalThis.crypto}={}){
 if(!crypto?.subtle||await sha(catalogueBytes,crypto)!==CATALOGUE_SHA256||await sha(baseCatalogueBytes,crypto)!==BASE_SHA256||await sha(gapsBytes,crypto)!==INPUT_SHA256)fail('overlay-source-fingerprint-mismatch');
 const catalogue=freeze(JSON.parse(new TextDecoder().decode(catalogueBytes))),base=JSON.parse(new TextDecoder().decode(baseCatalogueBytes));
 if(catalogue.schema!=='roster-room-pose-gaps/v1'||catalogue.coverage.requested!==43)fail('overlay-scope-invalid');let dead=false;
 function receiptFor(scope){
  if(dead)fail('pose-overlay-disposed');const r=catalogue.records[scope?.definition];
  if(!r||r.modelKey!==scope.modelKey||r.modelSha256!==scope.modelSha256)fail('exact-pose-model-mismatch');
  for(const field of ['legacyPoseSha256','avatarTreeSha256','controllerTreeSha256','clipTreeSha256'])if(scope[field]!==undefined&&scope[field]!==r[field])fail('pose-source-substitution');
  const b=base.models[r.modelKey];if(!b||b.modelSha256!==r.modelSha256||!b.definitions.includes(scope.definition))fail('base-unit-binding-mismatch');return r;
 }
 return Object.freeze({receiptFor,coverage:catalogue.coverage,
  async decodePose(scope,bytes){const r=receiptFor(scope);if(await sha(bytes,crypto)!==r.sha256)fail('pose-bytes-mismatch');if(dead)fail('pose-overlay-disposed');const p=JSON.parse(new TextDecoder().decode(bytes));for(const k of ['definition','modelKey','modelSha256','legacyPoseSha256','avatarTreeSha256','controllerTreeSha256','clipTreeSha256','sourceTime'])if(p[k]!==({...r,definition:scope.definition})[k])fail('pose-receipt-identity-mismatch');validatePoseStructure(p);return freeze(p);},
  async verifyModelBytes(scope,bytes){const r=receiptFor(scope);if(await sha(bytes,crypto)!==r.modelSha256)fail('model-bytes-mismatch');if(dead)fail('pose-overlay-disposed');return r;},
  dispose(){dead=true;}
 });
}
