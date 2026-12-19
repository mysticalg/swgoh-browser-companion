/** Additive original single-index skin inputs. Parent owns mesh installation and GPU lifetime. */
import {createNativeIdleStore,createNativeIdlePlayer,sha256} from '../roster-room-animated-idles/player.mjs';
const PREFIX='assets/roster-room-skin-recovery/',OLD='assets/roster-room-animated-idles/';
const checkAbort=s=>{if(s?.aborted)throw s.reason??new DOMException('Aborted','AbortError');};
const safe=p=>{if(typeof p!=='string'||!p||p.includes('..')||p.startsWith('/')||!/^[a-zA-Z0-9_./-]+$/.test(p))throw Error('Unpinned skin asset path');return PREFIX+p;};
function catalogueGuard(c){if(c?.schema!=='roster-native-skin-recovery/1'||c.baseCommit!=='5a96f383914fbd2970eb9daa7c3cd7a3d1ef69ea'||c.engineSha256!=='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'||Object.keys(c.models).length!==35)throw Error('Exact pinned engine/35-case skin catalogue required');}
export function createSkinRecoveryStore({catalogue,resolveAsset,fetcher=globalThis.fetch,maxBytes=16*1024*1024}){
 catalogueGuard(catalogue);if(typeof resolveAsset!=='function'||!Number.isSafeInteger(maxBytes)||maxBytes<=0)throw TypeError('Asset resolver and positive byte budget required');
 const entries=new Map();let bytes=0,dead=false,tail=Promise.resolve(),loads=0;
 async function fetchBytes(path,hash,signal){checkAbort(signal);const r=await fetcher(resolveAsset(safe(path)),{signal});if(!r.ok)throw Error('Skin asset load '+r.status);const b=await r.arrayBuffer();checkAbort(signal);if(await sha256(b)!==hash)throw Error('Original skin payload hash mismatch');return b;}
 function evict(required=0){for(const [k,e] of entries){if(bytes+required<=maxBytes)break;if(!e.refs){entries.delete(k);bytes-=e.bytes;}}}
 async function acquire(modelKey,{modelSha256,signal}={}){
  const record=catalogue.models[modelKey];if(!record||record.modelSha256!==modelSha256)throw Error('Exact original target model hash required');checkAbort(signal);let unlock;const previous=tail;tail=new Promise(r=>unlock=r);await previous;
  try{
   checkAbort(signal);if(dead)throw Error('Skin store disposed');let e=entries.get(modelKey);
   if(!e){
    const encoded=await fetchBytes(record.skinReceiptFile,record.skinReceiptSha256,signal),receipt=JSON.parse(new TextDecoder().decode(encoded));
    if(receipt.schema!=='roster-native-recovered-skin/1'||receipt.modelKey!==modelKey||receipt.modelSha256!==modelSha256||receipt.sourceBundleSha256!==record.sourceBundleSha256)throw Error('Original skin source identity mismatch');
    const skins=[];let cost=encoded.byteLength;
    for(const m of receipt.sourceSkinInputs){
     if(m.sourceKind!=='dynamicWeightedSkin'||m.indexReceipt.format!==10||m.indexReceipt.dimension!==1||m.nativeProof.bitExact!==true||m.channels[12].dimension!==0||m.channels[13].dimension!==1||m.channels[13].format!==10)throw Error('Not the proved original implicit single-weight branch');
     const packed=await fetchBytes(m.file,m.sha256,signal),raw=await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();checkAbort(signal);
     if(raw.byteLength!==m.vertices*28||await sha256(raw)!==m.rawSha256)throw Error('Original skin stream shape/hash mismatch');
     const positions=new Float32Array(raw,0,m.vertices*3),normals=new Float32Array(raw,m.vertices*12,m.vertices*3),boneIndices=new Uint32Array(raw,m.vertices*24,m.vertices),weights=new Float32Array(m.vertices).fill(1);
     if(positions.some(v=>!Number.isFinite(v))||normals.some(v=>!Number.isFinite(v))||boneIndices.some(v=>v>=m.bones.length))throw Error('Invalid original skin values');
     skins.push({metadata:m,positions,normals,boneIndices,weights});cost+=raw.byteLength+weights.byteLength;
    }
    if(dead)throw Error('Skin store disposed during load');evict(cost);if(bytes+cost>maxBytes)throw Error('Skin CPU payload budget exceeded');e={receipt,skins,bytes:cost,refs:0};entries.set(modelKey,e);bytes+=cost;loads++;
   }
   checkAbort(signal);e.refs++;let released=false;return {receipt:e.receipt,skins:e.skins,recoveryOverlaySha256:record.skinReceiptSha256,release(){if(released)return;released=true;e.refs--;if(dead&&!e.refs){entries.delete(modelKey);bytes-=e.bytes;}else evict();}};
  }finally{unlock();}
 }
 return {acquire,getDiagnostics:()=>({models:entries.size,bytes,maxBytes,loads,leases:[...entries.values()].reduce((n,e)=>n+e.refs,0),concurrentLoads:1,gpuResources:0}),dispose(){dead=true;for(const [k,e]of entries)if(!e.refs){entries.delete(k);bytes-=e.bytes;}}};
}

/** Existing 5a player is reused unchanged; pinned files resolve solely into this new package. */
export function createRecoveredIdleStore({catalogue,resolveAsset,fetcher,maxBytes}){
 catalogueGuard(catalogue);return createNativeIdleStore({catalogue:{schema:'roster-native-idles/1',models:catalogue.models},resolveAsset:p=>{if(!p.startsWith(OLD))throw Error('Unexpected pinned idle path');return resolveAsset(safe(p.slice(OLD.length)));},fetcher,maxBytes});
}
export async function createRecoveredIdlePlayer({catalogue,skinReceipt,...options}){
 catalogueGuard(catalogue);const record=catalogue.models[options.modelKey];if(!record||record.status!=='source-cycle-ready')throw Error('Recovered skin available; cycle unavailable: '+(record?.reason??options.modelKey));
 if(skinReceipt?.recoveryOverlaySha256!==record.skinReceiptSha256||skinReceipt?.recoveredSkinsInstalled!==true)throw Error('Exact recovered original skins must be installed by parent first');
 return createNativeIdlePlayer({...options,skinReceipt});
}
