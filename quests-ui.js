import {addEnergyRefillSettings,energyRefillSettings} from './energy-refill-ui.js';
import {iconForText} from './game-icons.js';
import {renderJourneyCoverage} from './journey-ui.js';

const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};

let latest,send,filter='pending',query='',category='all',visible=20;
function recentQuestRewards(data){const map=new Map();const visit=value=>{if(!value||typeof value!=='object')return;if(Array.isArray(value)){for(const row of value)visit(row);return;}if(value.questId&&value.rewards?.length)map.set(value.questId,value.rewards);for(const child of Object.values(value))visit(child);};visit(data.actionResults);return map;}

export function showQuests(open=true){

 const activities=document.querySelector('#activities');activities.dataset.questView=open?'quests':'overview';

 for(const child of activities.children)child.hidden=open?child.id!=='questscontrols':child.id==='questscontrols';

 document.querySelector('[data-quest-tab]')?.setAttribute('aria-pressed',String(open));

 document.querySelector(open?'#questscontrols':'#smartcontrols')?.scrollIntoView({block:'start'});

}

export function renderQuests(data,request){

 latest=data;send=request;let box=document.querySelector('#questscontrols');

 if(!box){box=el('section');box.id='questscontrols';box.className='activitycard';box.hidden=true;

 box.innerHTML=`<div class="questtoolbar"><h3>Quests</h3><button id="questscomplete" title="Run available quest battles first, then only the preparation options selected below, and claim completed rewards.">Complete all</button><button id="questsback">Back</button></div>
 <div class="questoptions" aria-label="Quest preparation options">
 <label title="Apply quest-related training, promotions, gear and mod upgrades using owned materials. Spending is capped by the upgrade credit limit."><input id="questupgrades" type="checkbox"> Apply owned-resource upgrades</label>
 <label title="Spend energy to farm missing quest materials. Leave off to preserve energy for quest battles."><input id="questfarming" type="checkbox"> Farm missing materials</label>
 <label title="Buy required materials from shipments and convert eligible gear in the scavenger. The crystal limit still applies."><input id="questresources" type="checkbox"> Buy materials / scavenger</label>
 </div>
 <label class="questrepeat" title="Repeat supported combat objectives while the server confirms progress, up to 100 battles per quest."><input id="questrepeat" type="checkbox" checked> Repeat combat objectives until complete</label>
 <p id="questsummary"></p><p id="questsstatus" role="status" aria-live="polite"></p>
 <details class="helperdrawer"><summary>Spending limits</summary><label title="Maximum crystals across this quest run, shared across all alts when selected.">Crystal limit <input id="questcrystals" type="number" min="0" max="100000" value="0"></label><label title="Maximum credits for selected quest purchases, crafting and upgrades, for each account.">Credit limit <input id="questcredits" type="number" min="0" max="1000000000000" value="1000000"></label></details>
 <details id="questlistdrawer" class="helperdrawer"><summary>Browse quests</summary><button id="questsclaim">Claim completed rewards</button><nav id="questcategories" role="tablist" aria-label="Quest types"></nav><nav id="questfilters" aria-label="Quest filters"></nav><label>Search quests <input id="questsearch" type="search" placeholder="Moroff, ability, achievement…"></label><p id="questcount"></p><div id="questrows"></div><button id="questmore">Show 20 more</button></details><details class="helperdrawer"><summary>Completion log and rewards</summary><div id="questslog"></div></details>`;

 addEnergyRefillSettings(box.querySelector('#questcrystals').closest('label'),'quest');
 try{box.querySelector('#questupgrades').checked=localStorage.getItem('swgohAutoUpgrades')==='true';}catch{}
 try{box.querySelector('#questrepeat').checked=localStorage.getItem('swgohRepeatQuestCombat')!=='false';}catch{}
 box.querySelector('#questrepeat').onchange=e=>{try{localStorage.setItem('swgohRepeatQuestCombat',String(e.target.checked));}catch{}rows();};

 document.querySelector('#activities').append(box);

 box.querySelector('#questsback').onclick=()=>showQuests(false);

 box.querySelector('#questscomplete').onclick=()=>send('/api/action/quests.complete',{...energyRefillSettings(),crystalLimit:Number(box.querySelector('#questcrystals').value),creditLimit:Number(box.querySelector('#questcredits').value),autoUpgrades:box.querySelector('#questupgrades').checked,autoFarming:box.querySelector('#questfarming').checked,autoResources:box.querySelector('#questresources').checked,prioritizeQuests:true,repeatCombat:box.querySelector('#questrepeat').checked,maxPasses:3});

 box.querySelector('#questsclaim').onclick=()=>send('/api/action/quests.run');

 for(const [id,label] of [['pending','Not claimed'],['claimed','Claimed'],['ready','Ready to claim'],['combat','Special combat'],['all','All']]){const b=el('button',label);b.dataset.filter=id;b.onclick=()=>{filter=id;visible=20;rows();};box.querySelector('#questfilters').append(b);}

 box.querySelector('#questlistdrawer').ontoggle=()=>rows();box.querySelector('#questmore').onclick=()=>{visible+=20;rows();};

 box.querySelector('#questsearch').oninput=e=>{query=e.target.value;visible=20;rows();};

 }

 for(const b of box.querySelectorAll('#questscomplete,#questsclaim'))b.disabled=data.busy;

 const objectives=data.profile.objectives||[];box.querySelector('#questsummary').textContent=data.allAccounts?`Shared quest settings · ${data.savedAccounts?.length||0} saved accounts`:`${objectives.filter(q=>!q.claimed&&!q.passGated).length} unfinished · ${objectives.filter(q=>q.ready).length} ready to claim`;

 const result=data.actionResults?.['quests.complete'];box.querySelector('#questsstatus').textContent=data.busy?'An account action is running…':result?`${result.running?'Completing…':result.error?'Stopped for review':'Quest run finished'} · ${result.crystalsSpent||0} crystals · ${result.creditsSpent||0} upgrade credits${result.error?' · '+result.error:result.reason?' · '+result.reason:''}`:'Completes supported quests and claims available rewards.';

 const log=box.querySelector('#questslog');log.replaceChildren();

 const add=(r,parent)=>{const rewardLine=reward=>{const line=el('p');line.className='reward-log-row';const icon=iconForText(reward.name||reward.id||'',reward.icon||reward.iconId);if(icon)line.append(icon);line.append(el('span',`${reward.name||reward.id||'Reward'} × ${Number(reward.quantity||0).toLocaleString('en-GB')}`));return line;};const rows=r?.results||[];for(const row of rows){parent.append(el('p',`${row.activity||row.name||row.title}: ${row.status}${row.reason?' · '+row.reason:''}${row.before!==undefined?` · ${row.before} → ${row.current}`:''}`));for(const reward of row.rewards||[])parent.append(rewardLine(reward));}if(!rows.some(row=>row.rewards?.length))for(const reward of r?.rewards||[])parent.append(rewardLine(reward));};

 add(result,log);for(const [label,r] of Object.entries(result?.details||{})){log.append(el('h4',label));add(r,log);}add(data.actionResults?.['quests.combat'],log);rows();renderJourneyCoverage(data,request);

}

function rows(){

 const box=document.querySelector('#questscontrols');if(!box)return;

 const conditions=new Map();for(const c of latest.profile.questCombat||[]){const key=c.parentId||c.id;if(!conditions.has(key)||c.available)conditions.set(key,c);}const rewardHistory=recentQuestRewards(latest);

 const labels={daily:'Daily quests',episode:'Episode quests',character:'Character quests',journey:'Journey quests','journey-guide':'Journey Guide','galactic-legends':'Galactic Legends',achievements:'Achievements',quests:'Quests',feats:'Feats',returning:'Returning player'};const tabs=box.querySelector('#questcategories');tabs.replaceChildren();for(const [id,label] of [['all','All types'],...Object.entries(labels).filter(([id])=>(latest.profile.objectives||[]).some(q=>q.category===id))]){const b=el('button',label);b.setAttribute('role','tab');b.dataset.category=id;b.onclick=()=>{category=id;visible=20;rows();};tabs.append(b);}

 const list=(latest.profile.objectives||[]).filter(q=>(category==='all'||q.category===category)&&(filter==='all'||filter==='combat'&&conditions.has(q.id)||filter==='ready'&&q.ready||filter==='claimed'&&q.claimed||filter==='pending'&&!q.claimed)&&`${q.name} ${q.description}`.toLowerCase().includes(query.toLowerCase()));

 box.querySelector('#questcount').textContent=`${list.length} quests · ${list.filter(q=>q.ready).length} ready to claim`;

 for(const b of box.querySelectorAll('[data-filter]'))b.setAttribute('aria-pressed',String(b.dataset.filter===filter));

 for(const b of box.querySelectorAll('[data-category]')){const count=(latest.profile.objectives||[]).filter(q=>b.dataset.category==='all'||q.category===b.dataset.category).length;b.setAttribute('aria-selected',String(b.dataset.category===category));b.title=`${count} tracked objectives`;}
 const target=box.querySelector('#questrows');target.replaceChildren();box.querySelector('#questmore').hidden=list.length<=visible;if(!box.querySelector('#questlistdrawer').open)return;

 for(const q of list.slice(0,visible)){const c=conditions.get(q.id),card=el('article');card.className='questcard';const main=el('div');main.className='questcard-main';const title=el('h4',q.name);const icon=c?.base?iconForText(latest.profile.roster?.find(u=>u.definition===c.base)?.name||''):null;if(icon)title.prepend(icon);main.append(title,el('p',q.description),el('strong',`${q.current} / ${q.target} · ${q.claimed?'Claimed':q.passGated?'Episode Pass gated · skipped':q.ready?'Ready to claim':c?.available?'Eligible combat objective':q.claimBlocked||c?.reason||'Requires further progress'}`));

 const bar=el('progress');bar.max=Math.max(1,q.target);bar.value=q.current;bar.setAttribute('aria-label',q.description||q.name);main.append(bar);for(const t of q.tasks||[])if(t.target>0)main.append(el('p',`${t.description}: ${t.current} / ${t.target}`));

 for(const lock of q.shardRequirements||[])main.append(el('p',`Requires ${lock.quantity} ${lock.base} shards collected`));card.append(main);

 const rewards=(Array.isArray(q.rewards)?q.rewards:q.reward?[q.reward]:rewardHistory.get(q.id)||[]).filter(Boolean);if(rewards.length){const aside=el('aside');aside.className='quest-reward';aside.setAttribute('aria-label','Quest rewards');for(const reward of rewards){const name=reward.name||reward.title||reward.id||reward.type||'Reward';const item=el('span');const rewardIcon=iconForText(name,reward.icon||reward.iconId);if(rewardIcon)item.append(rewardIcon);item.append(el('span',`${name}${reward.quantity>1?` × ${Number(reward.quantity).toLocaleString('en-GB')}`:''}`));aside.append(item);}card.append(aside);}

 if(!q.claimed&&!q.passGated){const b=el('button',q.ready?'Claim reward':box.querySelector('#questrepeat').checked?'Complete until done':'Run one battle');b.className='questcard-action';b.disabled=latest.busy||(!q.ready&&!c?.available);b.title=c?.reason||(!q.ready&&!c?'This objective has no dedicated completion action yet':'');b.onclick=()=>q.ready?send('/api/action/quests.run'):send('/api/action/quests.combat',{questId:c.id,maxBattles:box.querySelector('#questrepeat').checked?100:1});card.append(b);}

 target.append(card);}

 if(!list.length)target.append(el('p','No quests match this filter.'));

}

