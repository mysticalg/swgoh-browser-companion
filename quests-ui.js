import {addEnergyRefillSettings,energyRefillSettings} from './energy-refill-ui.js';
import {iconForText} from './game-icons.js';
import {renderJourneyCoverage} from './journey-ui.js';
import {bindCreditBudget,budgetValue,shopBudgetValues} from './credit-budget-ui.js';

const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};

let latest,send,filter='pending',query='',category='all',visible=20;
let rewardCache={source:null,map:new Map()};
let questListCache={source:null,objectives:null,combat:null,conditions:new Map(),rewardHistory:new Map(),list:[],categoryCounts:new Map()};
let rowRender={key:'',target:null,token:0,pending:false,count:0,handle:null};
function recentQuestRewards(data){
 if(data?.actionResults===rewardCache.source)return rewardCache.map;
 const map=new Map();const visit=value=>{if(!value||typeof value!=='object')return;if(Array.isArray(value)){for(const row of value)visit(row);return;}if(value.questId&&value.rewards?.length)map.set(value.questId,value.rewards);for(const child of Object.values(value))visit(child);};
 visit(data?.actionResults);rewardCache={source:data?.actionResults||null,map};return map;
}

const defer=(fn)=>{
 if(typeof globalThis.requestIdleCallback==='function')return globalThis.requestIdleCallback(fn,{timeout:120});
 if(typeof globalThis.requestAnimationFrame==='function')return globalThis.requestAnimationFrame(fn);
 return globalThis.setTimeout(fn,0);
};
const cancelDefer=(handle)=>{if(handle==null)return;globalThis.cancelIdleCallback?.(handle);globalThis.cancelAnimationFrame?.(handle);globalThis.clearTimeout?.(handle);};

function questSource(data){
 const objectives=data?.profile?.objectives||[],combat=data?.profile?.questCombat||[];
 if(objectives===questListCache.objectives&&combat===questListCache.combat)return questListCache;
 const conditions=new Map();for(const c of combat){const key=c.parentId||c.id;if(!conditions.has(key)||c.available)conditions.set(key,c);}
 const categoryCounts=new Map();for(const q of objectives)categoryCounts.set(q.category,(categoryCounts.get(q.category)||0)+1);
 questListCache={source:data?.profile?.snapshotRevision||data?.profile?.syncedAt||null,objectives,combat,conditions,rewardHistory:recentQuestRewards(data),list:[],categoryCounts};
 return questListCache;
}

function questCard(q,c,rewardHistory,box){
 const card=el('article');card.className='questcard';const main=el('div');main.className='questcard-main';const title=el('h4',q.name);const icon=c?.base?iconForText(latest.profile.roster?.find(u=>u.definition===c.base)?.name||''):null;if(icon)title.prepend(icon);main.append(title,el('p',q.description),el('strong',`${q.current} / ${q.target} · ${q.claimed?'Claimed':q.passGated?'Episode Pass gated · skipped':q.ready?'Ready to claim':c?.available?'Eligible combat objective':q.claimBlocked||c?.reason||'Requires further progress'}`));
 const bar=el('progress');bar.max=Math.max(1,q.target);bar.value=q.current;bar.setAttribute('aria-label',q.description||q.name);main.append(bar);for(const t of q.tasks||[])if(t.target>0)main.append(el('p',`${t.description}: ${t.current} / ${t.target}`));
 for(const lock of q.shardRequirements||[])main.append(el('p',`Requires ${lock.quantity} ${lock.base} shards collected`));card.append(main);
 const rewards=(Array.isArray(q.rewards)?q.rewards:q.reward?[q.reward]:rewardHistory.get(q.id)||[]).filter(Boolean);if(rewards.length){const aside=el('aside');aside.className='quest-reward';aside.setAttribute('aria-label','Quest rewards');for(const reward of rewards){const name=reward.name||reward.title||reward.id||reward.type||'Reward';const item=el('span');const rewardIcon=iconForText(name,reward.icon||reward.iconId);if(rewardIcon)item.append(rewardIcon);item.append(el('span',`${name}${reward.quantity>1?` × ${Number(reward.quantity).toLocaleString('en-GB')}`:''}`));aside.append(item);}card.append(aside);}
 if(!q.claimed&&!q.passGated){const b=el('button',q.ready?'Claim reward':box.querySelector('#questrepeat').checked?'Complete until done':'Run one battle');b.className='questcard-action';b.disabled=latest.busy||(!q.ready&&!c?.available);b.title=c?.reason||(!q.ready&&!c?'This objective has no dedicated completion action yet':'');b.onclick=()=>q.ready?send('/api/action/quests.run'):send('/api/action/quests.combat',{...energyRefillSettings(),questId:c.id,maxBattles:box.querySelector('#questrepeat').checked?100:1,crystalLimit:Number(box.querySelector('#questcrystals').value)});card.append(b);}
 return card;
}

export function showQuests(open=true){

 const activities=document.querySelector('#activities');activities.dataset.questView=open?'quests':'overview';

 for(const child of activities.children)child.hidden=open?child.id!=='questscontrols':child.id==='questscontrols';

 document.querySelector('[data-quest-tab]')?.setAttribute('aria-pressed',String(open));

 document.querySelector(open?'#questscontrols':'#smartcontrols')?.scrollIntoView({block:'start'});

}

export function renderQuests(data,request){

 latest=data;send=request;let box=document.querySelector('#questscontrols');

 if(!box){box=el('section');box.id='questscontrols';box.className='activitycard';box.hidden=true;

 box.innerHTML=`<div class="questtoolbar"><h3>Quests</h3><button id="questscomplete" title="Run available quest battles first, then only the preparation options selected below, and claim completed rewards.">Complete all</button><button type="button" id="questsrefresh">Refresh</button><button id="questsback">Back</button></div>
 <div class="questoptions" aria-label="Quest preparation options">
 <label title="Apply quest-related training, promotions, gear and mod upgrades using owned materials. Spending is capped by the upgrade credit limit."><input id="questupgrades" type="checkbox"> Apply owned-resource upgrades</label>
 <label title="Spend energy to farm missing quest materials. Leave off to preserve energy for quest battles."><input id="questfarming" type="checkbox"> Farm missing materials</label>
 <label title="Buy required materials from shipments and convert eligible gear in the scavenger. The crystal limit still applies."><input id="questresources" type="checkbox"> Buy materials / scavenger</label>
 </div>
 <label class="questrepeat" title="Repeat supported combat objectives while the server confirms progress, up to 100 battles per quest."><input id="questrepeat" type="checkbox" checked> Repeat combat objectives until complete</label>
 <p id="questsummary"></p><p id="questsstatus" role="status" aria-live="polite"></p>
 <details class="helperdrawer"><summary>Spending limits</summary><label title="Maximum crystals per account for this quest run.">Crystal limit <input id="questcrystals" type="number" min="0" max="100000" value="0"></label><label title="Maximum credits for selected quest purchases, crafting and upgrades, for each account.">Credit limit <input id="questcredits" type="number" min="0" max="1000000000000" value="1000000"></label></details>
 <details id="questlistdrawer" class="helperdrawer"><summary>Browse quests</summary><button id="questsclaim">Claim completed rewards</button><nav id="questcategories" role="tablist" aria-label="Quest types"></nav><nav id="questfilters" aria-label="Quest filters"></nav><label>Search quests <input id="questsearch" type="search" placeholder="Moroff, ability, achievement…"></label><p id="questcount"></p><div id="questrows"></div><button id="questmore">Show 20 more</button></details><details class="helperdrawer"><summary>Completion log and rewards</summary><div id="questslog"></div></details>`;

 addEnergyRefillSettings(box.querySelector('#questcrystals').closest('label'),'quest');
 try{box.querySelector('#questupgrades').checked=localStorage.getItem('swgohAutoUpgrades')==='true';}catch{}
 try{box.querySelector('#questrepeat').checked=localStorage.getItem('swgohRepeatQuestCombat')!=='false';}catch{}
 box.querySelector('#questrepeat').onchange=e=>{try{localStorage.setItem('swgohRepeatQuestCombat',String(e.target.checked));}catch{}rows();};

 document.querySelector('#activities').append(box);

 box.querySelector('#questsrefresh').onclick=()=>send('/api/refresh');
 box.querySelector('#questsback').onclick=()=>showQuests(false);

 box.querySelector('#questscomplete').onclick=()=>send('/api/action/quests.complete',{...energyRefillSettings(),crystalLimit:Number(box.querySelector('#questcrystals').value),creditLimit:budgetValue(box.querySelector('#questcredits')),dailyCreditLimit:budgetValue('#smartdailycredits'),shipCreditLimit:budgetValue('#shipcredits'),shopLimits:shopBudgetValues(),autoUpgrades:box.querySelector('#questupgrades').checked,autoFarming:box.querySelector('#questfarming').checked,autoResources:box.querySelector('#questresources').checked,prioritizeQuests:true,repeatCombat:box.querySelector('#questrepeat').checked,maxPasses:3});

 box.querySelector('#questsclaim').onclick=()=>send('/api/action/quests.run');

 for(const [id,label] of [['pending','Not claimed'],['claimed','Claimed'],['ready','Ready to claim'],['combat','Special combat'],['all','All']]){const b=el('button',label);b.dataset.filter=id;b.onclick=()=>{filter=id;visible=20;rows();};box.querySelector('#questfilters').append(b);}

 box.querySelector('#questlistdrawer').ontoggle=()=>{if(!box.querySelector('#questlistdrawer').open){rowRender.token+=1;cancelDefer(rowRender.handle);rowRender.handle=null;rowRender.pending=false;return;}rows();};box.querySelector('#questmore').onclick=()=>{visible+=20;rows();};

 box.querySelector('#questsearch').oninput=e=>{query=e.target.value;visible=20;rows();};

 }

 bindCreditBudget(box.querySelector('#questcredits'),1);
 for(const b of box.querySelectorAll('#questscomplete,#questsclaim,#questsrefresh'))b.disabled=data.busy;

 const objectives=data.profile.objectives||[];box.querySelector('#questsummary').textContent=data.allAccounts?`Shared quest settings · ${data.savedAccounts?.length||0} saved accounts`:`${objectives.filter(q=>!q.claimed&&!q.passGated).length} unfinished · ${objectives.filter(q=>q.ready).length} ready to claim`;

 const result=data.actionResults?.['quests.complete'];box.querySelector('#questsstatus').textContent=data.busy?'An account action is running…':result?`${result.running?'Completing…':result.cancelled?'Stopped':result.error||result.reconciliationNeeded?'Stopped for review':result.completedWithErrors?'Quest scan finished with warnings':result.complete&&result.remaining?.length===0?'All active quests complete':result.remaining?.length?`${result.remaining.length} quests remaining`:'Quest completion unverified'} · ${result.crystalsSpent||0} crystals · ${result.creditsSpent||0} credits${result.error?' · '+result.error:result.reason?' · '+result.reason:''}`:'Completes supported quests and claims available rewards.';

 const log=box.querySelector('#questslog');log.replaceChildren();

 const add=(r,parent)=>{const rewardLine=reward=>{const line=el('p');line.className='reward-log-row';const icon=iconForText(reward.name||reward.id||'',reward.icon||reward.iconId);if(icon)line.append(icon);line.append(el('span',`${reward.name||reward.id||'Reward'} × ${Number(reward.quantity||0).toLocaleString('en-GB')}`));return line;};const rows=r?.results||[];for(const row of rows){parent.append(el('p',`${row.activity||row.name||row.title}: ${row.status}${row.reason?' · '+row.reason:''}${row.before!==undefined?` · ${row.before} → ${row.current}`:''}`));for(const reward of row.rewards||[])parent.append(rewardLine(reward));}if(!rows.some(row=>row.rewards?.length))for(const reward of r?.rewards||[])parent.append(rewardLine(reward));};

 add(result,log);for(const [label,r] of Object.entries(result?.details||{})){log.append(el('h4',label));add(r,log);}add(data.actionResults?.['quests.combat'],log);
 const battleCheck=data.actionResults?.['quests.inspectBattleInputs'];
 if(battleCheck){
  log.append(el('h4','Cached battle simulation check'));
  const passives=battleCheck.openingPassives?.status||'not checked',leader=battleCheck.openingLeader?.status||'not checked';
  log.append(el('p',`Opening uniques: ${passives} · opening leader: ${leader} · full battle simulation: ${battleCheck.combatExecutionReady?'ready':'still guarded'}`));
  if(battleCheck.openingLeader?.ability&&battleCheck.openingLeader?.status==='simulated')log.append(el('p',`Applied native start-of-encounter leader buffs from ${battleCheck.openingLeader.ability}.`));
  for(const blocker of battleCheck.initializationBlockers||[])log.append(el('p',blocker));
  if(battleCheck.openingLeader?.reason)log.append(el('p',battleCheck.openingLeader.reason));
 }
 rows();renderJourneyCoverage(data,request);

}

function rows(){
 const box=document.querySelector('#questscontrols');if(!box||!latest)return;
 const source=questSource(latest),objectives=source.objectives,conditions=source.conditions;
 const labels={daily:'Daily quests',episode:'Episode quests',character:'Character quests',journey:'Journey quests','journey-guide':'Journey Guide','galactic-legends':'Galactic Legends',achievements:'Achievements',quests:'Quests',feats:'Feats',returning:'Returning player'};
 const tabs=box.querySelector('#questcategories');
 const availableTabs=[['all','All types'],...Object.entries(labels).filter(([id])=>source.categoryCounts.has(id))];
 const tabKey=availableTabs.map(([id])=>`${id}:${source.categoryCounts.get(id)||0}`).join('|');
 if(tabs.dataset.key!==tabKey){
  tabs.replaceChildren();for(const [id,label] of availableTabs){const b=el('button',label);b.setAttribute('role','tab');b.dataset.category=id;b.onclick=()=>{category=id;visible=20;rows();};tabs.append(b);}tabs.dataset.key=tabKey;
 }
 const search=query.trim().toLowerCase();
 const listKey=`${source.source||''}|${filter}|${category}|${search}`;
 if(questListCache.listKey!==listKey){
  source.list=objectives.filter(q=>(category==='all'||q.category===category)&&(filter==='all'||filter==='combat'&&conditions.has(q.id)||filter==='ready'&&q.ready||filter==='claimed'&&q.claimed||filter==='pending'&&!q.claimed)&&`${q.name} ${q.description}`.toLowerCase().includes(search));
  source.listKey=listKey;
 }
 const list=source.list;
 box.querySelector('#questcount').textContent=`${list.length} quests · ${list.filter(q=>q.ready).length} ready to claim · loaded ${Math.min(visible,list.length)} of ${list.length}`;
 for(const b of box.querySelectorAll('[data-filter]'))b.setAttribute('aria-pressed',String(b.dataset.filter===filter));
 for(const b of box.querySelectorAll('[data-category]')){const count=b.dataset.category==='all'?objectives.length:source.categoryCounts.get(b.dataset.category)||0;b.setAttribute('aria-selected',String(b.dataset.category===category));b.title=`${count} tracked objectives`;}
 const drawer=box.querySelector('#questlistdrawer'),target=box.querySelector('#questrows'),count=Math.min(visible,list.length),renderKey=`${listKey}|${count}|${source.objectives.length}`;
 box.querySelector('#questmore').hidden=list.length<=visible;
 if(!drawer.open)return;
 if(rowRender.key===renderKey&&rowRender.target===target)return;
 rowRender.key=renderKey;rowRender.target=target;rowRender.token+=1;rowRender.pending=true;rowRender.count=count;cancelDefer(rowRender.handle);rowRender.handle=null;
 const token=rowRender.token;target.replaceChildren();
 if(!list.length){target.append(el('p','No quests match this filter.'));rowRender.pending=false;return;}
 let index=0;const appendBatch=()=>{
  if(token!==rowRender.token)return;
  const frag=document.createDocumentFragment(),end=Math.min(index+20,count);for(;index<end;index++)frag.append(questCard(list[index],conditions.get(list[index].id),source.rewardHistory,box));target.append(frag);
  if(index<count)rowRender.handle=defer(appendBatch);else{rowRender.handle=null;rowRender.pending=false;}
 };
 rowRender.handle=defer(appendBatch);
}

