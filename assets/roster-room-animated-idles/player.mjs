/** Original source-local matrix playback. No renderer, mixer, account, stage or skin ownership. */
const PREFIX='assets/roster-room-animated-idles/';
const owners=new WeakMap();
const abort=signal=>{if(signal?.aborted)throw signal.reason??new DOMException('Aborted','AbortError');};
const hex=bytes=>Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
export async function sha256(bytes){return hex(await crypto.subtle.digest('SHA-256',bytes));}
export function deterministicPhase(seed){let h=2166136261;for(const c of String(seed)){h^=c.codePointAt(0);h=Math.imul(h,16777619);}return (h>>>0)/4294967296;}
function safe(path){if(!/^[a-zA-Z0-9_./-]+$/.test(path)||path.includes('..')||path.startsWith('/'))throw Error('Unpinned asset path');return PREFIX+path;}

/** Catalogue is immutable caller-pinned data. fetcher has the Fetch Response contract. */
export function createNativeIdleStore({catalogue,resolveAsset,fetcher=globalThis.fetch,maxBytes=32*1024*1024}){
 if(catalogue?.schema!=='roster-native-idles/1'||typeof resolveAsset!=='function'||!Number.isSafeInteger(maxBytes)||maxBytes<1)throw TypeError('Pinned catalogue, asset resolver and positive byte budget required');
 const entries=new Map();let tail=Promise.resolve(),disposed=false,bytes=0,loads=0;
 async function request(path,expected,signal){abort(signal);const response=await fetcher(resolveAsset(safe(path)),{signal});if(!response.ok)throw Error(`Asset ${path}: ${response.status}`);const b=await response.arrayBuffer();abort(signal);if(await sha256(b)!==expected)throw Error('Source asset hash mismatch '+path);return b;}
 function evict(){for(const [k,e] of entries){if(bytes<=maxBytes)break;if(e.refs===0){entries.delete(k);bytes-=e.bytes;}}}
 async function acquire(modelKey,{signal}={}){
  const record=catalogue.models[modelKey];if(record?.status!=='source-cycle-ready')throw Error('Native idle unavailable: '+(record?.reason??modelKey));abort(signal);
  let unlock;const previous=tail;tail=new Promise(r=>unlock=r);await previous;
  try{
   abort(signal);if(disposed)throw Error('Store disposed');let e=entries.get(modelKey);
   if(!e){
    const encoded=await request(record.file,record.sha256,signal),metadata=JSON.parse(new TextDecoder().decode(encoded));if(metadata.modelKey!==modelKey||metadata.modelSha256!==record.modelSha256||metadata.schema!=='roster-native-idle-cycle/1')throw Error('Source identity mismatch');
    const packed=await request(metadata.matrices.file,metadata.matrices.sha256,signal);const unpacked=await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();abort(signal);
    if(unpacked.byteLength!==metadata.matrices.rawBytes||await sha256(unpacked)!==metadata.matrices.rawSha256)throw Error('Native matrix payload mismatch');
    const m=metadata.matrices,t=metadata.sourceTime;if(unpacked.byteLength!==t.frames*m.variableColumns.length*4||m.columns!==metadata.sourceTransformIds.length*16||m.constantValues.length!==m.columns||m.variableColumns.some((c,i)=>!Number.isInteger(c)||c<0||c>=m.columns||(i&&c<=m.variableColumns[i-1])))throw Error('Invalid native matrix shape');
    if(disposed)throw Error('Store disposed during load');
    const data=new Float32Array(unpacked);if(data.some(v=>!Number.isFinite(v))||m.constantValues.some(v=>!Number.isFinite(v)))throw Error('Nonfinite native matrix');
    const cost=unpacked.byteLength+encoded.byteLength+m.columns*4;if(cost>maxBytes)throw Error('Cycle exceeds caller CPU memory budget');
    for(const [k,cached] of entries){if(bytes+cost<=maxBytes)break;if(!cached.refs){entries.delete(k);bytes-=cached.bytes;}}
    if(bytes+cost>maxBytes)throw Error('Active native idle leases exceed caller CPU memory budget');
    e={metadata,data,bytes:cost,refs:0};entries.set(modelKey,e);bytes+=cost;loads++;
   }
   abort(signal);e.refs++;entries.delete(modelKey);entries.set(modelKey,e);evict();let released=false;
   return {metadata:e.metadata,data:e.data,release(){if(!released){released=true;e.refs--;if(disposed&&!e.refs){entries.delete(modelKey);bytes-=e.bytes;}else evict();}}};
  }finally{unlock();}
 }
 return {acquire,getDiagnostics:()=>({models:entries.size,bytes,loads,maxBytes,activeLeases:[...entries.values()].reduce((n,e)=>n+e.refs,0),gpuResources:0,concurrentLoads:1}),dispose(){disposed=true;for(const [k,e] of entries)if(!e.refs){entries.delete(k);bytes-=e.bytes;}}};
}

/** Adapter applies IDs/local matrices before parent's root prefix, world/skeleton update. */
export async function createNativeIdlePlayer({store,modelKey,modelSha256,skinReceipt,adapter,signal,phaseSeed=modelKey,phase=deterministicPhase(phaseSeed)}){
 if(!adapter||typeof adapter.applySourceLocalMatrices!=='function'||typeof adapter.captureSourcePose!=='function'||typeof adapter.restoreSourcePose!=='function')throw TypeError('Source-local adapter required');
 let ownershipKey=adapter.ownershipKey??adapter;
 if((typeof ownershipKey!=='object'&&typeof ownershipKey!=='function')||ownershipKey===null)throw TypeError('Actor ownership key must be an object');
 if(owners.has(ownershipKey))throw Error('Adapter already owns a native idle player');
 if(!Number.isFinite(phase)||phase<0||phase>=1)throw TypeError('Phase in [0,1) required');
 const token={};owners.set(ownershipKey,token);let lease,prior,onAbort,dead=false,paused=false,visible=true,reduced=false,elapsed=0,last=-1,framesApplied=0;
 try{
  lease=await store.acquire(modelKey,{signal});abort(signal);let m=lease.metadata;
  const variant=m.variants.find(v=>v.modelSha256===modelSha256&&v.receiptSha256===skinReceipt?.basisReceiptSha256&&v.priorSourcePoseSha256===skinReceipt?.priorSourcePoseSha256&&v.skinMode===skinReceipt?.mode);
  if(!variant||skinReceipt?.originalWeightedSkinRestored!==true||skinReceipt?.sourceBundleSha256!==m.sourceBundleSha256)throw Error('Matching source weighted-skin restoration receipt required');
  if(adapter.hasCompetingMixer?.())throw Error('Competing mixer must be released by parent');
  if(m.sourceRendererStates&&typeof adapter.applySourceRendererStates!=='function')throw Error('Original renderer-enabled source adapter required');
  prior=adapter.captureSourcePose();if(prior===undefined)throw TypeError('Restorable source pose token required');abort(signal);
  let scratch=new Float32Array(m.matrices.constantValues);const ids=Object.freeze([...m.sourceTransformIds]),diagnosticSource={humanoid:m.humanoid,limitations:[...m.limitations],matrixPolicy:m.sourceTime.evaluation};
  function apply(time){
   if(dead)return;
   const t=m.sourceTime,d=t.duration;let local=reduced?0:time+phase*d;local=t.loop?((local%d)+d)%d:Math.max(0,Math.min(d,local));const frame=Math.min(t.frames-1,Math.floor(local*t.rate+1e-7));
   if(frame===last)return;const vc=m.matrices.variableColumns,offset=frame*vc.length;for(let i=0;i<vc.length;i++)scratch[vc[i]]=lease.data[offset+i];
   if(m.sourceRendererStates)adapter.applySourceRendererStates({channels:m.sourceRendererStates.channels,enabled:m.sourceRendererStates.frames[frame],frame});
   adapter.applySourceLocalMatrices({sourceTransformIds:ids,matrices:scratch,sourceTime:t.start+Math.min(d,frame/t.rate),frame,rootTransformId:m.basis.rootTransformId,space:'original-unity-prefab-local',prefixOwner:'parent'});last=frame;framesApplied++;
  }
  function dispose(){if(dead)return;dead=true;signal?.removeEventListener('abort',dispose);try{if(prior!==undefined)adapter.restoreSourcePose(prior);}finally{lease.release();if(owners.get(ownershipKey)===token)owners.delete(ownershipKey);prior=undefined;lease=null;m=null;scratch=null;adapter=null;ownershipKey=null;}}
  const api={update(deltaSeconds){if(dead)return;if(!Number.isFinite(deltaSeconds)||deltaSeconds<0)throw TypeError('Nonnegative finite elapsed seconds required');if(!paused&&visible&&!reduced)elapsed+=deltaSeconds;if(visible)apply(elapsed);},setPaused(value){if(!dead)paused=!!value;},setVisible(value){if(!dead)visible=!!value;},setReducedMotion(value){if(dead)return;reduced=!!value;last=-1;if(visible)apply(elapsed);},seek(seconds){if(dead)return;if(!Number.isFinite(seconds)||seconds<0)throw TypeError('Nonnegative source elapsed required');elapsed=seconds;if(visible)apply(elapsed);},getDiagnostics:()=>({modelKey,elapsed,sourceFrame:last,framesApplied,disposed:dead,paused,visible,reducedMotion:reduced,...diagnosticSource,phase,phaseProvenance:'application-authored',gpuResources:0}),dispose};
  onAbort=dispose;signal?.addEventListener('abort',onAbort,{once:true});abort(signal);apply(0);return api;
 }catch(e){dead=true;if(onAbort)signal?.removeEventListener('abort',onAbort);try{if(prior!==undefined)adapter.restoreSourcePose(prior);}finally{lease?.release();if(owners.get(ownershipKey)===token)owners.delete(ownershipKey);}throw e;}
}
