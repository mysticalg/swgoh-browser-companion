import {gameIcon,iconForText,unitIcon,unitName} from './game-icons.js';
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
export function unitBadge(base,detail=''){
 const name=unitName(base),card=el('div',undefined,'visualunit');
 const portrait=el('span',name.split(/\s+/).slice(0,2).map(s=>s[0]).join(''),'visualportrait');
 const image=unitIcon(base);if(image)portrait.append(image);
 const info=el('span',undefined,'visualunitinfo');info.append(el('strong',name));if(detail)info.append(el('small',detail));
 card.append(portrait,info);return card;
}
export function progressVisual(label,current,target){
 const card=el('div',undefined,'visualobjective');card.append(el('span',label),el('strong',`${current} / ${target}`));
 const bar=el('progress');bar.max=Math.max(1,Number(target)||1);bar.value=Math.max(0,Number(current)||0);bar.setAttribute('aria-label',label);card.append(bar);return card;
}
export function resourceChip(name,value){const chip=el('span',undefined,'resourcechip');const image=iconForText(name);if(image)chip.append(image);chip.append(el('span',`${value} ${name}`));return chip;}
export function missionVisual(plan){
 const card=el('div',undefined,'visualmission'),icon=iconForText('Regular energy');if(icon)card.append(icon);
 const text=el('div');text.append(el('strong',plan.missionName||'Reviewed campaign mission'),el('small',plan.mission));card.append(text,resourceChip('Regular energy',plan.energyCost));return card;
}
const shortcutIcons={Quests:'icon_questreward_title',Ships:'icon_energy_ship_pve',Mods:'icon_energy_mod','Smart complete':'icon_dailybox',Conquest:'icon_energy_pathofconquest',Events:'icon_dailybox',Dailies:'icon_dailybox','Free rewards':'icon_dailybox',Guild:'icon_guild_raid_points',Farming:'icon_energy_pve',Shop:'goldcreditbar',Bronzium:'icon_dailybox',Inbox:'icon_dailybox'};
export function decorateVisualRows(){
 for(const button of document.querySelectorAll('.helpernav button,#smartsteps label')){
  if(button.dataset.visualDone)continue;button.dataset.visualDone='1';
  const label=button.textContent.trim(),key=shortcutIcons[label]||(/ship|fleet/i.test(label)?'icon_energy_ship_pve':/conquest/i.test(label)?'icon_energy_pathofconquest':/farm|campaign/i.test(label)?'icon_energy_pve':/shop/i.test(label)?'goldcreditbar':'icon_dailybox');
  button.querySelector('.gameicon')?.remove();const image=gameIcon(key);if(image)button.prepend(image);button.classList.add('visualshortcut');
 }
 for(const row of document.querySelectorAll('#questslog p,#smartlog p,#smartrelics p,#eventgains li,#allygains li')){
  if(row.querySelector('.gameicon'))continue;const label=row.textContent.split(/ × |: /)[0];const image=iconForText(label);if(image){row.prepend(image);row.classList.add('visualreward');}
 }
}
