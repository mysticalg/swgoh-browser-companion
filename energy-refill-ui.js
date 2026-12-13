const key='swgohEnergyRefillPolicy';
const defaults={autoEnergyRefills:true,energyRefillMax:50,cantinaRefillMax:100};
let settings={...defaults};
try{const saved=JSON.parse(localStorage.getItem(key)||'null');if(saved){settings={autoEnergyRefills:typeof saved.autoEnergyRefills==='boolean'?saved.autoEnergyRefills:true,energyRefillMax:[50,100,150,200].includes(saved.energyRefillMax)?saved.energyRefillMax:50,cantinaRefillMax:[100,150,200].includes(saved.cantinaRefillMax)?saved.cantinaRefillMax:100};}}catch{}
export function energyRefillSettings(){return {...settings};}
export function addEnergyRefillSettings(after,prefix){
 const box=document.createElement('fieldset');box.className='refillsettings';const legend=document.createElement('legend');legend.textContent='Energy refills';box.append(legend);
 const toggleLabel=document.createElement('label'),toggle=document.createElement('input');toggle.type='checkbox';toggle.id=prefix+'energyrefills';toggle.dataset.persist='false';toggleLabel.title='Up to three refills per energy type and account per server day, including refills bought in the official game. Smart Complete buys the remaining daily quota first, even above normal energy capacity, then completes selected dailies before other quests or farming. Standalone quest actions refill as needed. The total crystal budget still applies, and crystals are reserved for energy.';toggleLabel.append(toggle,document.createTextNode('Automatically refill energy (up to 3/day per type)'));box.append(toggleLabel);
 const selects={};
 for(const [field,label,values] of [['energyRefillMax','Regular / Fleet / Mod / Conquest',[50,100,150,200]],['cantinaRefillMax','Cantina',[100,150,200]]]){
  const row=document.createElement('label');row.append(document.createTextNode(label+' '));row.title='Maximum crystals per refill. Higher-priced refills are skipped. This does not increase the total run budget; Conquest also keeps its separate budget share.';const icon=document.createElement('img');icon.src=new URL('./assets/icons/crystals.webp',import.meta.url).href;icon.alt='Crystals';row.append(icon);
  const select=document.createElement('select');select.id=prefix+field;select.dataset.persist='false';select.setAttribute('aria-label',label+' maximum crystals per refill');
  for(const value of values){const option=document.createElement('option');option.value=String(value);option.textContent=String(value);select.append(option);}row.append(select);box.append(row);selects[field]=select;
 }
 const sync=()=>{toggle.checked=settings.autoEnergyRefills;for(const [field,select] of Object.entries(selects)){select.value=String(settings[field]);select.disabled=!settings.autoEnergyRefills;}};
 const save=()=>{settings={autoEnergyRefills:toggle.checked,energyRefillMax:Number(selects.energyRefillMax.value),cantinaRefillMax:Number(selects.cantinaRefillMax.value)};try{localStorage.setItem(key,JSON.stringify(settings));}catch{}window.dispatchEvent(new Event('swgoh-energy-refills'));};
 toggle.onchange=save;for(const select of Object.values(selects))select.onchange=save;window.addEventListener('swgoh-energy-refills',sync);sync();after.after(box);return box;
}
