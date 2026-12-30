// Bounded display history of saved Companion outcomes; never submits commands.
const obj=v=>v&&typeof v==='object'&&!Array.isArray(v);
const clean=(v,n=500)=>typeof v==='string'?v.slice(0,n):'';
const code=v=>String(v||'').replace(/\D/g,'');
const numeric=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=Number.MAX_SAFE_INTEGER;
const METRICS={scoreAfter:'Score',earnedScore:'Score earned',bestScore:'Best score',dailyScore:'Daily score',score:'Score',rank:'Rank',bannersEarned:'Banners earned',earnedBanners:'Banners earned',banners:'Banners',keycards:'Keycards',deployedGP:'Deployed GP',deployedPower:'Deployed GP',battles:'Battles',battlesStarted:'Battles started',wins:'Wins',stars:'Stars',sims:'SIMs',claimed:'Rewards claimed',damageDealt:'Damage dealt'};
const CHILDREN=['results','entries','details','battleResults','outcome','nativeOutcome','acceptedState','verification'];
const unplayed=/^(?:planned|preview|quote|ready|not configured|manual review required|skipped|blocked|failed|unverified|not-claimed|ineligible)$/i;
function hash(text){let value=2166136261;for(let i=0;i<text.length;i++)value=Math.imul(value^text.charCodeAt(i),16777619);return (value>>>0).toString(36);}

export function tableForActivity(label=''){
 if(/coliseum/i.test(label))return '7';
 if(/territory|\bTB\b|\bTW\b/i.test(label))return '2';
 if(/grand arena|era arena|fleet arena|squad arena|\bGAC\b/i.test(label))return '4';
 if(/raid/i.test(label))return '1';
 if(/galactic war|conquest|galactic challenge/i.test(label))return '11';
 if(/marquee|era rewards|overcharge|loaned era|merrick/i.test(label))return '8';
 if(/scaveng|scrap/i.test(label))return '12';
 if(/guild|donation|exchange/i.test(label))return '3';
 if(/shipment|shop purchase|shop\.buy|token spending/i.test(label))return '5';
 if(/bronzium|pack|free reward|reward pickup|episode reward|inbox/i.test(label))return '6';
 if(/event|challenge/i.test(label))return '10';
 if(/campaign|fleet|ship|mod|farming|farming\.run/i.test(label))return '9';
 return null;
}

function activity(label,value,confirmed){
 const rows=[],metrics=[];let budget=160,actualParticipation=false;
 function visit(node,depth=0,blocked=false){
  if(!obj(node)||depth>5||budget--<=0)return;
  const status=clean(node.status,60),title=clean(node.title||node.activity||node.name||node.eventName,160);let reason=clean(node.reason||node.error||node.message,450);
  if(node.savedAccountConfirmed===true||node.scoreEntryVerified===true){
   const facts=[clean(node.boss,60),numeric(node.tier)?`Tier ${node.tier}`:'',clean(node.outcome,30),numeric(node.rawEarnedScore)?`${node.rawEarnedScore.toLocaleString('en-GB')} points`:'',numeric(node.turns)?`${node.turns} turns`:''].filter(Boolean);
   reason=[reason,...facts].filter(Boolean).join(' · ');
  }
  if(status||title||reason)rows.push({title,status,reason:reason.slice(0,500)});
  blocked=blocked||unplayed.test(status)||node.verificationPending===true||node.confirmed===false;
  const saved=node.savedAccountConfirmed===true||node.scoreEntryVerified===true;
  if((confirmed||saved)&&!blocked&&!node.error){
   if(/^(purchased|claimed|played result verified|score entry verified|deployed)$/i.test(status))actualParticipation=true;
   for(const [key,name] of Object.entries(METRICS))if(numeric(node[key]))metrics.push({key,name,value:node[key],context:title||label});
  }
  for(const key of CHILDREN){
   const child=node[key];
   if(Array.isArray(child))for(const item of child.slice(-50))visit(item,depth+1,blocked);
   else if(obj(child)){if(key==='details')for(const item of Object.values(child).slice(-30))visit(item,depth+1,blocked);else visit(child,depth+1,blocked);}
  }
 }
 visit(value,0,/practice|simulat|forecast|quote|preview|predicted/i.test(label));
 const unique=new Map();for(const item of metrics)unique.set(JSON.stringify([item.key,item.value,item.context]),item);
 const list=[...unique.values()].slice(-35);
 return {label:clean(label,180),error:clean(value?.error,400),rows:rows.slice(-45),metrics:list,
  played:actualParticipation||list.some(item=>item.value>0&&['earnedScore','scoreAfter','bestScore','dailyScore','score','banners','bannersEarned','earnedBanners','deployedGP','deployedPower','battles','battlesStarted','sims','stars','keycards','claimed'].includes(item.key))};
}

export function newCantinaEventStore(){return {schema:1,records:[],seen:[]};}
export function readCantinaEventStore(raw){
 try{const value=typeof raw==='string'?JSON.parse(raw):raw;
  if(value?.schema===1&&Array.isArray(value.records)&&Array.isArray(value.seen))return {schema:1,
   records:value.records.filter(row=>obj(row)&&/^\d{9}$/.test(row.code)&&/^([1-9]|1[0-2])$/.test(row.tableId)&&typeof row.name==='string'&&Array.isArray(row.activities)&&numeric(row.recordedAt)&&row.activities.every(activity=>obj(activity)&&typeof activity.label==='string'&&Array.isArray(activity.rows)&&activity.rows.every(item=>obj(item))&&Array.isArray(activity.metrics)&&activity.metrics.every(item=>obj(item)&&typeof item.name==='string'&&numeric(item.value)))).slice(-240),
   seen:value.seen.filter(row=>typeof row==='string').slice(-1200)};
 }catch{}return newCantinaEventStore();
}

/** Only terminal, explicitly owned account rows are admitted. Quotes,
 * simulations, progress percentages and wallets are not event scores. */
export function ingestCantinaActivity(store,status={},now=Date.now()){
 if(!numeric(now))return false;
 const saved=new Map((status.savedAccounts||[]).filter(obj).map(row=>[code(row.allyCode),row]));
 const sources=[];
 const add=container=>{if(!obj(container))return;for(const row of container.accounts||[])if(obj(row)&&obj(row.result)&&row.result.running!==true&&typeof row.ok==='boolean'&&!row.skipped)sources.push({row,path:container.path||''});};
 add(status.multiRun);for(const run of Object.values(status.accountRuns||{}))add(run);
 const seen=new Set(store.seen);let changed=false;
 for(const {row,path} of sources){
  const identity=code(row.allyCode);if(!/^\d{9}$/.test(identity))continue;
  const result=row.result,confirmed=row.ok===true&&!result.reconciliationNeeded&&!result.spendingUncertain&&!result.accountUnavailable;
  const groups=new Map();
  for(const [label,value] of Object.entries(result.details||{})){
   const tableId=tableForActivity(label);if(!tableId||!obj(value))continue;
   if(!groups.has(tableId))groups.set(tableId,[]);groups.get(tableId).push(activity(label,value,confirmed&&!value.error&&!value.verificationPending));
  }
  if(!groups.size){const label=path.replace('/api/action/','').replaceAll('.',' '),tableId=tableForActivity(label);
   if(tableId)groups.set(tableId,[activity(label,result,confirmed)]);
  }
  // Final Episode pickup sits outside .details and is an earned Store update.
  if(result.episodeRewardPickup?.claimed>0){if(!groups.has('6'))groups.set('6',[]);groups.get('6').push(activity('Episode reward pickup',result.episodeRewardPickup,confirmed));}
  for(const [tableId,items] of groups){
   const activities=items.slice(-12),fingerprint=identity+':'+tableId+':'+hash(JSON.stringify(activities));
   if(seen.has(fingerprint))continue;seen.add(fingerprint);changed=true;
   const account=saved.get(identity)||{};
   store.records.push({id:fingerprint,code:identity,name:clean(row.name||account.name||'Saved account',120),alias:clean(account.alias,160),
    tableId,recordedAt:now,confirmed,played:activities.some(item=>item.played),status:confirmed&&activities.every(item=>!item.error)?'Confirmed update':'Needs attention',activities});
  }
 }
 if(changed){store.records=store.records.slice(-240);store.seen=[...seen].slice(-1200);}
 return changed;
}

export function eventTableView(store,tableId){
 const records=store.records.filter(row=>row.tableId===String(tableId)).sort((a,b)=>b.recordedAt-a.recordedAt);
 const latest=new Map(),played=new Map();for(const row of records){if(!latest.has(row.code))latest.set(row.code,row);if(row.played&&!played.has(row.code))played.set(row.code,row.recordedAt);}
 const accounts=[...latest.values()].map(row=>({...row,played:played.has(row.code),lastPlayedAt:played.get(row.code)||null}));
 return {records,accounts:accounts.sort((a,b)=>Number(b.played)-Number(a.played)||a.name.localeCompare(b.name)),
  playedAccounts:accounts.filter(row=>row.played),latestAt:records[0]?.recordedAt||null};
}
