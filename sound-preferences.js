const SOUND='swgoh-sound-enabled',VOLUME='swgoh-sfx-volume';
const volume=value=>Math.max(0,Math.min(1,Number(value)||0));

/** Stored preferences stay authoritative unless an explicit session change could not be saved. */
export function createSoundPreferences({storage,enabled=true,effectsVolume=.45}={}){
 let enabledOverride,volumeOverride;
 const read=(key,fallback)=>{try{return (storage??globalThis.localStorage)?.getItem(key)??fallback;}catch{return fallback;}};
 const write=(key,value)=>{try{const target=storage??globalThis.localStorage;if(!target)return false;target.setItem(key,String(value));return true;}catch{return false;}};
 const current=()=>{
  enabled=enabledOverride??(read(SOUND,String(enabled))!=='false');
  effectsVolume=volumeOverride??volume(read(VOLUME,String(effectsVolume)));
  return {enabled,effectsVolume};
 };
 return {
  read:current,
  setEnabled(value){enabled=Boolean(value);enabledOverride=write(SOUND,enabled)?undefined:enabled;return current();},
  setEffectsVolume(value){effectsVolume=volume(value);volumeOverride=write(VOLUME,effectsVolume)?undefined:effectsVolume;return current();},
  refresh(key){if(key===null||key===SOUND)enabledOverride=undefined;if(key===null||key===VOLUME)volumeOverride=undefined;return current();}
 };
}

/** Apply restored/current preferences without creating or resuming audio. */
export function syncSoundPreferences({preferences,audio,button,onEnabled}={}){
 const {enabled,effectsVolume}=preferences;
 audio?.setVolume(effectsVolume);if(!enabled)audio?.stop();
 if(button){button.textContent=enabled?'Sound on':'Sound off';button.setAttribute?.('aria-pressed',String(enabled));}
 onEnabled?.(enabled);return {enabled,effectsVolume};
}
