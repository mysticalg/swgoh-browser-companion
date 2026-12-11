let context=null;

function enabled(){
 try{return localStorage.getItem('swgoh-sound-enabled')!=='false';}catch{return true;}
}

/** A short game-style confirmation cue for a verified energy refill. */
export function playEnergyRefillCue(){
 if(!enabled())return;
 try{
  context ||= new (window.AudioContext||window.webkitAudioContext)();
  const start=()=>{
   const now=context.currentTime,master=context.createGain();
   master.gain.setValueAtTime(.0001,now);master.gain.exponentialRampToValueAtTime(.075,now+.015);master.gain.exponentialRampToValueAtTime(.0001,now+.42);master.connect(context.destination);
   for(const [offset,frequency] of [[0,440],[.09,660],[.18,880]]){
    const oscillator=context.createOscillator();oscillator.type='triangle';oscillator.frequency.setValueAtTime(frequency,now+offset);oscillator.frequency.exponentialRampToValueAtTime(frequency*1.08,now+offset+.16);oscillator.connect(master);oscillator.start(now+offset);oscillator.stop(now+.44);
   }
  };
  if(context.state==='suspended')context.resume().then(start).catch(()=>{});else start();
 }catch{}
}
