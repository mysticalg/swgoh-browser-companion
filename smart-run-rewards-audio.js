/** Finite source-derived reward/victory programs on the existing Effects context.
 * The presentation adapter supplies only recovered media/gain/pitch/timing.
 * This module never constructs or resumes an AudioContext or loops a sting.
 */
export function createSmartRunRewardsAudio({getContext,enabled,volume,fetchBuffer,
 onMusic=()=>{},onDiagnostic=()=>{},maxVoices=12}={}){
 const raw=new Map(),decoded=new Map(),voices=new Set(),seen=new Set();
 let epoch=0,destroyed=false,musicActive=false;
 const loudness=bus=>Math.max(0,Math.min(1,Number(volume?.(bus)??0)||0));
 const live=()=>!destroyed&&Boolean(enabled?.());
 function music(){const active=[...voices].some(v=>v.bus==='music');if(active!==musicActive){musicActive=active;onMusic(active);}}
 function release(voice){if(!voices.delete(voice))return;voice.source.onended=null;voice.source.disconnect();voice.envelope?.disconnect();voice.gain.disconnect();music();}
 function stop(){epoch++;for(const voice of [...voices]){try{voice.source.stop();}catch{}release(voice);}music();}
 function tracks(program){
  if(!Array.isArray(program?.tracks)||!program.tracks.length||program.tracks.length>maxVoices)return null;
  if(program.tracks.some(t=>typeof t.url!=='string'||!t.url||!['music','effects'].includes(t.bus)
   ||!Number.isFinite(t.start)||t.start<0||t.start>60||!Number.isFinite(t.gain)||t.gain<0||t.gain>16
   ||!Number.isFinite(t.rate??1)||(t.rate??1)<=0||(t.rate??1)>4
   ||!Number.isFinite(t.offset??0)||(t.offset??0)<0
   ||t.duration!==undefined&&(!Number.isFinite(t.duration)||t.duration<=0||t.duration>60)
   ||t.automation!==undefined&&(!Array.isArray(t.automation)||t.automation.length>1||t.automation.some(a=>a.type!=='gain'||a.timeBasis!=='source-seconds'||!Array.isArray(a.points)||!a.points.length||a.points.some((p,i)=>!Number.isFinite(p.time)||p.time<0||i&&p.time<=a.points[i-1].time||!Number.isFinite(p.value)||p.value<0||p.value>1||![4,7,9].includes(p.sourceInterp))))))return null;
  return program.tracks;
 }
 function bytes(url){if(!raw.has(url))raw.set(url,Promise.resolve().then(()=>fetchBuffer(url)).catch(error=>{raw.delete(url);throw error;}));return raw.get(url);}
 async function prepare(program){const rows=tracks(program);if(!rows||destroyed)return false;try{await Promise.all(rows.map(t=>bytes(t.url)));return true;}catch{onDiagnostic({status:'unavailable'});return false;}}
 async function play(program,key){
  if(typeof key!=='string'||!key||seen.has(key))return false;
  seen.add(key);if(seen.size>256)seen.delete(seen.values().next().value);
  const rows=tracks(program),ctx=getContext?.(),generation=epoch;
  if(!rows||!live()||ctx?.state!=='running'||rows.every(t=>loudness(t.bus)===0)||voices.size+rows.length>maxVoices)return false;
  try{
   const buffers=await Promise.all(rows.map(async t=>{
    let cached=decoded.get(t.url);if(!cached||cached.context!==ctx){cached={context:ctx,promise:bytes(t.url).then(b=>ctx.decodeAudioData(b.slice(0))).catch(e=>{if(decoded.get(t.url)===cached)decoded.delete(t.url);throw e;})};decoded.set(t.url,cached);}
    return cached.promise;
   }));
   if(generation!==epoch||!live()||getContext?.()!==ctx||ctx.state!=='running'||voices.size+rows.length>maxVoices)return false;
   const batch=[];
   try{
    for(let i=0;i<rows.length;i++){
     const row=rows[i],gain=ctx.createGain(),source=ctx.createBufferSource();
     gain.gain.value=row.gain*loudness(row.bus);gain.connect(ctx.destination);
     source.buffer=buffers[i];source.playbackRate.value=row.rate??1;
     const envelope=row.automation?.length?ctx.createGain():null;
     if(envelope){source.connect(envelope);envelope.connect(gain);}else source.connect(gain);
     const voice={source,gain,envelope,bus:row.bus,baseGain:row.gain};source.onended=()=>release(voice);voices.add(voice);batch.push(voice);
    }
    const start=ctx.currentTime+.025;for(let i=0;i<batch.length;i++){
     const row=rows[i],at=start+row.start,offset=row.offset??0;
     if(batch[i].envelope){const points=row.automation[0].points,param=batch[i].envelope.gain,rate=row.rate??1;
      param.setValueAtTime(points[0].value,at);
      for(let j=1;j<points.length;j++){const a=points[j-1],b=points[j],t=at+(b.time-offset)/rate;
       if(t<at)continue;
       if(a.sourceInterp===9)param.setValueAtTime(b.value,t);
       else if(a.sourceInterp===4)param.linearRampToValueAtTime(b.value,t);
       else {const curve=new Float32Array(129);for(let k=0;k<curve.length;k++){const x=1.5707964*k/(curve.length-1),xx=x*x;
         const factor=((xx*-.0012712094+.04148775)*xx-.49991244)*xx+.99999332;
         curve[k]=factor*(a.value-b.value)+b.value;}
        // Preserve the source SineRecip shape as a sampled WebAudio curve;
        // this does not claim the Wwise engine's floating-point bit parity.
        param.setValueCurveAtTime(curve,Math.max(at,at+(a.time-offset)/rate),(b.time-a.time)/rate);}
      }
     }
     if(row.duration===undefined)batch[i].source.start(at,offset);else batch[i].source.start(at,offset,row.duration);
    }
    music();onDiagnostic({status:'playing',voices:batch.length});return true;
   }catch(error){for(const voice of batch){try{voice.source.stop();}catch{}release(voice);}throw error;}
  }catch{onDiagnostic({status:'unavailable'});return false;}
 }
 function sync(){if(!live()){stop();return;}for(const voice of voices)voice.gain.gain.value=voice.baseGain*loudness(voice.bus);}
 return {prepare,play,sync,stop,snapshot:()=>({voices:voices.size,musicActive,destroyed}),destroy(){if(destroyed)return;destroyed=true;stop();raw.clear();decoded.clear();}};
}
