import {sampleScalar,nativeClipTime} from '../cantina-modern-runtime/animation.mjs';
export const BASE_COMMIT='f712b478f0224f2c82f9ec70c3ec403cc4e549c7';
export const MANIFEST_SHA256='6f914a36ff1b68221ad208d5863e1b1390cd280311d1a51c98a71ca802a8ff90';
const PREFIX='assets/cantina-modern-npc-playback/';
const OWNER=Symbol.for('swgoh.modernNativeNpcPlayback.owner');
const aborted=()=>new DOMException('Native NPC attachment aborted','AbortError');
const hash=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');

/** Pure diagnostic sampler. Values are local t.xyz / q.xyzw / s.xyz. */
export function sampleB7Pose(THREE,clip,poses,elapsed){
 const t=clip.loop?((elapsed%clip.duration)+clip.duration)%clip.duration:Math.min(clip.duration,Math.max(0,elapsed));
 const times=clip.times;let lo=0,hi=times.length-1;
 while(hi-lo>1){const mid=(lo+hi)>>1;if(times[mid]<=t)lo=mid;else hi=mid;}
 const alpha=(t-times[lo])/(times[hi]-times[lo]),width=clip.bones.length*10;
 const a=new THREE.Quaternion(),b=new THREE.Quaternion();
 return clip.bones.map((_,i)=>{
  const ia=lo*width+i*10,ib=hi*width+i*10,result=[];
  for(let k=0;k<10;k++)result[k]=poses[ia+k]+(poses[ib+k]-poses[ia+k])*alpha;
  a.fromArray(poses,ia+3).normalize();b.fromArray(poses,ib+3).normalize();a.slerp(b,alpha).toArray(result,3);
  return result;
 });
}

/** Parent order: room.update(t); playback.update(t); renderer.render(...). */
export async function attachModernNativeNpcPlayback({room,THREE:T,resolveAsset,fetcher=globalThis.fetch,signal}={}){
 if(!room?.root?.traverse||typeof room.getDiagnostics!=='function'||!T?.Quaternion||typeof resolveAsset!=='function'||typeof fetcher!=='function')throw new TypeError('Inject the b904 room, its THREE, resolver and fetcher');
 if(signal?.aborted)throw aborted();
 if(room.getDiagnostics().disposed)throw new Error('Cannot attach to a disposed room');
 if(room.root[OWNER])throw new Error('Native NPC playback already attached or loading');
 const root=room.root,token={},controller=new AbortController();
 Object.defineProperty(root,OWNER,{value:token,configurable:true});
 let disposed=false,manifest=null,poses=null,nodes=new Map(),skins=[],rest=new Map(),time=null,reason=null;
 const paths=[];let listener;
 function check(){if(disposed||signal?.aborted||room.getDiagnostics().disposed)throw aborted();}
 function release(){if(root[OWNER]===token)delete root[OWNER];}
 function refresh(){root.updateMatrixWorld(true);for(const s of skins)s.skeleton.update();}
 function dispose(why='caller'){
  if(disposed)return;disposed=true;reason=why;controller.abort();signal?.removeEventListener('abort',listener);
  if(!room.getDiagnostics().disposed){for(const [id,r] of rest){const n=nodes.get(id);n.position.copy(r.p);n.quaternion.copy(r.q);n.scale.copy(r.s);}refresh();}
  rest.clear();nodes.clear();skins.length=0;poses=null;
  if(manifest){manifest.gonk.tracks.length=0;manifest.b7n5.times.length=0;manifest.b7n5.bones.length=0;manifest.rest={};}
  release();
 }
 listener=()=>dispose('signal');signal?.addEventListener('abort',listener,{once:true});
 async function bytes(path,expected){
  check();paths.push(path);const response=await fetcher(resolveAsset(path),{signal:controller.signal,credentials:'same-origin'});check();
  if(!response.ok)throw new Error('NPC asset HTTP '+response.status+': '+path);
  const raw=await response.arrayBuffer();check();if(await hash(raw)!==expected)throw new Error('NPC asset hash mismatch: '+path);check();return raw;
 }
 function getDiagnostics(){return {disposed,reason,time,baseCommit:BASE_COMMIT,requestedPaths:[...paths],
  enabled:manifest?{b7n5:{clip:manifest.b7n5.clipId,feetIK:false,method:'own Avatar, original native CPU pose table'},gonk:{clip:manifest.gonk.clipId,tracks:18,method:'own source direct Transform bindings'}}:null,
  ownership:{secondMixer:false,newRenderer:false,parentResourcesDisposed:false,ownedNodes:manifest?[...manifest.ownedNodeIds]:[],activeLease:root[OWNER]===token},
  limitations:manifest?[...manifest.limitations]:[]};}
 try{
  manifest=JSON.parse(new TextDecoder().decode(await bytes(PREFIX+'manifest.json',MANIFEST_SHA256)));
  const d=room.getDiagnostics();
  if(manifest.baseCommit!==BASE_COMMIT||d.baseCommit!==manifest.sceneCommit||d.records?.nodes!==1723||d.records?.skinned!==9)throw new Error('Unsupported immutable room identity');
  for(const actorId of manifest.actorNodeIds){const a=d.actorPlayback.find(a=>a.nodeId===actorId);if(!a||a.supported)throw new Error('Base now animates target NPC; explicit integration review required');}
  root.traverse(n=>{if(n.userData.nativeTransformId){const id=n.userData.nativeNodeId;if(nodes.has(id))throw new Error('Duplicate native node '+id);nodes.set(id,n);}if(manifest.rendererIds.includes(n.userData.nativeRendererId))skins.push(n);});
  if(skins.length!==2||skins.some(s=>!s.isSkinnedMesh))throw new Error('Exact two native skins are required');
  for(const id of manifest.ownedNodeIds){
   const n=nodes.get(id),r=manifest.rest[id];if(!n||!r)throw new Error('Missing own source node '+id);
   for(const [key,field,axes] of [['position','m_LocalPosition','xyz'],['quaternion','m_LocalRotation','xyzw'],['scale','m_LocalScale','xyz']])
    if([...axes].some(c=>Math.abs(n[key][c]-r[field][c])>2e-6))throw new Error('Target is already posed or local basis changed: '+id);
  }
  poses=new Float32Array(await bytes(PREFIX+manifest.b7n5.poseFile,manifest.b7n5.poseSha256));
  if(poses.length!==manifest.b7n5.frameCount*manifest.b7n5.bones.length*10||!poses.every(Number.isFinite))throw new Error('Invalid native pose table');
  check();
  // Snapshot only after all asynchronous work succeeds. No late pose attachment.
  for(const id of manifest.ownedNodeIds){const n=nodes.get(id);rest.set(id,{p:n.position.clone(),q:n.quaternion.clone(),s:n.scale.clone()});}
  function update(elapsedSeconds){
   if(disposed)return false;
   if(room.getDiagnostics().disposed){dispose('parent-disposed');return false;}
   if(!Number.isFinite(elapsedSeconds)||elapsedSeconds<0)throw new TypeError('Finite nonnegative absolute room elapsed seconds required');
   const values=sampleB7Pose(T,manifest.b7n5,poses,elapsedSeconds*manifest.b7n5.speed);
   for(let i=0;i<values.length;i++){const n=nodes.get(manifest.b7n5.bones[i].nodeId),v=values[i];n.position.fromArray(v,0);n.quaternion.fromArray(v,3);n.scale.fromArray(v,7);}
   const t=nativeClipTime(manifest.gonk,elapsedSeconds*manifest.gonk.speed);
   for(const tr of manifest.gonk.tracks){const n=nodes.get(tr.nodeId),v=tr.channels.map(c=>sampleScalar(c,t));if(tr.attribute===1)n.position.fromArray(v);else if(tr.attribute===2)n.quaternion.fromArray(v).normalize();else n.scale.fromArray(v);}
   refresh();time=elapsedSeconds;return true;
  }
  return {update,dispose,getDiagnostics};
 }catch(error){dispose('load-failed');if(signal?.aborted||error.name==='AbortError')throw aborted();throw error;}
}
