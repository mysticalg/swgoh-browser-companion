const limit=(value,max=1)=>Math.max(0,Math.min(max,Number(value)||0));
/** Native static graph player. The host owns the already-unlocked AudioContext and settings. */
export function createQuestToastNativeAudio({manifest,mediaUrls,getContext,enabled=()=>true,volume=()=>1,fetchBuffer=async(url,{signal}={})=>{const response=await fetch(url,{signal,priority:'high'});if(!response.ok)throw Error('Native toast media unavailable');return response.arrayBuffer();},now=()=>Date.now(),maxVoices=12,maxGroups=12,maxCache=5,maxSeen=512,maxCueAgeMs=1000,scheduleAheadSeconds=.05,onDiagnostic}={}){
 const events=new Map((manifest?.events||[]).map(e=>[e.id,e])),media=new Map((manifest?.media||[]).map(m=>[m.id,m]));
 const groups=new Map(),cache=new Map(),rawCache=new Map(),seen=new Map();let context=null,master=null,destroyed=false,epoch=0,lastFailure=null;
 const maxVoiceCount=Math.max(1,Math.floor(limit(maxVoices,32))),maxGroupCount=Math.max(1,Math.floor(limit(maxGroups,32))),cacheLimit=Math.max(1,Math.floor(limit(maxCache,5))),seenLimit=Math.max(1,Math.floor(limit(maxSeen,4096)));
 const used=()=>[...groups.values()].reduce((n,g)=>n+g.reserved,0);
 function disposeVoice(group,voice,stop=false){
  if(voice.removed)return;voice.removed=true;voice.source.onended=null;
  if(stop){try{voice.source.stop(context?.currentTime||0);}catch{}}
  try{voice.source.disconnect();voice.gain.disconnect();}catch{}
  group.voices.delete(voice);group.reserved=Math.max(0,group.reserved-1);if(!group.reserved){groups.delete(group.key);try{group.bus?.disconnect();}catch{}}
 }
 function cancelGroup(group){group.cancelled=true;groups.delete(group.key);if(group.bus){try{group.bus.gain.cancelScheduledValues?.(context?.currentTime||0);group.bus.gain.value=0;group.bus.disconnect();}catch{}}for(const voice of [...group.voices])disposeVoice(group,voice,true);group.reserved=0;}
 function stopAll(){epoch++;for(const group of [...groups.values()])cancelGroup(group);}
 function clearCache(){for(const entry of rawCache.values())entry.abort?.abort();rawCache.clear();cache.clear();}
 function settings(){try{return {context:getContext?.()||null,on:Boolean(enabled()),volume:limit(volume())};}catch{return {context:null,on:false,volume:0};}}
 function sync(){
  if(destroyed)return false;const current=settings();
  if(current.context!==context){stopAll();if(context)clearCache();try{master?.disconnect();}catch{}master=null;context=current.context;}
  if(!current.on||!current.volume||!context||context.state!=='running'){stopAll();return false;}
  try{if(!master){master=context.createGain();master.connect(context.destination);}master.gain.setValueAtTime?.(current.volume,context.currentTime);master.gain.value=current.volume;return true;}
  catch{stopAll();lastFailure='context-unavailable';return false;}
 }
 function seenOnce(key){if(seen.has(key))return false;seen.set(key,now());while(seen.size>seenLimit)seen.delete(seen.keys().next().value);return true;}
 function diagnostic(detail,status,reason,extra={}){try{onDiagnostic?.({id:detail.id,name:detail.name,eventKey:detail.eventKey,accountCode:detail.accountCode,phase:detail.phase,status,reason,at:now(),ageMs:Number.isFinite(detail.scheduledAt)?now()-detail.scheduledAt:null,...extra});}catch{}}
 function fetchRaw(mediaId){
  const existing=rawCache.get(mediaId);if(existing){rawCache.delete(mediaId);rawCache.set(mediaId,existing);return existing.promise;}
  const url=mediaUrls?.[mediaId];if(!url||!media.has(mediaId))return Promise.reject(Error('Missing proven native media'));
  const abort=typeof AbortController==='function'?new AbortController():null,entry={abort,promise:null};
  entry.promise=Promise.resolve().then(()=>fetchBuffer(url,{signal:abort?.signal})).catch(error=>{if(rawCache.get(mediaId)===entry)rawCache.delete(mediaId);throw error;});
  rawCache.set(mediaId,entry);while(rawCache.size>cacheLimit){const oldest=rawCache.keys().next().value,old=rawCache.get(oldest);old.abort?.abort();rawCache.delete(oldest);}return entry.promise;
 }
 async function prepare(){
  if(destroyed)return false;const current=settings();if(!current.on||!current.volume)return false;
  // Five bounded local static fetches can complete before the trusted SFX gesture.
  // No context is constructed/resumed and no audio node is created by preparation.
  const result=await Promise.allSettled([...media.keys()].slice(0,cacheLimit).map(id=>cache.has(id)?Promise.resolve():fetchRaw(id)));
  return !destroyed&&result.every(row=>row.status==='fulfilled');
 }
 function load(mediaId,ctx){
  const existing=cache.get(mediaId);if(existing){cache.delete(mediaId);cache.set(mediaId,existing);return existing.promise;}
  const entry={promise:null};entry.promise=fetchRaw(mediaId).then(bytes=>ctx.decodeAudioData(bytes.slice(0))).then(buffer=>{
   rawCache.delete(mediaId);if(!buffer||!Number.isFinite(buffer.duration)||buffer.duration<=0)throw Error('Invalid decoded media');return buffer;
  }).catch(error=>{if(cache.get(mediaId)===entry)cache.delete(mediaId);throw error;});
  cache.set(mediaId,entry);while(cache.size>cacheLimit)cache.delete(cache.keys().next().value);return entry.promise;
 }
 async function handleCue(detail){
  if(destroyed||!detail||detail.source!=='native-serialized-timeline')return false;
  const event=events.get(Number(detail.id)),account=String(detail.accountCode||'').replace(/\D/g,''),emitter=detail.eventKey;
  if(!event||detail.name&&detail.name!==event.name||account.length!==9||typeof emitter!=='string'||!emitter||emitter.length>240)return false;
  const scope=JSON.stringify([account,emitter]),key=JSON.stringify([scope,event.id]);if(!seenOnce(key)){diagnostic(detail,'skipped','duplicate');return false;}
  // A native stop is authoritative even if the matching play is still loading or sound is now muted.
  if(event.operation==='stop'){
   for(const group of [...groups.values()])if(group.scope===scope&&group.layers.some(l=>l.soundId===event.targetId))cancelGroup(group);
   diagnostic(detail,'stopped','native-stop');return true;
  }
  const age=()=>Number.isFinite(detail.scheduledAt)?now()-detail.scheduledAt:Number(detail.lateByMs)||0;
  if(age()>maxCueAgeMs||age()<-1000){lastFailure='stale-cue';diagnostic(detail,'skipped',lastFailure);return false;}
  if(!sync()){lastFailure='disabled-or-context-unavailable';diagnostic(detail,'skipped',lastFailure);return false;}
  const layers=event.layers||[];
  if(!layers.length||layers.some(l=>!media.has(l.mediaId)||!Number.isFinite(l.staticHierarchyLinearGain)||l.staticHierarchyLinearGain<0||!Number.isFinite(l.playbackRate)||l.playbackRate<=0||!Number.isSafeInteger(l.nativeLoopCount)||l.nativeLoopCount<1||l.nativeLoopCount>1000))return false;
  if(groups.size>=maxGroupCount||used()+layers.length>maxVoiceCount){lastFailure='capacity';diagnostic(detail,'skipped',lastFailure);return false;}
  const group={key,scope,layers,reserved:layers.length,voices:new Set(),cancelled:false,status:'loading'},ctx=context,token=epoch;groups.set(key,group);
  try{
   const buffers=await Promise.all(layers.map(layer=>load(layer.mediaId,ctx)));
   const ready=sync();
   if(!ready||group.cancelled||destroyed||token!==epoch||context!==ctx||age()>maxCueAgeMs){const reason=age()>maxCueAgeMs?'media-load-stale':'playback-invalidated';cancelGroup(group);diagnostic(detail,'skipped',reason);return false;}
   // Prepare the entire layer group before any source starts; capacity is reserved during decode.
   group.bus=ctx.createGain();group.bus.gain.value=0;group.bus.connect(master);
   for(let i=0;i<layers.length;i++){
    const layer=layers[i],source=ctx.createBufferSource(),gain=ctx.createGain(),voice={source,gain,layer,removed:false};group.voices.add(voice);
    source.buffer=buffers[i];source.playbackRate.value=layer.playbackRate;gain.gain.value=layer.staticHierarchyLinearGain;source.connect(gain);gain.connect(group.bus);
    source.onended=()=>disposeVoice(group,voice);
    if(layer.nativeLoopCount>1){source.loop=true;source.loopStart=0;source.loopEnd=buffers[i].duration;}
   }
   const start=ctx.currentTime+limit(scheduleAheadSeconds,.05);group.status='playing';let i=0;
   for(const voice of group.voices){
    const layer=layers[i++],when=start+(layer.layerOffsetSeconds||0)+(layer.actionDelayMs||0)/1000+(layer.initialDelayMs||0)/1000;voice.source.start(when);
    // Loop50 is finite:50 complete source passes, never an unattended infinite loop.
    if(layer.nativeLoopCount>1)voice.source.stop(when+voice.source.buffer.duration*layer.nativeLoopCount/layer.playbackRate);
   }
   // Keep every layer inaudible until the complete group has scheduled successfully.
   if(ctx.currentTime>start)throw Error('Atomic sound scheduling deadline passed');
   if(group.bus.gain.setValueAtTime)group.bus.gain.setValueAtTime(1,start);else group.bus.gain.value=1;
   lastFailure=null;diagnostic(detail,'playing','native-graph',{voices:layers.length});return true;
  }catch(error){cancelGroup(group);lastFailure=error?.message==='Atomic sound scheduling deadline passed'?'scheduling-deadline':'media-or-graph-unavailable';diagnostic(detail,'skipped',lastFailure);return false;}
 }
 return {handleCue,sync,prepare,destroy(){if(destroyed)return;destroyed=true;stopAll();clearCache();seen.clear();try{master?.disconnect();}catch{}master=null;context=null;},
  snapshot:()=>({groups:groups.size,voices:[...groups.values()].reduce((n,g)=>n+g.voices.size,0),reserved:used(),cached:cache.size,prepared:rawCache.size,seen:seen.size,destroyed,lastFailure})};
}
