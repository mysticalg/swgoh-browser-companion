import {dailyResetView} from './daily-reset-view.js';
import {isDailyResetPause,isDailyResumeWait} from './account-run-status.js';
import {energyRefillLabel} from './energy-display-state.js';
import {accountLabel,summaryAccountLabel,mountAccountAliasEditor,destroyAccountAliasEditor} from './account-aliases.js';
import './account-aliases.css';
import './smart-alt-selection.css';
import {cantinaGuildFields} from './cantina-guild-identity.js';
import {createGuildManagement} from './guild-management-ui.js';
import {companionEndpoint} from './companion-endpoint.js';
import {createConnectionNotice} from './connection-notice.js';
const connectionNotice=createConnectionNotice({ttlMs:5000});
import {selectedCantinaPortrait} from './cantina-identity.js';
import {registerPrivateAccounts,privateText} from './privacy-mode.js';
import {rosterFrame,rosterRelicBadge} from './roster-presentation.js';
import {accountRenderKeys} from './account-render-state.js';
import {createStatusPollPolicy,readStatusPollContext,statusNeedsFull,statusDetailsAvailable} from './status-poll-policy.js';

import {accountCode,scopedAccountData,activityRequest,liveControlRequest,accountRemovalTarget} from './account-scope.js';

import {renderOperationLog,logLocal} from './operation-log.js';
import {mountCompanionSmartRunRewards} from './smart-run-rewards-entry.js';

import {simplifyCompanion,retryEvents} from './companion-layout.js';

import {decorateGameIcons} from './game-icons.js';

import catalogue from './assets/roster/catalogue.json';

import playerPortraitCatalogue from './assets/player-portraits/catalogue.json';

import {renderActivities} from './activity-ui.js';

import {renderInbox} from './inbox-ui.js';

import {enrichRoster,filterRoster,rosterSummary,CURRENCIES,ENERGY} from './roster-data.js';

import {gameIcon,iconForText,rewardIcon} from './game-icons.js';
import {mountPortraitRewardGains} from './portrait-reward-gains.js';
import './portrait-reward-gains.css';
const portraitRewardGains=mountPortraitRewardGains({icon:rewardIcon,storage:(()=>{try{return localStorage;}catch{return undefined;}})()});
import {mountCantinaRunStatus,cantinaRunView} from './cantina-run-status.js';
mountCompanionSmartRunRewards({icon:rewardIcon,reportError:message=>logLocal(message,'warning')});
import './cantina-run-status.css';
mountCantinaRunStatus();


import {renderStatistics,recordAccountStatistics} from './statistics-ui.js';

const $=s=>document.querySelector(s),dialog=$('#accountdialog'),status=$('#accountstatus'),connectButton=$('#accountconnect');
let connectionStatusKey='',connectionStatusAnimation=null;
function setConnectionStatus(message,{persistent=false}={}){
 const text=String(message||''),key=JSON.stringify([text,persistent]);
 if(key===connectionStatusKey)return;
 connectionStatusKey=key;connectionStatusAnimation?.cancel();connectionStatusAnimation=null;
 status.textContent=text;
 if(!persistent&&text&&typeof status.animate==='function'){
  const reduced=globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  connectionStatusAnimation=status.animate([{opacity:1,visibility:'visible'},{opacity:1,visibility:'visible',offset:5000/5400},{opacity:0,visibility:'hidden'}],{duration:reduced?5000:5400,fill:'forwards'});
 }
}


const {local,privateServer,supported,apiBase}=companionEndpoint(),apiFetch=(path,options)=>fetch(apiBase+path,options),nf=new Intl.NumberFormat('en-GB');let nonce='',timer=null,units=[],selected=null,pollFlight=null,pollGeneration=0,requesting=false,lastKeys={};
const statusPollPolicy=createStatusPollPolicy();
let statusDetailsNotice=null,statusDetailOwner=null;
function updateStatusDetailsView(raw=lastStatus){
 const loading=statusNeedsFull(readStatusPollContext(document))&&!statusDetailsAvailable(raw);
 if(!statusDetailsNotice){statusDetailsNotice=el('p','Loading task details…','accountstatusdetails');statusDetailsNotice.id='accountstatusdetails';statusDetailsNotice.setAttribute('role','status');dialog.querySelector('.accounthead')?.after(statusDetailsNotice);}
 statusDetailsNotice.hidden=!loading;
 const profile=$('#accountprofile');
 if(loading&&profile&&!statusDetailOwner){statusDetailOwner={profile,inert:profile.inert,visibility:profile.style.visibility,busy:profile.getAttribute('aria-busy')};profile.inert=true;profile.style.visibility='hidden';profile.setAttribute('aria-busy','true');}
 else if(!loading&&statusDetailOwner){const old=statusDetailOwner;old.profile.inert=old.inert;old.profile.style.visibility=old.visibility;old.busy===null?old.profile.removeAttribute('aria-busy'):old.profile.setAttribute('aria-busy',old.busy);statusDetailOwner=null;}
}

const ACCOUNT_PORTRAITS='swgohAccountPortraits';let accountPortraits={};try{accountPortraits=JSON.parse(localStorage.getItem(ACCOUNT_PORTRAITS)||'{}')||{};}catch{}

const CURRENCY_ICONS={1:'goldcreditbar',2:'crystals',4:'icon_dailybox',8:'events_icon_tournament_generic',9:'icon_episode_xp',10:'icon_pvp_credit',11:'icon_force_pts',12:'icon_pvp_credit_ship',13:'icon_dailybox',14:'icon_galactic_currency',15:'grind_ticket',16:'icon_fragments',17:'icon_guild_raid_points',18:'icon_guild_raid_points',19:'icon_ship_currency_lg',32:'icon_territory_credit',33:'icon_championshippoints',34:'icon_territory_geonosis_credit',35:'icon_galactic_bundle_currency',36:'icon_light_currency',37:'icon_dark_currency',38:'icon_currency_galacticchallenge',39:'icon_currency_pathofconquest',40:'icon_currency_datacron',41:'icon_currency_modreroll',42:'icon_territory_iii_credit',43:'icon_guild_raid_points',44:'icon_guild_raid_points',45:'icon_guild_raid_points',46:'icon_guild_raid_points',47:'icon_currency_galacticlegends',48:'icon_currency_episode',49:'icon_currency_eralevels',50:'icon_currency_eralevels',51:'icon_currency_arena'};

const ENERGY_ICONS={1:'icon_energy_pve',3:'icon_energy_ship_pve',4:'icon_energy_ship_pve',5:'icon_energy_cantina',6:'icon_energy_mod',7:'icon_energy_pathofconquest'};

let lastStatus=null,viewCode='',inspectionSerial=0;const inspectedProfiles=new Map(),inspectionRevisions=new Map();
const guildSettingsCache=new Map(),guildSettingsPending=new Set();
const guildManagement=createGuildManagement();

const rosterSnapshots=new Map(),balanceSnapshots=new Map(),altBalanceSnapshots=new Map();let changedRosterDefinitions=new Set(),rosterChangeDeltas=new Map(),rosterGlowTimer=null,balanceGlowTimer=null,dailyResetTimer=null;

function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}

async function saveAccountAlias(allyCode,alias){
 const send=()=>apiFetch('/api/account-aliases',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce||lastStatus?.nonce||''},body:JSON.stringify({allyCode,alias})});
 let response=await send();
 if(response.status===403){const fresh=await apiFetch('/api/status',{cache:'no-store'});if(!fresh.ok)throw Error('Helper unavailable');nonce=(await fresh.json()).nonce;response=await send();}
 const result=await response.json();if(!response.ok||result.allyCode!==allyCode||typeof result.alias!=='string')throw Error('Alias could not be saved');
 return result;
}

function aliasOptions(account){return {account,save:saveAccountAlias,onSaved:({allyCode,alias})=>{
 if(lastStatus){for(const saved of lastStatus.savedAccounts||[])if(saved.allyCode===allyCode)saved.alias=alias;show(lastStatus);}schedulePoll(0);
}};}

function portrait(u){
 const wrap=el('div',undefined,'rosterportrait');wrap.append(el('span',u.name.split(/\s+/).slice(0,2).map(s=>s[0]).join('')));
 if(u.portrait){const img=document.createElement('img');img.className='rosterface';img.alt='';img.loading='lazy';img.src=new URL(`./assets/roster/${u.portrait}.webp`,import.meta.url).href;img.onerror=()=>img.remove();wrap.append(img);}
 const image=(name,cls)=>{const img=document.createElement('img');img.src=new URL(`./assets/roster-frames/${name}.webp`,import.meta.url).href;img.alt='';img.className=cls;wrap.append(img);};
 const frame=rosterFrame(u);if(frame){image(frame,'rosterframe');wrap.title=`Gear ${u.gear}${u.relic?` · Relic ${u.relic}`:''}`;}
 if(u.type===1){const level=el('span',String(u.level),'rosterlevelbadge');wrap.append(level);const relic=rosterRelicBadge(u);if(relic){const badge=el('span',String(u.relic),'rosterrelicbadge');badge.style.backgroundImage=`url(${new URL(`./assets/roster-frames/${relic}.webp`,import.meta.url).href})`;wrap.append(badge);}}
 return wrap;
}

function tile(parent,label,value,note){const t=el('div',undefined,'accounttile');t.append(el('span',label),el('strong',value));if(note)t.append(el('small',note));parent.append(t);return t;}

function markChanged(node){if(!node)return;node.classList.remove('balancechanged');void node.offsetWidth;node.classList.add('balancechanged');}

function scheduleBalanceGlow(){clearTimeout(balanceGlowTimer);balanceGlowTimer=setTimeout(()=>{document.querySelectorAll('.balancechanged').forEach(node=>node.classList.remove('balancechanged'));},2200);}

function animateNumber(node,from,to,format=nf){if(!node)return;const a=Number(from),b=Number(to);if(!Number.isFinite(a)||!Number.isFinite(b)||a===b)return;const renderValue=typeof format==='function'?format:value=>format.format(value),started=performance.now(),duration=650;const tick=now=>{const progress=Math.min(1,(now-started)/duration),eased=1-Math.pow(1-progress,3);node.textContent=renderValue(Math.round(a+(b-a)*eased));if(progress<1)requestAnimationFrame(tick);};requestAnimationFrame(tick);}

function showBalanceDelta(node,from,to){const a=Number(from),b=Number(to),delta=b-a;if(!node||!Number.isFinite(a)||!Number.isFinite(b)||!delta)return;node.querySelectorAll('.balancedelta').forEach(item=>item.remove());const value=el('b',`${delta>0?'+':''}${nf.format(delta)}`,'balancedelta');value.classList.add(delta>0?'positive':'negative');value.setAttribute('aria-hidden','true');node.append(value);requestAnimationFrame(()=>value.classList.add('balancedeltaactive'));setTimeout(()=>value.remove(),1900);}

function dailyResetNode(row){const node=el('small',undefined,'altdailyreset');node.dataset.resetAt=String(row?.dailyResetAt||0);node.dataset.resetVerified=String(row?.dailyResetVerified===true);node.dataset.resetSource=row?.dailyResetSource||'unknown';node.dataset.serverTime=String(row?.serverTime||0);node.dataset.syncedAt=String(row?.syncedAt||0);node.title=row?.dailyResetVerified?'This account’s server daily quest expiry':(row?.dailyResetReason||'Awaiting this account’s verified daily quest expiry');return node;}
function updateDailyResetCountdowns(){const now=Date.now()/1000;for(const node of document.querySelectorAll('.altdailyreset'))node.textContent=dailyResetView({dailyResetAt:Number(node.dataset.resetAt||0),dailyResetVerified:node.dataset.resetVerified==='true',dailyResetSource:node.dataset.resetSource,serverTime:Number(node.dataset.serverTime||0),syncedAt:Number(node.dataset.syncedAt||0)},now).text;}

function ensureDailyResetTicker(){if(!dailyResetTimer)dailyResetTimer=setInterval(updateDailyResetCountdowns,1000);updateDailyResetCountdowns();}

function rosterChangeSet(code,next){const previous=rosterSnapshots.get(code),changed=new Set(),deltas=new Map(),labels=['level','stars','gear','relic','mods','skills','galacticPower'];if(previous)for(const [definition,value] of next){const prior=previous.get(definition);if(prior===value)continue;changed.add(definition);try{const before=JSON.parse(prior),after=JSON.parse(value),changes=[];for(const [index,label] of labels.entries()){const delta=Number(after[index])-Number(before[index]);if(Number.isFinite(delta)&&delta)changes.push({label,delta});}if(changes.length)deltas.set(definition,changes);}catch{}}rosterSnapshots.set(code,next);changedRosterDefinitions=changed;rosterChangeDeltas=deltas;clearTimeout(rosterGlowTimer);if(changed.size)rosterGlowTimer=setTimeout(()=>{changedRosterDefinitions.clear();rosterChangeDeltas.clear();document.querySelectorAll('.rostercard.rosterchanged').forEach(node=>node.classList.remove('rosterchanged'));},2200);return changed;}

function rosterValue(u){return JSON.stringify([u.level,u.stars,u.gear,u.relic,u.mods,u.skills,u.galacticPower]);}

function balanceValue(p){return {currencies:new Map((p.currencies||[]).map(c=>[Number(c.type),Number(c.quantity)])),energy:new Map((p.energy||[]).map(e=>[Number(e.type),Number(e.current)]))};}

async function loadGuildSettings(code){
 code=accountCode(code);if(!code||guildSettingsPending.has(code)||guildSettingsCache.has(code))return;
 const active=accountCode(lastStatus?.profile?.allyCode);if(!lastStatus?.connected||active!==code)return;
 guildSettingsPending.add(code);renderGuildSettings(lastStatus.profile);
 try{const response=await apiFetch('/api/guild/settings',{cache:'no-store'}),value=await response.json();if(!response.ok)throw Error(value.error||'Guild settings could not be loaded.');guildSettingsCache.set(code,value);}catch(error){guildSettingsCache.set(code,{error:error.message||'Guild settings could not be loaded.'});}
 finally{guildSettingsPending.delete(code);if(lastStatus?.profile&&accountCode(lastStatus.profile.allyCode)===code){renderGuildSettings(lastStatus.profile);}}
}

async function saveGuildSettings(code,form){
 code=accountCode(code);if(!code||guildSettingsPending.has(code))return;
 const payload={name:form.elements.name.value,description:form.elements.description.value,levelRequirement:Number(form.elements.levelRequirement.value)};
 guildSettingsPending.add(code);form.querySelector('button[type="submit"]').disabled=true;setConnectionStatus('Saving guild settings and waiting for confirmation…');
 try{const current=await apiFetch('/api/status',{cache:'no-store'});if(!current.ok)throw Error('The local companion is unavailable.');const status=await current.json();if(!status.connected||accountCode(status.profile?.allyCode)!==code)throw Error('Connect this account before changing its guild settings.');if(status.busy)throw Error('Wait for the current account activity to finish.');nonce=status.nonce;const response=await apiFetch('/api/guild/settings',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce},body:JSON.stringify(payload)}),value=await response.json();if(!response.ok)throw Error(value.error||'Guild settings could not be confirmed.');guildSettingsCache.set(code,value);setConnectionStatus('Guild settings updated and confirmed.');}
 catch(error){guildSettingsCache.set(code,{error:error.message||'Guild settings could not be confirmed.'});setConnectionStatus(error.message||'Guild settings could not be confirmed.',{persistent:true});}
 finally{guildSettingsPending.delete(code);if(lastStatus?.profile&&accountCode(lastStatus.profile.allyCode)===code){renderGuildSettings(lastStatus.profile);}schedulePoll(0);}
}

function renderGuildSettings(p){
 const details=$('#accountdetails');if(!details||!p?.guild)return;details.querySelector('.guildsettings')?.remove();
 const code=accountCode(p.allyCode),panel=el('section',undefined,'guildsettings'),heading=el('div',undefined,'guildsettingsheading');heading.append(el('h4','Guild settings'),el('small','Native game settings'));panel.append(heading);
 const active=accountCode(lastStatus?.profile?.allyCode)===code&&Boolean(lastStatus?.connected),value=guildSettingsCache.get(code);
 if(!active){panel.append(el('p','Connect this account to load and edit its guild settings.','accountnote'));details.append(panel);return;}
 if(guildSettingsPending.has(code)){panel.append(el('p','Loading guild settings…','accountnote'));details.append(panel);return;}
 if(!value){const button=el('button','Load guild settings','guildsettingsload');button.type='button';button.onclick=()=>loadGuildSettings(code);panel.append(button);details.append(panel);return;}
 if(value.error){panel.append(el('p',value.error,'accountwarning'));const button=el('button','Try again','guildsettingsload');button.type='button';button.onclick=()=>{guildSettingsCache.delete(code);loadGuildSettings(code);};panel.append(button);details.append(panel);return;}
 const role=el('p',`Role: ${value.memberRole||'Unknown'}${value.memberCount!==null&&value.memberCount!==undefined?` · ${value.memberCount}/${value.memberMax||'?' } members`:''}`,'accountnote');panel.append(role);
 if(!value.canEdit){panel.append(el('p','Only the guild leader can change these settings.','accountnote'));details.append(panel);return;}
 const form=el('form',undefined,'guildsettingsform');form.addEventListener('submit',event=>{event.preventDefault();saveGuildSettings(code,form);});
 const titleLabel=el('label','Guild title');titleLabel.htmlFor='guild-setting-name';const name=document.createElement('input');name.id='guild-setting-name';name.name='name';name.maxLength=40;name.required=true;name.value=value.name||'';titleLabel.append(name);
 const descriptionLabel=el('label','Description');descriptionLabel.htmlFor='guild-setting-description';const description=document.createElement('textarea');description.id='guild-setting-description';description.name='description';description.maxLength=500;description.rows=3;description.value=value.description||'';descriptionLabel.append(description);
 const levelLabel=el('label','Entry level');levelLabel.htmlFor='guild-setting-level';const level=document.createElement('input');level.id='guild-setting-level';level.name='levelRequirement';level.type='number';level.min='1';level.max='95';level.required=true;level.value=String(value.levelRequirement??1);levelLabel.append(level);
 const save=el('button','Save guild settings','guildsettingssave');save.type='submit';form.append(titleLabel,descriptionLabel,levelLabel,save);panel.append(form);details.append(panel);
}

let inventoryCategory='All',inventorySearch='',inventorySort='name',inventoryLimit=60,inventoryKey='';

function renderInventory(profile){

 const items=profile.inventoryItems||[],key=JSON.stringify(items);if(key!==inventoryKey){inventoryKey=key;inventoryLimit=60;}

 const nav=$('#inventorycategories'),list=$('#inventoryitems'),summary=$('#inventorysummary');if(!nav||!list)return;

 let modTools=$('#modtools');if(!modTools){modTools=el('div',undefined,'inventorytools');modTools.id='modtools';for(const [label,payload,hint] of [['Sort mods + claim mail',{equipBest:true,maxUnits:500,maxClaims:500},'Fill compatible empty slots, sell spare low-dot mods and collect mail. Use Smart Complete for five-dot sales and reveals.'],['Equip empty slots',{sell:false,claim:false,equipBest:true,maxUnits:500},'Fill compatible empty slots, prioritizing speed and role. Preserves existing builds.'],['Sell low-dot mods',{equip:false,claim:false},'Sell only unlocked unequipped mods below five dots. Preserves five/six-dot, locked and equipped mods.']]){const button=el('button',label,'modmanagebutton');button.type='button';button.title=hint;const icon=gameIcon('icon_energy_mod');if(icon)button.prepend(icon);button.onclick=()=>{const target=modTools.dataset.account;if(target)request('/api/action/mods.manage',payload,false,target);};modTools.append(button);}list.before(modTools);}modTools.dataset.account=accountCode(profile.allyCode);modTools.hidden=inventoryCategory!=='Mods';
 let storage=modTools.querySelector('#modstoragestatus');if(!storage){storage=el('p');storage.id='modstoragestatus';modTools.append(storage);}
 const review=$('#modcontrols');if(review){if(modTools.nextElementSibling!==review)modTools.after(review);review.hidden=modTools.hidden;}
 const m=profile.modStorage;storage.textContent=m?.canEquipBest!==undefined?`${m.stored}/${m.capacity} stored · ${m.mailbox} in mail · ${m.canEquipBest} matching empty slots · ${m.unrevealed} with hidden stats · Farming target 450`:'';
 for(const button of modTools.querySelectorAll('button'))button.disabled=Boolean(lastStatus?.busy)||!modTools.dataset.account;



 const counts=new Map();for(const item of items)counts.set(item.category,(counts.get(item.category)||0)+1);
 if(!counts.has('Mods'))counts.set('Mods',0);

 nav.replaceChildren();for(const name of ['All',...counts.keys()]){const button=el('button',`${name} · ${name==='All'?items.length:counts.get(name)}`);button.type='button';button.dataset.category=name;button.setAttribute('role','tab');button.setAttribute('aria-selected',String(inventoryCategory===name));button.onclick=()=>{inventoryCategory=name;inventoryLimit=60;renderInventory(profile);};nav.append(button);}

 const search=$('#inventorysearch');if(search&&search.value!==inventorySearch)search.value=inventorySearch;

 if(search&&!search.dataset.bound){search.dataset.bound='true';search.addEventListener('input',()=>{inventorySearch=search.value;inventoryLimit=60;renderInventory(profile);});}

 const sort=$('#inventorysort');if(sort&&sort.value!==inventorySort)sort.value=inventorySort;

 if(sort&&!sort.dataset.bound){sort.dataset.bound='true';sort.addEventListener('change',()=>{inventorySort=sort.value;inventoryLimit=60;renderInventory(profile);});}

 const rows=items.filter(item=>(inventoryCategory==='All'||item.category===inventoryCategory)&&`${item.name} ${item.id} ${item.detail||''}`.toLocaleLowerCase().includes(inventorySearch.toLocaleLowerCase()));

 rows.sort((a,b)=>inventorySort==='quantity'?(b.quantity-a.quantity)||a.name.localeCompare(b.name):inventorySort==='value'?((b.value??-1)-(a.value??-1))||a.name.localeCompare(b.name):a.name.localeCompare(b.name)||String(a.id).localeCompare(String(b.id)));

 summary.textContent=`${nf.format(rows.length)} items shown · grouped from this account snapshot`;list.replaceChildren();

 for(const item of rows.slice(0,inventoryLimit)){const tile=el('article',undefined,'inventorytile'),base=item.category==='Character shards'?item.id.replace(/^unitshard_/,''):['Characters','Ships'].includes(item.category)?item.id:'',portrait=catalogue.units[base]?.portrait,icon=portrait?gameIcon(`portrait:${portrait}`):iconForText(item.name,item.icon),quantity=nf.format(item.quantity),tooltip=[item.name,item.detail,item.category,`Quantity: ${quantity}`,item.value?`Estimated inventory value / potential: ${nf.format(item.value)}`:''].filter(Boolean).join('\n');tile.title=tooltip;tile.setAttribute('aria-label',tooltip);tile.tabIndex=0;if(icon){icon.classList.add('inventoryicon');icon.alt=item.name;tile.append(icon);}else tile.append(el('span','◈','inventoryicon inventoryfallback'));tile.append(el('strong',item.name,'inventoryname'),el('b',`× ${quantity}`,'inventoryquantity'));list.append(tile);}

 const more=$('#inventorymore');more.hidden=rows.length<=inventoryLimit;more.onclick=()=>{inventoryLimit+=60;renderInventory(profile);};

}

function portraitFor(roster){for(const unit of roster||[]){const meta=catalogue.units[unit.definition];if(meta?.type===1&&meta.portrait)return meta.portrait;}for(const unit of roster||[]){const portrait=catalogue.units[unit.definition]?.portrait;if(portrait)return portrait;}return '';}

function rememberPortrait(allyCode,roster,portraitId){const code=String(allyCode||'').replace(/\D/g,'');const hasPortrait=portraitId!==undefined&&portraitId!==null&&portraitId!=='',selected=hasPortrait&&String(portraitId)!=='0'&&gameIcon(`playerportrait:${portraitId}`)?`playerportrait:${portraitId}`:'';const old=accountPortraits[code]||'';const portrait=selected||(!hasPortrait&&old.startsWith('playerportrait:')?old:portraitFor(roster));if(!code||!portrait||old===portrait)return;accountPortraits[code]=portrait;try{localStorage.setItem(ACCOUNT_PORTRAITS,JSON.stringify(accountPortraits));}catch{}}

function appendAvatar(parent,accountName,roster,allyCode,portraitId){const code=String(allyCode||'').replace(/\D/g,'');rememberPortrait(code,roster,portraitId);const portrait=accountPortraits[code]||portraitFor(roster)||'',fallback=()=>el('span',(accountName||'?').split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase(),'accountavatar accountavatar-fallback');const avatar=portrait?gameIcon(portrait.startsWith('playerportrait:')?portrait:`portrait:${portrait}`):null;if(avatar){avatar.className='accountavatar';avatar.alt='';avatar.setAttribute('aria-hidden','true');avatar.title=accountName;avatar.onerror=()=>avatar.replaceWith(fallback());parent.append(avatar);}else parent.append(fallback());}

let cantinaRosterKey='';

function publishCantinaRoster(raw){

 const balances=new Map((raw.accountBalances?.accounts||[]).map(row=>[accountCode(row.allyCode),row])),active=accountCode(raw.profile?.allyCode);

 const accounts=(raw.savedAccounts||[]).map(saved=>{

  const code=accountCode(saved.allyCode),row=balances.get(code)||{},profile=code===active?raw.profile||{}:{},roster=profile.roster?.length?profile.roster:row.roster||[];

  const best=roster.filter(unit=>catalogue.units[unit.definition]?.type===1).sort((a,b)=>Number(b.galacticPower||0)-Number(a.galacticPower||0))[0],meta=best?catalogue.units[best.definition]:null;

  const reportedPortraitId=[row.portraitId,profile.portraitId].find(id=>id!==undefined&&id!==null&&id!=='')??'',{portraitId,portraitSource}=selectedCantinaPortrait({reported:reportedPortraitId,cached:accountPortraits[code],definitions:playerPortraitCatalogue.definitions}),portraitTexture=playerPortraitCatalogue.definitions[portraitId]?.texture||'';

  return {allyCode:code,name:row.name||profile.name||saved.name||'SWGoH account',...cantinaGuildFields(row,profile,saved),level:Number(row.level??profile.level)||0,highestGalacticPower:Number(row.highestGalacticPower??profile.highestGalacticPower)||0,portraitId,portraitSource,portraitTexture,fallbackPortrait:meta?.portrait||'',fallbackCharacter:meta?.name||'',fallbackDefinition:best?.definition||'',rosterConfirmed:Boolean((row.snapshotRevision||row.syncedAt||profile.snapshotRevision||profile.syncedAt)&&roster.length),ownedDefinitions:roster.filter(unit=>catalogue.units[unit.definition]?.type===1).map(unit=>unit.definition).filter(Boolean).sort(),cantinaUnlockHistory:profile.cantinaUnlockHistory||row.cantinaUnlockHistory||null};

 });

 const key=JSON.stringify(accounts);if(key===cantinaRosterKey)return;cantinaRosterKey=key;

 try{localStorage.setItem('swgoh-cantina-alt-roster-v1',key);}catch{}

 window.dispatchEvent(new CustomEvent('swgoh:alt-roster',{detail:{accounts}}));

}

async function inspectAccount(code){

 viewCode=accountCode(code);$('#runallaccounts').checked=false;$('#runallaccounts').dispatchEvent(new Event('input',{bubbles:true}));lastKeys={};if(!dialog.open)dialog.showModal();if(lastStatus)show(lastStatus);

 await loadInspection(viewCode);

}

async function loadInspection(code){

 const serial=++inspectionSerial;

 try{const response=await apiFetch(`/api/accounts/inspect?allyCode=${encodeURIComponent(code)}`,{cache:'no-store'});if(!response.ok)return;const result=await response.json();if(serial!==inspectionSerial||code!==viewCode||accountCode(result.profile?.allyCode)!==code)return;inspectedProfiles.set(code,result.profile);if(lastStatus)show(lastStatus);}catch{}

}

function scopeControls(raw,data){

 const all=data.allAccounts;dialog.classList.toggle('allaccounts',all);dialog.querySelector('.accounthead h2').textContent=all?'All saved accounts':'Your SWGoH account';

 let views=$('#accountviewcontrols');if(!views){views=el('nav',undefined,'accountviewcontrols');views.id='accountviewcontrols';views.setAttribute('aria-label','Account views');const allButton=el('button','All alts summary');allButton.type='button';allButton.id='viewallaccounts';allButton.onclick=()=>{$('#runallaccounts').checked=true;$('#runallaccounts').dispatchEvent(new Event('change',{bubbles:true}));};const picker=el('select');picker.id='accountviewpicker';picker.setAttribute('aria-label','Inspect saved account');picker.onchange=()=>inspectAccount(picker.value);views.append(allButton,picker);dialog.querySelector('.accounthead').after(views);}

 const saved=raw.savedAccounts||[],picker=$('#accountviewpicker'),key=JSON.stringify(saved.map(row=>[row.allyCode,row.name,row.alias]));picker.dataset.persist='false';if(picker.dataset.accounts!==key){picker.replaceChildren();for(const row of saved){const option=el('option',accountLabel(row));option.value=row.allyCode;picker.append(option);}picker.dataset.accounts=key;}picker.value=viewCode||raw.profile?.allyCode||'';picker.hidden=all||saved.length<2;picker.disabled=all;$('#viewallaccounts').hidden=saved.length<2;$('#viewallaccounts').setAttribute('aria-pressed',String(all));

 let note=$('#accountscopenote');if(!note){note=el('p',undefined,'accountnote');note.id='accountscopenote';$('#accountprofile').prepend(note);}

 note.hidden=!all&&!data.profile?.inspectionCached;note.textContent=all?`Shared Smart Complete and quest settings · all ${saved.length} saved accounts`:data.profile?.inspectionPartial?'Viewing cached balances and roster. Use Refresh account to load its full details.':'Viewing the last account snapshot. Balances continue updating while jobs run.';note.title=all?'The selected job and these settings apply independently to every saved account. Every budget is per account; unused allowance is not transferred between alts.':'';

 let quick=$('#allaccountactions');if(!quick){quick=el('section',undefined,'allaccountactions');quick.id='allaccountactions';quick.append(el('h3','Run on all saved accounts'));for(const [label,path] of [['Dailies','/api/dailies/run'],['Free rewards','/api/free/claim-all'],['Events','/api/events/run'],['Bronzium','/api/bronzium/spend-all'],['Inbox rewards','/api/inbox/claim-all']]){const button=el('button',label);button.type='button';button.onclick=()=>request(path);quick.append(button);}$('#activities').before(quick);}

 quick.hidden=!all;for(const button of quick.querySelectorAll('button'))button.disabled=data.busy||!data.connected;

 $('#accountrefresh').textContent=all?'Refresh all accounts':'Refresh account';
 $('#accountrefresh').hidden=all;

 // Linking is global setup, so keep it directly visible even in the aggregate view.

 if(all&&$('#accountlink').parentElement!==views)views.append($('#accountlink'));

}

function renderAltBalances(data){

 const box=$('#altbalanceoverview'),target=$('#altbalancerows'),saved=data.savedAccounts||[],enabled=$('#runallaccounts').checked;
 const balances=data.accountBalances||{},refresh=$('#altbalancesrefresh');
 refresh.hidden=saved.length<2;refresh.disabled=Boolean(balances.running||data.busy&&!data.liveControls?.supported);
 refresh.textContent=balances.running?`Refreshing ${balances.completed||0}/${balances.total||saved.length}…`:'Refresh all accounts';

 box.hidden=!enabled||saved.length<2;if(box.hidden)return;

 const rows=balances.accounts||[],current=String(data.profile?.allyCode||'').replace(/\D/g,''),accountTasks=cantinaRunView(lastStatus||data).accounts;

 const known=new Map([...target.children].map(card=>[card.dataset.allyCode,card]));

 for(const [code,card] of known)if(!saved.some(account=>String(account.allyCode)===code)){destroyAccountAliasEditor(card);card.remove();}

 for(const account of saved){

  const code=String(account.allyCode||''),row=rows.find(item=>item.allyCode===code)||(code===current?data.profile:null);let card=known.get(code);

  if(!card){card=el('article',undefined,'altbalancecard');card.dataset.allyCode=code;card.append(el('div',undefined,'altbalancecardhead'));const inspect=el('button','Inspect','altinspect');inspect.type='button';inspect.onclick=()=>inspectAccount(code);card.append(inspect,el('div',undefined,'altbalancecardbody'));target.append(card);}

 // The account renderer owns a single footer; layout adapters never reparent its timer.
 let footer=card.querySelector(':scope > .altbalancecardfooter');if(!footer){footer=el('div',undefined,'altbalancecardfooter');card.append(footer);}
 const resetNodes=[...card.querySelectorAll('.altdailyreset')],retainedReset=footer.querySelector('.altdailyreset')||resetNodes[0]||dailyResetNode(row);
 if(footer.childElementCount!==1||footer.firstElementChild!==retainedReset)footer.replaceChildren(retainedReset);
 for(const resetNode of resetNodes)if(resetNode!==retainedReset)resetNode.remove();

 const run=data.multiRun,ownedTask=accountTasks.get(code)?.source==='account-run',singleJob=ownedTask||!run?.accounts?.length?accountTasks.get(code):null,job=ownedTask?null:run?.accounts?.find(item=>accountCode(item.allyCode)===accountCode(code)),refillQuotes=row?.energyRefillQuotes||inspectedProfiles.get(code)?.energyRefillQuotes,key=JSON.stringify([account,row,refillQuotes,job,singleJob,run?.running,balances.running]),resourceKey=JSON.stringify([row?.currencies,row?.energy,row?.level,row?.rosterCount,row?.highestGalacticPower]),previousResource=altBalanceSnapshots.get(code),currentResource={key:resourceKey,currencies:new Map((row?.currencies||[]).map(item=>[Number(item.type),Number(item.quantity)])),energy:new Map((row?.energy||[]).map(item=>[Number(item.type),Number(item.current)]))};if(card.dataset.renderKey===key)continue;card.dataset.renderKey=key;altBalanceSnapshots.set(code,currentResource);const balanceChanged=Boolean(previousResource&&previousResource.key!==resourceKey);

  const header=card.querySelector('.altbalancecardhead'),inspectButton=card.querySelector('.altinspect');header.replaceChildren();const avatarWrap=el('div',undefined,'altportraitwrap');appendAvatar(avatarWrap,row?.name||account.name,row?.roster,code,row?.portraitId);const deltaRows=altBalanceDeltas(row,previousResource);if(deltaRows.length){const badge=el('div',undefined,'altportraitdeltas');for(const change of deltaRows){const line=el('div',undefined,'altportraitdelta');line.classList.add(change.delta>0?'positive':'negative');const icon=iconForText(change.label,change.iconKey);if(icon){icon.classList.add('altportraitdeltaicon');icon.alt=change.label;line.append(icon);}line.append(el('b',`${change.delta>0?'+':''}${nf.format(change.delta)}`));line.title=`${change.label}: ${change.delta>0?'+':''}${nf.format(change.delta)}`;badge.append(line);}avatarWrap.append(badge);}header.append(avatarWrap);const identity=el('div',undefined,'altbalanceidentity'),name=el('strong',undefined,'altbalancename');name.textContent=summaryAccountLabel({...account,name:`${row?.name||account.name}${row?.level!==undefined?` (${row.level})`:''}`});identity.append(name);const gp=Number(row?.highestGalacticPower??row?.galacticPower??(code===current?data.profile?.highestGalacticPower:inspectedProfiles.get(code)?.highestGalacticPower));identity.append(el('small',Number.isFinite(gp)&&gp>0?`GP: ${nf.format(gp)}`:'GP: refresh balances to load','altbalancegp'));const headerActions=el('div',undefined,'altbalanceactions');headerActions.append(el('small',code==='legacy'?'Legacy session':code.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3')),inspectButton);header.append(identity,headerActions);card.querySelector('.altinspect').setAttribute('aria-label',`Inspect ${accountLabel({...account,name:row?.name||account.name||code})}`);

  const body=card.querySelector('.altbalancecardbody'),wasOpen=body.querySelector('details')?.open;body.replaceChildren();

  if(job){const paused=isDailyResetPause(job),deferred=job.waitingForFreeAttempts||isDailyResumeWait(job),failed=Boolean(!paused&&!deferred&&(job.error||job.ok===false)),state=el('p',run.running?(job.current||'Waiting'):paused||deferred?`Last group run: ${job.current}`:failed?`Last group run: Needs attention · ${job.error||job.current||'No further error details were supplied'}`:`Last group run: ${job.ok?'finished':'stopped'}`,'altaccountstate');state.classList.add(failed?'failed':run.running?'running':paused?'paused':'finished');state.title=job.error||job.current||'';body.append(state);const spent=Number(job.crystalsSpent??job.progress?.crystalsSpent??0);if(spent){const cost=el('span',`${nf.format(spent)} `,'altaccountspent');cost.append(gameIcon('crystals')||document.createTextNode('crystals'),document.createTextNode(' used'));body.append(cost);}}

  if(!job&&singleJob&&singleJob.state!=='idle'){const state=el('p',singleJob.text+(singleJob.percent!==null?` \u00b7 planned stages ${Math.round(singleJob.percent)}%`:''),'altaccountstate');state.classList.add(singleJob.state==='attention'?'failed':singleJob.state==='complete'?'finished':'running');state.title=state.textContent;body.append(state);}

  const reset=dailyResetNode(row);footer.replaceChildren(reset);

  if(!row){body.append(el('p',balances.running?'Waiting for balance snapshot…':'Press Refresh all to load this account.','accountnote'));continue;}

  if(row?.error){body.append(el('p',row.error,'accountwarning')); continue;}

  const currencies=new Map((row?.currencies||[]).map(item=>[Number(item.type),item.quantity])),money=el('div',undefined,'altbalancemoney');

  for(const [id,label] of [[1,'Credits'],[2,'Crystals'],[19,'Ship building materials']])money.append(balanceIcon(label,nf.format(currencies.get(id)??0),previousResource?.currencies.get(id),CURRENCY_ICONS[id]));body.append(money);

  const more=el('div',undefined,'altbalanceother'),title=el('div',`Energy + currencies · ${row?.syncedAt?new Date(row.syncedAt*1000).toLocaleTimeString('en-GB'):'not refreshed'}`,'altbalancesynced');more.append(title);

  const extra=el('div',undefined,'altbalanceextra');for(const item of row?.energy||[]){const label=ENERGY[item.type]||`Energy ${item.type}`,quote=refillQuotes?.[item.type]??refillQuotes?.[String(item.type)],crystals=Number(currencies.get(2)||0),button=el('button',undefined,'energybalancebutton');button.type='button';button.dataset.refillAvailable=String(Boolean(quote&&crystals>=Number(quote.price)));button.append(balanceIcon(label,`${nf.format(item.current)} / ${nf.format(item.maximum)}`,previousResource?.energy.get(Number(item.type)),ENERGY_ICONS[item.type]));button.disabled=button.dataset.refillAvailable!=='true'||Boolean(data.busy&&!data.liveControls?.supported);button.title=quote?`${label}: refill costs ${nf.format(quote.price)} crystals. Click to review and confirm.`:`${label}: no refill is currently available`;button.setAttribute('aria-label',`${label} ${item.current} of ${item.maximum}${quote?`, refill for ${quote.price} crystals`:''}`);if(quote)button.onclick=()=>confirmEnergyRefill(code,Number(item.type),quote,item.current,item.maximum,crystals,row?.name||account.name);extra.append(button);}

  for(const item of row?.currencies||[]){if([1,2,3,19].includes(Number(item.type)))continue;extra.append(balanceIcon(CURRENCIES[item.type]||`Currency ${item.type}`,nf.format(item.quantity),previousResource?.currencies.get(Number(item.type)),CURRENCY_ICONS[item.type]));}more.append(extra);more.open=true;body.append(more);if(balanceChanged){markChanged(card);scheduleBalanceGlow();}

 }


}

function altBalanceDeltas(row,previous){if(!row||!previous)return[];const changes=[];for(const item of row.currencies||[]){const id=Number(item.type),before=previous.currencies.get(id),after=Number(item.quantity);if(before!==undefined&&Number.isFinite(after)&&after!==Number(before)&&CURRENCY_ICONS[id])changes.push({label:CURRENCIES[id]||`Currency ${id}`,iconKey:CURRENCY_ICONS[id],delta:after-Number(before)});}for(const item of row.energy||[]){const id=Number(item.type),before=previous.energy.get(id),after=Number(item.current);if(before!==undefined&&Number.isFinite(after)&&after!==Number(before)&&ENERGY_ICONS[id])changes.push({label:ENERGY[id]||`Energy ${id}`,iconKey:ENERGY_ICONS[id],delta:after-Number(before)});}return changes;}

function balanceIcon(label,value,from,iconKey){const span=el('span');span.title=label;span.setAttribute('aria-label',`${label}: ${value}`);const icon=iconForText(label,iconKey);if(icon){icon.alt=label;span.append(icon);}else span.append(el('span',label,'balancefallback'));const amount=el('b',value,'balancevalue'),to=Number(String(value).replace(/,/g,'').split('/')[0].trim());span.append(amount);if(from!==undefined&&Number.isFinite(Number(from))&&Number.isFinite(to)&&Number(from)!==to){const suffix=String(value).includes('/')?` / ${String(value).split('/').slice(1).join('/').trim()}`:'';animateNumber(amount,from,to,v=>`${nf.format(v)}${suffix}`);showBalanceDelta(span,from,to);}return span;}

function confirmEnergyRefill(code,kind,quote,current,maximum,crystals,name='this account'){const label=ENERGY[kind]||`Energy ${kind}`,price=Number(quote?.price);if(!Number.isInteger(price)||price<=0)return;if(!window.confirm(privateText(`Refill ${label} for ${name}?\nCurrent energy: ${nf.format(current)} / ${nf.format(maximum)}\nCurrent price: ${nf.format(price)} crystals\nCrystal balance: ${nf.format(crystals)}`)))return;request('/api/action/energy.refill',{energyType:Number(kind),expectedPrice:price},false,code);}

function renderLiveQueue(data){

 let box=$('#livecontrolqueue');if(!box){box=el('div',undefined,'accountnote');box.id='livecontrolqueue';box.setAttribute('aria-live','polite');$('#accountviewcontrols').after(box);}

 const rows=(data.liveControls?.commands||[]).filter(row=>['queued','running'].includes(row.status));box.hidden=!rows.length;box.replaceChildren();

 for(const row of rows){const name=(data.savedAccounts||[]).find(account=>accountCode(account.allyCode)===row.allyCode)?.name||row.allyCode,label=row.kind==='refresh'?'Refresh account':row.kind==='guild.view'?'Load guild management':row.kind==='guild.manage'?'Guild change · after current run':`${ENERGY[row.payload?.energyType]||'Energy'} refill · ${row.payload?.expectedPrice} crystals`;box.append(el('div',`${name} · ${label} · ${row.status}`));}

}

function renderGroupRun(data,all){

 const batch=data.multiRun,summary=$('#multirunstatus');summary.hidden=!all||!batch;summary.replaceChildren();if(!batch)return;

 const rows=batch.accounts||[],failed=rows.filter(row=>!isDailyResetPause(row)&&!isDailyResumeWait(row)&&!row.waitingForFreeAttempts&&(row.error||row.ok===false)).length,paused=rows.filter(isDailyResetPause).length,queued=rows.filter(isDailyResumeWait).length;

 summary.append(el('strong',`${batch.running?'Running across':'Last group run ·'} ${rows.length||data.savedAccounts?.length||0} accounts`));

 if(batch.crystalLimit!==undefined){const total=el('p',undefined,'accountnote');total.append(el('span',`${batch.crystalsSpent||0} `),gameIcon('crystals')||document.createTextNode('crystals'),el('span',` used in total · up to ${batch.crystalLimit} per account`));summary.append(total);}

 if(!batch.running&&failed)summary.append(el('small',`${failed} account${failed===1?'':'s'} needed attention in that run. Inspect the account or its log for details.`,'accountwarning'));
 if(!batch.running&&paused)summary.append(el('small',`${paused} account${paused===1?'':'s'} paused at daily reset. Run Smart Complete for the new daily objectives.`,'accountnote'));
 if(!batch.running&&queued)summary.append(el('small',`${queued} account${queued===1?'':'s'} queued to resume remaining dailies automatically. Keep Companion running.`,'accountnote'));

}

function stats(p){

 const code=accountCode(p.allyCode)||'active',previous=balanceSnapshots.get(code),current=balanceValue(p);balanceSnapshots.set(code,current);

 const currency=new Map((p.currencies||[]).map(c=>[Number(c.type),c])),wallet=$('#wallet');wallet.replaceChildren();

 for(const [id,label] of [[1,'Credits'],[2,'Crystals'],[19,'Ship building materials']]){const c=currency.get(id),next=c?.quantity,from=previous?.currencies.get(id),t=tile(wallet,label,next===undefined?'—':nf.format(next),c?.bonus?`Bonus: ${nf.format(c.bonus)}`:undefined);t.dataset.balanceKey=`currency:${id}`;if(previous&&from!==next){markChanged(t);animateNumber(t.querySelector('strong'),from,next);showBalanceDelta(t,from,next);}}

 const summary=rosterSummary(units);tile(wallet,'Roster',`${summary.characters} characters`,`${summary.ships} ships · ${summary.sevenStar} at 7★`);

 const energy=$('#accountenergy');energy.replaceChildren();

  for(const e of p.energy||[]){const id=Number(e.type),label=ENERGY[id]||`Energy ${id}`,quote=p.energyRefillQuotes?.[id]??p.energyRefillQuotes?.[String(id)],crystals=Number(currency.get(2)?.quantity||0),t=el('button',undefined,'energytile');t.type='button';t.dataset.balanceKey=`energy:${id}`;t.dataset.refillAvailable=String(Boolean(quote&&crystals>=Number(quote.price)));const title=el('span',undefined,'energytilelabel'),icon=iconForText(label,ENERGY_ICONS[id]);if(icon){icon.alt=label;title.append(icon);}title.append(document.createTextNode(label));t.append(title,el('strong',`${nf.format(e.current)} / ${nf.format(e.maximum)}`));const bar=el('div',undefined,'energybar'),fill=el('i');fill.style.width=`${e.maximum?Math.min(100,e.current/e.maximum*100):0}%`;bar.append(fill);const refill=el('small',energyRefillLabel(p.energyRefillQuotes,id,n=>nf.format(n)),'energyrefillprice');t.append(bar,el('small',e.current>e.maximum?'Above cap':e.current===e.maximum?'Full':e.regenSeconds?`+1 every ${Math.round(e.regenSeconds/60)} min`:'Regeneration details not loaded'),refill);t.disabled=t.dataset.refillAvailable!=='true'||Boolean(lastStatus?.busy&&!lastStatus?.liveControls?.supported||$('#runallaccounts').checked||!p.allyCode);t.title=quote?`${label} refill · current price ${nf.format(quote.price)} crystals`:`Refresh ${label} details to check refill availability`;if(quote)t.onclick=()=>confirmEnergyRefill(p.allyCode,id,quote,e.current,e.maximum,crystals,p.name);const before=previous?.energy.get(id);if(previous&&before!==e.current){markChanged(t);animateNumber(t.querySelector('strong'),before,e.current,v=>`${nf.format(v)} / ${nf.format(e.maximum)}`);showBalanceDelta(t,before,e.current);}energy.append(t);}

 if(!p.energy)energy.append(el('p','Refresh to load energy and currency balances.','accountnote'));

  const more=$('#otherbalances');more.replaceChildren();for(const c of p.currencies||[]){const id=Number(c.type);if(id===3||[1,2,19].includes(id))continue;const row=el('div',undefined,'balancerow'),from=previous?.currencies.get(id);row.dataset.balanceKey=`currency:${id}`;row.append(el('span',CURRENCIES[id]||(id>=20&&id<=31?`Guild raid currency ${id-19}`:`Currency ${id}`)),el('strong',nf.format(c.quantity)));if(previous&&from!==c.quantity){markChanged(row);animateNumber(row.querySelector('strong'),from,c.quantity);showBalanceDelta(row,from,c.quantity);}more.append(row);}

 const details=$('#accountdetails');details.replaceChildren();if(p.guild)tile(details,'Guild',p.guild);if(p.allyCode&&p.allyCode!=='0')tile(details,'Ally code',p.allyCode.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3'));if(p.highestGalacticPower)tile(details,'Highest galactic power',nf.format(p.highestGalacticPower));if(p.xp!==undefined)tile(details,'Player XP',nf.format(p.xp));tile(details,'Relic units',String(summary.relic));guildManagement.render(p,details);

 if(previous&&[...current.currencies].some(([id,value])=>value!==previous.currencies.get(id))||previous&&[...current.energy].some(([id,value])=>value!==previous.energy.get(id)))scheduleBalanceGlow();

 $('#accountupdated').textContent=(p.balanceSyncedAt||p.syncedAt)?`Balances confirmed ${new Date((p.balanceSyncedAt||p.syncedAt)*1000).toLocaleTimeString('en-GB')} | Updated during running actions`:'Account snapshot | Refresh to update';

}

let unitModelCleanup=null;

function details(u,refreshRoster=true){unitModelCleanup?.();unitModelCleanup=null;selected=u.definition;const d=$('#unitdetail');d.hidden=false;d.replaceChildren();const close=el('button','Close details','detailclose');close.onclick=()=>{unitModelCleanup?.();unitModelCleanup=null;selected=null;d.hidden=true;render();};const hero=el('section',undefined,'unitbrowserhero'),model=el('div',undefined,'unitmodelpreview');model.setAttribute('aria-label',`${u.name} 3D model preview`);hero.append(model,portrait(u),el('div',undefined,'unitbrowserheading'));hero.querySelector('.unitbrowserheading').append(el('h3',`${u.name} (${u.level})`),el('p',Number.isFinite(u.galacticPower)?`GP ${nf.format(u.galacticPower)}`:'GP —','unitpower'));d.append(close,hero,el('p',u.type===2?'Ship':u.type===1?'Character':'Unit','unitkind'));if(u.type===1&&typeof window.__swgohRenderRosterUnitModel==='function')unitModelCleanup=window.__swgohRenderRosterUnitModel(model,u);else model.textContent=u.type===1?'3D preview is unavailable.':'No cached character model for this unit.';const list=el('dl');const values=[['Galactic Power',Number.isFinite(u.galacticPower)?nf.format(u.galacticPower):'Refresh to load'],['Level',u.level],['Stars',`${u.stars} / 7`],...(u.type===1?[['Gear',u.gear],['Relic',u.relic??'Refresh to load'],['Equipped mods',u.mods??'Refresh to load']]:[]),['Skills',u.skills??'Refresh to load'],['Alignment',({1:'Neutral',2:'Light Side',3:'Dark Side'})[u.alignment]||'Unknown']];for(const [label,value] of values)list.append(el('dt',label),el('dd',String(value)));const loadout=el('section',undefined,'unitloadout');loadout.append(el('h4','Loadout and mods'),el('p',u.type===1?(u.mods!==undefined?`${u.mods} equipped mods are recorded in this snapshot.`:'Refresh to load equipped mods.'):'Ships use ship components rather than character mods.','unitloadoutnote'));if(u.type===1)loadout.append(el('p',u.gear?`Gear ${u.gear}${u.relic?` · Relic ${u.relic}`:''} · Skills ${u.skills??'refresh needed'}`:'Gear data unavailable.','unitloadoutnote'));d.append(list,loadout,el('p',u.categories.join(' · '),'unitcategories'),el('code',u.definition));if(refreshRoster)render();}

function render(){const filters={search:$('#rostersearch').value,type:$('#rostertype').value,alignment:$('#rosteralignment').value,stars:$('#rosterstars').value,gear:$('#rostergear').value,sort:$('#rostersort').value};const filtered=filterRoster(units,filters);$('#rostercount').textContent=`${filtered.length} of ${units.length} units`;const grid=$('#roster');grid.replaceChildren();for(const u of filtered){const card=el('button',undefined,'rostercard');card.setAttribute('aria-pressed',String(selected===u.definition));card.dataset.unit=u.definition;if(changedRosterDefinitions.has(u.definition))card.classList.add('rosterchanged');const portraitNode=portrait(u);const changes=rosterChangeDeltas.get(u.definition);if(changes?.length){const badge=el('div',undefined,'rosterdelta');for(const change of changes){const value=el('b',`${change.delta>0?'+':''}${nf.format(change.delta)}`,'rosterdeltavalue');value.classList.add(change.delta>0?'positive':'negative');value.title=change.label;badge.append(value);}portraitNode.append(badge);}card.append(portraitNode);const info=el('div',undefined,'rostercardinfo');info.append(el('strong',`${u.name} (${u.level})`),Number.isFinite(u.galacticPower)?el('small',`GP ${nf.format(u.galacticPower)}`,'unitpower'):el('small','GP —','unitpower'),el('span','★'.repeat(u.stars)+'☆'.repeat(7-u.stars),'unitstars'),el('small',u.type===2?'Ship':`Gear ${u.gear}${u.relic?` · R${u.relic}`:''}`));card.append(info);card.onclick=()=>details(u);grid.append(card);}$('#rosterempty').hidden=filtered.length!==0;}

function show(raw){lastStatus=raw;updateStatusDetailsView(raw);registerPrivateAccounts([...(raw.savedAccounts||[]),...(raw.accountBalances?.accounts||[]),...(raw.multiRun?.accounts||[]),raw.profile],[raw.profile?.guild]);publishCantinaRoster(raw);for(const button of document.querySelectorAll('.modmanagebutton'))button.disabled=Boolean(raw.busy);if(!viewCode&&!$('#runallaccounts').checked)viewCode=accountCode(raw.profile?.allyCode);if(viewCode&&!(raw.savedAccounts||[]).some(row=>accountCode(row.allyCode)===viewCode))viewCode='';const all=$('#runallaccounts').checked&&(raw.savedAccounts?.length||0)>1;$('#runallaccounts').checked=all;const data=scopedAccountData(raw,{all,code:viewCode,cached:inspectedProfiles.get(viewCode)});if(raw.maintenance?.requested)data.busy=true;window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:raw,all,accountCode:viewCode,selectedProfile:data.profile}}));scopeControls(raw,data);renderOperationLog(raw,request);rememberPortrait(data.profile?.allyCode,data.profile?.roster,data.profile?.portraitId);const cancel=$('#jobcancel');if(cancel){/* Cancellation lives in the live-output dock, away from the account switcher. */cancel.hidden=true;cancel.disabled=true;}const link=raw.linkStatus,linkNotice=connectionNotice.read(link,{accountCode:all?'':viewCode,runActive:Boolean(raw.busy||raw.multiRun?.running)});connectButton.disabled=data.busy;$('#accountlink').hidden=privateServer;$('#accountlink').disabled=Boolean(link?.running||raw.maintenance?.requested);$('#accountlink').textContent=link?.running?'Linking running game…':raw.busy?'Link/reconnect running game':'Link running game';$('#accountforget').disabled=raw.busy||!accountRemovalTarget(raw,viewCode,all);$('#accountrefresh').disabled=Boolean(raw.maintenance?.requested||data.busy&&!raw.liveControls?.supported)||!data.connected;$('#accountreload').disabled=raw.busy;$('#accountinbox').disabled=!data.connected;connectButton.textContent=data.busy?(data.connected?'Connected · busy':'Connecting…'):data.connected?'Reconnect saved account':'Connect saved account';setConnectionStatus((raw.maintenance?.requested?'The current run is finishing for a private-service handoff. New account actions are paused.':null)||raw.error||linkNotice?.message||(raw.busy?'Account jobs are running. You can inspect each alt without interrupting them.':all?(raw.connected?'Connected · shared settings for all saved accounts.':'Choose Inspect to reconnect a saved account.'):data.profile?.inspectionCached?'Loading the selected account…':data.connected?(data.profile?.sessionWarning||(privateServer?'Connected to the private companion using the saved game session.':'Connected. SWGoH can stay closed; the helper uses your saved game session.')):'Connect the saved account, or link the official game once for first setup.'),{persistent:Boolean(raw.maintenance?.requested||raw.error||linkNotice?.kind==='error'||data.profile?.sessionWarning)});

 const saved=data.savedAccounts||[],switcher=$('#accountswitch'),switchKey=JSON.stringify(saved.map(a=>[a.allyCode,a.name,a.alias]));if(switcher.dataset.accounts!==switchKey){switcher.replaceChildren();for(const a of saved){const option=el('option',`${accountLabel(a)} · ${a.allyCode==='legacy'?'legacy session':a.allyCode.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3')}`);option.value=a.allyCode;switcher.append(option);}switcher.dataset.accounts=switchKey;}switcher.hidden=all||saved.length<2;switcher.disabled=all;switcher.title=all?'All saved accounts are selected.':'Choose an account to inspect';$('#runalllabel').hidden=saved.length<2;$('#runallaccounts').disabled=saved.length<2;

 if(data.profile&&saved.length){const current=viewCode||String(raw.profile?.allyCode||'');const match=saved.find(a=>a.allyCode===current.replace(/\D/g,''));if(match)switcher.value=match.allyCode;}renderAltBalances(raw);portraitRewardGains.update(raw);ensureDailyResetTicker();

 renderGroupRun(data,all);renderLiveQueue(raw);recordAccountStatistics(raw);renderStatistics(data);

 $('#accountprofile').hidden=!data.connected&&!(all&&saved.length);$('#accountinstructions').hidden=data.connected||all;if(!data.connected)$('#account').textContent='Connect account';if(data.profile){const p=data.profile;$('#accountname').replaceChildren();if(!all)appendAvatar($('#accountname'),p.name,p.roster,p.allyCode,p.portraitId);const aliasAccount=saved.find(a=>a.allyCode===accountCode(p.allyCode))||{...p};$('#accountname').append(document.createTextNode(accountLabel({...aliasAccount,name:p.name})));mountAccountAliasEditor($('#accountname').closest('.profileheading'),aliasOptions(aliasAccount));$('#accountstats').textContent=all?`${saved.length} saved accounts · shared activity settings`:`Level ${p.level} · ${p.rosterCount} roster units`;const keys=accountRenderKeys(data),rosterChanged=keys.roster!==lastKeys.roster;

  if(rosterChanged){const nextUnits=enrichRoster(p.roster,catalogue.units);rosterChangeSet(accountCode(p.allyCode)||'active',new Map(nextUnits.map(unit=>[unit.definition,rosterValue(unit)])));units=nextUnits;}

  if(keys.balances!==lastKeys.balances)stats(p);

 for(const button of document.querySelectorAll('[data-refill-available]'))button.disabled=button.dataset.refillAvailable!=='true'||Boolean(raw.busy&&!raw.liveControls?.supported||all&&!button.closest('.altbalancecard'));

 if(statusDetailsAvailable(raw)&&keys.panels!==lastKeys.panels){renderActivities(data,request);renderInbox(p,data.busy,data.claimResult,()=>request('/api/inbox/claim-all'),data.freeResult,()=>request('/api/free/claim-all'),()=>request('/api/free/retry-declined'));simplifyCompanion(data);}

 if(rosterChanged){render();if(selected){const u=units.find(u=>u.definition===selected);if(u)details(u,false);else{selected=null;$('#unitdetail').hidden=true;}}}

 renderInventory(p);if(rosterChanged||keys.balances!==lastKeys.balances||keys.panels!==lastKeys.panels)decorateGameIcons();

 lastKeys=statusDetailsAvailable(raw)?keys:{...keys,panels:lastKeys.panels};scopeControls(raw,data);if(!all&&!p.inspectionCached)retryEvents(data,(path,payload)=>request(path,payload,false));$('#account').textContent=all?`All alts · ${saved.length}`:`Account · ${accountLabel({...p,alias:saved.find(a=>a.allyCode===accountCode(p.allyCode))?.alias})}`;

 if(!all&&viewCode){const revision=raw.accountRuns?.[viewCode]?.updatedAt;if(revision&&!raw.accountRuns[viewCode].running&&inspectionRevisions.get(viewCode)!==revision){inspectionRevisions.set(viewCode,revision);loadInspection(viewCode);}}

 }}

// Dashboard setup can invalidate the first response while the dialog is still
// closed. Keep retrying until one status is accepted, then use normal idle rules.
function schedulePoll(delay){clearTimeout(timer);if((!lastStatus||dialog.open||lastStatus?.busy)&&!requesting)timer=setTimeout(poll,delay);}

async function poll(){

 clearTimeout(timer);if(pollFlight)return pollFlight;

 const generation=pollGeneration;

 pollFlight=(async()=>{try{

  const {data}=await statusPollPolicy.request(apiFetch,readStatusPollContext(document));
  if(generation!==pollGeneration)return;nonce=data.nonce;

  try{show(data);}catch(error){console.error('Account display failed',error);setConnectionStatus(data.connected?'Connected. The account display could not update; reload this page.':'The account display could not update; reload this page.',{persistent:true});}

  schedulePoll(data.busy?1000:5000);

 }catch{

  if(generation!==pollGeneration)return;

  setConnectionStatus('Local companion not reachable on this computer. Start Start Local Companion.cmd here, then allow local network access in your browser. Each computer needs its own companion and account link. Retrying...',{persistent:true});connectButton.disabled=true;$('#accountrefresh').disabled=true;schedulePoll(3000);

 }finally{pollFlight=null;if(generation!==pollGeneration)schedulePoll(0);}})();return pollFlight;

}

const statusViewObserver=new MutationObserver(()=>{pollGeneration++;updateStatusDetailsView();schedulePoll(0);});
statusViewObserver.observe(dialog,{attributes:true,attributeFilter:['data-dashboard-view','open']});

async function request(path,payload={},allowMulti=true,targetOverride=''){

 if(!supported||requesting)return;const targetCode=accountCode(targetOverride)||viewCode||accountCode(lastStatus?.profile?.allyCode),allMode=$('#runallaccounts').checked;requesting=true;clearTimeout(timer);logLocal('Requested: '+path.replace('/api/',''));

 connectButton.disabled=true;$('#accountrefresh').disabled=true;$('#inboxclaim').disabled=true;$('#freeclaimall').disabled=true;setConnectionStatus('Updating your account...');

 try{

  if(pollFlight)await pollFlight;clearTimeout(timer);

  const getNonce=async()=>{const current=await apiFetch('/api/status',{cache:'no-store'});if(!current.ok)throw Error('Local companion unavailable.');nonce=(await current.json()).nonce;};

  if(!nonce)await getNonce();

  const queued=liveControlRequest(path,payload,{supported:lastStatus?.liveControls?.supported,busy:lastStatus?.busy,all:allMode&&allowMulti,codes:(lastStatus?.savedAccounts||[]).map(row=>row.allyCode),target:targetCode,requestId:crypto.randomUUID()}),scoped=queued||activityRequest(path,payload,allMode,allowMulti,targetCode),runPath=scoped.path,runPayload=scoped.payload;

  if(runPath==='/api/accounts/action'&&!lastStatus?.accountScopedActions)throw Error('Update helper features before running a job on this account.');

  const send=()=>apiFetch(runPath,{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce},body:JSON.stringify(runPayload)});

  let response=await send();

  // A definite 403 is rejected before execution. Never retry an uncertain write.

  if(response.status===403){await getNonce();response=await send();}

  if(!response.ok){const result=await response.json();throw Error(result.error||'Request rejected.');}

  if(queued)logLocal('Queued '+runPayload.kind+' · runs at the next safe planning boundary');

 }catch(error){logLocal(error.message||'Request failed','warning');setConnectionStatus(error.message||'Could not complete the request. Refresh the account before retrying.',{persistent:true});}

 finally{requesting=false;schedulePoll(0);}

}

$('#account').onclick=()=>{dialog.showModal();if(supported){$('#opencompanion').hidden=local||privateServer;if(!local&&!privateServer)logLocal('Connecting to the companion on this PC. Allow local network access if your browser asks.');poll();}else{connectButton.hidden=true;$('#accountrefresh').hidden=true;$('#accountreload').hidden=true;$('#accountlink').hidden=true;$('#accountforget').hidden=true;setConnectionStatus('Start the local companion on your PC to browse your account.',{persistent:true});}};

$('#accountclose').onclick=()=>dialog.close();dialog.addEventListener('close',()=>{pollGeneration++;schedulePoll(1000);unitModelCleanup?.();unitModelCleanup=null;selected=null;$('#unitdetail').hidden=true;});connectButton.onclick=()=>request(viewCode?'/api/refresh':'/api/connect');$('#accountrefresh').onclick=()=>request('/api/refresh');$('#accountreload').onclick=()=>request('/api/helper/reload');$('#accountlink').onclick=()=>request('/api/session/link');$('#accountforget').onclick=()=>{const target=accountRemovalTarget(lastStatus,viewCode,$('#runallaccounts').checked);if(target)request('/api/session/forget',{allyCode:target},false,target);};

$('#accountswitch').onchange=()=>inspectAccount($('#accountswitch').value);

window.addEventListener('swgoh:inspect-account',event=>{const code=event.detail?.allyCode;if(code)inspectAccount(code);});
window.addEventListener('swgoh:social-updated',()=>{inspectedProfiles.clear();inspectionRevisions.clear();guildSettingsCache.clear();lastKeys={};schedulePoll(0);});

$('#runallaccounts').onchange=()=>{inspectionSerial++;viewCode='';lastKeys={};if(lastStatus)show(lastStatus);};

$('#altbalancesrefresh').onclick=()=>request('/api/accounts/balances',{force:true},false);

for(const id of ['rostersearch','rostertype','rosteralignment','rosterstars','rostergear','rostersort'])$('#'+id).addEventListener(id==='rostersearch'?'input':'change',render);

$('#rosterreset').onclick=()=>{for(const id of ['rostersearch','rostertype','rosteralignment','rosterstars','rostergear'])$('#'+id).value='';$('#rostersort').value='name';render();};



// Read companion status once on page load so active jobs and their cancel control are visible before opening the account panel.

if(supported)poll();
