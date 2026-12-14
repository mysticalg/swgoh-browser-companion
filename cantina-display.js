export const DISPLAY_KEY='swgoh-display-quality-v1';
export const DISPLAY_MODES=Object.freeze({high:{label:'High · 60 FPS target',fps:60,pixels:3840*2160,ratio:1.5,anisotropy:4},balanced:{label:'Balanced · 60 FPS target',fps:60,pixels:1920*1080,ratio:1.25,anisotropy:2},economy:{label:'Low power · 30 FPS target',fps:30,pixels:1280*720,ratio:1,anisotropy:1}});
export function displayMode(value){return Object.hasOwn(DISPLAY_MODES,value)?value:'high';}
export function mountCantinaDisplay({host,onChange=()=>{},doc=document,storage=globalThis.localStorage}={}){
 let mode='high';try{mode=displayMode(storage?.getItem(DISPLAY_KEY));}catch{}
 const details=doc.createElement('details');details.className='cantina-display';const summary=doc.createElement('summary');summary.textContent='Display and sound';details.append(summary);host.append(details);
 const label=doc.createElement('label');label.textContent='Graphics ';const select=doc.createElement('select');select.setAttribute('aria-label','Graphics quality');select.dataset.persist='false';
 for(const [key,value] of Object.entries(DISPLAY_MODES)){const option=doc.createElement('option');option.value=key;option.textContent=value.label;select.append(option);}select.value=mode;label.append(select);details.append(label);
 const meter=doc.createElement('output');meter.className='cantina-frame-rate';meter.setAttribute('aria-label','Observed scene frame rate');details.append(meter);
 select.onchange=()=>{mode=displayMode(select.value);try{storage?.setItem(DISPLAY_KEY,mode);}catch{}onChange(mode);};
 function compact(){for(const selector of ['.privacytoggle','#sound','.cantina-audio','#fullscreen','.companion-scene-controls']){const control=host.querySelector(selector);if(control&&!details.contains(control))details.append(control);}}
 compact();return {get mode(){return mode;},compact,update(ms){if(details.open)meter.textContent=ms>0?`${Math.round(1000/ms)} FPS · ${DISPLAY_MODES[mode].label.split(' · ')[0]}`:'';}};
}
