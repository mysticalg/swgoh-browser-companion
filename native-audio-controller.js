export function createNativeAudio({contextFactory,fetchBuffer,urls,enabled=()=>true,now=()=>Date.now(),volume=.45}){
 let context=null,gain=null,unlocked=false;const buffers=new Map(),voices=new Set(),last=new Map();
 async function unlock(){if(!enabled())return false;try{context ||= contextFactory();if(!gain){gain=context.createGain();gain.gain.value=volume;gain.connect(context.destination);}await context.resume();unlocked=context.state==='running';return unlocked;}catch{return false;}}
 async function play(name){
  if(!unlocked||!enabled()||!urls[name]||voices.size>=4)return false;const time=now();if(time-(last.get(name)??-Infinity)<(name==='energy-refill'?750:100))return false;last.set(name,time);
  try{if(!buffers.has(name))buffers.set(name,fetchBuffer(urls[name]).then(bytes=>context.decodeAudioData(bytes)).catch(error=>{buffers.delete(name);throw error;}));const buffer=await buffers.get(name);if(!enabled()||context.state!=='running'||voices.size>=4)return false;const source=context.createBufferSource();source.buffer=buffer;source.connect(gain);voices.add(source);source.onended=()=>{voices.delete(source);source.disconnect();};source.start();return true;}catch{return false;}
 }
 return {unlock,play,stop(){for(const source of voices){try{source.stop();source.disconnect();}catch{}}voices.clear();},setVolume(value){volume=Math.max(0,Math.min(1,Number(value)||0));if(gain)gain.gain.value=volume;},get volume(){return volume;},get context(){return context;}};
}
export function createRefillObserver(play){let initial=true;const seen=new Set();return rows=>{for(const row of rows||[]){const key=String(row.id??`${row.time}:${row.accountName}:${row.message}`);if(seen.has(key))continue;seen.add(key);if(!initial&&row.level==='success'&&/\brefill verified\b/i.test(row.message||''))play('energy-refill');}initial=false;if(seen.size>1600){const tail=[...seen].slice(-800);seen.clear();for(const key of tail)seen.add(key);}};}
