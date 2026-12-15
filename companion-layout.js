// Move existing controls once; polling updates their contents without replacing disclosure state.
import {showQuests} from './quests-ui.js';
import {iconForText} from './game-icons.js';
import {renderStatistics} from './statistics-ui.js';
let ready=false;
function revealPanel(node){
 if(!node||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 node.getAnimations().forEach(animation=>animation.cancel());
 node.animate([{opacity:.35,transform:'translateY(7px)'},{opacity:1,transform:'translateY(0)'}],{duration:180,easing:'cubic-bezier(.2,.8,.2,1)'});
}

function disclosure(title,nodes,parent){const d=document.createElement('details');d.className='helperdrawer';const s=document.createElement('summary');s.textContent=title;d.append(s);parent.append(d);for(const n of nodes)if(n)d.append(n);return d;}
export function simplifyCompanion(data){
 const profile=document.querySelector('#accountprofile');if(!ready){
  ready=true;const activities=document.querySelector('#activities');const children=[...activities.children];let group=[];let title='Daily activities';
  const flush=()=>{if(!group.length)return;const card=document.createElement('section');card.className='activitycard';const h=document.createElement('h3');h.textContent=title;card.append(h);const direct=group.filter(n=>n.matches('button')||n.querySelector('#rundailies'));const rest=group.filter(n=>!direct.includes(n));for(const n of direct)card.append(n);disclosure('Details, settings and logs',rest,card);activities.append(card);group=[];};
  for(const n of children){if(n.matches('#conquestcontrols,#farmcontrols,#shopcontrols,#smartcontrols,#territorycontrols,#questscontrols,#shipcontrols,#grandarenacontrols'))continue;if(n.tagName==='H3'){flush();title=n.textContent;n.remove();continue;}group.push(n);}flush();
  const free=document.querySelector('#freeclaims');disclosure('Reward categories and claim log',[...free.children].filter(n=>!n.matches('.rosterheading')),free);
  const inbox=document.querySelector('#inboxsection');inbox.open=false;
  const rosterHeading=document.querySelector('#rostercount').parentElement;const rosterNodes=[];let n=rosterHeading;while(n){const next=n.nextElementSibling;rosterNodes.push(n);n=next;}const collection=disclosure('Your collection — browse characters and ships',rosterNodes,profile);collection.id='collectiondrawer';
  const settings=document.querySelector('.accountactions');disclosure('Connection and helper settings',[...settings.children].filter(n=>!['accountrefresh','accountinbox'].includes(n.id)),settings);
  const nav=document.createElement('nav');nav.className='helpernav';nav.setAttribute('aria-label','Account shortcuts');profile.insertBefore(nav,profile.firstChild);
  for(const [label,id,filter] of [['Quests','questscontrols'],['Inventory','inventorypanel'],['Characters','collectiondrawer'],['Mods','inventorypanel','Mods'],['Farm mods','farmcontrols','mod'],['Ships','shipcontrols'],['Era Arena','eraarena'],['Grand Arena','grandarenacontrols'],['Smart complete','smartcontrols'],['Conquest','conquestcontrols'],['Events','eventrun'],['Dailies','rundailies'],['Free rewards','freeclaimall'],['Guild','territorycontrols'],['Farming','farmcontrols'],['Shop','shopcontrols'],['Bronzium','spendally'],['Inbox','inboxsection']]){const b=document.createElement('button');const icon=iconForText(label,({Quests:'icon_questreward_title',Inventory:'icon_dailybox',Characters:'icon_questreward_title',Mods:'icon_energy_mod','Farm mods':'icon_energy_mod',Ships:'icon_ship_currency_lg','Era Arena':'events_icon_territory_tournament','Grand Arena':'events_icon_territory_tournament','Smart complete':'icon_dailybox',Conquest:'icon_energy_pathofconquest',Events:'events_icon_tournament_generic',Dailies:'icon_energy_pve','Free rewards':'icon_dailybox',Guild:'icon_guild_raid_points',Farming:'icon_energy_pve',Shop:'icon_currency_arena',Bronzium:'icon_dailybox',Inbox:'icon_dailybox'})[label]);if(icon)b.append(icon);b.append(document.createTextNode(label));if(filter)b.dataset.shortcutFilter=filter;if(id==='questscontrols'){b.dataset.questTab='';b.setAttribute('aria-pressed','false');}b.onclick=()=>{if(id==='inventorypanel'){showQuests(false);for(const key of ['activities','freeclaims','collectiondrawer','inboxsection']){const section=document.getElementById(key);if(section)section.hidden=true;}const panel=document.getElementById('inventorypanel');panel.hidden=false;if(filter)panel.querySelector(`#inventorycategories [data-category="${filter}"]`)?.click();revealPanel(panel);panel.scrollIntoView({behavior:'smooth',block:'start'});return;}const inventory=document.getElementById('inventorypanel');if(inventory)inventory.hidden=true;for(const key of ['activities','freeclaims','collectiondrawer','inboxsection']){const section=document.getElementById(key);if(section)section.hidden=false;}showQuests(id==='questscontrols');const target=document.getElementById(id);for(let p=target;p&&p!==profile;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;if(filter&&id==='farmcontrols'){const search=document.getElementById('farmsearch');if(search){search.value=filter;search.dispatchEvent(new Event('input',{bubbles:true}));}}revealPanel(target);target?.scrollIntoView({behavior:'smooth',block:'start'});};nav.append(b);}
  const statisticsButton=document.createElement('button');const statisticsIcon=iconForText('Statistics','icon_dailybox');if(statisticsIcon)statisticsButton.append(statisticsIcon);statisticsButton.append(document.createTextNode('Statistics'));statisticsButton.type='button';statisticsButton.title='Charts of confirmed local account snapshots';statisticsButton.onclick=()=>{showQuests(false);for(const key of ['activities','freeclaims','collectiondrawer','inboxsection']){const section=document.getElementById(key);if(section)section.hidden=true;}const panel=document.getElementById('statisticspanel');if(panel){panel.hidden=false;renderStatistics(window.__swgohLastData||{});revealPanel(panel);panel.scrollIntoView({behavior:'smooth',block:'start'});}};nav.append(statisticsButton);
  for(const button of nav.children){const label=button.textContent.trim();if(label==='Smart complete')button.dataset.sharedShortcut='';if(button.hasAttribute('data-quest-tab'))button.dataset.sharedShortcut='';if(button!==statisticsButton)button.addEventListener('click',()=>{const panel=document.getElementById('statisticspanel');if(panel)panel.hidden=true;});}
  // Wrapped shortcut rows must not cover the button reached by scrolling.
  new ResizeObserver(()=>{const height=getComputedStyle(nav).position==='sticky'?Math.ceil(nav.getBoundingClientRect().height)+12:12;document.querySelector('#accountdialog').style.setProperty('--helpernav-offset',`${height}px`);}).observe(nav);
  document.getElementById('inventorypanel').hidden=true;
  for(const id of ['dailyresult','eventresult','eventgains','allygains','unlockresult','conquestresults','farmresult','shopresult']){const node=document.getElementById(id);if(node)disclosure('Results and rewards',[node],node.parentElement);}
  const farm=document.querySelector('#farmcontrols');disclosure('Farming target and spending settings',[...farm.children].filter(n=>n.matches('label')||n.tagName==='P'&&n.id!=='farmquote'),farm);
  const shop=document.querySelector('#shopcontrols');disclosure('Currency spending limits',[document.querySelector('#shopbudgets')],shop);
  const event=document.querySelector('#eventrun');const label=document.createElement('label');label.className='autoretry';label.innerHTML='<input id="eventautoretry" type="checkbox"> Automatically retry eligible events while this account panel is open';event.after(label);
 }
 // Form values and details remain mounted throughout account polling.
 document.querySelector('#accountdialog').classList.add('simplified');const smart=document.querySelector('#smartcontrols');if(smart&&smart.parentElement.firstElementChild!==smart)smart.parentElement.prepend(smart);
}
let nextScan=0,lastAttempt='';
export function retryEvents(data,request){
 if(!document.querySelector('#eventautoretry')?.checked||data.busy||!document.querySelector('#accountdialog').open)return;
 const preview=(data.eventResult?.preview?.checkedAt||0)>(data.eventPreview?.checkedAt||0)?data.eventResult.preview:data.eventPreview;
 const fingerprint=JSON.stringify((preview?.events||[]).filter(e=>!e.reason).map(e=>[e.event,e.instance,e.mission,e.progress]));
 if(preview&&!preview.eligible)lastAttempt='';
 if(preview?.eligible&&fingerprint!==lastAttempt){lastAttempt=fingerprint;nextScan=Date.now()+60000;request('/api/events/run');return;}
 if(Date.now()>=nextScan){nextScan=Date.now()+60000;request('/api/events/scan');}
}
