const HISTORY_KEY='swgoh-progress-history-v1',MAX_SAMPLES=5000,MIN_SAMPLE_INTERVAL=15000;
const nf=new Intl.NumberFormat('en-GB');
const $=s=>document.querySelector(s);
const metricLabels={level:'Level',galacticPower:'Galactic power',rosterCount:'Roster units',credits:'Credits',crystals:'Crystals',shipMaterials:'Ship materials',energy:'Total energy',questProgress:'Quest progress',battles:'Tracked battles'};

function read(){
 try{const value=JSON.parse(localStorage.getItem(HISTORY_KEY)||'[]');return Array.isArray(value)?value.filter(row=>row&&row.code&&Number.isFinite(Number(row.t))):[];}catch{return [];}
}
function write(rows){try{localStorage.setItem(HISTORY_KEY,JSON.stringify(rows.slice(-MAX_SAMPLES)));}catch{}}
function number(value){const n=Number(value);return Number.isFinite(n)?n:null;}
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
 return {level:number(profile.level),galacticPower:number(profile.highestGalacticPower),rosterCount:number(profile.rosterCount ?? profile.roster?.length),credits:currency(profile,1),crystals:currency(profile,2),shipMaterials:currency(profile,19),energy:totalEnergy(profile),questProgress:objectiveProgress(profile),battles:trackedBattles(profile)};
}
export function recordStatisticsSnapshot(profile={},options={}){
 const rawCode=String(profile.allyCode||options.code||'active'),code=/\d/.test(rawCode)?rawCode.replace(/\D/g,''):rawCode;
 const now=Date.now(),rows=read(),previous=rows.filter(row=>row.code===code).at(-1),metrics=progressMetrics(profile);
 if(previous&&now-Number(previous.t)<MIN_SAMPLE_INTERVAL&&JSON.stringify(previous.metrics)===JSON.stringify(metrics))return previous;
 const sample={t:now,code,name:String(profile.name||options.name||'SWGoH account'),metrics};
 if(previous&&now-Number(previous.t)<MIN_SAMPLE_INTERVAL){rows[rows.lastIndexOf(previous)]=sample;}else rows.push(sample);
 write(rows);return sample;
}
export function clearStatisticsHistory(){try{localStorage.removeItem(HISTORY_KEY);}catch{}}
export function statisticsHistory(code=''){
 const raw=String(code||''),wanted=/\d/.test(raw)?raw.replace(/\D/g,''):raw;return read().filter(row=>!wanted||row.code===wanted);
}
function format(value){return value===null||value===undefined?'—':nf.format(value);}
function delta(series,key){const values=series.flatMap(item=>item.points.map(point=>point.metrics[key])).filter(value=>Number.isFinite(value));if(values.length<2)return null;return values.at(-1)-values[0];}
function card(label,value,change){const node=document.createElement('article');node.className='statmetric';node.append(document.createElement('span'));node.firstChild.textContent=label;const strong=document.createElement('strong');strong.textContent=format(value);node.append(strong);if(change!==null&&change!==undefined){const small=document.createElement('small');small.textContent=`${change>=0?'+':''}${format(change)} in range`;small.className=change>0?'positive':change<0?'negative':'';node.append(small);}return node;}
function svgElement(name,attrs={}){const node=document.createElementNS('http://www.w3.org/2000/svg',name);for(const [key,value] of Object.entries(attrs))node.setAttribute(key,String(value));return node;}
function chart(label,key,series){
 const article=document.createElement('article');article.className='statschart';const heading=document.createElement('h4');heading.textContent=label;article.append(heading);
 const values=series.flatMap(item=>item.points.map(point=>point.metrics[key])).filter(value=>Number.isFinite(value));
 if(!values.length){article.append(Object.assign(document.createElement('p'),{className:'accountnote',textContent:'No confirmed history yet. Keep the helper connected and this chart will fill as snapshots change.'}));return article;}
 const width=560,height=166,pad={top:14,right:14,bottom:25,left:48},innerW=width-pad.left-pad.right,innerH=height-pad.top-pad.bottom,min=Math.min(...values),max=Math.max(...values),range=max-min||1;
 const graph=svgElement('svg',{viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':`${label} over time`});
 for(let i=0;i<3;i++){const y=pad.top+innerH*i/2;graph.append(svgElement('line',{x1:pad.left,y1:y,x2:width-pad.right,y2:y,class:'statsgridline'}));const text=svgElement('text',{x:pad.left-7,y:y+4,'text-anchor':'end',class:'statsaxis'});text.textContent=format(Math.round(max-(max-min)*i/2));graph.append(text);}
 const colors=['#62d7ff','#f7c75d','#81e7a1','#e88bff','#ff9b7a','#9cb6ff'];
 series.forEach((item,index)=>{const points=item.points.filter(point=>Number.isFinite(point.metrics[key]));if(!points.length)return;const coords=points.map((point,i)=>{const x=pad.left+(points.length===1?innerW/2:innerW*i/(points.length-1));const y=pad.top+innerH-(point.metrics[key]-min)/range*innerH;return `${x},${y}`;}).join(' ');graph.append(svgElement('polyline',{points:coords,fill:'none','stroke-width':2,stroke:colors[index%colors.length],class:'statsline'}));});
 const start=series.flatMap(item=>item.points).map(point=>point.t).sort()[0],end=series.flatMap(item=>item.points).map(point=>point.t).sort().at(-1);for(const [x,textValue] of [[pad.left,start],[width-pad.right,end]]){const text=svgElement('text',{x,y:height-6,'text-anchor':x===pad.left?'start':'end',class:'statsaxis'});text.textContent=textValue?new Date(textValue).toLocaleDateString('en-GB',{day:'2-digit',month:'short'}):'';graph.append(text);}article.append(graph);
 const legend=document.createElement('div');legend.className='statslegend';for(const [index,item] of series.entries()){const swatch=document.createElement('span');swatch.style.setProperty('--stats-color',colors[index%colors.length]);swatch.textContent=item.name;legend.append(swatch);}article.append(legend);return article;
}
function ensurePanel(){
 const panel=$('#statisticspanel');if(!panel||panel.dataset.bound)return panel;panel.dataset.bound='true';
 const controls=$('#statisticscontrols'),account=document.createElement('select');account.id='statisticsaccount';account.setAttribute('aria-label','Statistics account');const range=document.createElement('select');range.id='statisticsrange';range.setAttribute('aria-label','Statistics time range');for(const [value,label] of [['24h','Last 24 hours'],['7d','Last 7 days'],['30d','Last 30 days'],['all','All saved history']]){const option=document.createElement('option');option.value=value;option.textContent=label;range.append(option);}const clear=document.createElement('button');clear.type='button';clear.textContent='Clear local history';clear.title='Remove only the locally stored chart history on this browser';clear.onclick=()=>{if(confirm('Clear the locally stored statistics history?')){clearStatisticsHistory();renderStatistics(window.__swgohLastData||{});}};controls.append(account,range,clear);account.onchange=()=>renderStatistics(window.__swgohLastData||{});range.onchange=()=>renderStatistics(window.__swgohLastData||{});return panel;
}
export function renderStatistics(data={}){
 // Keep the newest confirmed snapshot even while the panel is hidden.  The
 // normal account poll intentionally avoids redrawing hidden charts, but the
 // Statistics button must open against the latest values rather than the
 // snapshot from the last time the panel was visible.
 window.__swgohLastData=data;
 const existingPanel=document.querySelector('#statisticspanel');if(existingPanel?.hidden&&existingPanel.dataset.statisticsRendered==='true')return;
 if(existingPanel)existingPanel.dataset.statisticsRendered='true';
 const panel=ensurePanel();if(!panel)return;const account=$('#statisticsaccount'),saved=data.savedAccounts||[],active=String(data.profile?.allyCode||'').replace(/\D/g,'');if(account){const previous=account.value;account.replaceChildren();const all=document.createElement('option');all.value='all';all.textContent='All saved accounts';account.append(all);for(const row of saved){const option=document.createElement('option');option.value=String(row.allyCode||'');option.textContent=row.name||row.allyCode;account.append(option);}account.value=previous&&[...account.options].some(option=>option.value===previous)?previous:(data.allAccounts?'all':active||'all');}
 const selected=account?.value||active||'all',cutoff=Date.now()-({24:86400000,7:604800000,30:2592000000}[String($('#statisticsrange')?.value||'all')]||0),history=statisticsHistory(selected==='all'?'':selected).filter(row=>!cutoff||row.t>=cutoff),groups=new Map();for(const row of history){if(selected!=='all'&&row.code!==selected)continue;if(!groups.has(row.code))groups.set(row.code,{name:row.name,points:[]});groups.get(row.code).points.push(row);}if(!groups.size&&selected!=='all'){const profile=data.profile?.allyCode===selected?data.profile:null;if(profile)groups.set(selected,{name:profile.name,points:[{t:Date.now(),metrics:progressMetrics(profile)}]});}const series=[...groups.values()];const current=series.map(item=>item.points.at(-1)).filter(Boolean);const metrics=$('#statisticsmetrics');metrics.replaceChildren();for(const key of ['level','galacticPower','rosterCount','credits','crystals','shipMaterials','energy','questProgress','battles']){const value=current.length===1?current[0].metrics[key]:current.map(point=>point.metrics[key]).filter(Number.isFinite).reduce((sum,n)=>sum+n,0)||null;metrics.append(card(metricLabels[key],value,delta(series,key)));}const charts=$('#statisticscharts');charts.replaceChildren();for(const key of ['level','galacticPower','credits','crystals','shipMaterials','energy','questProgress','battles'])charts.append(chart(metricLabels[key],key,series));const note=$('#statisticssummary');note.textContent=series.length?`${series.reduce((sum,item)=>sum+item.points.length,0)} local samples · ${series.length} account${series.length===1?'':'s'} · charts update when a confirmed snapshot changes`:'No local history yet — keep the helper connected and the first confirmed snapshot will appear here.';}
