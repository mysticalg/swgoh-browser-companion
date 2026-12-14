function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;}
export function renderGrandArena(data,request){
 let box=document.querySelector('#grandarenacontrols');
 if(!box){box=el('section');box.id='grandarenacontrols';box.className='activitycard';document.querySelector('#activities').append(box);}
 box.replaceChildren(el('h3','Grand Arena attacks'));
 const check=el('button','Check attack phase');check.disabled=data.busy;check.onclick=()=>request('/api/action/grandArena.attack-status',{});box.append(check);
 const result=data.actionResults?.['grandArena.attack-status'];
 if(!result){box.append(el('p','Check the current opponent, deadline and locked quest roster before playing in the official game.'));return;}
 for(const m of result.matches||[]){
  box.append(el('p',`${m.phase} · Round ${(m.round??0)+1} · ${m.joined?'Joined':'Not joined'} · ends ${new Date(m.endsAt*1000).toLocaleString()}`));
  for(const z of m.targets||[])for(const t of z.remainingSquadRows||[])box.append(el('p',`${t.playerName} · ${t.power.toLocaleString()} power · ${t.successfulDefends||0} successful defenses · ${z.state===2||z.state===3?'Reachable':'Locked'}`));
 }
 for(const q of result.questPlans||[])box.append(el('p',`${q.description}: ${q.current}/${q.target} · ${q.eligibleSquad?'Locked quest squad available':q.reason}`));
 if(result.baselineAvailable){const verify=el('button','Verify played attack and quests');verify.disabled=data.busy;verify.onclick=()=>request('/api/action/grandArena.attack-status',{verify:true});box.append(verify);}
 box.append(el('p',result.verification?`${result.verification.status}${result.verification.outcome?` · ${result.verification.outcome}`:''}: ${result.verification.reason}`:result.reason||result.error||''));
 for(const q of result.verification?.questDeltas||[])box.append(el('p',`${q.questId}: ${q.before.current} → ${q.current.current}${q.newlyClaimed?' · reward claimed':''}`));
}
