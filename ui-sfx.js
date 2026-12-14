import {nativeAudioEligible} from './native-audio-eligibility.js';
import {createNativeAudio,createRefillObserver} from './native-audio-controller.js';
import {createSoundPreferences,syncSoundPreferences} from './sound-preferences.js';
const preferences=createSoundPreferences();
const eligible=nativeAudioEligible();
const cue=name=>new URL(`./local-native-audio/${name}.wav`,location.href).href;
const enabled=()=>eligible&&preferences.read().enabled;
const audio=createNativeAudio({contextFactory:()=>new (window.AudioContext||window.webkitAudioContext)(),fetchBuffer:async url=>{const response=await fetch(url);if(!response.ok)throw Error('Audio unavailable');return response.arrayBuffer();},urls:{'energy-refill':cue('energy-refill'),'menu-open':cue('menu-open'),'menu-close':cue('menu-close')},enabled,volume:preferences.read().effectsVolume});
export const playEnergyRefillCue=()=>audio.play('energy-refill');
export const observeRefillSounds=createRefillObserver(name=>audio.play(name));
export const nativeEffectsContext=()=>audio.context;
// Called synchronously from the parent's original trusted gesture only.
export const unlockNativeEffects=event=>event?.isTrusted===true?audio.unlock():Promise.resolve(false);
export const nativeEffectsEnabled=enabled;
export const nativeEffectsVolume=()=>audio.volume;
export const nativeSoundPreferences=()=>preferences.read();
export function setSoundEnabled(value){preferences.setEnabled(value);updateSoundEnabled();}
export function setSfxVolume(value){preferences.setEffectsVolume(value);updateSoundEnabled();}
export function updateSoundEnabled(){syncSoundPreferences({audio,preferences:preferences.read()});if(!eligible)audio.stop();window.dispatchEvent(new Event('swgoh:sound-settings'));}
export function initNativeSounds(){
 const gesture=event=>{void unlockNativeEffects(event);};document.addEventListener('pointerdown',gesture,{passive:true});document.addEventListener('keydown',gesture);
 const dialog=document.querySelector('#accountdialog');if(dialog){let wasOpen=dialog.open;new MutationObserver(()=>{if(dialog.open===wasOpen)return;wasOpen=dialog.open;void audio.play(wasOpen?'menu-open':'menu-close');}).observe(dialog,{attributes:true,attributeFilter:['open']});}
 document.addEventListener('visibilitychange',()=>{if(document.hidden)audio.stop();});
 window.addEventListener('storage',event=>{if(event.key===null||['swgoh-sound-enabled','swgoh-sfx-volume'].includes(event.key)){preferences.refresh(event.key);updateSoundEnabled();}});
}
