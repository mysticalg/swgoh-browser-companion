import {createDialogueDatabase} from './database.js';
import {createParentAdapter} from './parent-adapter.js';
import {createDialogueAudio} from './audio/player.js';
import {createClassicVoicebox} from './audio/voicebox.js';
/** Static assets only. Parent owns clock, population, trusted context and scene. */
export async function createPrimaryRuntime({assetBase,metadataPaths={},approvedDialogueIds=null,preloadDialogueLimit=4,resolveAsset=p=>p,fetcher=globalThis.fetch,nativeEffectsContext,nativeEffectsEnabled=()=>true,nativeEffectsVolume=()=>1,audioDestination=ctx=>ctx.destination,isCurrent,seed,host,projectHead,reservedRects,safePairs,requestConversation,arbiter,viewFactory,crypto=globalThis.crypto,characterClicksWhilePrivate=false,preferredDefinitions=[],uniqueDefinitions=false}={}){
 const base=new URL(assetBase),controllers=new Set();let dead=false;
 function url(path){const value=new URL(resolveAsset(path),base);if(value.origin!==base.origin||!value.href.startsWith(base.href)||value.search||value.hash||value.username||value.password)throw Error('Static same-origin asset required');return value;}
 async function json(path){const c=new AbortController();controllers.add(c);try{const r=await fetcher(url(path),{signal:c.signal});if(!r.ok)throw Error('Missing Cantina asset '+path);return await r.json();}finally{controllers.delete(c);}}
 const [raw,native,manifest,classic,delivery]=await Promise.all(['database.json','native-definitions.json','audio/dialogue-audio-manifest.json','audio/classic-manifest.json','audio/delivery-settings.json'].map(path=>json(metadataPaths[path]??path)));
 if(delivery.timeStretchAllowed!==false||delivery.playbackRate!==1||delivery.baseTempo!==1)throw Error('Natural speech timing required');
 const ready={entries:manifest.entries.filter(r=>r.status==='ready')};
 if(!Number.isInteger(preloadDialogueLimit)||preloadDialogueLimit<0||preloadDialogueLimit>64)throw Error('Bounded dialogue preload required');
 if(approvedDialogueIds!==null){
  if(!Array.isArray(approvedDialogueIds)||new Set(approvedDialogueIds).size!==approvedDialogueIds.length||ready.entries.length!==approvedDialogueIds.length||ready.entries.some(r=>!approvedDialogueIds.includes(r.id)))throw Error('Published dialogue admission IDs mismatch');
 }else if(ready.entries.length>4)throw Error('Unexpected unreviewed dialogue expansion');
 for(const row of ready.entries)if(row.kind==='original-generated-dialogue'&&(row.userApproved!==true||row.identity?.engine?.postprocess?.tempo!==1||row.identity?.engine?.postprocess?.timeStretch!==false||row.duration!==row.unprocessedDuration))throw Error('Unreviewed or stretched generated speech');
 const database=createDialogueDatabase(raw);let owned=new Map(),handles=[],revision='',signature=[],context=null,dialogue=null,voicebox=null,lastNow=0,policy={sceneScope:'cantina',visible:true,privacy:false,modal:false,muted:false},audioEnabled=true;
 const isOwned=h=>owned.get(h.accountKey+':'+h.instanceId)===h.definition;
 const dialogueProxy={play:t=>dialogue?.play(t),stop:()=>dialogue?.stop(),preload:t=>dialogue?.preload(t)};
 const voiceProxy={playCharacter:(h,o)=>voicebox?.playCharacter(h,o),stop:()=>voicebox?.stop()};
 const adapter=createParentAdapter({database,characters:native.definitions,seed,host,projectHead,reservedRects,safePairs,requestConversation,isOwned,isCurrent,arbiter,viewFactory,dialogueAudio:dialogueProxy,voicebox:voiceProxy,characterClicksWhilePrivate,preferredDefinitions,uniqueDefinitions});
 function syncAudio(){const enabled=nativeEffectsEnabled()===true;audioEnabled=enabled;const candidate=nativeEffectsContext();if(candidate&&candidate!==context){dialogue?.dispose();voicebox?.dispose();context=candidate;dialogue=createDialogueAudio({context,destination:audioDestination(context),manifest:ready,baseURL:url('audio/').href,fetcher,crypto});voicebox=createClassicVoicebox({context,destination:audioDestination(context),clips:classic.clips,characters:native.definitions,baseURL:url('audio/classic/').href,isOwned,isCurrent,now:()=>lastNow,seed,fetcher,crypto});void dialogue.preload(ready.entries.slice(0,preloadDialogueLimit));}
  const volume=Math.max(0,Math.min(1,Number(nativeEffectsVolume())||0));dialogue?.setVolume(volume);voicebox?.setVolume(volume);dialogue?.setMuted(!enabled||policy.muted);voicebox?.setMuted(!enabled||policy.muted);adapter.setPolicy({...policy,muted:policy.muted||!enabled});
 }
 function cancel(reason){adapter.cancel(reason);}
 return {
  confirmedProjection(input){if(dead)return [];const next=new Map();
   if(input?.ready===true&&Array.isArray(input.frames)&&Array.isArray(input.scope?.accounts))for(const account of input.scope.accounts){const frames=input.frames.filter(f=>f?.profile?.allyCode===account);if(frames.length!==1)continue;const f=frames[0],p=f.profile;
    if(f.source!=='confirmed-snapshot'||f.confirmed!==true||typeof p.snapshotRevision!=='string'||!p.snapshotRevision||!Number.isFinite(p.syncedAt)||p.syncedAt<=0||!Array.isArray(p.roster)||p.rosterCount!==p.roster.length||['preview','isOpponent','rosterPartial'].some(k=>p[k]===true))continue;
    const instances=new Map(),defs=new Map();for(const u of p.roster){instances.set(u.instanceId,(instances.get(u.instanceId)||0)+1);const d=u.definition??u.definitionId;defs.set(d,(defs.get(d)||0)+1);}
    for(const u of p.roster){const d=u.definition??u.definitionId;if(/^\d{9}$/.test(account)&&native.definitions[d]?.type===1&&(u.type===undefined||u.type===1)&&typeof u.instanceId==='string'&&u.instanceId.length>0&&u.instanceId.length<=256&&u.instanceId!=='0'&&instances.get(u.instanceId)===1&&defs.get(d)===1&&u.owned!==false&&u.isOwned!==false&&!['loaned','borrowed','preview','temporary','npc','isNpc'].some(k=>u[k]===true))next.set(account+':'+u.instanceId,d);}
   }
   const changed=owned.size!==next.size||[...owned].some(([k,v])=>next.get(k)!==v);owned=next;if(changed)cancel('ownership-change');return adapter.recommendCohort(input);
  },
  setActors(next,rootGeneration=''){if(dead)return;const sig=next.map(h=>[h.accountKey,h.instanceId,h.definition,h.root,h.generation,h.exactRig,h.modelKey,h.sourceCapability,h.head,h.facingYaw,h.mobile]);if(revision===rootGeneration&&sig.length===signature.length&&sig.every((row,i)=>row.every((v,j)=>v===signature[i][j])))return;signature=sig;handles=next.map(h=>({...h,displayName:native.definitions[h.definition]?.name||h.displayName||h.definition}));revision=rootGeneration;adapter.setActors(handles,revision);},
  frame(now){if(dead)return null;if(!Number.isFinite(now)||now<lastNow)throw TypeError('Monotonic seconds required');lastNow=now;syncAudio();voicebox?.update({...policy,scope:policy.sceneScope,privacy:policy.privacy&&!(characterClicksWhilePrivate===true&&policy.sceneScope==='cantina')});return adapter.frame(now);},
  setScenePolicy(scope,visible=true,privacy=false,modal=false,muted=false){if(dead)return;policy={...policy,sceneScope:scope,visible,privacy,modal,muted};adapter.setPolicy({...policy,muted:muted||!audioEnabled});},
  clickCharacter(handle,{scope,event}={}){if(dead)return Promise.resolve(null);syncAudio();if(!context||context.state!=='running')return Promise.resolve(null);return adapter.clickCharacter(handle,scope);},
  cancel,
  inspect:()=>({dead,ownedInstances:owned.size,actors:handles.length,audioContextReady:context?.state==='running',readyDialogue:ready.entries.length,adapter:adapter.inspect(),dialogue:dialogue?.inspect(),voicebox:voicebox?.inspect()}),
  dispose(){if(dead)return;dead=true;try{adapter.dispose();}finally{dialogue?.dispose();voicebox?.dispose();for(const c of controllers)c.abort();owned.clear();handles=[];}}
 };
}
