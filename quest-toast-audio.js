import {nativeAudioEligible} from './native-audio-eligibility.js';
import manifest from './assets/quest-toast-native/audio/manifest.json';
import {createQuestToastNativeAudio} from './quest-toast-native-audio-controller.js';
const mediaUrls={
 29994940:new URL('./assets/quest-toast-native/audio/pcm/29994940.wav',import.meta.url).href,
 200517878:new URL('./assets/quest-toast-native/audio/pcm/200517878.wav',import.meta.url).href,
 422387771:new URL('./assets/quest-toast-native/audio/pcm/422387771.wav',import.meta.url).href,
 869024121:new URL('./assets/quest-toast-native/audio/pcm/869024121.wav',import.meta.url).href,
 1021069278:new URL('./assets/quest-toast-native/audio/pcm/1021069278.wav',import.meta.url).href,
};
/** No AudioContext construction/resume here. The existing trusted SFX gesture owns unlock. */
export function mountQuestToastAudio({getContext,enabled,volume,window:win=globalThis.window,document:doc=win.document,fetchBuffer,now,onDiagnostic}={}){
 let observedContext=null,destroyed=false;
 const sync=()=>{const ready=controller.sync();void controller.prepare();return ready;};
 const context=()=>{
  const current=getContext?.()||null;
  if(current!==observedContext){observedContext?.removeEventListener?.('statechange',sync);observedContext=current;current?.addEventListener?.('statechange',sync);}
  return current;
 };
 const eligible=()=>nativeAudioEligible({location:win.location,document:doc});
 const controller=createQuestToastNativeAudio({manifest,mediaUrls,getContext:context,enabled:()=>!destroyed&&eligible()&&Boolean(enabled?.())&&!doc.hidden&&!doc.querySelector('dialog[open]')&&(!win.__game?.mode||win.__game.mode==='menu'),volume,fetchBuffer,now,onDiagnostic:detail=>{if(onDiagnostic)onDiagnostic(detail);else win.dispatchEvent(new CustomEvent('swgoh:quest-toast-audio-diagnostic',{detail}));}});
 const cue=event=>{void controller.handleCue(event.detail);};
 const gesture=event=>{if(event.isTrusted)win.queueMicrotask(()=>{if(!destroyed)sync();});};
 win.addEventListener('swgoh:quest-toast-cue',cue);win.addEventListener('swgoh:sound-settings',sync);win.addEventListener('swgoh:cantina-mode',sync);win.addEventListener('storage',sync);doc.addEventListener('visibilitychange',sync);doc.addEventListener('pointerdown',gesture,{passive:true});doc.addEventListener('keydown',gesture);
 const modal=new win.MutationObserver(sync);modal.observe(doc.body,{subtree:true,attributes:true,attributeFilter:['open']});sync();
 return {handleCue:controller.handleCue,sync,prepare:controller.prepare,snapshot:controller.snapshot,destroy(){if(destroyed)return;destroyed=true;modal.disconnect();observedContext?.removeEventListener?.('statechange',sync);win.removeEventListener('swgoh:quest-toast-cue',cue);win.removeEventListener('swgoh:sound-settings',sync);win.removeEventListener('swgoh:cantina-mode',sync);win.removeEventListener('storage',sync);doc.removeEventListener('visibilitychange',sync);doc.removeEventListener('pointerdown',gesture);doc.removeEventListener('keydown',gesture);controller.destroy();}};
}
