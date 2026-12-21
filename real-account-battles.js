import {activityViewScope,viewActivityRequest} from './account-scope.js';

const owners=new WeakMap();
export function outcomeReceipt(data,action){
 const scope=activityViewScope(data);
 if(!scope.valid||scope.all)return null;
 for(const source of [data.actionResults,data.foregroundActionResults]){
  const result=source?.[action];
  if(result && (!result.accountId||String(result.accountId)===scope.code))return result;
 }
 return null;
}

export function missionOutcomeState(data,mission,incomplete=[]){
 const scope=activityViewScope(data);
 if(!scope.valid||scope.all)return {ready:false,reason:'Select one saved account.'};
 if(data.busy)return {ready:false,reason:'Wait for the current account job to finish.'};
 if(!mission)return {ready:false,reason:'Scan and select a mission.'};
 const result=outcomeReceipt(data,'campaigns.run');
 const receipt=result?.results?.find(r=>r.activity===mission.id);
 if(!result?.error && receipt?.serverProgressAfter===7 && receipt.stars===3 && receipt.status==='three stars')
  return {ready:false,verified:true,reason:'Game server confirmed 3/3 stars for this mission.'};
 if(mission.stars===3||mission.progress===7)return {ready:false,reason:'This mission is already saved at three stars.'};
 if(receipt && (receipt.status==='unverified'||receipt.status==='battle-unconfirmed'||receipt.status==='server-declined'))
  return {ready:false,reason:receipt.reason||'The previous mission result was not confirmed. Refresh and reconcile it before another attempt.'};
 if(result?.error)return {ready:false,reason:result.error};
 const entry=incomplete.find(r=>r.id===mission.id);
 if(!entry)return {ready:false,reason:'Scan again to check first-clear eligibility.'};
 if(entry.reason)return {ready:false,reason:entry.reason};
 if(!Number.isInteger(entry.progress)||entry.progress<3||entry.progress>=7)return {ready:false,reason:'The game has not unlocked this mission.'};
 if(!Number.isInteger(entry.cost)||entry.cost<=0||!Number.isInteger(entry.energyType))return {ready:false,reason:'Mission energy cost is not available.'};
 const available=data.profile?.energy?.find(r=>r.type===entry.energyType)?.current;
 if(!Number.isFinite(available)||available<entry.cost)return {ready:false,reason:`Requires ${entry.cost} stored energy. No refill will be purchased.`};
 return {ready:true,reason:`One mission attempt · ${entry.cost} stored energy · no crystal refill.`};
}

export function questOutcomeState(data,id){
 const scope=activityViewScope(data);
 if(!scope.valid||scope.all)return {ready:false,reason:'Select one saved account.'};
 if(data.busy)return {ready:false,reason:'Wait for the current account job to finish.'};
 const row=data.profile?.questCombat?.find(r=>r.id===id);
 if(!row)return {ready:false,reason:'No pending combat quest selected.'};
 if(row.current>=row.target)return {ready:false,reason:'This quest counter is complete.'};
 if(row.kind==='manual-gac')return {ready:false,reason:'Use the Grand Arena controls for this quest.'};
 const report=outcomeReceipt(data,'quests.combat');
 const attempt=report?.results?.findLast(r=>r.questId===id && (r.battleAttempted||r.status?.startsWith('paused after')||r.status==='battle reconciliation required'));
 const failed=attempt && attempt.status!=='progress verified' && attempt.status!=='progress projected';
 if(failed && (!Number.isFinite(attempt.before)||row.current<=attempt.before))return {ready:false,reason:attempt.reason||'The previous battle did not confirm saved quest progress. This attempt is paused.'};
 if(!row.available)return {ready:false,reason:row.reason||'This objective needs additional gameplay support.'};
 return {ready:true,reason:`Saved counter: ${row.current}/${row.target}. ${row.claimReason||'Earned rewards are claimed through the existing quest controls.'}`};
}

export function realBattleRequest(data,kind,id){
 const scope=activityViewScope(data);
 if(!scope.valid||scope.all||data.busy||typeof id!=='string'||!id)return null;
 if(kind==='mission')return viewActivityRequest('/api/action/campaigns.run',{nodeId:id,maxBattles:1,crystalLimit:0},data);
 if(kind==='quest'){
  if(!questOutcomeState(data,id).ready)return null;
  return viewActivityRequest('/api/action/quests.combat',{questId:id,maxBattles:1,crystalLimit:0},data);
 }
 return null;
}

function node(tag,text){const n=document.createElement(tag);if(text!=null)n.textContent=text;return n;}
export function renderRealAccountBattles(host,data,send,{mission,incompleteMissions=[]}={}){
 let owner=owners.get(host);
 if(!owner){
  const root=node('section');root.className='real-account-battles';
  const heading=node('h4','Real account results'),notice=node('p','These actions submit client-reported battle outcomes and then check saved game stars or quest counters. They use your real account and stored resources; they are separate from local practice.');
  const clear=node('button','Clear selected mission on this account');clear.type='button';clear.id='campaignclear';
  const clearState=node('p');clearState.id='campaignclearstatus';clearState.setAttribute('role','status');
  const questLabel=node('label','Combat quest '),quest=node('select');quest.id='realcombatquest';quest.setAttribute('aria-label','Real account combat quest');questLabel.append(quest);
  const questState=node('p');questState.id='realcombatstatus';questState.setAttribute('role','status');
  const run=node('button','Run one real quest battle');run.type='button';run.id='realcombatrun';
  const result=node('p');result.id='realcombatresult';result.setAttribute('role','status');
  root.append(heading,notice,clear,clearState,questLabel,questState,run,result);host.append(root);
  owner={root,clear,clearState,quest,questState,run,result,account:'',selectedQuest:''};owners.set(host,owner);
  clear.onclick=()=>{
   const state=missionOutcomeState(owner.data,owner.mission,owner.incomplete);
   if(!state.ready)return;
   const request=realBattleRequest(owner.data,'mission',owner.mission.id);if(request)owner.send(request.path,request.payload,false);
  };
  run.onclick=()=>{const request=realBattleRequest(owner.data,'quest',quest.value);if(request)owner.send(request.path,request.payload,false);};
  quest.onchange=()=>{owner.selectedQuest=quest.value;draw(owner);};
 }
 owner.data=data;owner.send=send;owner.mission=mission;owner.incomplete=incompleteMissions;
 draw(owner);
}

function draw(owner){
 const {data,mission}=owner,scope=activityViewScope(data),valid=scope.valid&&!scope.all;
 if(owner.account!==scope.code){owner.account=scope.code;owner.selectedQuest='';}
 const state=missionOutcomeState(data,mission,owner.incomplete);owner.clear.disabled=!state.ready;owner.clearState.textContent=state.reason;
 const clearResult=outcomeReceipt(data,'campaigns.run');
 if(clearResult?.error)owner.clearState.textContent=clearResult.error;
 else if(clearResult?.running)owner.clearState.textContent='Mission outcome pending; waiting for saved server stars.';
 const rows=valid?(data.profile?.questCombat||[]).filter(r=>r.current<r.target):[];
 const keys=rows.map(r=>r.id);
 if(!owner.selectedQuest)owner.selectedQuest=rows.find(r=>r.available&&r.kind!=='manual-gac')?.id||rows[0]?.id||'';
 const selected=rows.find(r=>r.id===owner.selectedQuest);
 owner.quest.replaceChildren(...rows.map(row=>{const option=node('option',`${row.description} · ${row.current}/${row.target}`);option.value=row.id;return option;}));
 if(owner.selectedQuest&&!keys.includes(owner.selectedQuest)){const option=node('option','Previous selected quest is no longer pending');option.value=owner.selectedQuest;owner.quest.append(option);}
 owner.quest.value=owner.selectedQuest;
 owner.quest.disabled=!valid||Boolean(data.busy)||!rows.length;
 owner.run.disabled=!realBattleRequest(data,'quest',owner.selectedQuest);
 owner.questState.textContent=questOutcomeState(data,owner.selectedQuest).reason;
 const report=outcomeReceipt(data,'quests.combat'),result=report?.results?.findLast(r=>r.questId===owner.selectedQuest);
 owner.result.textContent=report?.error||'';
 if(report?.running)owner.result.textContent='Quest battle pending; waiting for the saved counter.';
 else if(result && !report?.error){
  if(result.status==='progress verified' && Number.isFinite(result.before) && Number.isFinite(result.current) && result.current>result.before)
   owner.result.textContent=`Game server confirmed quest progress: ${result.before} → ${result.current}.`;
  else owner.result.textContent=result.reason||result.status||'Saved quest progress has not been confirmed.';
 }
}
