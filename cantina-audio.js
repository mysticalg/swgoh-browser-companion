import {companionEndpoint} from './companion-endpoint.js';
import {createAudioLayer} from './cantina-audio-layer.js';
import {setSfxVolume} from './ui-sfx.js';
import {loadNativeCantinaChannels} from './native-cantina-audio.js';
import {nativeMusicDucker} from './native-music-duck.js';
export async function initCantinaAudio({isActive=()=>true}={}){
 const read=(key,value)=>{try{return localStorage.getItem(key)??value;}catch{return value;}},save=(key,value)=>{try{localStorage.setItem(key,String(value));}catch{}};
 const box=document.createElement('details');box.className='cantina-audio';const summary=document.createElement('summary');summary.textContent='Audio';summary.title='Native Cantina music, ambience and effects';box.append(summary);const panel=document.createElement('div');panel.className='cantina-audio-panel';box.append(panel);document.querySelector('#sound').after(box);
 const range=(label,key,initial,change)=>{const row=document.createElement('label');row.textContent=label;const input=document.createElement('input');Object.assign(input,{type:'range',min:'0',max:'1',step:'.01',value:read(key,initial)});input.setAttribute('aria-label',label);input.oninput=()=>{save(key,input.value);change(Number(input.value));};row.append(input);panel.append(row);};range('Effects','swgoh-sfx-volume','.45',setSfxVolume);
 const status=document.createElement('small');status.textContent='Loading native Cantina audio…';panel.append(status);
 const endpoint=companionEndpoint(),base=new URL('./local-native-audio/manifest.json',location.href).href,channels=await loadNativeCantinaChannels({base,...(endpoint.privateServer?{privateOrigin:location.origin,privateBase:endpoint.apiBase}:{})});
 status.textContent=Object.keys(channels).length?(endpoint.privateServer?'Native Cantina · private cache':'Native Cantina · local cache'):'Native Cantina audio unavailable';status.title='Original cache-derived playback, restricted to the local or authenticated private app. Click anywhere if the browser requires an audio gesture.';
 for(const kind of ['music','ambience']){
  const label=kind==='music'?'Music':'Ambience',key=`swgoh-cantina-${kind}-volume`,media=new Audio(),layer=createAudioLayer({media,enabled:()=>read('swgoh-sound-enabled','true')!=='false',visible:()=>!document.hidden&&isActive(),volume:Number(read(key,'.25'))});media.preload='none';media.dataset.cantinaChannel=kind;
  const removeDucking=kind==='music'?nativeMusicDucker.add(layer):()=>{};
  const toggle=document.createElement('button');toggle.type='button';toggle.textContent=`Pause ${kind}`;toggle.disabled=!channels[kind];panel.append(toggle);toggle.onclick=()=>{void layer.toggle();toggle.textContent=`${layer.playing?'Pause':'Play'} ${kind}`;};range(`${label} volume`,key,'.25',value=>layer.setVolume(value));
  const row=document.createElement('label');row.textContent=`Loop ${kind}`;const loop=document.createElement('input');loop.type='checkbox';loop.checked=read(`swgoh-cantina-${kind}-loop`,'true')!=='false';loop.setAttribute('aria-label',`Loop ${kind}`);layer.setLoop(loop.checked);loop.onchange=()=>{layer.setLoop(loop.checked);save(`swgoh-cantina-${kind}-loop`,loop.checked);};row.append(loop);panel.append(row);
  const sync=()=>void layer.sync(),gesture=event=>{if(event.isTrusted)sync();};window.addEventListener('swgoh:sound-settings',sync);window.addEventListener('swgoh:cantina-mode',sync);document.addEventListener('visibilitychange',sync);document.addEventListener('pointerdown',gesture,{passive:true});document.addEventListener('keydown',gesture);
  media.addEventListener('error',()=>{toggle.disabled=true;toggle.textContent=`${label} unavailable`;});
  if(channels[kind])void layer.select(channels[kind]);
  window.addEventListener('pagehide',()=>{removeDucking();window.removeEventListener('swgoh:sound-settings',sync);window.removeEventListener('swgoh:cantina-mode',sync);document.removeEventListener('visibilitychange',sync);document.removeEventListener('pointerdown',gesture);document.removeEventListener('keydown',gesture);layer.destroy();},{once:true});
 }
}
