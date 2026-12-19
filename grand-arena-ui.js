import {accountCode,activityViewScope,viewActivityRequest} from './account-scope.js';

function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;}
const rows=value=>Array.isArray(value)?value:[];
const record=value=>value&&typeof value==='object'&&!Array.isArray(value);
const count=value=>Number.isInteger(value)&&value>=0?value:null;
const number=value=>typeof value==='number'&&Number.isFinite(value);

function phaseLine(match={},phase,now){
 const parts=[phase||match.phase||'Phase not returned'];
 if(count(match.round)!==null)parts.push(`Round ${match.round+1}`);
 if(typeof match.joined==='boolean')parts.push(match.joined?'Joined':'Not joined');
 if(number(match.endsAt)&&match.endsAt>0){
  parts.push(`ends ${new Date(match.endsAt*1000).toLocaleString()}`);
  if(match.endsAt*1000<=now)parts.push('reported deadline passed');
 }else parts.push('deadline not returned');
 return parts.join(' · ');
}

function questRow(row){
 const parts=[`${row.activity||row.description||row.questId||'Grand Arena'}: ${row.status||'Outcome not returned'}`];
 if(number(row.before)&&number(row.current))parts.push(`${row.before} → ${row.current}`);
 if(row.pendingFinalSnapshot)parts.push('final account verification pending');
 if(row.method)parts.push(row.method);
 if(row.reason)parts.push(row.reason);
 return parts.join(' · ');
}

function renderClaims(box,claims){
 if(!record(claims))return;
 for(const row of rows(claims.results)){
  box.append(el('p',`Reward ${row.questId||row.activity||row.title||'pickup'}: ${row.status||'Outcome not returned'}${row.confirmation?` · ${row.confirmation}`:''}${row.reason?` · ${row.reason}`:''}`));
  for(const reward of rows(row.rewards))box.append(el('p',`${reward.name||reward.id||'Reward'}${number(reward.quantity)?` × ${reward.quantity.toLocaleString()}`:''}`));
 }
 if(claims.error)box.append(el('p',`Reward pickup needs attention: ${claims.error}`));
}

function renderAutomaticReport(box,label,result,claims,now){
 box.append(el('h4',label));
 if(record(result.phaseEvidence)||result.automaticPhase)box.append(el('p',`Reported phase: ${phaseLine(record(result.phaseEvidence)?result.phaseEvidence:{},result.automaticPhase,now)}`));
 else box.append(el('p','Phase and deadline were not returned in this report.'));
 const entries=count(result.battles),limit=count(result.battleLimit);
 box.append(el('p',`${result.running?'Helper running':'Helper report'} · ${entries===null?'Entry count not returned':`${entries} ${entries===1?'entry':'entries'} started`}${limit===null?'':` · limit ${limit} per run`}`));
 const outcomes=rows(result.results);
 for(const row of outcomes)box.append(el('p',questRow(row)));
 if(!outcomes.length)box.append(el('p',result.running?'Waiting for an attack or setup outcome.':'No verified attack or quest outcome was returned.'));
 if(result.error)box.append(el('p',`Needs attention: ${result.error}`));
 renderClaims(box,result.rewardClaims);
 if(claims!==result.rewardClaims)renderClaims(box,claims);
}

export function renderGrandArena(data,request){
 let box=document.querySelector('#grandarenacontrols');
 if(!box){box=el('section');box.id='grandarenacontrols';box.className='activitycard';document.querySelector('#activities').append(box);}
 const scope=activityViewScope(data),canRun=scope.valid&&!data.busy;
 const submit=(path,payload={})=>{if(!scope.valid||data.busy)return;const scoped=viewActivityRequest(path,payload,data);if(scoped)request(scoped.path,scoped.payload,false);};
 box.replaceChildren(el('h3','Grand Arena'));
 box.append(el('p',scope.all?'Actions run independently for all saved accounts. Select an account to review its reports.':scope.valid?`Actions run only for ${scope.name}.`:'Select a saved account before starting Grand Arena.'));
 const run=el('button',`Run current phase · ${scope.name}`);run.disabled=!canRun;run.onclick=()=>submit('/api/action/grandArena.auto');box.append(run);
 box.append(el('p','Runs eligible enrollment and defenses, or at most one attack entry. Quest entries use client-reported results and saved quest counters confirm progress. When no quest entry runs, the helper can enter and retreat once for participation. Ready rewards are claimed only with confirmation.'));

 // Results are already account-scoped by the account view. Never borrow a
 // foreground account's report for an aggregate or mismatched inspection.
 const matching=!scope.all&&scope.valid&&accountCode(data.profile?.allyCode)===scope.code;
 const results=matching&&record(data.actionResults)?data.actionResults:{};
 const foreground=matching&&record(data.foregroundActionResults)?data.foregroundActionResults:{};
 const sources=[{label:foreground===results?'Connected account':'Selected account',results}];
 if(foreground!==results)sources.push({label:'Connected account',results:foreground});
 const seen=new Set(),checks=[];let reported=false;
 for(const source of sources){
  const automatic=source.results['grandArena.auto'],smart=source.results['smart.run'];
  const stage=record(smart?.details)?smart.details['Grand Arena setup and attack quests']:null;
  if(record(automatic)&&!seen.has(automatic)){
   seen.add(automatic);reported=true;
   renderAutomaticReport(box,`Last direct helper report · ${source.label}`,automatic,null,Date.now());
  }
  if(record(stage)&&!seen.has(stage)){
   seen.add(stage);reported=true;
   renderAutomaticReport(box,`Last Smart Complete Grand Arena report · ${source.label}`,stage,smart.grandArenaRewardPickup,Date.now());
   if(smart.error)box.append(el('p',`Smart Complete stopped: ${smart.error}`));
  }else if(!record(stage)&&smart?.running&&!seen.has(smart)){
   seen.add(smart);box.append(el('p',`${source.label}: Smart Complete is running; Grand Arena has not reported an outcome in this run.`));
  }
  const checked=source.results['grandArena.attack-status'];
  if(record(checked)&&!seen.has(checked)){seen.add(checked);checks.push({label:source.label,result:checked});}
 }
 if(reported)box.append(el('p','Each report belongs to its named action and account source. Check the phase again for a fresh deadline.'));

 const check=el('button','Check phase and official-game attacks');check.disabled=!canRun;check.onclick=()=>submit('/api/action/grandArena.attack-status');box.append(check);
 if(!checks.length){if(matching)box.append(el('p','Check the phase for the current opponent, deadline and locked quest roster. You can also play an attack in the official game and verify it here.'));return;}
 for(const {label,result} of checks){
  box.append(el('h4',`Last phase / official-game check · ${label}`));
  for(const m of rows(result.matches)){
   box.append(el('p',phaseLine(m,null,Date.now())));
   for(const z of rows(m.targets))for(const t of rows(z.remainingSquadRows))box.append(el('p',`${t.playerName||'Opponent squad'} · ${number(t.power)?t.power.toLocaleString():'Unknown'} power · ${count(t.successfulDefends)??0} successful defenses · ${z.state===2||z.state===3?'Reachable':'Locked'}`));
  }
  for(const q of rows(result.questPlans))box.append(el('p',`${q.description}: ${q.current}/${q.target} · ${q.eligibleSquad?'Locked quest squad available':q.reason||'Quest squad unavailable'}`));
  box.append(el('p',result.verification?`${result.verification.status}${result.verification.outcome?` · ${result.verification.outcome}`:''}: ${result.verification.reason||''}`:result.reason||result.error||'No attack verification returned.'));
  for(const q of rows(result.verification?.questDeltas))box.append(el('p',`${q.questId}: ${q.before?.current??'?'} → ${q.current?.current??'?'}${q.newlyClaimed?' · reward claimed':''}`));
 }
 if(checks.some(({result})=>result.baselineAvailable)){const verify=el('button','Verify played attack and quests');verify.disabled=!canRun;verify.onclick=()=>submit('/api/action/grandArena.attack-status',{verify:true});box.append(verify);}
}
