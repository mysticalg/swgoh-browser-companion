import {observeRefillSounds} from './ui-sfx.js';
import {progressView,readableMessage} from './operation-progress.js';
import {gameIcon,iconForText,rewardIcon} from './game-icons.js';
import {createRewardChip,groupRewardRows} from './reward-chip.js';
import rosterCatalogue from './assets/roster/catalogue.json';
import {logAccountName,logAccountOptions,matchesLogAccount,readLogAccounts,toggleLogAccount} from './operation-log-accounts.js';
import {createRewardLedger} from './operation-log-rewards.js';
import {createOperationLogStream} from './operation-log-stream-client.js';
import {companionEndpoint} from './companion-endpoint.js';
import {presentOperationLogRow,isWhiteInfoLogRow} from './operation-log-presentation.js';
import './operation-log-presentation.css';
const entries=[],seen=new Set(),rewardDelta=createRewardLedger();let sequence=0,lastData=null,observedAt=0,observedKey='',sendCancel=null,cancelPending=null;
let liveStream=null;
function ingestLogRows(rows,data=lastData){
 for(const row of rows||[]){const key=`server-${row.id}-${row.time}`;if(seen.has(key))continue;seen.add(key);entries.push({...row,accountName:row.accountName||(data?.multiRun?.accounts?.length>1?'All alts':data?.profile?.name||''),category:row.category||categoryOf(row.message),id:key});}
 if(entries.length>400)entries.splice(0,entries.length-400);
 if(seen.size>4000){seen.clear();for(const row of entries)seen.add(row.id);}
}
function observeStream(data){
 if(!liveStream){liveStream=createOperationLogStream({apiBase:companionEndpoint().apiBase,
  onRows:rows=>{observeRefillSounds(rows);ingestLogRows(rows);syncCategoryFilter(document.querySelector('#operationfilter'));paint();},
  onProgress:frame=>{if(lastData){lastData={...lastData,operationProgress:frame};paintProgress();}},
  onState:({state})=>{const box=document.querySelector('#operationdock');if(box)box.dataset.logTransport=state;}});liveStream.start();}
 liveStream.observe(data);
}
const LOG_CATEGORIES=['Account','Quests','Battles','Events','Conquest','Shop','Resources','Rewards','Guild','Other'],LOG_FILTER_KEY='swgohOperationLogCategories',CATEGORY_ICONS={Account:'icon_dailybox',Quests:'icon_questreward_title',Battles:'events_icon_tournament_generic',Events:'events_icon_tournament_generic',Conquest:'icon_energy_pathofconquest',Shop:'icon_currency_arena',Resources:'icon_energy_pve',Rewards:'icon_dailybox',Guild:'icon_guild_raid_points',Other:'icon_dailybox'};
function loadLogCategories(){try{const value=JSON.parse(localStorage.getItem(LOG_FILTER_KEY));if(Array.isArray(value))return new Set(LOG_CATEGORIES.filter(category=>value.includes(category)));}catch{}return new Set(LOG_CATEGORIES);}
const visibleCategories=loadLogCategories();
const LOG_INFO_FILTER_KEY='swgohOperationLogShowInfo';
let showInfoLines=true;try{showInfoLines=localStorage.getItem(LOG_INFO_FILTER_KEY)!=='false';}catch{}
const LOG_ACCOUNT_FILTER_KEY='swgohOperationLogAccounts';
let visibleAccounts=null;try{visibleAccounts=readLogAccounts(localStorage,LOG_ACCOUNT_FILTER_KEY);}catch{}
function categoryOf(message=''){
 const text=String(message),method=text.match(/([A-Za-z]+Rpc)\.([A-Za-z0-9_]+)/)?.[2]||'';
 if(method==='GetInitialData'||/AuthRpc|session|account snapshot|alt balances/i.test(text))return 'Account';
 if(/QuestRpc|\bquests?\b|\bachievements?\b/i.test(text))return 'Quests';
 if(/StoreRpc|shipment|shop|purchase verified/i.test(text))return 'Shop';
 if(/ConquestRpc|conquest/i.test(text))return 'Conquest';
 if(/EventRpc|event|marquee|journey|arena/i.test(text))return 'Events';
 if(/BattleRpc|battle|mission|combat|ability|feat|enemy|squad/i.test(text))return 'Battles';
 if(/GuildRpc|guild|territory|raid/i.test(text))return 'Guild';
 if(/UnitRpc|StatModRpc|CraftingRpc|energy|farm|scaveng|craft|upgrade|training|promotion|relic|material|resource|currency|\bFleet:/i.test(text))return 'Resources';
 if(/claim|reward|inbox|free offer/i.test(text))return 'Rewards';
 return 'Other';
}
function accountRoster(name){
 const batch=(lastData?.multiRun?.accounts||[]).find(row=>row.name===name);
 if(batch?.roster?.length)return batch.roster;
 if(lastData?.profile?.name===name)return lastData.profile.roster||[];
 return [];
}
function savedPortrait(name){
 const account=(lastData?.savedAccounts||[]).find(row=>row.name===name);
 const code=String(account?.allyCode||(lastData?.multiRun?.accounts||[]).find(row=>row.name===name)?.allyCode||'').replace(/\D/g,'');
 if(!code)return '';
 try{return JSON.parse(localStorage.getItem('swgohAccountPortraits')||'{}')?.[code]||'';}catch{return '';}
}
function paintAccount(account,name){
 account.title=name;
 account.replaceChildren();
 const units=accountRoster(name);
 const record=(lastData?.multiRun?.accounts||[]).find(row=>row.name===name)||(lastData?.profile?.name===name?lastData.profile:null)||(lastData?.accountBalances?.accounts||[]).find(row=>row.name===name);
 const candidates=[record?.portraitId?`playerportrait:${record.portraitId}`:'',savedPortrait(name),...units.map(unit=>rosterCatalogue.units[unit.definition]?.portrait).filter(Boolean)];let shown=false;
 for(const portrait of candidates){if(!portrait)continue;const avatar=gameIcon(portrait.startsWith('playerportrait:')?portrait:`portrait:${portrait}`);if(!avatar)continue;avatar.classList.add('operationavatar');avatar.alt='';avatar.setAttribute('aria-hidden','true');avatar.onerror=()=>avatar.replaceWith(operationAvatarFallback(name));account.append(avatar);shown=true;break;}
 if(!shown)account.append(operationAvatarFallback(name));
 account.append(document.createTextNode(name));
}
function operationAvatarFallback(name){const avatar=document.createElement('span');avatar.className='operationavatar operationavatar-fallback';avatar.textContent=String(name||'?').split(/\s+/).slice(0,2).map(part=>part[0]).join('').toUpperCase();avatar.setAttribute('aria-hidden','true');return avatar;}
function paintProgress(){
 const box=document.querySelector('#operationdock');if(!box||!lastData)return;
 let frame=lastData.operationProgress||[...(lastData.operationLog||[])].reverse().find(r=>r.progress)?.progress;
 if(lastData.busy&&!frame?.running)frame=null;
 const v=progressView(frame,lastData.busy,observedAt?(Date.now()-observedAt)/1000:0);
 // This renderer owns the nodes even when the dashboard lends them toolbar space.
 const metrics=box.operationMetrics||box;
 metrics.querySelector('#operationpercent').textContent=v.progress;
 const bar=metrics.querySelector('#operationprogress');if(v.percent===null)bar.removeAttribute('value');else bar.value=v.percent;
 metrics.querySelector('#operationelapsed').textContent=`${v.elapsedLabel} ${v.elapsed}`;
 metrics.querySelector('#operationeta').textContent=`Remaining ${v.eta}`;metrics.querySelector('#operationeta').title=v.explanation;
 metrics.querySelector('#operationrequests').textContent=v.requests;
 box.querySelector('#operationpath').textContent=v.path;box.querySelector('#operationpath').title=v.path;
 if(lastData.busy&&frame?.current)box.querySelector('#operationcurrent').textContent=`Running · ${frame.current}`;
}
setInterval(paintProgress,1000);
function setupResize(box){
 const handle=box.querySelector('#operationresize'),root=document.documentElement,key='swgohOperationDockHeight';let height=0;
 const limit=()=>Math.max(100,Math.floor(innerHeight*.8));
 const apply=(value,save=false)=>{height=Math.max(100,Math.min(limit(),Math.round(value)));root.style.setProperty('--operation-dock-height',`${height}px`);handle.setAttribute('aria-valuenow',String(height));handle.setAttribute('aria-valuemax',String(limit()));if(save){try{localStorage.setItem(key,String(height));}catch{}}};
 try{const saved=Number(localStorage.getItem(key));if(Number.isFinite(saved)&&saved>=100)apply(saved);}catch{}
 handle.addEventListener('pointerdown',event=>{if(event.button!==0)return;event.preventDefault();box.classList.remove('collapsed');apply(box.getBoundingClientRect().height);handle.setPointerCapture(event.pointerId);});
 handle.addEventListener('pointermove',event=>{if(handle.hasPointerCapture(event.pointerId))apply(innerHeight-event.clientY);});
 const finish=event=>{if(handle.hasPointerCapture(event.pointerId)){apply(height,true);handle.releasePointerCapture(event.pointerId);}};
 handle.addEventListener('pointerup',finish);handle.addEventListener('pointercancel',finish);
 handle.addEventListener('keydown',event=>{if(event.key==='ArrowUp'||event.key==='ArrowDown'||event.key==='Home'||event.key==='End'){event.preventDefault();const base=height||box.getBoundingClientRect().height;apply(event.key==='Home'?100:event.key==='End'?limit():base+(event.key==='ArrowUp'?24:-24),true);}});
 addEventListener('resize',()=>{if(height)apply(height,true);});
}
export function logLocal(message,level='info'){entries.push({id:`local-${++sequence}`,time:Date.now()/1000,message,level,accountName:lastData?.multiRun?.accounts?.length>1?'All alts':lastData?.profile?.name||''});if(entries.length>400)entries.shift();paint();}
function buildCategoryFilter(box){
 const details=document.createElement('details');details.className='operationfilter';details.id='operationfilter';
 const summary=document.createElement('summary');summary.setAttribute('aria-label','Choose live output categories and accounts');details.append(summary);
 const menu=document.createElement('div');menu.className='operationfiltermenu';menu.setAttribute('aria-label','Log categories and accounts');
 const infoLabel=document.createElement('label'),infoInput=document.createElement('input');infoInput.type='checkbox';infoInput.dataset.showInfo='true';infoLabel.append(infoInput,document.createTextNode('Show white info lines'));menu.append(infoLabel);
 const all=document.createElement('label');all.className='operationfilterall';const allInput=document.createElement('input');allInput.type='checkbox';allInput.dataset.category='__all';all.append(allInput,document.createTextNode('All categories'));menu.append(all);
 for(const category of LOG_CATEGORIES){const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.dataset.category=category;label.append(input,document.createTextNode(category));menu.append(label);}
 const accounts=document.createElement('div');accounts.className='operationfilteraccounts';menu.append(accounts);
 details.append(menu);details.addEventListener('change',event=>{const input=event.target.closest('input[type="checkbox"]');if(!input)return;
 if(input.dataset.showInfo!==undefined){showInfoLines=input.checked;try{localStorage.setItem(LOG_INFO_FILTER_KEY,String(showInfoLines));}catch{}syncCategoryFilter(details);paint();return;}
 if(input.dataset.account!==undefined){
  visibleAccounts=input.dataset.account==='__all'?input.checked?null:new Set():toggleLogAccount(visibleAccounts,logAccountOptions(lastData,entries),input.dataset.account,input.checked);
  try{localStorage.setItem(LOG_ACCOUNT_FILTER_KEY,JSON.stringify(visibleAccounts===null?null:[...visibleAccounts]));}catch{}
  syncCategoryFilter(details);paint();return;
 }
 if(input.dataset.category==='__all'){
  if(input.checked)for(const category of LOG_CATEGORIES)visibleCategories.add(category);else visibleCategories.clear();
 }else if(input.checked)visibleCategories.add(input.dataset.category);else visibleCategories.delete(input.dataset.category);
 try{localStorage.setItem(LOG_FILTER_KEY,JSON.stringify([...visibleCategories]));}catch{}
 syncCategoryFilter(details);paint();
 });details.addEventListener('toggle',()=>positionFilter(details));addEventListener('resize',()=>positionFilter(details));syncCategoryFilter(details);return details;
}
function positionFilter(details){
 if(!details?.open)return;const menu=details.querySelector('.operationfiltermenu'),anchor=details.querySelector('summary').getBoundingClientRect(),width=Math.min(290,innerWidth-16),below=innerHeight-anchor.bottom-12,above=anchor.top-12,up=below<Math.min(menu.scrollHeight,360)&&above>below;
 menu.style.width=`${width}px`;menu.style.left=`${Math.max(8,Math.min(innerWidth-width-8,anchor.right-width))}px`;menu.style.right='auto';menu.style.maxHeight=`${Math.max(80,Math.min(460,up?above:below))}px`;menu.style.top=up?'auto':`${anchor.bottom+5}px`;menu.style.bottom=up?`${innerHeight-anchor.top+5}px`:'auto';
}
function syncCategoryFilter(details){
 if(!details)return;const count=visibleCategories.size,summary=details.querySelector('summary'),names=logAccountOptions(lastData,entries),selected=visibleAccounts===null?names.length:names.filter(name=>visibleAccounts.has(name)).length;
 summary.textContent=`Show (${count}/${LOG_CATEGORIES.length})${showInfoLines?'':' · info hidden'}${visibleAccounts===null?'':` · ${selected} ${selected===1?'account':'accounts'}`}`;
 details.querySelector('input[data-show-info]').checked=showInfoLines;
 summary.title=`${count} of ${LOG_CATEGORIES.length} categories; ${visibleAccounts===null?'all accounts':`${selected} of ${names.length} account/message scopes`}`;
 for(const input of details.querySelectorAll('input[data-category]')){input.checked=input.dataset.category==='__all'?count===LOG_CATEGORIES.length:visibleCategories.has(input.dataset.category);input.indeterminate=input.dataset.category==='__all'&&count>0&&count<LOG_CATEGORIES.length;}
 const section=details.querySelector('.operationfilteraccounts'),key=JSON.stringify(names);
 if(section.dataset.options!==key){
  section.replaceChildren();section.dataset.options=key;
  const heading=document.createElement('strong');heading.className='operationfilterheading';heading.textContent='Accounts';section.append(heading);
  const allLabel=document.createElement('label'),allInput=document.createElement('input');allInput.type='checkbox';allInput.dataset.account='__all';allLabel.className='operationfilterall';allLabel.append(allInput,document.createTextNode('All accounts'));section.append(allLabel);
  for(const name of names){const label=document.createElement('label'),input=document.createElement('input'),identity=document.createElement('span');input.type='checkbox';input.dataset.account=name;identity.className='operationfilteridentity';paintAccount(identity,name);if(name==='All alts'||name==='General')identity.append(document.createTextNode(' (shared)'));label.append(input,identity);section.append(label);}
 }
 for(const input of section.querySelectorAll('input[data-account]')){input.checked=input.dataset.account==='__all'?visibleAccounts===null:visibleAccounts===null||visibleAccounts.has(input.dataset.account);input.indeterminate=input.dataset.account==='__all'&&visibleAccounts!==null&&selected>0;}
 positionFilter(details);
}
export function renderOperationLog(data,request){
 observeRefillSounds(data.operationLog);
 sendCancel=request;
 let box=document.querySelector('#operationdock');
 if(!box){box=document.createElement('aside');box.id='operationdock';box.setAttribute('aria-label','Live operation log');box.innerHTML='<div id="operationresize" role="separator" aria-orientation="horizontal" aria-label="Resize live output log" aria-valuemin="100" tabindex="0"></div><div class="operationbar"><strong>Live output</strong><span id="operationcurrent"></span><button id="operationtoggle" aria-expanded="true">Collapse</button><button id="operationclear">Clear</button></div><div id="operationmetrics" class="operationmetrics"><div class="operationwork"><span id="operationpercent">Run progress</span><progress id="operationprogress" max="100" aria-label="Current run progress"></progress></div><span id="operationelapsed"></span><span id="operationeta"></span><span id="operationrequests"></span></div><div id="operationpath"></div><div id="operationcolumns" aria-hidden="true"><span>Time</span><span>Account</span><span>Type</span><span>Output</span></div><div id="operationentries" role="log" aria-label="Timestamped process output" aria-live="polite" aria-relevant="additions"></div>';box.operationMetrics=box.querySelector('.operationmetrics');const bar=box.querySelector('.operationbar');bar.insertBefore(buildCategoryFilter(box),box.querySelector('#operationtoggle'));document.querySelector('#accountdialog').append(box);setupResize(box);box.querySelector('#operationtoggle').onclick=e=>{box.classList.toggle('collapsed');e.target.textContent=box.classList.contains('collapsed')?'Expand':'Collapse';e.target.setAttribute('aria-expanded',String(!box.classList.contains('collapsed')));};box.querySelector('#operationclear').onclick=()=>{entries.length=0;paint();};}
 ingestLogRows(data.operationLog,data);
 // Summarise results from every helper route, including older workers.
  function collect(value,path,depth=0,accountName='',aggregateOnly=false,scope=[path]){
  if(!value||depth>5)return;
  let hasRowRewards=false;
   for(const [index,row] of (aggregateOnly?[]:(value.results||[]).entries())){
   const label=row.activity||row.title||row.name;if(!label)continue;
   const rewards=Array.isArray(row.rewards)?row.rewards:row.reward?[row.reward]:[];hasRowRewards ||= rewards.length>0;
   const rewardItems=rewardDelta(JSON.stringify(['row',scope,accountName,label,index]),rewards);
    const progress=row.serverProgressBefore!==undefined?` · server progress ${row.serverProgressBefore} → ${row.serverProgressAfter??'?'}`:'';
    const message=`${path}: ${label} · ${row.status||''}${progress}${row.reason?' · '+row.reason:''}${row.code?' · server code '+row.code:''}`;
   const key=JSON.stringify([scope,accountName,row]);
   // New helpers already publish these exact reports once. Pass ancestry must
   // not reconstruct an unchanged blocker or counter as a new battle attempt.
   const loggedQuest=typeof row.questId==='string'&&(row.logSource==='questcombat.blocker'&&row.battleAttempted===false||row.logSource==='questcombat.counter'&&row.battleAttempted===true);
   if(!loggedQuest&&!seen.has(key)){seen.add(key);entries.push({id:`result-${++sequence}`,time:Date.now()/1000,message,accountName,category:rewardItems.length?'Rewards':categoryOf(message),rewardItems,level:/unverified|not-claimed|declined|blocked|no quest progress|unconfirmed/.test(row.status)?'warning':'info'});}
   else if(rewardItems.length)entries.push({id:`reward-${++sequence}`,time:Date.now()/1000,message:`${path}: ${label} · additional rewards`,accountName,category:'Rewards',rewardItems,level:'success'});
  }
    // Older helper receipts expose claims as a keyed object (for example
    // {claimed: 3, results: [...]}) while newer receipts use an array.  The
    // live log is observational, so normalize both shapes instead of letting
    // one account's receipt abort the entire account panel render.
    const claimValue=value.claims,claimEntries=Array.isArray(claimValue)?claimValue.entries():claimValue&&typeof claimValue==='object'?Object.entries(claimValue):[];
    if(!aggregateOnly)for(const [indexKey,claimRow] of claimEntries){
     const index=Number.isFinite(Number(indexKey))?Number(indexKey):indexKey,row=claimRow&&typeof claimRow==='object'?claimRow:{title:String(claimRow??indexKey)},label=row.title||row.activity||row.name||`Claim ${typeof index==='number'?index+1:index}`,rewards=Array.isArray(row.rewards)?row.rewards:row.reward?[row.reward]:[];
    const rewardItems=rewardDelta(JSON.stringify(['claim',scope,accountName,label,index]),rewards);
    if(rewardItems.length)entries.push({id:`claim-${++sequence}`,time:Date.now()/1000,message:`${path}: ${label} · ${row.status||'claimed'}`,accountName,category:'Rewards',rewardItems,level:'success'});
   }
   if((aggregateOnly||!Object.keys(value.details||{}).length&&!hasRowRewards)&&Array.isArray(value.rewards)&&value.rewards.length){
   const rewardItems=rewardDelta(JSON.stringify(['total',scope,accountName]),value.rewards);
   if(rewardItems.length)entries.push({id:`reward-${++sequence}`,time:Date.now()/1000,message:`${path}: rewards gained`,accountName,category:'Rewards',rewardItems,level:'success'});
  }
   // Different quest passes reuse activity labels. Retain their ancestry so
   // one pass cannot overwrite another pass's reward history on each poll.
   if(!aggregateOnly)for(const [label,child] of Object.entries(value.details||{}))if(!Array.isArray(child))collect(child,label,depth+1,accountName,false,[...scope,label]);
 }
 for(const [name,value] of Object.entries(data.actionResults||{}))collect(value,name);
  for(const row of data.multiRun?.accounts||[]){
   // Use the cumulative server receipt totals as they arrive, and keep a
   // stable per-account scope so the completed result only contributes its
   // final increment instead of replaying already logged rewards.
   const snapshot=Array.isArray(row.result?.rewards)&&row.result.rewards.length?row.result:Array.isArray(row.progress?.rewards)?row.progress:row.result||row.progress;
   if(snapshot)collect(snapshot,'Smart Complete',0,row.name||'',Array.isArray(snapshot.rewards));
  }
 for(const key of ['dailyResult','eventResult','freeResult','claimResult','allyResult','unlockResult'])collect(data[key],key.replace('Result',''));
 if(entries.length>400)entries.splice(0,entries.length-400);if(seen.size>4000){seen.clear();for(const r of entries)seen.add(r.id);}
 const active=Object.entries(data.actionResults||{}).find(([,v])=>v?.running),current=active?.[1]?.current;
 let cancel=box.querySelector('#operationcancel');
 if(!cancel){
  cancel=document.createElement('button');cancel.id='operationcancel';cancel.textContent='Cancel run';
  box.querySelector('#operationtoggle').before(cancel);
  cancel.onclick=async()=>{
   const job=lastData?.jobControl;
   if(!lastData?.busy||!job?.id||!sendCancel)return;
   if(!window.confirm('Cancel the current run? The active game request will finish first.'))return;
   cancelPending=job.id;cancel.disabled=true;cancel.textContent='Cancelling…';
   try{await sendCancel('/api/cancel',{jobId:job.id});}
   finally{cancelPending=null;}
  };
 }
 const cancelling=data.jobControl?.cancelRequested||Boolean(data.jobControl?.id&&cancelPending===data.jobControl.id);
 cancel.disabled=!data.busy||!data.jobControl?.id||cancelling;
 cancel.textContent=cancelling?'Cancelling…':'Cancel run';
 cancel.title=data.jobControl?.supported?'Stops before the next game request after the current request finishes':'Restart the local companion to enable cancellation';
 const key=active?.[0]||'account activity';if(data.busy&&(!observedAt||key!==observedKey)){observedAt=Date.now();observedKey=key;}if(!data.busy)observedAt=0;lastData=data;
 box.querySelector('#operationcurrent').textContent=data.busy?(data.jobControl?.cancelRequested?`Cancelling · waiting for active requests to finish`:`Running · ${current||active?.[0]||'account activity'}`):data.error?data.error:data.connected?'Connected · idle':'Disconnected';
 // Keep the single dock as the output destination; source controls stay in place.
 for(const id of ['smartlog','questslog','dailyresult','eventgains','allygains','unlockresult','conquestresults','farmresult','shopresult','freeclaimresult','inboxresult']){const node=document.getElementById(id);if(node){const parent=node.closest('details');if(parent)parent.hidden=true;else node.hidden=true;}}
 syncCategoryFilter(box.querySelector('#operationfilter'));paintProgress();paint();observeStream(data);
}
function paint(){
 const target=document.querySelector('#operationentries');if(!target)return;
 const follow=target.scrollHeight-target.scrollTop-target.clientHeight<35;
 const visible=entries.filter(row=>visibleCategories.has(row.category||categoryOf(row.message))&&matchesLogAccount(row,visibleAccounts,lastData)&&(showInfoLines||!isWhiteInfoLogRow(row,logAccountName(row,lastData)))),ids=new Set(visible.map(e=>String(e.id)));
 for(const node of [...target.children])if(!ids.has(node.dataset.entry))node.remove();
 const rendered=new Map([...target.children].map(n=>[n.dataset.entry,n]));let visibleIndex=0;
 for(const row of visible){
  const insertionPoint=target.children[visibleIndex++]||null,name=logAccountName(row,lastData);
  if(rendered.has(String(row.id))){const existing=rendered.get(String(row.id));if(insertionPoint!==existing)target.insertBefore(existing,insertionPoint);const account=existing.querySelector('.operationaccount');if(account)paintAccount(account,name);continue;}
  const display=presentOperationLogRow(row,name),line=document.createElement('div');line.dataset.entry=String(row.id);line.className='operationline '+display.tone;
  const time=document.createElement('time');time.dateTime=new Date(row.time*1000).toISOString();time.textContent=new Date(row.time*1000).toLocaleTimeString('en-GB',{hour12:false});
  const account=document.createElement('span');account.className='operationaccount';paintAccount(account,name);
  const category=document.createElement('span'),categoryName=row.category||categoryOf(row.message);category.className='operationcategory';category.dataset.category=categoryName;
  const categoryIcon=gameIcon(CATEGORY_ICONS[categoryName]);if(categoryIcon){categoryIcon.classList.add('operationcategoryicon');categoryIcon.alt='';category.append(categoryIcon);}category.append(document.createTextNode(categoryName));
  const message=document.createElement('span');message.className='operationmessage';message.textContent=readableMessage(display.message);
  for(const reward of groupRewardRows(row.rewardItems||[]))message.append(createRewardChip(reward,rewardIcon));
  line.append(time,account,category,message);target.insertBefore(line,insertionPoint);rendered.set(String(row.id),line);
 }
 if(follow)target.scrollTop=target.scrollHeight;
}
