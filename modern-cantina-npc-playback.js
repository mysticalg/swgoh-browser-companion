import {attachModernNativeNpcPlayback} from './assets/cantina-modern-npc-playback/playback.mjs';

const MANIFEST='assets/cantina-modern-npc-playback/manifest.json';

/** Retain the immutable source player and its full timing/ownership contract.
 * The parent may admit a targeted refresh immediately after room.update(t)
 * refreshed the entire source hierarchy. Without that explicit admission the
 * original player still refreshes the full room, including during disposal.
 */
export async function attachModernNpcPlayback(options={}){
 const {room,resolveAsset,fetcher=globalThis.fetch}=options;
 let manifestBytes=null,attached=false,targetRoots=[],reason=null,targetedRefreshes=0,fullRefreshes=0;
 const expected=String(resolveAsset(MANIFEST));
 const observedFetch=async(url,request)=>{
  const response=await fetcher(url,request);if(String(url)!==expected)return response;
  return new Proxy(response,{get(target,key){
   if(key==='arrayBuffer')return async()=>{const raw=await target.arrayBuffer();manifestBytes=raw;return raw;};
   const value=Reflect.get(target,key,target);return typeof value==='function'?value.bind(target):value;
  }});
 };
 // Attachment uses the complete source diagnostics and validation. Only the
 // already-attached player asks this facade for its cheap per-frame lifetime.
 const playerRoom={root:room.root,getDiagnostics:()=>attached&&typeof room.isDisposed==='function'?{disposed:room.isDisposed()}:room.getDiagnostics()};
 const player=await attachModernNativeNpcPlayback({...options,room:playerRoom,fetcher:observedFetch});
 try{
  // The immutable player has now verified these exact bytes against its hash.
  const manifest=JSON.parse(new TextDecoder().decode(manifestBytes)),nodes=new Map();
  room.root.traverse(node=>{const id=node.userData.nativeNodeId;if(!id||!node.userData.nativeTransformId)return;if(nodes.has(id))throw Error('ambiguous-source-node');nodes.set(id,node);});
  targetRoots=manifest.actorNodeIds.map(id=>nodes.get(id));
  if(targetRoots.some(node=>!node)||new Set(targetRoots).size!==targetRoots.length)throw Error('source-actor-roots-unavailable');
  const inside=node=>{for(let current=node;current;current=current.parent)if(targetRoots.includes(current))return true;return false;};
  if(manifest.ownedNodeIds.some(id=>!inside(nodes.get(id))))throw Error('owned-source-node-outside-actor-roots');
  const renderers=[];room.root.traverse(node=>{if(manifest.rendererIds.includes(node.userData.nativeRendererId))renderers.push(node);});
  if(renderers.length!==manifest.rendererIds.length||renderers.some(node=>!inside(node)))throw Error('source-skin-outside-actor-roots');
  if(targetRoots.some(node=>targetRoots.some(other=>node!==other&&insideAncestor(node,other))))throw Error('overlapping-source-actor-roots');
 }catch(error){targetRoots=[];reason=String(error.message||error);}
 attached=true;
 function insideAncestor(node,ancestor){for(let current=node.parent;current;current=current.parent)if(current===ancestor)return true;return false;}
 function withRootRefresh(refresh,callback){
  const root=room.root,prior=Object.getOwnPropertyDescriptor(root,'updateMatrixWorld');
  root.updateMatrixWorld=refresh;
  try{return callback();}finally{if(prior)Object.defineProperty(root,'updateMatrixWorld',prior);else delete root.updateMatrixWorld;}
 }
 const fullRefresh=callback=>typeof room.updateSourceWorld==='function'?withRootRefresh(force=>room.updateSourceWorld(force),callback):callback();
 function update(time,{parentWorldCurrent=false}={}){
  if(parentWorldCurrent!==true||!targetRoots.length){fullRefreshes++;return fullRefresh(()=>player.update(time));}
  return withRootRefresh(function(force){
   // Updating the actor ancestors first retains arbitrary parent/root mounting
   // transforms. updateMatrixWorld also retains SkinnedMesh's bind-space hook.
   for(const actor of targetRoots){actor.parent?.updateWorldMatrix(true,false);actor.updateMatrixWorld(force);}
   targetedRefreshes++;
  },()=>player.update(time));
 }
 return {...player,update,dispose:(...args)=>fullRefresh(()=>player.dispose(...args)),getDiagnostics:()=>({...player.getDiagnostics(),refreshPolicy:{mode:targetRoots.length?'parent-admitted-source-subtrees':'original-full-room',reason,targetedRefreshes,fullRefreshes,actorRootCount:targetRoots.length}})};
}
