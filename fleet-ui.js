import {practiceRows,renderPractice} from './battle-practice-ui.js';
import {bindCreditBudget,budgetValue,shopBudgetValues} from './credit-budget-ui.js';
import {unitBadge} from './game-visuals.js';
const el=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e;};
export function renderFleet(data,request){
 let box=document.querySelector('#shipcontrols');if(!box){box=document.createElement('section');box.id='shipcontrols';box.className='activitycard';box.innerHTML='<h3>Ships and Era battles</h3><p id="fleetstatus"></p><p id="fleetnext" class="inboxnote"></p><div id="fleetpractice" hidden></div><details id="fleetready" class="helperdrawer"><summary></summary><p></p></details><button id="fleetcomplete">Manage ships and blueprints</button><button id="eraarena">Complete free Era Arena battles</button><p id="erastatus"></p><button id="coliseumcomplete">Play Coliseum free battles</button><label><input id="coliseumupgrades" type="checkbox" checked> Upgrade the Coliseum squad with owned Era materials</label><p id="coliseumstatus"></p><button id="marqueecomplete">Complete eligible Marquee tiers</button><details class="helperdrawer"><summary>Fleet spending and collection</summary><label>Ship building materials upgrade limit <input id="shipcredits" type="number" min="0" max="1000000000000" value="0"></label><p>Blueprint purchases share Shop currency limits. Ship training and unlocks use the separate limit above. Smart Complete checks each pilot and blueprint count. It clears unlocked Fleet missions to three stars, then uses remaining fleet energy and SIM tickets on cleared nodes without buying refills.</p><div id="fleetcollection"></div></details>';document.querySelector('#activities').append(box);}
 bindCreditBudget(box.querySelector('#shipcredits'),19);
 box.querySelector('#eraarena').onclick=()=>request('/api/action/era-arena.run',{maxBattles:5});const era=data.profile.eraArena;box.querySelector('#erastatus').textContent=era?`Era Arena · rank ${era.rank||'unranked'} · ${era.counterKnown?'':'up to '}${era.remaining} free attempts · ${era.rewardReady?'daily reward ready':'no daily reward to claim'}`:'Era Arena status unavailable';box.querySelector('#fleetcomplete').onclick=()=>request('/api/action/fleet.run',{shipCreditLimit:budgetValue(box.querySelector('#shipcredits')),shopLimits:shopBudgetValues()});box.querySelector('#coliseumcomplete').onclick=()=>request('/api/action/coliseum.run',{properCombat:true,maxBattles:15,autoUpgrades:box.querySelector('#coliseumupgrades').checked});box.querySelector('#marqueecomplete').onclick=()=>request('/api/action/marquee.run');
 const col=data.profile.coliseum;box.querySelector('#coliseumstatus').textContent=col?.boss?`Coliseum · ${col.boss} · tier ${col.tier} · ${col.remaining} / ${col.maxAttempts} free attempts remaining · ${col.participatedToday?'entered today':'no saved entry today'}${col.reason?' · '+col.reason:''}. ${col.properCombatEligible?'Plays free battles and checks the saved result and leaderboard at the end.':col.properCombatReason||'No supported free battle is available.'}`:'Coliseum status unavailable';box.querySelector('#coliseumupgrades').disabled=data.busy;
 for(const b of box.querySelectorAll('button'))b.disabled=data.busy;
 box.querySelector('#coliseumcomplete').disabled=data.busy||!col?.properCombatEligible;
 const ships=data.profile.fleet||[],fleet=data.profile.fleetProgress;
 const eligible=fleet?.ready??(data.profile.unlocks?.units||[]).filter(u=>u.type===2).map(u=>u.name);
 const summary=[`${ships.filter(s=>s.owned).length} ships owned`,`${eligible.length} ready to activate`];
 if(fleet)summary.push(`${fleet.energy} fleet energy`,fleet.cleared?`${fleet.available} of ${fleet.cleared} cleared nodes available`:'No nodes cleared for SIM');
 box.querySelector('#fleetstatus').textContent=summary.join(' · ');
 const next=box.querySelector('#fleetnext');
 next.textContent=fleet?.reason||'Smart Complete clears unlocked Fleet missions to three stars before using leftover fleet energy on cleared nodes.';
 renderPractice(box.querySelector('#fleetpractice'),practiceRows(data,'ships'));
 const ready=box.querySelector('#fleetready');
 ready.hidden=!eligible.length;
 ready.querySelector('summary').textContent=`Ready to activate (${eligible.length})`;
 ready.querySelector('p').textContent=eligible.join(' · ');
 const list=box.querySelector('#fleetcollection');list.replaceChildren();for(const s of ships.filter(s=>s.owned))list.append(el('p',`${s.name} · ${s.stars}★ · level ${s.level}${s.missingCrew.length?' · missing pilots: '+s.missingCrew.join(', '):''}`));
}
