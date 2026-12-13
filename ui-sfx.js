import {nativeAudioEligible} from './native-audio-eligibility.js';
import {createNativeAudio,createRefillObserver} from './native-audio-controller.js';
const read=(key,fallback)=>{try{return localStorage.getItem(key)??fallback;}catch{return fallback;}};
const eligible=nativeAudioEligible();
const cue=name=>new URL(`./local-native-audio/${name}.wav`,location.href).href;
const enabled=()=>eligible&&read('swgoh-sound-enabled','true')!=='false';
const audio=createNativeAudio({contextFactory:()=>new (window.AudioContext||window.webkitAudioContext)(),fetchBuffer:async url=>{const response=await fetch(url);if(!response.ok)throw Error('Audio unavailable');return response.arrayBuffer();},urls:{'energy-refill':cue('energy-refill'),'menu-open':cue('menu-open'),'menu-close':cue('menu-close')},enabled,volume:Number(read('swgoh-sfx-volume','.45'))});
export const playEnergyRefillCue=()=>audio.play('energy-refill');
export const observeRefillSounds=createRefillObserver(name=>audio.play(name));
export const nativeEffectsContext=()=>audio.context;
// Called synchronously from the parent's original trusted gesture only.
export const unlockNativeEffects=event=>event?.isTrusted===true?audio.unlock():Promise.resolve(false);
export const nativeEffectsEnabled=enabled;
export const nativeEffectsVolume=()=>audio.volume;
export function setSfxVolume(value){audio.setVolume(value);try{localStorage.setItem('swgoh-sfx-volume',String(audio.volume));}catch{}window.dispatchEvent(new Event('swgoh:sound-settings'));}
export function updateSoundEnabled(){if(!enabled())audio.stop();window.dispatchEvent(new Event('swgoh:sound-settings'));}
export function initNativeSounds(){
 const gesture=event=>{void unlockNativeEffects(event);};document.addEventListener('pointerdown',gesture,{passive:true});document.addEventListener('keydown',gesture);
 const dialog=document.querySelector('#accountdialog');if(dialog){let wasOpen=dialog.open;new MutationObserver(()=>{if(dialog.open===wasOpen)return;wasOpen=dialog.open;void audio.play(wasOpen?'menu-open':'menu-close');}).observe(dialog,{attributes:true,attributeFilter:['open']});}
 document.addEventListener('visibilitychange',()=>{if(document.hidden)audio.stop();});
}
