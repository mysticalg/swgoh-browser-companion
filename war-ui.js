import {practiceRows,renderPractice} from './battle-practice-ui.js';
import {viewActivityRequest} from './account-scope.js';
const nf=new Intl.NumberFormat('en-GB');
function el(tag,text,cls){
 const e=document.createElement(tag);
 if(text!==undefined)e.textContent=text;
 if(cls)e.className=cls;
 return e;
}
export function warStatus(w){
 if(w.invalid||!w.known)return 'Refresh this account in the game to check the Galactic War map.';
 if(w.claimableChests.length)return 'Collect the earned chests to advance the map.';
 if(w.complete&&w.resetAvailable)return 'Free restart available. Smart Complete can restart and advance the next map.';
 if(w.complete)return w.simUnlocked?'Map complete. SIM unlocked.':'Map complete. Waiting for the next free restart.';
 if(w.simAvailable)return 'SIM enabled. Smart Complete will simulate the remaining battles and collect rewards.';
 if(w.battlesCompleted===w.battlesTotal)return 'All battles complete. Waiting for chest rewards.';
 const next=w.nextBattle?`Battle ${w.nextBattle}`:'The next battle';
 return `${next} is ready. Smart Complete can advance battles while SIM remains locked.`;
}
export function renderWars(data,request){
 const box=document.querySelector('#warlist'),practice=box.querySelector('.practice-reports')||el('div');box.replaceChildren();const wars=data.profile.wars||[];
 if(!wars.length)box.append(el('p',data.profile.level<40?'Galactic War opens at level 40.':'No open map was returned. Smart Complete will check again on the next run.','inboxnote'));
 for(const w of wars){
  const card=el('div',undefined,'warcard');
  card.append(el('p',`${w.battlesCompleted} / ${w.battlesTotal} battles · ${w.chestsClaimed} / ${w.chestsTotal} chests claimed · ${nf.format(w.warsCompleted)} ${w.warsCompleted===1?'war':'wars'} completed`));
  card.append(el('p',warStatus(w),'warstatus'));
  if(w.resetAt)card.append(el('p',`Daily restart available after ${new Date(w.resetAt*1000).toLocaleString('en-GB')}.`,'inboxnote'));
  const buttons=el('div',undefined,'accountactions');
  const available=w.known&&!w.invalid&&!data.busy&&(data.accountScopedActions||!data.profile.inspectionCached);
  const choices=[
   ['run','Advance Galactic War',w.claimableChests.length||w.simAvailable||w.resetAvailable||w.nextBattle],
   ['claim',`Claim ${w.claimableChests.length} earned chests`,w.claimableChests.length],
   ['sim',`SIM ${w.battlesTotal-w.battlesCompleted} remaining battles`,w.simAvailable],
   ['restart','Restart completed war',w.resetAvailable],
  ];
  for(const [mode,label,enabled] of choices){
   if(mode!=='run'&&!enabled)continue;
   const button=el('button',label);
   button.type='button';button.dataset.warAction=mode;button.disabled=!available||!enabled;
   if(mode==='run')button.title='Advance eligible battles, claim earned chests, use SIM when enabled and at most one free restart.';
   button.onclick=()=>{const scoped=viewActivityRequest(`/api/action/war.${mode}`,{warId:w.id},data);if(scoped)request(scoped.path,scoped.payload,false);};
   buttons.append(button);
  }
  card.append(buttons);
  if(wars.length===1){
   renderPractice(practice,practiceRows(data,'galacticWar'));
   card.append(practice);
  }
  for(const mode of ['claim','sim','run','restart']){
   const result=data.actionResults?.[`war.${mode}`];
   if(!result||result.warId&&result.warId!==w.id)continue;
   const log=el('div',undefined,'warresult');
   log.append(el('strong',`${({claim:'Chest claims',sim:'Simulation',run:'Galactic War',restart:'Restart'})[mode]}${result.running?' · running':''}`));
   if(result.error)log.append(el('p',result.error));
   for(const r of result.results||[])log.append(el('p',[r.activity,r.status,r.reason].filter(Boolean).join(' · ')));
   for(const r of result.rewards||[])log.append(el('p',`${r.name} × ${nf.format(r.quantity)}${r.bonus?` (+${nf.format(r.bonus)})`:''}`));
   card.append(log);
  }
  box.append(card);
 }
}
