import {renderRefillPolicy} from './refill-ui.js';
import {bindCreditBudget,budgetValue,updateCreditBudgets} from './credit-budget-ui.js';
import {renderNativeCombat} from './native-combat-ui.js';
import {renderFleet} from './fleet-ui.js';
import {renderMods} from './mods-ui.js';
import {renderOperationControls} from './operation-controls.js';
const nf=new Intl.NumberFormat('en-GB');

import {renderWars} from './war-ui.js';
import {renderGuild} from './guild-ui.js';
import {renderCommerce} from './commerce-ui.js';
import {renderConquest} from './conquest-ui.js';
import {renderSmart} from './smart-ui.js';
import {renderQuests} from './quests-ui.js';
import {renderTerritories} from './territory-ui.js';
import {renderGrandArena} from './grand-arena-ui.js';
import {renderCampaigns} from './campaign-ui.js';

function node(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}

function rewardSummary(result,id='#allygains'){

 const box=document.querySelector(id),wasOpen=box.querySelector('details')?.open;box.replaceChildren();if(!result)return;

 if(!Array.isArray(result.rewards)){if(result.cards)box.append(node('p','Reward details are available for batches opened after this update.'));return;}

 if(result.rewardReceipts)box.append(node('h4','Rewards gained in this batch'));

 const groups=new Map();for(const r of result.rewards){if(!groups.has(r.category))groups.set(r.category,[]);groups.get(r.category).push(r);}

 for(const [category,rows] of groups){box.append(node('h5',category));const list=node('ul','');for(const r of rows)list.append(node('li',`${r.name} × ${nf.format(r.quantity)}${r.bonus?` (+${nf.format(r.bonus)} bonus)`:''}`));box.append(list);}

 if(result.conversions?.length){const details=node('details','');details.open=wasOpen||false;details.append(node('summary','Duplicate character conversions (included in rewards above)'));const list=node('ul','');for(const c of result.conversions){const output=c.converted.map(i=>`${i.name} × ${nf.format(i.minimum*c.count)}${i.maximum!==i.minimum?`–${nf.format(i.maximum*c.count)}`:''}`).join(', ');list.append(node('li',`${c.source.name} × ${nf.format(c.count*c.source.minimum)} → ${output}`));}details.append(list);box.append(details);}

 if(result.unverifiedCards)box.append(node('p',`${nf.format(result.unverifiedCards)} card purchase(s) returned rewards but still need balance verification.`));

 if(result.unparsedRewardFields?.length)box.append(node('p','The server also returned reward details that are not decoded yet.'));

}

export function renderActivities(data,request){

 renderWars(data,request);
 renderGuild(data,request);
 renderCommerce(data,request);
 renderSmart(data,request);
 renderFleet(data,request);
 renderMods(data,request);
 renderQuests(data,request);
 renderNativeCombat(data,request);
 renderTerritories(data,request);
 renderGrandArena(data,request);
 renderCampaigns(data,request);
 renderConquest(data,request);
 renderOperationControls(data,request);
 renderRefillPolicy(data,request);

 const p=data.profile,box=document.querySelector('#activitylist');box.replaceChildren();

 for(const d of p.dailies||[]){const row=node('div','');row.className='balancerow';row.append(node('span',d.description),node('strong',d.claimed?'Claimed':`${d.current} / ${d.target}`));box.append(row);}

 let dailyCredits=document.querySelector('#dailycredits');if(!dailyCredits){const label=document.createElement('label');label.textContent='Daily shipment credit limit ';dailyCredits=document.createElement('input');dailyCredits.id='dailycredits';dailyCredits.type='number';dailyCredits.min='0';dailyCredits.max='1000000000000';dailyCredits.defaultValue='0';label.append(dailyCredits);document.querySelector('#rundailies').after(label);}bindCreditBudget(dailyCredits,1);updateCreditBudgets(data.profile);
 const run=document.querySelector('#rundailies');run.disabled=data.busy;run.onclick=()=>request('/api/action/dailies.run',{creditLimit:budgetValue('#dailycredits')});

 const log=document.querySelector('#dailyresult');log.replaceChildren();for(const r of data.dailyResult?.results||[])log.append(node('p',`${r.activity}: ${r.status}${r.energy?` · ${r.energy} energy`:''}${r.credits?` · ${nf.format(r.credits)} credits`:''}${r.reason?` · ${r.reason}`:''}`));

 const preview=(data.eventResult?.preview?.checkedAt||0)>(data.eventPreview?.checkedAt||0)?data.eventResult.preview:data.eventPreview;

 const scan=document.querySelector('#eventscan'),runEvents=document.querySelector('#eventrun');scan.disabled=data.busy;scan.onclick=()=>request('/api/events/scan');runEvents.disabled=data.busy;runEvents.textContent='Complete eligible events';runEvents.onclick=()=>request('/api/events/run');

 const eventList=document.querySelector('#eventlist');eventList.replaceChildren();for(const e of preview?.events||[])eventList.append(node('li',`${e.name}: ${(e.reason?`${e.reason}${e.resetAt?` · resets ${new Date(e.resetAt*1000).toLocaleString()}`:''}`:'')||`${e.missionName} · ${e.mode==='win'?'submit win':'simulate'}${e.costs?.length?` · ${e.costs.map(c=>`${c.quantity} energy (type ${c.type})`).join(', ')}`:' · no energy cost'}`}${e.requirements?.length?` · ${e.requirements.map(r=>`${r.tier}: ${r.requirement}`).join('; ')}`:''}`));

 const eventResult=document.querySelector('#eventresult');const unavailableOpen=eventResult.querySelector('details')?.open||false;eventResult.replaceChildren();for(const e of data.eventResult?.results||[])eventResult.append(node('p',`${e.name}${e.mission?` · ${e.mission}`:''}: ${e.status}${e.code?` (server code ${e.code})`:''}${e.reason?` · ${e.reason}`:''}`));if(data.eventResult?.running)eventResult.append(node('p',data.eventResult.phase||'Processing events…'));if(data.eventResult?.unavailable?.length){const details=node('details','');details.open=unavailableOpen;details.append(node('summary','Events that could not run'));for(const e of data.eventResult.unavailable)details.append(node('p',`${e.name}: ${e.reason}`));eventResult.append(details);}rewardSummary(data.eventResult,'#eventgains');

 const unlocks=p.unlocks||{},unlockButton=document.querySelector('#unlockall');unlockButton.disabled=data.busy||!unlocks.count;unlockButton.textContent=`Unlock ${nf.format(unlocks.count||0)} available units`;unlockButton.onclick=()=>request('/api/units/unlock-all');

 document.querySelector('#unlockquote').textContent=unlocks.count?`Total cost: ${(unlocks.costs||[]).map(c=>`${nf.format(c.quantity)} ${c.currency===19?'ship building materials':'credits'}`).join(' + ')||'no credits'}. Uses existing shards and blueprints.`:'No new units can currently be unlocked with your available shards, blueprints and credits.';

 const unlockList=document.querySelector('#unlocklist');unlockList.replaceChildren();for(const u of unlocks.units||[])unlockList.append(node('li',`${u.name} · ${u.type===2?'Ship':'Character'} · ${u.stars}★`));

 const unlockResult=document.querySelector('#unlockresult');unlockResult.replaceChildren();if(data.unlockResult){if(data.unlockResult.error)unlockResult.append(node('p',data.unlockResult.error));for(const u of data.unlockResult.results||[])unlockResult.append(node('p',`${u.name}: ${u.status}`));}

 const q=p.bronzium||{},buy=document.querySelector('#spendally');buy.disabled=data.busy||!q.available;buy.textContent=data.allyResult?.running?'Opening Bronzium cards…':`Open ${nf.format(q.cards||0)} Bronzium cards`;

 document.querySelector('#allyquote').textContent=`${nf.format(q.balance||0)} ally points · 250 per card · ${nf.format(q.remainder||0)} points left after opening.`;

 buy.onclick=()=>request('/api/bronzium/spend-all');const r=data.allyResult;const stop=document.querySelector('#stopally');stop.hidden=!r?.running;stop.onclick=()=>request('/api/bronzium/stop');document.querySelector('#allyresult').textContent=r?`${r.running?'Opening… ':r.cancelled?'Stopped. ':''}${nf.format(r.cards||0)} cards opened · ${nf.format(r.spent||0)} ally points spent${r.error?` · ${r.error}`:''}`:'';rewardSummary(r);

}

