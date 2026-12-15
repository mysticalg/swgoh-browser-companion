import {companionEndpoint} from './companion-endpoint.js';
import {renderItemAnalytics} from './statistics-items-ui.js';
import {COMBAT_METRICS} from './statistics-combat.js';
import {normalizeStatisticsCode,statisticsPlotPoints} from './statistics-model.js';
import {createStatisticsChartColors} from './statistics-chart-colors.js';
import {statisticsAccountScope} from './statistics-account-scope.js';
import {createStatisticsCache} from './statistics-cache.js';
let cache=null,cacheStorage,cacheIdb,refreshScheduled=false;
let historyFlight=null,lastHistorySync=0,historyUnavailable=false;
const nf=new Intl.NumberFormat('en-GB');
const $=s=>document.querySelector(s);
const metricLabels={...Object.fromEntries(Object.entries(COMBAT_METRICS).map(([key,label])=>['combat_'+key,label])),level:'Level',galacticPower:'Galactic power',rosterCount:'Roster units',credits:'Credits',crystals:'Crystals',shipMaterials:'Ship materials',energy:'Total energy',questProgress:'Current objective counters',battles:'Tracked battles',creditsGained:'Credits gained',crystalsGained:'Crystals gained',shipMaterialsGained:'Ship materials gained',energyGained:'Energy gained',energySpent:'Energy spent / lost',questProgressGained:'Quest progress gained',itemsGained:'Items collected',itemCollectionRate:'Items/min · 5-minute bins'};

function chartCache(){
 let storage=null,idb=null;try{storage=globalThis.localStorage??null;}catch{}try{idb=globalThis.indexedDB??null;}catch{}
 if(!cache||storage!==cacheStorage||idb!==cacheIdb){cache?.close();cacheStorage=storage;cacheIdb=idb;cache=createStatisticsCache({storage,indexedDB:idb,metricsForProfile:progressMetrics,onChange(){
  const panel=globalThis.document?.querySelector?.('#statisticspanel');if(panel)delete panel.dataset.statisticsSignature;
  if(!refreshScheduled&&panel&&!panel.hidden&&globalThis.window?.__swgohLastData){refreshScheduled=true;queueMicrotask(()=>{refreshScheduled=false;renderStatistics(window.__swgohLastData||{});});}
 }});}return cache;
}
function readStore(){return chartCache().read('progress');}
function readTelemetry(){return chartCache().read('telemetry');}
function effectiveStore(){const browser=readStore(),helper=readTelemetry(),codes=new Set(helper.rows.map(row=>row.code));return {...browser,accounts:{...browser.accounts,...helper.accounts},rows:[...browser.rows.filter(row=>!codes.has(row.code)),...helper.rows].sort((a,b)=>a.t-b.t),retentionGap:helper.retentionGap};}
function read(){return effectiveStore().rows;}
async function syncTelemetry(data){
 if(historyFlight||historyUnavailable||Date.now()-lastHistorySync<5000)return;lastHistorySync=Date.now();
 historyFlight=(async()=>{try{const current=chartCache();await current.ready;const token=current.token();let changed=false;for(let page=0;page<3;page++){
  const base=companionEndpoint().apiBase,response=await fetch(`${base}/api/telemetry-history?after=${current.read('telemetry').telemetryCursor||0}&limit=1000`,{cache:'no-store'});
  if(current!==cache||current.token()!==token)break;if(response.status===404){historyUnavailable=true;break;}if(!response.ok)break;
  const result=await response.json();if(current!==cache||current.token()!==token)break;changed=current.telemetry(result)||changed;await current.whenSettled();if(!result.hasMore)break;
 }if(changed){const panel=document.querySelector('#statisticspanel');if(panel)delete panel.dataset.statisticsSignature;renderStatistics(window.__swgohLastData||data);}}catch{}finally{historyFlight=null;}})();
}
function number(value){if(value===null||value===undefined||value==='')return null;const n=Number(value);return Number.isFinite(n)?n:null;}
function currency(profile,type){return number((profile?.currencies||[]).find(row=>Number(row.type)===type)?.quantity);}
function totalEnergy(profile){const values=(profile?.energy||[]).map(row=>number(row.current)).filter(value=>value!==null);return values.length?values.reduce((sum,value)=>sum+value,0):null;}
function objectiveProgress(profile){
 const rows=profile?.objectives||[];let current=0,seen=false;
 for(const row of rows){for(const task of row.tasks||[]){const value=number(task.current);if(value!==null){current+=value;seen=true;}}}
 return seen?current:null;
}
function trackedBattles(profile){
 const sources=[];const war=(profile?.wars||[]).reduce((sum,row)=>sum+(number(row.battlesCompleted)||0),0);
 if((profile?.wars||[]).length)sources.push(war);
 const conquest=number(profile?.conquest?.completedBattles);if(conquest!==null)sources.push(conquest);
 const explicit=number(profile?.battlesCompleted ?? profile?.battleCount);if(explicit!==null)sources.push(explicit);
 return sources.length?sources.reduce((sum,value)=>sum+value,0):null;
}
export function progressMetrics(profile={}){
 return {level:number(profile.level)===null?null:Math.max(1,Math.min(85,number(profile.level))),galacticPower:number(profile.highestGalacticPower),rosterCount:number(profile.rosterCount ?? profile.roster?.length),credits:currency(profile,1),crystals:currency(profile,2),shipMaterials:currency(profile,19),energy:totalEnergy(profile),questProgress:objectiveProgress(profile),battles:trackedBattles(profile)};
}
export function recordStatisticsSnapshot(profile={},options={}){
 const code=normalizeStatisticsCode(profile.allyCode||options.code);if(!code)return null;recordAccountStatistics({profile:{...profile,allyCode:code,name:profile.name||options.name}});return statisticsHistory(code).at(-1);
}
export async function clearStatisticsHistory(){historyUnavailable=false;lastHistorySync=0;return chartCache().clear();}
export function statisticsHistory(code=''){
 const raw=String(code||''),wanted=/\d/.test(raw)?raw.replace(/\D/g,''):raw;return read().filter(row=>!wanted||row.code===wanted);
}
export function statisticsInRange(rows,range='all',now=Date.now()){
 const duration={'24h':86400000,'7d':604800000,'30d':2592000000}[range];
 return duration?rows.filter(row=>Number(row.t)>=now-duration):rows;
}
export function recordAccountStatistics(data={}){
 const profiles=new Map();for(const profile of [...(data.accountBalances?.accounts||[]),data.profile]){if(!profile||profile.error||!profile.allyCode)continue;const code=normalizeStatisticsCode(profile.allyCode);profiles.set(code,{code,profile,metrics:progressMetrics(profile)});}
 chartCache().observe([...profiles.values()],data.operationLog||[],Date.now(),data.confirmedBattleEvents||[]);
}
function format(value){return value===null||value===undefined?'—':typeof value==='string'?value:nf.format(value);}
function delta(series,key){let total=0,seen=false;for(const item of series){const values=item.points.map(point=>point.metrics[key]).filter(Number.isFinite);if(values.length>1){total+=values.at(-1)-values[0];seen=true;}}return seen?total:null;}
function card(label,value,change){const node=document.createElement('article');node.className='statmetric';node.append(document.createElement('span'));node.firstChild.textContent=label;const strong=document.createElement('strong');strong.textContent=format(value);node.append(strong);if(change!==null&&change!==undefined){const small=document.createElement('small');small.textContent=`${change>=0?'+':''}${format(change)} in range`;small.className=change>0?'positive':change<0?'negative':'';node.append(small);}return node;}
function svgElement(name,attrs={}){const node=document.createElementNS('http://www.w3.org/2000/svg',name);for(const [key,value] of Object.entries(attrs))node.setAttribute(key,String(value));return node;}
function chart(label,key,series,colorFor=createStatisticsChartColors(series.map(item=>item.code))){
 const keys=Array.isArray(key)?key:[key],lines=series.flatMap(item=>keys.map(metric=>({code:item.code,name:item.name+(keys.length>1?' · '+metricLabels[metric]:''),metric,points:statisticsPlotPoints(item.points,metric)})));
 const article=document.createElement('article');article.className='statschart';const heading=document.createElement('h4');heading.textContent=label;article.append(heading);
 const values=lines.flatMap(item=>item.points.map(point=>point.value)).filter(Number.isFinite);
 if(!values.length){article.append(Object.assign(document.createElement('p'),{className:'accountnote',textContent:keys.some(k=>k.startsWith('combat_'))?'No confirmed data. Current account snapshots and battle receipts do not expose this metric.':'No baseline for this series yet. Confirmed changes will appear as they are observed.'}));return article;}
 const times=lines.flatMap(item=>item.points.map(point=>point.t)),start=Math.min(...times),end=Math.max(...times),width=560,height=166,pad={top:14,right:14,bottom:25,left:48},innerW=width-pad.left-pad.right,innerH=height-pad.top-pad.bottom;
 const minimum=key==='level'?1:keys.some(k=>/Gained|Spent/.test(k))?0:Math.min(...values),maximum=key==='level'?85:Math.max(...values),span=maximum-minimum||1;
 const x=t=>pad.left+(end===start?innerW/2:(t-start)/(end-start)*innerW),y=value=>pad.top+innerH-(value-minimum)/span*innerH;
 const graph=svgElement('svg',{viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':`${label} over time; observed samples only`});
 for(let i=0;i<3;i++){const yy=pad.top+innerH*i/2;graph.append(svgElement('line',{x1:pad.left,y1:yy,x2:width-pad.right,y2:yy,class:'statsgridline'}));const text=svgElement('text',{x:pad.left-7,y:yy+4,'text-anchor':'end',class:'statsaxis'});text.textContent=format(Math.round((maximum-(maximum-minimum)*i/2)*100)/100);graph.append(text);}
 const legend=document.createElement('div');legend.className='statslegend';
 lines.forEach((item,index)=>{let path='',prior=null;for(const point of item.points){if(point.value===null){prior=null;continue;}const xx=x(point.t),yy=y(point.value);path+=!prior||point.segment!==prior.segment?` M${xx},${yy}`:` H${xx} V${yy}`;prior=point;}if(!path)return;const color=colorFor(item.code,item.metric),line=svgElement('path',{d:path,fill:'none','stroke-width':2,stroke:color,class:'statsline'});if(keys.length>1&&index%keys.length)line.setAttribute('stroke-dasharray','5 3');const tip=svgElement('title');tip.textContent=item.name;line.append(tip);graph.append(line);const last=item.points.findLast(point=>point.value!==null);if(last){const dot=svgElement('circle',{cx:x(last.t),cy:y(last.value),r:2.5,fill:color}),title=svgElement('title');title.textContent=`${item.name}: ${format(last.value)} · ${new Date(last.t).toLocaleString()}`;dot.append(title);graph.append(dot);}const swatch=document.createElement('span');swatch.style.setProperty('--stats-color',color);swatch.textContent=item.name;legend.append(swatch);});
 for(const [xx,time] of [[pad.left,start],[width-pad.right,end]]){const text=svgElement('text',{x:xx,y:height-6,'text-anchor':xx===pad.left?'start':'end',class:'statsaxis'});text.textContent=new Date(time).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'});graph.append(text);}article.append(graph,legend);return article;
}
function ensurePanel(){
 const panel=$('#statisticspanel');if(!panel||panel.dataset.bound)return panel;panel.dataset.bound='true';
 const controls=$('#statisticscontrols'),account=document.createElement('select');account.id='statisticsaccount';account.setAttribute('aria-label','Statistics account');const range=document.createElement('select');range.id='statisticsrange';range.setAttribute('aria-label','Statistics time range');for(const [value,label] of [['24h','Last 24 hours'],['7d','Last 7 days'],['30d','Last 30 days'],['all','All saved history']]){const option=document.createElement('option');option.value=value;option.textContent=label;range.append(option);}const clear=document.createElement('button');clear.type='button';clear.textContent='Clear browser cache';clear.title='Clear this browser’s chart cache. The helper archive remains and will be restored when available.';clear.onclick=async()=>{if(confirm('Clear the browser chart cache? Confirmed helper history remains and will be restored.')){await clearStatisticsHistory();renderStatistics(window.__swgohLastData||{});}};const combat=document.createElement('select');combat.id='statisticscombat';combat.setAttribute('aria-label','Combat statistic');for(const [key,label] of Object.entries(COMBAT_METRICS)){const option=document.createElement('option');option.value='combat_'+key;option.textContent=label;combat.append(option);}combat.onchange=()=>renderStatistics(window.__swgohLastData||{});controls.append(account,range,combat,clear);account.onchange=()=>renderStatistics(window.__swgohLastData||{});range.onchange=()=>renderStatistics(window.__swgohLastData||{});return panel;
}
export function renderStatistics(data={}){
 // Keep the newest confirmed snapshot even while the panel is hidden.  The
 // normal account poll intentionally avoids redrawing hidden charts, but the
 // Statistics button must open against the latest values rather than the
 // snapshot from the last time the panel was visible.
 window.__swgohLastData=data;
 const existingPanel=document.querySelector('#statisticspanel');if(existingPanel?.hidden&&existingPanel.dataset.statisticsRendered==='true')return;
 if(existingPanel)existingPanel.dataset.statisticsRendered='true';
 const panel=ensurePanel();if(!panel)return;if(!panel.hidden)void syncTelemetry(data);const account=$('#statisticsaccount'),saved=data.savedAccounts||[],active=String(data.profile?.allyCode||'').replace(/\D/g,'');if(account){const previous=account.value;account.replaceChildren();const all=document.createElement('option');all.value='all';all.textContent='All saved accounts';account.append(all);const recorded=document.createElement('option');recorded.value='recorded';recorded.textContent='All recorded accounts';account.append(recorded);for(const row of saved){const option=document.createElement('option');option.value=String(row.allyCode||'');option.textContent=row.name||row.allyCode;account.append(option);}account.value=previous&&[...account.options].some(option=>option.value===previous)?previous:(data.allAccounts?'all':active||'all');}
 const selected=account?.value||active||'all',allHistory=statisticsHistory(),colorScope=[...new Set(saved.map(row=>normalizeStatisticsCode(row.allyCode)))].sort(),colorFor=createStatisticsChartColors(colorScope,allHistory.map(row=>row.code)),history=statisticsInRange(allHistory,$('#statisticsrange')?.value||'all'),includes=statisticsAccountScope(selected,colorScope),groups=new Map();for(const row of history){if(!includes(row.code))continue;if(!groups.has(row.code))groups.set(row.code,{code:row.code,name:row.name,points:[]});groups.get(row.code).points.push(row);}if(!groups.size&&!['all','recorded'].includes(selected)){const profile=data.profile?.allyCode===selected?data.profile:null;if(profile)groups.set(selected,{code:selected,name:profile.name,points:[{t:Date.now(),metrics:progressMetrics(profile)}]});}const series=[...groups.values()];
 const signature=JSON.stringify([selected,$('#statisticsrange')?.value,$('#statisticscombat')?.value,colorScope,series.map(item=>[item.code,item.name,item.points.length,item.points.at(-1)?.t,item.points.at(-1)?.metrics])]);if(panel.dataset.statisticsSignature===signature)return;panel.dataset.statisticsSignature=signature;
 const current=series.map(item=>item.points.at(-1)).filter(Boolean),metrics=$('#statisticsmetrics');metrics.replaceChildren();
 for(const key of ['level','galacticPower','creditsGained','crystalsGained','shipMaterialsGained','energy','energySpent','questProgressGained','itemsGained','battles']){const values=current.map(point=>point.metrics[key]).filter(Number.isFinite);let value=values.length?values.reduce((sum,n)=>sum+n,0):null;let label=metricLabels[key];if(key==='level'&&values.length>1){label='Level range';value=`${Math.min(...values)}–${Math.max(...values)}`;}metrics.append(card(label,value,key==='level'&&values.length>1?null:delta(series,key)));}
 const charts=$('#statisticscharts');charts.replaceChildren();for(const key of ['level','galacticPower','creditsGained','crystalsGained','shipMaterialsGained','questProgressGained','itemsGained','itemCollectionRate','battles'])charts.append(chart(metricLabels[key],key,series,colorFor));charts.append(chart('Total energy and cumulative spent / lost',['energy','energySpent'],series,colorFor));const combat=$('#statisticscombat')?.value||'combat_battlesCompleted';charts.append(chart(metricLabels[combat],combat,series,colorFor));charts.append(renderItemAnalytics(Object.fromEntries(Object.entries(effectiveStore().accounts).filter(([code])=>includes(code))),selected==='recorded'?'all':selected,(label,key,series)=>chart(label,key,series,colorFor)));
 const note=$('#statisticssummary');note.textContent=series.length?`${series.reduce((sum,item)=>sum+item.points.length,0)} samples · ${series.length} account${series.length===1?'':'s'} · cumulative observed changes since each baseline; incomplete between snapshots${historyUnavailable?' · browser history only':''}${effectiveStore().retentionGap?' · older helper events expired':''}`:'No local history yet — the first confirmed snapshot establishes a baseline.';
 const persistence=chartCache().status();if(persistence.mode==='memory')note.textContent+=' · Latest charts are available in this tab; history could not be saved.';else if(persistence.mode==='legacy')note.textContent+=' · Using the browser storage fallback.';
}
