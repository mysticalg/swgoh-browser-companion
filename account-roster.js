import {accountRenderKeys} from './account-render-state.js';
import {accountCode,scopedAccountData,activityRequest} from './account-scope.js';
import {renderOperationLog,logLocal} from './operation-log.js';
import {simplifyCompanion,retryEvents} from './companion-layout.js';
import {decorateGameIcons} from './game-icons.js';
import catalogue from './assets/roster/catalogue.json';
import {renderActivities} from './activity-ui.js';
import {renderInbox} from './inbox-ui.js';
import {enrichRoster,filterRoster,rosterSummary,CURRENCIES,ENERGY} from './roster-data.js';
import {gameIcon,iconForText} from './game-icons.js';
const $=s=>document.querySelector(s),dialog=$('#accountdialog'),status=$('#accountstatus'),connectButton=$('#accountconnect');
const local=location.hostname==='127.0.0.1'&&location.port==='5185',supported=local||location.origin==='https://mysticalg.github.io',apiBase=local?'':'http://127.0.0.1:5185',apiFetch=(path,options)=>fetch(apiBase+path,options),nf=new Intl.NumberFormat('en-GB');let nonce='',timer=null,units=[],selected=null,pollFlight=null,pollGeneration=0,requesting=false,lastKeys={};
const ACCOUNT_PORTRAITS='swgohAccountPortraits';let accountPortraits={};try{accountPortraits=JSON.parse(localStorage.getItem(ACCOUNT_PORTRAITS)||'{}')||{};}catch{}
let lastStatus=null,viewCode='',inspectionSerial=0;const inspectedProfiles=new Map(),inspectionRevisions=new Map();
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function portrait(u){const wrap=el('div',undefined,'rosterportrait');wrap.append(el('span',u.name.split(/\s+/).slice(0,2).map(s=>s[0]).join('')));if(u.portrait){const img=document.createElement('img');img.alt='';img.loading='lazy';img.src=new URL(`./assets/roster/${u.portrait}.webp`,import.meta.url).href;img.onerror=()=>img.remove();wrap.append(img);}return wrap;}
function tile(parent,label,value,note){const t=el('div',undefined,'accounttile');t.append(el('span',label),el('strong',value));if(note)t.append(el('small',note));parent.append(t);}
let inventoryCategory='All',inventorySearch='',inventorySort='name',inventoryLimit=60,inventoryKey='';
function renderInventory(profile){
 const items=profile.inventoryItems||[],key=JSON.stringify(items);if(key!==inventoryKey){inventoryKey=key;inventoryLimit=60;}
 const nav=$('#inventorycategories'),list=$('#inventoryitems'),summary=$('#inventorysummary');if(!nav||!list)return;
 let modTools=$('#modtools');if(!modTools){modTools=el('div',undefined,'inventorytools');modTools.id='modtools';for(const [label,payload,hint] of [['Sort mods + claim mail',{},'Sell unlocked unequipped mods below five dots, fill empty slots with known-speed mods, then claim mod mail. Unknown five-dot potential is retained.'],['Equip empty slots',{sell:false,claim:false},'Fill empty character slots with owned five/six-dot mods that have known speed. Preserves existing builds.'],['Sell low-dot mods',{equip:false,claim:false},'Sell only unlocked unequipped mods below five dots. Preserves five/six-dot, locked and equipped mods.']]){const button=el('button',label,'modmanagebutton');button.type='button';button.title=hint;const icon=gameIcon('icon_energy_mod');if(icon)button.prepend(icon);button.onclick=()=>request('/api/action/mods.manage',payload);modTools.append(button);}list.before(modTools);}modTools.hidden=inventoryCategory!=='Mods';for(const button of modTools.querySelectorAll('button'))button.disabled=Boolean(lastStatus?.busy);

 const counts=new Map();for(const item of items)counts.set(item.category,(counts.get(item.category)||0)+1);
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
function rememberPortrait(allyCode,roster,portraitId){const code=String(allyCode||'').replace(/\D/g,'');const selected=portraitId&&gameIcon(`playerportrait:${portraitId}`)?`playerportrait:${portraitId}`:'';const old=accountPortraits[code]||'';const portrait=selected||(!portraitId&&old.startsWith('playerportrait:')?old:portraitFor(roster));if(!code||!portrait||old===portrait)return;accountPortraits[code]=portrait;try{localStorage.setItem(ACCOUNT_PORTRAITS,JSON.stringify(accountPortraits));}catch{}}
function appendAvatar(parent,accountName,roster,allyCode,portraitId){const code=String(allyCode||'').replace(/\D/g,'');rememberPortrait(code,roster,portraitId);const portrait=accountPortraits[code]||portraitFor(roster)||'',fallback=()=>el('span',(accountName||'?').split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase(),'accountavatar accountavatar-fallback');const avatar=portrait?gameIcon(portrait.startsWith('playerportrait:')?portrait:`portrait:${portrait}`):null;if(avatar){avatar.className='accountavatar';avatar.alt=`${accountName} account portrait`;avatar.title=accountName;avatar.onerror=()=>avatar.replaceWith(fallback());parent.append(avatar);}else parent.append(fallback());}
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
 const saved=raw.savedAccounts||[],picker=$('#accountviewpicker'),key=saved.map(row=>`${row.allyCode}:${row.name}`).join('|');picker.dataset.persist='false';if(picker.dataset.accounts!==key){picker.replaceChildren();for(const row of saved){const option=el('option',row.name);option.value=row.allyCode;picker.append(option);}picker.dataset.accounts=key;}picker.value=viewCode||raw.profile?.allyCode||'';picker.hidden=all||saved.length<2;picker.disabled=all;$('#viewallaccounts').hidden=saved.length<2;$('#viewallaccounts').setAttribute('aria-pressed',String(all));
 let note=$('#accountscopenote');if(!note){note=el('p',undefined,'accountnote');note.id='accountscopenote';$('#accountprofile').prepend(note);}
 note.hidden=!all&&!data.profile?.inspectionCached;note.textContent=all?`Shared Smart Complete and quest settings · all ${saved.length} saved accounts`:data.profile?.inspectionPartial?'Viewing cached balances and roster. Use Refresh account to load its full details.':'Viewing the last account snapshot. Balances continue updating while jobs run.';note.title=all?'The selected job and these settings apply independently to every saved account. Every budget is per account; unused allowance is not transferred between alts.':'';
 let quick=$('#allaccountactions');if(!quick){quick=el('section',undefined,'allaccountactions');quick.id='allaccountactions';quick.append(el('h3','Run on all saved accounts'));for(const [label,path] of [['Dailies','/api/dailies/run'],['Free rewards','/api/free/claim-all'],['Events','/api/events/run'],['Bronzium','/api/bronzium/spend-all'],['Inbox rewards','/api/inbox/claim-all']]){const button=el('button',label);button.type='button';button.onclick=()=>request(path);quick.append(button);}$('#activities').before(quick);}
 quick.hidden=!all;for(const button of quick.querySelectorAll('button'))button.disabled=data.busy||!data.connected;
 $('#accountrefresh').textContent=all?'Refresh all accounts':'Refresh account';
 // Linking is global setup, so keep it directly visible even in the aggregate view.
 if(all&&$('#accountlink').parentElement!==views)views.append($('#accountlink'));
}
function renderAltBalances(data){
 const box=$('#altbalanceoverview'),target=$('#altbalancerows'),saved=data.savedAccounts||[],enabled=$('#runallaccounts').checked;
 box.hidden=!enabled||saved.length<2;if(box.hidden)return;
 const balances=data.accountBalances||{},rows=balances.accounts||[],current=String(data.profile?.allyCode||'').replace(/\D/g,'');
 const known=new Map([...target.children].map(card=>[card.dataset.allyCode,card]));
 for(const [code,card] of known)if(!saved.some(account=>String(account.allyCode)===code))card.remove();
 for(const account of saved){
  const code=String(account.allyCode||''),row=rows.find(item=>item.allyCode===code)||(code===current?data.profile:null);let card=known.get(code);
  if(!card){card=el('article',undefined,'altbalancecard');card.dataset.allyCode=code;card.append(el('div',undefined,'altbalancecardhead'));const inspect=el('button','Inspect','altinspect');inspect.type='button';inspect.onclick=()=>inspectAccount(code);card.append(inspect,el('div',undefined,'altbalancecardbody'));target.append(card);}
  const run=data.multiRun,job=run?.accounts?.find(item=>accountCode(item.allyCode)===accountCode(code)),key=JSON.stringify([account,row,job,run?.running,balances.running]);if(card.dataset.renderKey===key)continue;card.dataset.renderKey=key;
  const header=card.querySelector('.altbalancecardhead');header.replaceChildren();appendAvatar(header,row?.name||account.name,row?.roster,code,row?.portraitId);header.append(el('strong',row?.name||account.name||'SWGoH account'),el('small',code==='legacy'?'Legacy session':code.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3')));card.querySelector('.altinspect').setAttribute('aria-label',`Inspect ${row?.name||account.name||code}`);
  const body=card.querySelector('.altbalancecardbody'),wasOpen=body.querySelector('details')?.open;body.replaceChildren();
  if(job){const failed=Boolean(job.error||job.ok===false),state=el('p',run.running?(job.current||'Waiting'):failed?`Last group run: Needs attention · ${job.error||job.current||'No further error details were supplied'}`:`Last group run: ${job.ok?'finished':'stopped'}`,'altaccountstate');state.classList.add(failed?'failed':run.running?'running':'finished');state.title=job.error||job.current||'';body.append(state);const spent=Number(job.crystalsSpent??job.progress?.crystalsSpent??0);if(spent){const cost=el('span',`${nf.format(spent)} `,'altaccountspent');cost.append(gameIcon('crystals')||document.createTextNode('crystals'),document.createTextNode(' used'));body.append(cost);}}
  if(!row){body.append(el('p',balances.running?'Waiting for balance snapshot…':'Press Refresh all to load this account.','accountnote'));continue;}
  if(row?.error){body.append(el('p',row.error,'accountwarning'));continue;}
  const currencies=new Map((row?.currencies||[]).map(item=>[Number(item.type),item.quantity])),money=el('div',undefined,'altbalancemoney');
  for(const [id,label] of [[1,'Credits'],[2,'Crystals'],[19,'Ship building materials']])money.append(balanceIcon(label,nf.format(currencies.get(id)??0)));body.append(money);
  const more=el('details',undefined,'altbalanceother'),title=el('summary',`Energy + currencies · ${row?.syncedAt?new Date(row.syncedAt*1000).toLocaleTimeString('en-GB'):'not refreshed'}`);more.append(title);
  const extra=el('div',undefined,'altbalanceextra');for(const item of row?.energy||[])extra.append(balanceIcon(ENERGY[item.type]||`Energy ${item.type}`,`${nf.format(item.current)} / ${nf.format(item.maximum)}`));
  for(const item of row?.currencies||[]){if([1,2,3,19].includes(Number(item.type)))continue;extra.append(balanceIcon(CURRENCIES[item.type]||`Currency ${item.type}`,nf.format(item.quantity)));}more.append(extra);more.open=Boolean(wasOpen);body.append(more);
 }
 const refresh=$('#altbalancesrefresh');refresh.disabled=Boolean(balances.running||data.busy);refresh.textContent=balances.running?`Refreshing ${balances.completed||0}/${balances.total||saved.length}…`:'Refresh all';
}
function balanceIcon(label,value){const span=el('span');span.title=label;span.setAttribute('aria-label',`${label}: ${value}`);const icon=iconForText(label);if(icon){icon.alt=label;span.append(icon);}else span.append(document.createTextNode(`${label} `));span.append(document.createTextNode(value));return span;}
function renderGroupRun(data,all){
 const batch=data.multiRun,summary=$('#multirunstatus');summary.hidden=!all||!batch;summary.replaceChildren();if(!batch)return;
 const rows=batch.accounts||[],failed=rows.filter(row=>row.error||row.ok===false).length;
 summary.append(el('strong',`${batch.running?'Running across':'Last group run ·'} ${rows.length||data.savedAccounts?.length||0} accounts`));
 if(batch.crystalLimit!==undefined){const total=el('p',undefined,'accountnote');total.append(el('span',`${batch.crystalsSpent||0} `),gameIcon('crystals')||document.createTextNode('crystals'),el('span',` used in total · up to ${batch.crystalLimit} per account`));summary.append(total);}
 if(!batch.running&&failed)summary.append(el('small',`${failed} account${failed===1?'':'s'} needed attention in that run. Inspect the account or its log for details.`,'accountwarning'));
}
function stats(p){
 const currency=new Map((p.currencies||[]).map(c=>[c.type,c]));const wallet=$('#wallet');wallet.replaceChildren();
 for(const [id,label] of [[1,'Credits'],[2,'Crystals'],[19,'Ship building materials']]){const c=currency.get(id);tile(wallet,label,c?nf.format(c.quantity):'—',c?.bonus?`Bonus: ${nf.format(c.bonus)}`:undefined);}
 const summary=rosterSummary(units);tile(wallet,'Roster',`${summary.characters} characters`,`${summary.ships} ships · ${summary.sevenStar} at 7★`);
 const energy=$('#accountenergy');energy.replaceChildren();
 for(const e of p.energy||[]){const t=el('div',undefined,'energytile');t.append(el('span',ENERGY[e.type]||`Energy ${e.type}`),el('strong',`${nf.format(e.current)} / ${nf.format(e.maximum)}`));const bar=el('div',undefined,'energybar'),fill=el('i');fill.style.width=`${e.maximum?Math.min(100,e.current/e.maximum*100):0}%`;bar.append(fill);t.append(bar,el('small',e.current>e.maximum?'Above cap':e.current===e.maximum?'Full':e.regenSeconds?`+1 every ${Math.round(e.regenSeconds/60)} min`:'No regeneration'));energy.append(t);}
 if(!p.energy)energy.append(el('p','Refresh to load energy and currency balances.','accountnote'));
 const more=$('#otherbalances');more.replaceChildren();for(const c of p.currencies||[]){if(c.type===3||[1,2,19].includes(c.type))continue;const row=el('div',undefined,'balancerow');row.append(el('span',CURRENCIES[c.type]||(c.type>=20&&c.type<=31?`Guild raid currency ${c.type-19}`:`Currency ${c.type}`)),el('strong',nf.format(c.quantity)));more.append(row);}
 const details=$('#accountdetails');details.replaceChildren();if(p.guild)tile(details,'Guild',p.guild);if(p.allyCode&&p.allyCode!=='0')tile(details,'Ally code',p.allyCode.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3'));if(p.highestGalacticPower)tile(details,'Highest galactic power',nf.format(p.highestGalacticPower));if(p.xp!==undefined)tile(details,'Player XP',nf.format(p.xp));tile(details,'Relic units',String(summary.relic));
 $('#accountupdated').textContent=(p.balanceSyncedAt||p.syncedAt)?`Balances confirmed ${new Date((p.balanceSyncedAt||p.syncedAt)*1000).toLocaleTimeString('en-GB')} | Updated during running actions`:'Account snapshot | Refresh to update';
}
function details(u,refreshRoster=true){selected=u.definition;const d=$('#unitdetail');d.hidden=false;d.replaceChildren();const close=el('button','Close details','detailclose');close.onclick=()=>{selected=null;d.hidden=true;render();};d.append(close,portrait(u),el('h3',u.name),el('p',u.type===2?'Ship':u.type===1?'Character':'Unit','unitkind'));const list=el('dl');const values=[['Galactic Power',Number.isFinite(u.galacticPower)?nf.format(u.galacticPower):'Refresh to load'],['Level',u.level],['Stars',`${u.stars} / 7`],...(u.type===1?[['Gear',u.gear],['Relic',u.relic??'Refresh to load'],['Equipped mods',u.mods??'Refresh to load']]:[]),['Skills',u.skills??'Refresh to load'],['Alignment',({1:'Neutral',2:'Light Side',3:'Dark Side'})[u.alignment]||'Unknown']];for(const [label,value] of values)list.append(el('dt',label),el('dd',String(value)));d.append(list,el('p',u.categories.join(' · '),'unitcategories'),el('code',u.definition));if(refreshRoster)render();}
function render(){const filters={search:$('#rostersearch').value,type:$('#rostertype').value,alignment:$('#rosteralignment').value,stars:$('#rosterstars').value,gear:$('#rostergear').value,sort:$('#rostersort').value};const filtered=filterRoster(units,filters);$('#rostercount').textContent=`${filtered.length} of ${units.length} units`;const grid=$('#roster');grid.replaceChildren();for(const u of filtered){const card=el('button',undefined,'rostercard');card.setAttribute('aria-pressed',String(selected===u.definition));card.dataset.unit=u.definition;card.append(portrait(u));const info=el('div',undefined,'rostercardinfo');info.append(el('strong',u.name),el('span','★'.repeat(u.stars)+'☆'.repeat(7-u.stars),'unitstars'),el('small',u.type===2?`Level ${u.level} · Ship`:`Level ${u.level} · Gear ${u.gear}${u.relic?` · R${u.relic}`:''}`));const power=el('small',Number.isFinite(u.galacticPower)?`GP ${nf.format(u.galacticPower)}`:'GP —','unitpower');power.title=u.powerUnavailable||'Galactic Power calculated locally from the game tables and this account snapshot';info.append(power);card.append(info);card.onclick=()=>details(u);grid.append(card);}$('#rosterempty').hidden=filtered.length!==0;}
function show(raw){lastStatus=raw;for(const button of document.querySelectorAll('.modmanagebutton'))button.disabled=Boolean(raw.busy);if(!viewCode&&!$('#runallaccounts').checked)viewCode=accountCode(raw.profile?.allyCode);if(viewCode&&!(raw.savedAccounts||[]).some(row=>accountCode(row.allyCode)===viewCode))viewCode='';const all=$('#runallaccounts').checked&&(raw.savedAccounts?.length||0)>1;$('#runallaccounts').checked=all;const data=scopedAccountData(raw,{all,code:viewCode,cached:inspectedProfiles.get(viewCode)});scopeControls(raw,data);renderOperationLog(raw,request);rememberPortrait(data.profile?.allyCode,data.profile?.roster,data.profile?.portraitId);const cancel=$('#jobcancel'),job=raw.jobControl||{};cancel.hidden=!raw.busy;cancel.disabled=!raw.busy||!job.id||!job.supported||job.cancelRequested;cancel.dataset.jobId=job.id||'';cancel.textContent=job.cancelRequested?'Cancelling…':'Cancel run';cancel.title=job.supported?'Stop the current account job. The active game request will finish first.':'Restart the local companion to enable cancellation.';connectButton.disabled=data.busy;$('#accountlink').disabled=raw.busy;$('#accountforget').disabled=raw.busy||Boolean(viewCode&&viewCode!==accountCode(raw.profile?.allyCode));$('#accountrefresh').disabled=data.busy||!data.connected;$('#accountreload').disabled=raw.busy;$('#accountinbox').disabled=!data.connected;connectButton.textContent=data.busy?(data.connected?'Connected · busy':'Connecting…'):data.connected?'Reconnect saved account':'Connect saved account';status.textContent=raw.error||(raw.busy?'Account jobs are running. You can inspect each alt without interrupting them.':all?(raw.connected?'Connected · shared settings for all saved accounts.':'Choose Inspect to reconnect a saved account.'):data.profile?.inspectionCached?'Loading the selected account…':data.connected?(data.profile?.sessionWarning||'Connected. SWGoH can stay closed; the helper uses your saved game session.'):'Connect the saved account, or link the official game once for first setup.');
 const saved=data.savedAccounts||[],switcher=$('#accountswitch'),switchKey=saved.map(a=>`${a.allyCode}:${a.name}`).join('|');if(switcher.dataset.accounts!==switchKey){switcher.replaceChildren();for(const a of saved){const option=el('option',`${a.name} · ${a.allyCode==='legacy'?'legacy session':a.allyCode.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3')}`);option.value=a.allyCode;switcher.append(option);}switcher.dataset.accounts=switchKey;}switcher.hidden=all||saved.length<2;switcher.disabled=all;switcher.title=all?'All saved accounts are selected.':'Choose an account to inspect';$('#runalllabel').hidden=saved.length<2;$('#runallaccounts').disabled=saved.length<2;
 if(data.profile&&saved.length){const current=viewCode||String(raw.profile?.allyCode||'');const match=saved.find(a=>a.allyCode===current.replace(/\D/g,''));if(match)switcher.value=match.allyCode;}renderAltBalances(raw);
 renderGroupRun(data,all);
 $('#accountprofile').hidden=!data.connected&&!(all&&saved.length);$('#accountinstructions').hidden=data.connected||all;if(!data.connected)$('#account').textContent='Connect account';if(data.profile){const p=data.profile;$('#accountname').replaceChildren();if(!all)appendAvatar($('#accountname'),p.name,p.roster,p.allyCode,p.portraitId);$('#accountname').append(document.createTextNode(p.name));$('#accountstats').textContent=all?`${saved.length} saved accounts · shared activity settings`:`Level ${p.level} · ${p.rosterCount} roster units`;const keys=accountRenderKeys(data),rosterChanged=keys.roster!==lastKeys.roster;
 if(rosterChanged)units=enrichRoster(p.roster,catalogue.units);
 if(keys.balances!==lastKeys.balances)stats(p);
 if(keys.panels!==lastKeys.panels){renderActivities(data,request);renderInbox(p,data.busy,data.claimResult,()=>request('/api/inbox/claim-all'),data.freeResult,()=>request('/api/free/claim-all'),()=>request('/api/free/retry-declined'));simplifyCompanion(data);}
 if(rosterChanged){render();if(selected){const u=units.find(u=>u.definition===selected);if(u)details(u,false);else{selected=null;$('#unitdetail').hidden=true;}}}
 renderInventory(p);if(rosterChanged||keys.balances!==lastKeys.balances||keys.panels!==lastKeys.panels)decorateGameIcons();
 lastKeys=keys;scopeControls(raw,data);if(!all&&!p.inspectionCached)retryEvents(data,(path,payload)=>request(path,payload,false));$('#account').textContent=all?`All alts · ${saved.length}`:`Account · ${p.name}`;
 if(!all&&viewCode){const revision=raw.accountRuns?.[viewCode]?.updatedAt;if(revision&&!raw.accountRuns[viewCode].running&&inspectionRevisions.get(viewCode)!==revision){inspectionRevisions.set(viewCode,revision);loadInspection(viewCode);}}
 }}
function schedulePoll(delay){clearTimeout(timer);if(dialog.open&&!requesting)timer=setTimeout(poll,delay);}
async function poll(){
 clearTimeout(timer);if(pollFlight)return pollFlight;
 const generation=pollGeneration;
 pollFlight=(async()=>{try{
  const response=await apiFetch('/api/status',{cache:'no-store'});if(!response.ok)throw Error();
  const data=await response.json();if(generation!==pollGeneration)return;nonce=data.nonce;
  try{show(data);}catch(error){console.error('Account display failed',error);status.textContent=data.connected?'Connected. The account display could not update; reload this page.':'The account display could not update; reload this page.';}
  schedulePoll(data.busy?1000:5000);
 }catch{
  if(generation!==pollGeneration)return;
  status.textContent='Local companion not reachable on this computer. Start Start Local Companion.cmd here, then allow local network access in your browser. Each computer needs its own companion and account link. Retrying...';connectButton.disabled=true;$('#accountrefresh').disabled=true;schedulePoll(3000);
 }finally{pollFlight=null;if(generation!==pollGeneration)schedulePoll(0);}})();return pollFlight;
}
async function request(path,payload={},allowMulti=true){
 if(!supported||requesting)return;const targetCode=viewCode||accountCode(lastStatus?.profile?.allyCode),allMode=$('#runallaccounts').checked;requesting=true;clearTimeout(timer);logLocal('Requested: '+path.replace('/api/',''));
 connectButton.disabled=true;$('#accountrefresh').disabled=true;$('#inboxclaim').disabled=true;$('#freeclaimall').disabled=true;status.textContent='Updating your account...';
 try{
  if(pollFlight)await pollFlight;clearTimeout(timer);
  const getNonce=async()=>{const current=await apiFetch('/api/status',{cache:'no-store'});if(!current.ok)throw Error('Local companion unavailable.');nonce=(await current.json()).nonce;};
  if(!nonce)await getNonce();
  const scoped=activityRequest(path,payload,allMode,allowMulti,targetCode),runPath=scoped.path,runPayload=scoped.payload;
  if(runPath==='/api/accounts/action'&&!lastStatus?.accountScopedActions)throw Error('Update helper features before running a job on this account.');
  const send=()=>apiFetch(runPath,{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce},body:JSON.stringify(runPayload)});
  let response=await send();
  // A definite 403 is rejected before execution. Never retry an uncertain write.
  if(response.status===403){await getNonce();response=await send();}
  if(!response.ok){const result=await response.json();throw Error(result.error||'Request rejected.');}
 }catch(error){logLocal(error.message||'Request failed','warning');status.textContent=error.message||'Could not complete the request. Refresh the account before retrying.';}
 finally{requesting=false;schedulePoll(0);}
}
$('#account').onclick=()=>{dialog.showModal();if(supported){$('#opencompanion').hidden=local;if(!local)logLocal('Connecting to the companion on this PC. Allow local network access if your browser asks.');poll();}else{connectButton.hidden=true;$('#accountrefresh').hidden=true;$('#accountreload').hidden=true;$('#accountlink').hidden=true;$('#accountforget').hidden=true;status.textContent='Start the local companion on your PC to browse your account.';}};
$('#jobcancel').onclick=async()=>{const jobId=$('#jobcancel').dataset.jobId;if(!jobId)return;if(!dialog.open)dialog.showModal();await request('/api/cancel',{jobId},false);poll();};$('#accountclose').onclick=()=>dialog.close();dialog.addEventListener('close',()=>{pollGeneration++;clearTimeout(timer);});connectButton.onclick=()=>request(viewCode?'/api/refresh':'/api/connect');$('#accountrefresh').onclick=()=>request('/api/refresh');$('#accountreload').onclick=()=>request('/api/helper/reload');$('#accountlink').onclick=()=>request('/api/session/link');$('#accountforget').onclick=()=>request('/api/session/forget');
$('#accountswitch').onchange=()=>inspectAccount($('#accountswitch').value);
$('#runallaccounts').onchange=()=>{inspectionSerial++;viewCode='';lastKeys={};if(lastStatus)show(lastStatus);};
$('#altbalancesrefresh').onclick=()=>request('/api/accounts/balances',{force:true},false);
for(const id of ['rostersearch','rostertype','rosteralignment','rosterstars','rostergear','rostersort'])$('#'+id).addEventListener(id==='rostersearch'?'input':'change',render);
$('#rosterreset').onclick=()=>{for(const id of ['rostersearch','rostertype','rosteralignment','rosterstars','rostergear'])$('#'+id).value='';$('#rostersort').value='name';render();};

// Read companion status once on page load so active jobs and their cancel control are visible before opening the account panel.
if(supported)poll();
