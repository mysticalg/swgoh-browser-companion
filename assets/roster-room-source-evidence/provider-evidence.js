// Pure evidence adapter: no account access, scene ownership, fetches or mixers.
export const CATALOGUE_SHA256 = 'c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0';
export const BASIS = 'unity-prefab-authoring-units-v1';
const fail = message => { throw new TypeError(message); };
const digest = async (bytes, crypto) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(x => x.toString(16).padStart(2, '0')).join('');
const freeze = value => { if (value && typeof value === 'object') { Object.values(value).forEach(freeze); Object.freeze(value); } return value; };
const close = (a,b) => Math.abs(a-b) <= 1e-8 * Math.max(1,Math.abs(a),Math.abs(b));
function affine(m) {
  if (!Array.isArray(m) || m.length !== 16 || !m.every(Number.isFinite) || !close(m[3],0) || !close(m[7],0) || !close(m[11],0) || !close(m[15],1)) fail('finite-affine-transform-required');
  return m;
}
function positiveUniform(m) {
  affine(m);
  const cols = [[m[0],m[1],m[2]],[m[4],m[5],m[6]],[m[8],m[9],m[10]]], s = cols.map(c => Math.hypot(...c));
  if (s.some(x => x <= 0) || !close(s[0],s[1]) || !close(s[1],s[2])) fail('positive-uniform-parent-required');
  for (const [a,b] of [[0,1],[0,2],[1,2]]) if (!close(cols[a].reduce((n,x,i) => n+x*cols[b][i],0)/s[0]**2,0)) fail('sheared-parent-refused');
  if (m[0]*(m[5]*m[10]-m[9]*m[6])-m[4]*(m[1]*m[10]-m[9]*m[2])+m[8]*(m[1]*m[6]-m[5]*m[2]) <= 0) fail('reflected-parent-refused');
  return s[0];
}
export function validateReceipt(row) {
  if (row?.verified !== true || row.nativeBasis !== BASIS || row.primaryPinned !== true || !/^[a-f0-9]{64}$/.test(row.modelSha256)) fail('verified-source-receipt-required');
  const M = affine(row.nativeRootWorldMatrix), N = affine(row.exportNormalizationMatrix), C = affine(row.modelToNativeMatrix);
  const s = positiveUniform(M);
  if (!close(s,row.nativeActorScale) || !(row.exporterNormalizationScale > 0)) fail('source-scale-conflict');
  // This pinned recipe has diagonal authoring roots and normalization. A new
  // rotated recipe requires new evidence, rather than weakening this check.
  for (const i of [1,2,4,6,8,9]) if (!close(M[i],0) || !close(N[i],0) || !close(C[i],0)) fail('different-export-recipe');
  for (let axis=0;axis<3;axis++) {
    const i=axis*5, sign=axis===2?-1:1;
    if (!close(N[i],sign*row.exporterNormalizationScale) || !close(C[i],sign*M[i]/N[i]) || !close(C[12+axis],sign*(M[12+axis]-M[i]*N[12+axis]/N[i]))) fail('native-basis-formula-mismatch');
  }
  if (!row.proof.positionAccessorsExact || !(row.anatomy.height>0) || !close(row.anatomy.height,row.anatomy.headY-row.anatomy.soleY)) fail('source-geometry-proof-required');
  return true;
}

/** Supply catalogue bytes intact. A parent is ONE explicit coordinate contract
 * for the authored display stage, not 351 approvals or an inferred room scale.
 * Ownership remains exclusively the caller's decision.
 */
export async function createRosterSourceEvidence({catalogueBytes,parent,crypto=globalThis.crypto}={}) {
  if (!crypto?.subtle || await digest(catalogueBytes,crypto) !== CATALOGUE_SHA256) fail('catalogue-fingerprint-mismatch');
  if (parent?.verified !== true || parent.basisId !== BASIS || typeof parent.sourceRef !== 'string' || !parent.sourceRef.length) fail('explicit-source-unit-parent-required');
  positiveUniform(parent.roomMatrix);
  const room = [...parent.roomMatrix], parentRef=parent.sourceRef;
  const catalogue=freeze(JSON.parse(new TextDecoder().decode(catalogueBytes)));
  if (catalogue.schema !== 'roster-room-source-evidence/v1' || catalogue.common.id !== BASIS) fail('catalogue-schema-mismatch');
  for (const row of Object.values(catalogue.models)) validateReceipt(row);
  let dead=false;
  function receiptFor({definition,modelKey,modelSha256,sourceBundleSha256,avatarTreeSha256}={}) {
    if (dead) fail('evidence-adapter-disposed');
    const row=catalogue.models[modelKey];
    if (!row || row.modelSha256 !== modelSha256 || !row.definitions.includes(definition)) fail('exact-model-definition-mismatch');
    if (sourceBundleSha256 !== undefined && row.sourceBundleSha256 !== sourceBundleSha256) fail('source-substitution-refused');
    if (avatarTreeSha256 !== undefined && !row.animators.some(a => a.avatarTreeSha256 === avatarTreeSha256)) fail('avatar-substitution-refused');
    return row;
  }
  function referenceFor(scope) {
    const row=receiptFor(scope);
    return {verified:true,unitBasisVerified:true,forDefinition:scope.definition,forModelSha256:row.modelSha256,nativeActorId:row.nativeActorId,
      nativeActorMatrix:[...row.nativeRootWorldMatrix],roomMatrix:[...room],sourceRef:`roster-room-source-evidence/catalogue.json#${row.modelKey}; ${parentRef}`};
  }
  function semanticFor({entry,record,mesh}) {
    const row=receiptFor({definition:entry.definition,modelKey:record.modelKey,modelSha256:record.modelSha256}), p=mesh.geometry?.attributes?.position;
    if (!p) fail('source-mesh-position-required');
    const matches=row.semanticRenderers.filter(r => r.signature.count===p.count && r.signature.indices.every((index,n) => [p.getX(index),p.getY(index),p.getZ(index)].every((v,k) => v===r.signature.values[n*3+k])));
    if (!matches.length) fail('source-renderer-identity-ambiguous');
    // Three original exports repeat an identical prop mesh. They are safe to
    // classify together only when full position hashes AND semantics agree.
    const equivalent=r=>JSON.stringify([r.positionSha256,r.role,r.soleVertices,r.headVertices]);
    if (matches.some(r=>equivalent(r)!==equivalent(matches[0]))) fail('source-renderer-identity-ambiguous');
    const r=matches[0];
    return {role:r.role,soleVertices:new Set(r.soleVertices),headVertices:new Set(r.headVertices),solePattern:/a^/,headPattern:/a^/};
  }
  return Object.freeze({referenceFor,semanticFor,receiptFor,
    async verifyModelBytes(scope,bytes) { const row=receiptFor(scope); if (await digest(bytes,crypto)!==row.modelSha256) fail('model-bytes-mismatch'); if(dead)fail('evidence-adapter-disposed'); return row; },
    poseEvidenceFor(scope) { return receiptFor(scope).poseEvidence; },
    summary:catalogue.summary,
    dispose() { dead=true; }
  });
}
