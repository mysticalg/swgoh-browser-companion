// Keep practice separate from earned battle counts, receipts and the SIM buttons.
function el(tag,text,cls){
 const node=document.createElement(tag);
 if(text!==undefined)node.textContent=text;
 if(cls)node.className=cls;
 return node;
}

export function practiceRows(data,step){
 if(data.allAccounts){
  if(step||data.multiRun?.path!=='/api/action/smart.run')return [];
  return (data.multiRun.accounts||[]).flatMap(account=>
   (account.result?.battleSimulations||[]).map(row=>({...row,account:account.name||'Account'})));
 }
 const profile=data.profile||{};
 if(profile.pendingReconciliation)return [];
 const result=data.actionResults?.['smart.run'];
 const rows=profile.inspectionPartial?result?.battleSimulations:profile.battleSimulations??result?.battleSimulations;
 return (rows||[]).filter(row=>(!step||row.step===step)&&
  (row.step!=='galacticWar'||!profile.wars||profile.wars.some(w=>!w.complete&&!w.invalid&&!w.simUnlocked&&w.nextBattle===row.nextBattle)));
}

function score(run){
 const draws=run.draws?` · ${run.draws} drawn`:'';
 return `${run.wins}/${run.trials} practice wins${draws}`;
}

function report(row){
 const details=el('details');
 const summary=el('summary');
 const best=row.comparisons?.[0],mirror=row.mode==='benchmark';
 const name=[row.account,row.label].filter(Boolean).join(' · ');
 summary.append(el('span',name),el('strong',best?score(best)+(mirror?' · vs own lineup':''):'Waiting for data'));
 details.append(summary);
 if(!best){details.append(el('p',row.reason));return details;}
 if(row.projected?.length)details.append(el('p',`Assumes level 1 activation for ${row.projected.join(', ')}.`,'practice-note'));
 if(mirror)details.append(el('p','The mission did not supply enemy stats. Each lineup faced a copy of the default squad.','practice-note'));
 const active=best.lineup.filter(name=>!row.reserves?.includes(name));
 const list=el('dl');
 const add=(label,text)=>{list.append(el('dt',label),el('dd',text));};
 add(row.comparisons.length>1?'Best tested lineup':'Lineup',active.join(' · '));
 if(row.reserves?.length)add('Reinforcements',row.reserves.join(' · '));
 add(mirror?'Practice opponents':'Saved opponents',row.opponents.join(' · '));
 if(best.firstTarget)add('First target',best.firstTarget);
 add('Average fight',`${best.turns} turns · ${best.standing} still standing`);
 for(const other of row.comparisons.slice(1))add('Other lineup',`${score(other)} · ${other.lineup.join(' · ')}`);
 details.append(list);
 const note='Direct attacks, protection, speed and cooldowns are modelled. Team bonuses and complex abilities are omitted.';
 details.append(el('p',note+(best.practiceHits?' Some turns used a basic practice attack.':''),'practice-note'));
 return details;
}

const rendered=new WeakMap();
export function renderPractice(container,rows){
 const signature=JSON.stringify(rows);
 if(rendered.get(container)===signature)return;
 const opened=new Set([...container.querySelectorAll('details[open]')].map(d=>d.querySelector('summary span').textContent));
 rendered.set(container,signature);
 container.classList.add('practice-reports');
 container.hidden=!rows.length;
 container.replaceChildren();
 if(!rows.length)return;
 container.append(el('h4','Local battle sim'),el('p','Practice only. No energy used, rewards earned or map progress.','practice-note'));
 for(const row of rows){
  const card=report(row);
  card.open=opened.has(card.querySelector('summary span').textContent);
  container.append(card);
 }
}
