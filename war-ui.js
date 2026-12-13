const nf=new Intl.NumberFormat('en-GB');
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
export function renderWars(data,request){
 const box=document.querySelector('#warlist');box.replaceChildren();const wars=data.profile.wars||[];
 if(!wars.length)box.append(el('p','No Galactic War data was returned.','inboxnote'));
 for(const w of wars){const card=el('div',undefined,'warcard');card.append(el('p',`${w.battlesCompleted} / ${w.battlesTotal} battles · ${w.chestsClaimed} / ${w.chestsTotal} chests claimed · ${nf.format(w.warsCompleted)} wars completed`));
  const buttons=el('div',undefined,'accountactions');for(const [mode,label,enabled] of [['claim',`Claim ${w.claimableChests.length} earned chests`,!!w.claimableChests.length&&!w.invalid],['sim',`Sim ${w.battlesTotal-w.battlesCompleted} remaining battles`,w.simAvailable],['run','Complete remaining battles',w.known&&!w.complete&&!w.invalid&&!w.simAvailable],['restart','Restart completed war',w.resetAvailable]]){if(mode==='run'&&w.simAvailable)continue;const button=el('button',label);button.dataset.warAction=mode;button.disabled=data.busy||!enabled;button.onclick=()=>request(`/api/action/war.${mode}`,{warId:w.id});buttons.append(button);}card.append(buttons);
  if(w.resetAt)card.append(el('p',`Daily restart available after ${new Date(w.resetAt*1000).toLocaleString('en-GB')}.`,'inboxnote'));
  if(w.invalid)card.append(el('p','The game marked this war unavailable. Refresh its state in the official client.','inboxnote'));
  for(const mode of ['claim','sim','run','restart']){const result=data.actionResults?.[`war.${mode}`];if(!result||result.warId&&result.warId!==w.id)continue;const log=el('div',undefined,'warresult');log.append(el('strong',`${mode==='claim'?'Chest claims':mode==='sim'?'Simulation':mode==='run'?'Battles':'Restart'}${result.running?' · running':''}`));if(result.error)log.append(el('p',result.error));for(const r of result.results||[])log.append(el('p',`${r.activity}: ${r.status}`));for(const r of result.rewards||[])log.append(el('p',`${r.name} × ${nf.format(r.quantity)}${r.bonus?` (+${nf.format(r.bonus)} bonus)`:''}`));card.append(log);}
  box.append(card);
 }
}
