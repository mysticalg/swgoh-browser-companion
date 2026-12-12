const codeOf=value=>String(value??'').replace(/\D/g,'');
const amount=value=>Number.isSafeInteger(value)&&value>=0?value:0;
const itemKey=row=>`${row.category||row.type||'Items'}:${row.id}`;
const resources=new Set(['currencies','currency','energy']);

/** Confirmed log events only. No inventory-baseline or balance inference. */
export function createPortraitRewardQueue({storage,now=()=>Date.now(),maxSeen=4000,maxQueued=40,lifetime=120000}={}){
 const queues=new Map();let initialized=false,floor=0,seen={};
 try{const saved=JSON.parse(storage?.getItem('swgoh-portrait-reward-proofs-v1')||'null');if(saved?.version===1&&saved.seen&&typeof saved.seen==='object')seen=saved.seen;}catch{}
 function persist(){const keys=Object.keys(seen);if(keys.length>maxSeen)for(const key of keys.sort((a,b)=>seen[a].at-seen[b].at).slice(0,-maxSeen))delete seen[key];try{storage?.setItem('swgoh-portrait-reward-proofs-v1',JSON.stringify({version:1,seen}));}catch{}}
 function account(row,status){
  const codes=new Set(),names=new Map();
  for(const item of [...(status.savedAccounts||[]),...(status.accountBalances?.accounts||[]),...(status.multiRun?.accounts||[]),status.profile||{}]){const code=codeOf(item.allyCode);if(code.length!==9)continue;codes.add(code);if(item.name){if(!names.has(item.name))names.set(item.name,new Set());names.get(item.name).add(code);}}
  const direct=codeOf(row.allyCode||row.accountCode);if(direct.length===9&&codes.has(direct))return direct;
  const matches=names.get(row.accountName);return matches?.size===1?[...matches][0]:null;
 }
 function ingest(status){
  const logs=Array.isArray(status.operationLog)?status.operationLog:[],first=!initialized;initialized=true;
  if(first)floor=Math.max(0,...logs.map(row=>Number(row.time)||0));
  for(const row of logs){
   if(!Array.isArray(row.rewardItems))continue;const at=Number(row.time)*1000,code=account(row,status);if(!code||!Number.isFinite(at)||typeof row.id!=='number')continue;
   const confirmed=row.level==='success'&&(row.category==='Rewards'||/claim verified$|rewards? (?:received|gained)|unit activated|unlocked/i.test(row.message||''));
   if(!confirmed||/unverified|preview|planned|baseline/i.test(row.message||''))continue;
   const grouped=new Map();
   for(const item of row.rewardItems){
    if(!item||!item.id||resources.has(String(item.category||'').toLowerCase())||item.direction==='spent')continue;
    const hasProofs=Array.isArray(item.loggedClaims)&&item.loggedClaims.length;const proofs=hasProofs?item.loggedClaims:[{id:row.receiptId||row.eventId||`log:${row.id}:${row.time}`,quantity:item.quantity,bonus:item.bonus}];
    for(const proof of proofs){if(typeof proof.id!=='string'||!proof.id||[proof.quantity,proof.bonus].some(value=>value!==undefined&&(!Number.isSafeInteger(value)||value<0)))continue;const total=amount(proof.quantity)+amount(proof.bonus);if(!Number.isSafeInteger(total)||!total)continue;const key=JSON.stringify([code,itemKey(item),proof.id]);const existing=grouped.get(key);grouped.set(key,{key,item,total:hasProofs?Math.max(existing?.total||0,total):(existing?.total||0)+total});}
   }
   const gains=[];
   for(const {key,item,total} of grouped.values()){
    const old=seen[key],before=amount(old?.quantity);seen[key]={quantity:Math.max(before,total),at};
    if(first||at<=floor*1000||now()-at>lifetime||at>now()+60000||total<=before)continue;
    gains.push({...item,quantity:total-before,bonus:0});
   }
   if(gains.length){const combined=new Map();for(const item of gains){const key=itemKey(item),previous=combined.get(key);combined.set(key,{...item,quantity:(previous?.quantity||0)+item.quantity});}if(!queues.has(code))queues.set(code,[]);const queue=queues.get(code);queue.push({items:[...combined.values()],at});if(queue.length>maxQueued)queue.splice(0,queue.length-maxQueued);}
  }
  persist();
 }
 return {ingest,take(code,limit=3){const queue=queues.get(code)||[];while(queue.length&&now()-queue[0].at>lifetime)queue.shift();if(!queue.length)return [];const batch=queue[0],items=batch.items.splice(0,limit);if(!batch.items.length)queue.shift();return items;},accounts:()=>[...queues.keys()],clear(){queues.clear();}};
}

/** Reuses the currency badge anchor; one bounded UI timeout, no network/polling. */
export function mountPortraitRewardGains({root=document,icon,storage,now=()=>Date.now()}={}){
 const queue=createPortraitRewardQueue({storage,now}),active=new Map(),pending=new Map(),readyAt=new Map();let timer=null,destroyed=false;
 function host(code){return root.querySelector(`.altbalancecard[data-ally-code="${code}"] .altportraitwrap`);}
 function paint(){
  if(destroyed)return;clearTimeout(timer);timer=null;let next=Infinity;
  for(const code of new Set([...queue.accounts(),...pending.keys(),...active.keys()])){
   const target=host(code),scene=root.querySelector(`[data-cantina-account="${code}"]`);let batch=active.get(code);
   if(batch&&batch.until<=now()){for(const line of [...batch.lines,...(batch.sceneLines||[])])line.remove();active.delete(code);batch=null;readyAt.set(code,now()+200);}
   if(document.hidden)continue;
   if(!target?.isConnected&&!scene?.isConnected)continue;
   if(!batch){const waiting=(readyAt.get(code)||0)-now();if(waiting>0){next=Math.min(next,waiting);continue;}const resources=pending.get(code)||[];while(resources.length&&now()-resources[0].at>120000)resources.shift();const resource=resources.shift();const items=resource?[]:queue.take(code,1);if(!resource&&!items.length)continue;const lines=resource?[resource.line]:items.map(item=>{const line=document.createElement('div');line.className='altportraitdelta positive altportraitreward';const image=icon(item);line.append(image||Object.assign(document.createElement('span'),{textContent:'?',className:'portraitrewardfallback'}));if(image){image.classList.add('altportraitdeltaicon');image.alt='';}const count=document.createElement('b');count.textContent='+'+item.quantity.toLocaleString('en-GB');line.append(count);line.title=`${item.name||item.id}: +${item.quantity.toLocaleString('en-GB')}${image?'':' (icon unavailable)'}`;line.setAttribute('aria-label',line.title);return line;});batch={lines,started:now(),until:now()+1900};active.set(code,batch);}
   if(target){let badge=target.querySelector('.altportraitdeltas');if(!badge){badge=document.createElement('div');badge.className='altportraitdeltas';target.append(badge);}for(const line of batch.lines)if(line.parentNode!==badge){line.style.animationDelay=`-${Math.max(0,now()-batch.started)}ms`;badge.append(line);}}
   if(scene){batch.sceneLines??=batch.lines.map(line=>{const clone=line.cloneNode(true);clone.classList.add('cantinaaccountgain');return clone;});for(const line of batch.sceneLines)if(line.parentNode!==scene){line.style.animationDelay=`-${Math.max(0,now()-batch.started)}ms`;scene.append(line);}}
   next=Math.min(next,batch.until-now());
  }
  if(next<Infinity)timer=setTimeout(paint,Math.max(20,next+10));
 }
 const wake=()=>paint();document.addEventListener('visibilitychange',wake);root.querySelector('#accountdialog')?.addEventListener('toggle',wake);
 return {update(status){queue.ingest(status);for(const card of root.querySelectorAll('.altbalancecard[data-ally-code]')){const code=card.dataset.allyCode;for(const line of card.querySelectorAll('.altportraitdelta:not(.altportraitreward):not([data-gain-queued])')){line.dataset.gainQueued='true';line.remove();if(!pending.has(code))pending.set(code,[]);const rows=pending.get(code);rows.push({line,at:now()});if(rows.length>80)rows.splice(0,rows.length-80);}}paint();},destroy(){destroyed=true;clearTimeout(timer);queue.clear();pending.clear();readyAt.clear();for(const batch of active.values())for(const line of [...batch.lines,...(batch.sceneLines||[])])line.remove();active.clear();document.removeEventListener('visibilitychange',wake);root.querySelector('#accountdialog')?.removeEventListener('toggle',wake);}};
}
