import {hash} from '../cohort.js';
/** Reviewed identity pools only. A species pool is explicitly identified as
 * such; it does not assert the recording belongs to a particular named Ewok. */
export function createVoiceboxSelector({clips,characters,seed='voicebox',cooldown=.6}={}){
 const pools=new Map(),last=new Map(),clicked=new Map();let serial=0;
 for(const clip of clips||[]){
  if(clip.status!=='cached'||clip.mappingReviewed!==true||!Array.isArray(clip.definitions)||!clip.id||!clip.file)continue;
  for(const definition of clip.definitions)if(characters[definition]?.type===1){if(!pools.has(definition))pools.set(definition,[]);pools.get(definition).push(clip);}
 }
 for(const rows of pools.values())rows.sort((a,b)=>a.id.localeCompare(b.id));
 return {choose(handle,now){
  if(!handle||!Number.isFinite(now)||typeof handle.definition!=='string'||!characters[handle.definition])return null;
  const key=handle.id||handle.definition;if(now-(clicked.get(key)??-Infinity)<cooldown)return null;
  const pool=pools.get(handle.definition)||[],choices=pool.length>1?pool.filter(c=>c.id!==last.get(handle.definition)):pool;if(!choices.length)return null;
  const row=choices[hash(seed+'|'+handle.definition+'|'+serial++)%choices.length];last.set(handle.definition,row.id);clicked.set(key,now);
  while(clicked.size>512)clicked.delete(clicked.keys().next().value);
  return {...row,actorId:handle.id,definition:handle.definition,selection:'random-matching-classic-sample'};
 },coverage:()=>Object.fromEntries([...pools].map(([id,rows])=>[id,rows.length])),reset(){last.clear();clicked.clear();serial=0;}};
}

/** One cached original sample at a time, using only the parent's shared trusted
 * AudioContext/master destination. Call from BOTH existing roster and Cantina
 * character click handlers. No new click listeners, timers, or game calls. */
export function createClassicVoicebox({context,destination,clips,characters,baseURL,isOwned,isCurrent,now,seed,fetcher=globalThis.fetch,crypto=globalThis.crypto,
 onBeforePlay=()=>{},onSample=()=>{},maxBuffers=16}={}){
 if(!context||!destination||![isOwned,isCurrent,now].every(x=>typeof x==='function')||!crypto?.subtle)throw TypeError('Parent shared audio and confirmed character callbacks required');
 const select=createVoiceboxSelector({clips,characters,seed}),base=new URL(baseURL),buffers=new Map(),pending=new Set(),gain=context.createGain();gain.gain.value=.7;gain.connect(destination);
 let active=null,epoch=0,dead=false,enabled=true,muted=false,lastClick=null;
 function stop(){epoch++;for(const c of pending)c.abort();pending.clear();if(active){const old=active;active=null;old.done=true;try{old.source.stop();}catch{}old.source.disconnect();}}
 async function playCharacter(handle,{scope='cantina'}={}){
  const click={definition:typeof handle?.definition==='string'?handle.definition:null,status:'blocked',reason:null};lastClick=click;
  const outcome=(status,reason=null)=>{if(lastClick===click){click.status=status;click.reason=reason;}};
  const blocked=dead?'disposed':!enabled?'disabled':muted?'muted':context.state!=='running'?'context-not-running':!['cantina','roster'].includes(scope)?'invalid-scope':isOwned(handle)!==true?'not-owned':isCurrent(handle,scope)!==true?'not-current':null;
  if(blocked){outcome('blocked',blocked);return null;}
  const sample=select.choose(handle,now());if(!sample){outcome('suppressed',select.coverage()[handle?.definition]?'cooldown':'no-matching-clip');return null;}stop();const generation=epoch;
  if(!/^[a-f0-9]{64}\.mp3$/.test(sample.file)||!/^[a-f0-9]{64}$/.test(sample.sha256)){outcome('failed','invalid-recording-receipt');return null;}
  const url=new URL(sample.file,base);if(url.origin!==base.origin||!url.href.startsWith(base.href)||url.search||url.hash||url.username||url.password){outcome('failed','invalid-recording-url');return null;}
  let stage='fetch';outcome('loading');
  try{
   let buffer=buffers.get(sample.sha256);
   if(!buffer){const controller=new AbortController();pending.add(controller);try{
    const response=await fetcher(url,{signal:controller.signal});if(!response.ok)throw Error('Classic sample unavailable');const bytes=await response.arrayBuffer();if(bytes.byteLength>4*1024*1024)throw Error('Classic sample exceeds bound');
    stage='fingerprint';const sha=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');if(sha!==sample.sha256)throw Error('Classic sample fingerprint changed');
    stage='decode';buffer=await context.decodeAudioData(bytes);if(!Number.isFinite(buffer.duration)||buffer.duration<=0||buffer.duration>60)throw Error('Classic sample duration exceeds bound');
    if(dead||generation!==epoch){outcome('cancelled');return null;}buffers.set(sample.sha256,buffer);while(buffers.size>maxBuffers)buffers.delete(buffers.keys().next().value);
   }finally{pending.delete(controller);}}
   if(dead||generation!==epoch||muted||!enabled||context.state!=='running'||isOwned(handle)!==true||isCurrent(handle,scope)!==true){outcome('cancelled');return null;}
   stage='playback';
   onBeforePlay({sample,handle,scope});const source=context.createBufferSource(),state={source,done:false,sample,handle,scope};source.buffer=buffer;source.connect(gain);source.onended=()=>{state.done=true;if(active===state)active=null;source.disconnect();};active=state;source.start();
   // Labels without verified transcription must not be presented as quotations.
   onSample({sample,handle,scope,duration:buffer.duration,caption:sample.transcriptStatus==='verified'?sample.transcript:null});
   outcome('playing');return {sample,duration:buffer.duration,ended:()=>state.done,stop(){if(active===state)stop();}};
  }catch{outcome(dead||generation!==epoch?'cancelled':'failed',dead||generation!==epoch?null:stage);return null;}
 }
 return {playCharacter,stop,
  update({visible=true,privacy=false,modal=false,scope}={}){if(!visible||privacy||modal||active&&(scope&&scope!==active.scope||isOwned(active.handle)!==true||isCurrent(active.handle,active.scope)!==true))stop();},
  setMuted(value){muted=Boolean(value);if(muted)stop();},setEnabled(value){enabled=Boolean(value);if(!enabled)stop();},setVolume(value){gain.gain.value=Math.max(0,Math.min(1,Number.isFinite(value)?value:0));},
  inspect:()=>({active:active?.sample.id||null,cached:buffers.size,pending:pending.size,coverage:select.coverage(),enabled,muted,lastClick:lastClick?{...lastClick}:null}),
  dispose(){if(dead)return;dead=true;stop();buffers.clear();select.reset();gain.disconnect();}};
}
