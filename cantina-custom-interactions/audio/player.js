/** Reuse the parent's trusted AudioContext and master gain. Never creates or
 * resumes a context; the parent's gesture owns unlock. MP3s are pre-generated.
 * Manifest maps exact speaker+text to content-addressed audio receipts. */
export function createDialogueAudio({context,destination,manifest,baseURL,fetcher=globalThis.fetch,maxBuffers=16,crypto=globalThis.crypto,onBeforePlay=()=>true}={}){
 if(!context||!destination||!manifest||!baseURL||!crypto?.subtle)throw TypeError('Shared audio context, static manifest, crypto and master destination required');
 const base=new URL(baseURL),rows=new Map(),buffers=new Map(),pending=new Map(),controllers=new Set();let dead=false,muted=false,enabled=true,active=null,epoch=0;
 const gain=context.createGain();gain.gain.value=.7;gain.connect(destination);
 for(const row of manifest.entries||[]){if(row.status==='ready'&&row.speaker&&row.text&&/^[a-f0-9]{64}$/.test(row.id)&&/^[a-f0-9]{64}$/.test(row.sha256)&&[row.id+'.mp3','classic/'+row.id+'.mp3','generated/'+row.id+'.mp3'].includes(row.file)&&row.duration>0&&row.duration<=30)rows.set(row.speaker+':'+row.text,row);}
 function stop(){epoch++;if(active){const prior=active;active=null;try{prior.source.stop();}catch{}prior.source.disconnect();prior.done=true;}}
 async function preload(turns){
  const admitted=turns.slice(0,64).map(t=>rows.get((t.definition||t.speaker)+':'+t.text)).filter(Boolean);
  for(const row of admitted){if(dead)break;if(buffers.has(row.id))continue;if(pending.has(row.id)){await pending.get(row.id).catch(()=>{});continue;}
   const controller=new AbortController();controllers.add(controller);
   const task=(async()=>{try{
    const url=new URL(row.file,base);if(url.origin!==base.origin||!url.href.startsWith(base.href)||url.username||url.password||url.search||url.hash)throw Error('Nonstatic dialogue URL');
    const response=await fetcher(url,{signal:controller.signal});if(!response.ok)throw Error('Missing generated speech');const bytes=await response.arrayBuffer();if(bytes.byteLength>2*1024*1024)throw Error('Speech asset too large');
    const sha=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');if(sha!==row.sha256)throw Error('Speech fingerprint mismatch');
    const buffer=await context.decodeAudioData(bytes);if(dead)return;
    if(Math.abs(buffer.duration-row.duration)>.3)throw Error('Speech duration mismatch');buffers.set(row.id,buffer);while(buffers.size>maxBuffers)buffers.delete(buffers.keys().next().value);
   }finally{controllers.delete(controller);pending.delete(row.id);}})();pending.set(row.id,task);await task.catch(()=>{});
  }
 }
 return {preload,
  play(turn){if(onBeforePlay(turn)===false)return null;stop();if(dead||muted||!enabled||context.state!=='running'||turn.voiceMode!=='speech')return null;
   const row=rows.get(turn.definition+':'+turn.text),buffer=row&&buffers.get(row.id);if(!buffer)return null;
   const source=context.createBufferSource(),state={source,done:false,generation:epoch};source.buffer=buffer;source.connect(gain);source.onended=()=>{state.done=true;if(active===state)active=null;source.disconnect();};active=state;source.start();
   return {id:row.id,duration:buffer.duration,ended:()=>state.done,stop(){if(active===state)stop();else if(!state.done){try{source.stop();}catch{}state.done=true;source.disconnect();}}};},
  stop,setVolume(value){gain.gain.value=Math.max(0,Math.min(1,Number.isFinite(value)?value:0));},setMuted(value){muted=Boolean(value);if(muted)stop();},setEnabled(value){enabled=Boolean(value);if(!enabled)stop();},
  inspect:()=>({readyLines:rows.size,cached:buffers.size,loading:pending.size,audible:Boolean(active),enabled,muted}),
  dispose(){if(dead)return;dead=true;stop();for(const c of controllers)c.abort();controllers.clear();buffers.clear();pending.clear();gain.disconnect();}};
}
