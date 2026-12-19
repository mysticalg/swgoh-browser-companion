import {refillBudget} from './refill-ui.js';
import {bindCreditBudget,budgetValue} from './credit-budget-ui.js';
import {iconForText} from './game-icons.js';
import {unitBadge} from './game-visuals.js';

const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};

let latest,send,filter='pending',query='',visible=20;

export function showQuests(open=true){

 const activities=document.querySelector('#activities');activities.dataset.questView=open?'quests':'overview';

 for(const child of activities.children)child.hidden=open?child.id!=='questscontrols':child.id==='questscontrols';

 document.querySelector('[data-quest-tab]')?.setAttribute('aria-pressed',String(open));

 document.querySelector(open?'#questscontrols':'#smartcontrols')?.scrollIntoView({block:'start'});

}

export function renderQuests(data,request){

 latest=data;send=request;let box=document.querySelector('#questscontrols');

 if(!box){box=el('section');box.id='questscontrols';box.className='activitycard';box.hidden=true;

 box.innerHTML='<div class="questtoolbar"><h3>Quests</h3><button id="questscomplete">Complete all</button><button id="questsback">Back</button><button id="questsrefresh">Refresh progress after official gameplay</button></div><p id="questsummary"></p><p id="questsstatus" role="status" aria-live="polite"></p><details class="helperdrawer"><summary>Spending and upgrades</summary><label>Crystal limit <input id="questcrystals" type="number" min="0" max="100000" value="0"></label><label>Upgrade credit limit <input id="questcredits" type="number" min="0" max="1000000000000" value="0"></label><label><input id="questupgrades" type="checkbox"> Unlock and upgrade required characters using available resources</label><p>Default: full available ordinary credits; no crystals. Supported battles can use available energy.</p></details><details id="questlistdrawer" class="helperdrawer"><summary>Browse quests</summary><button id="questsclaim">Claim completed rewards</button><nav id="questfilters" aria-label="Quest filters"></nav><label>Search quests <input id="questsearch" type="search" placeholder="Moroff, ability, achievement…"></label><p id="questcount"></p><div id="questrows"></div><button id="questmore">Show 20 more</button></details><details class="helperdrawer"><summary>Completion log and rewards</summary><div id="questslog"></div></details>';

 document.querySelector('#activities').append(box);

 box.querySelector('#questsrefresh').onclick=()=>send('/api/refresh');
 box.querySelector('#questsback').onclick=()=>showQuests(false);

 box.querySelector('#questscomplete').onclick=()=>send('/api/action/quests.complete',{crystalLimit:refillBudget('#questcrystals'),creditLimit:budgetValue('#questcredits'),autoUpgrades:box.querySelector('#questupgrades').checked,maxPasses:3});

 box.querySelector('#questsclaim').onclick=()=>send('/api/action/quests.run');

 for(const [id,label] of [['pending','Unfinished'],['combat','Special combat'],['ready','Ready to claim'],['all','All']]){const b=el('button',label);b.dataset.filter=id;b.onclick=()=>{filter=id;visible=20;rows();};box.querySelector('#questfilters').append(b);}

 box.querySelector('#questlistdrawer').ontoggle=()=>rows();box.querySelector('#questmore').onclick=()=>{visible+=20;rows();};

 box.querySelector('#questsearch').oninput=e=>{query=e.target.value;visible=20;rows();};

 }

 bindCreditBudget(box.querySelector('#questcredits'),1);
 for(const b of box.querySelectorAll('#questscomplete,#questsclaim,#questsrefresh'))b.disabled=data.busy;

 const objectives=data.profile.objectives||[];box.querySelector('#questsummary').textContent=`${objectives.filter(q=>!q.claimed).length} unfinished · ${objectives.filter(q=>q.ready).length} ready to claim`;

 const result=data.actionResults?.['quests.complete'];box.querySelector('#questsstatus').textContent=data.busy?'An account action is running…':result?`${result.running?'Completing…':result.cancelled?'Stopped':result.error?'Stopped for review':result.complete?'All quests complete':'Quests remain incomplete'} · ${result.crystalsSpent||0} crystals · ${result.creditsSpent||0} upgrade credits${result.error?' · '+result.error:result.reason?' · '+result.reason:''}`:'Completes supported quests and claims available rewards.';

 const log=box.querySelector('#questslog');log.replaceChildren();

 const add=(r,parent)=>{for(const row of r?.results||[])parent.append(el('p',`${row.activity||row.name}: ${row.status}${row.reason?' · '+row.reason:''}${row.before!==undefined?` · ${row.before} → ${row.current}`:''}`));for(const reward of r?.rewards||[])parent.append(el('p',`${reward.name} × ${reward.quantity}`));};

 add(result,log);for(const [label,r] of Object.entries(result?.details||{})){log.append(el('h4',label));add(r,log);}add(data.actionResults?.['quests.combat'],log);rows();

}

function rows(){

 const box=document.querySelector('#questscontrols');if(!box)return;

 const conditions=new Map();for(const c of latest.profile.questCombat||[]){const key=c.parentId||c.id;if(!conditions.has(key)||c.available)conditions.set(key,c);}

 const list=(latest.profile.objectives||[]).filter(q=>(filter==='all'||filter==='combat'&&conditions.has(q.id)||filter==='ready'&&q.ready||filter==='pending'&&!q.claimed)&&`${q.name} ${q.description}`.toLowerCase().includes(query.toLowerCase()));

 box.querySelector('#questcount').textContent=`${list.length} quests · ${list.filter(q=>q.ready).length} ready to claim`;

 for(const b of box.querySelectorAll('[data-filter]'))b.setAttribute('aria-pressed',String(b.dataset.filter===filter));

 const target=box.querySelector('#questrows');target.replaceChildren();box.querySelector('#questmore').hidden=list.length<=visible;if(!box.querySelector('#questlistdrawer').open)return;

 for(const q of list.slice(0,visible)){const c=conditions.get(q.id),card=el('article');card.className='questcard';const title=el('h4',q.name);if(c?.base)card.append(unitBadge(c.base,'Required unit or eligible category member'));card.append(title,el('p',q.description),el('strong',`${q.current} / ${q.target} · ${q.claimed?'Claimed':q.ready?'Ready to claim':c?.available?'Eligible combat objective':q.claimBlocked||c?.reason||'Requires further progress'}`));

 const bar=el('progress');bar.max=Math.max(1,q.target);bar.value=q.current;bar.setAttribute('aria-label',q.description||q.name);card.append(bar);for(const t of q.tasks||[])if(t.target>0)card.append(el('p',`${t.description}: ${t.current} / ${t.target}`));

 for(const lock of q.shardRequirements||[])card.append(el('p',`Requires ${lock.quantity} ${lock.base} shards collected`));

 if(!q.claimed){const b=el('button',q.ready?'Claim reward':'Complete');b.disabled=latest.busy||(!q.ready&&!c?.available);b.title=c?.reason||(!q.ready&&!c?'This objective has no dedicated completion action yet':'');b.onclick=()=>q.ready?send('/api/action/quests.run'):send('/api/action/quests.combat',{questId:c.id,maxBattles:100});card.append(b);}

 target.append(card);}

 if(!list.length)target.append(el('p','No quests match this filter.'));

}

