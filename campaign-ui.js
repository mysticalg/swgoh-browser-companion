import {activityViewScope,viewActivityRequest} from './account-scope.js';
import {renderRealAccountBattles} from './real-account-battles.js';

const savedViews=new Map();
let latest,send,box;
const element=(tag,text)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;return n;};

export function renderCampaigns(data,request){
 latest=data;send=request;
 if(!box?.isConnected){
  box=element('section');box.id='campaigncontrols';box.className='activitycard';
  box.innerHTML='<h3>Campaign missions</h3><p>Browse saved stars and simulate cleared missions using stored energy and SIM tickets.</p><button id="campaignscan">Scan missions</button><label>Campaign <select id="campaignmode"><option value="">All campaigns</option><option value="C01L">Light Side</option><option value="C01D">Dark Side</option><option value="C01H">Cantina</option><option value="C01SP">Fleet</option><option value="C01MB">Mods</option></select></label><label>Difficulty <select id="campaigndifficulty"><option value="">All difficulties</option><option value="4">Normal</option><option value="5">Hard</option></select></label><label>Show <select id="campaignavailability"><option value="">All missions</option><option value="ready">Ready to SIM</option><option value="incomplete">Below three stars</option></select></label><label>Search <input id="campaignsearch" type="search" placeholder="Mission name, stage or ID"></label><p id="campaigncount" role="status"></p><label>Mission <select id="campaignmission"></select></label><p id="campaigndetail"></p><label>SIM count <input id="campaignsims" type="number" min="1" max="20" value="1"></label><button id="campaignsim">Sim selected mission</button><p id="campaignresult" role="status"></p>';
  document.querySelector('#activities').append(box);
  for(const id of ['campaignmode','campaigndifficulty','campaignavailability','campaignmission'])box.querySelector('#'+id).onchange=draw;
  box.querySelector('#campaignsearch').oninput=draw;
  box.querySelector('#campaignsims').oninput=draw;
  box.querySelector('#campaignscan').onclick=()=>dispatch('/api/action/campaigns.scan',{});
  box.querySelector('#campaignsim').onclick=()=>dispatch('/api/action/campaigns.sim',{nodeId:box.querySelector('#campaignmission').value,maxSims:Number(box.querySelector('#campaignsims').value)});
 }
 const scope=activityViewScope(data);
 if(scope.valid&&!scope.all){
  const cache=savedViews.get(scope.code)||{};
  for(const source of [data.foregroundActionResults,data.actionResults])for(const action of ['campaigns.scan','campaigns.sim']){
   const receipt=source?.[action];
   if(receipt?.missions && receipt.accountId===scope.code && Number.isFinite(receipt.checkedAt) && receipt.checkedAt>(cache.result?.checkedAt||0)){cache.missions=receipt.missions;cache.result=receipt;if(receipt.incompleteMissions)cache.incompleteMissions=receipt.incompleteMissions;}
  }
  savedViews.set(scope.code,cache);
 }
 draw();
}

function dispatch(path,payload){
 const scope=activityViewScope(latest);if(!scope.valid||scope.all||latest.busy)return;
 const target=viewActivityRequest(path,payload,latest);if(target)send(target.path,target.payload,false);
}

function draw(){
 if(!box)return;
 const scope=activityViewScope(latest),cache=scope.valid&&!scope.all?savedViews.get(scope.code):null;
 const mode=box.querySelector('#campaignmode').value,difficulty=box.querySelector('#campaigndifficulty').value,availability=box.querySelector('#campaignavailability').value,query=box.querySelector('#campaignsearch').value.trim().toLowerCase();
 const rows=(cache?.missions||[]).filter(r=>(!mode||r.campaign===mode)&&(!difficulty||r.difficulty===Number(difficulty))&&(!availability||(availability==='ready'?r.simReady:r.stars<3))&&`${r.name} ${r.id} ${r.mode}`.toLowerCase().includes(query));
 const select=box.querySelector('#campaignmission'),previous=select.value;
 const key=JSON.stringify(rows.map(r=>[r.id,r.stars,r.simReady]));
 if(select.dataset.rows!==key){select.replaceChildren(...rows.map(r=>{const option=element('option',`${r.mode} · ${r.name} · ${r.stars}/3 stars · ${r.id}`);option.value=r.id;return option;}));select.dataset.rows=key;if(rows.some(r=>r.id===previous))select.value=previous;}
 const row=rows.find(r=>r.id===select.value),valid=scope.valid&&!scope.all;
 box.querySelector('#campaignscan').disabled=!valid||latest.busy;
 box.querySelector('#campaigncount').textContent=!valid?'Select one saved account to browse its missions.':!cache?.missions?'Scan to load this account’s mission progress.':`${rows.length} missions match · ${rows.filter(r=>r.simReady).length} ready to SIM`;
 box.querySelector('#campaigndetail').textContent=row?(row.simReady?`${row.cost} stored energy per SIM. Uses SIM tickets; no crystal refills.`:row.reason||'Mission is unavailable.'):'No mission selected.';
 const count=Number(box.querySelector('#campaignsims').value);
 box.querySelector('#campaignsim').disabled=!valid||latest.busy||!row?.simReady||!Number.isInteger(count)||count<1||count>20;
 const result=cache?.result;
 box.querySelector('#campaignresult').textContent=!valid?'':latest.actionResults?.['campaigns.sim']?.error||((result?.accountId===scope.code&&result.sims!=null)?`${result.sims} SIMs verified · ${result.spent||0} crystals spent. ${result.reason||''}`:'');
 renderRealAccountBattles(box,latest,send,{mission:row,incompleteMissions:cache?.incompleteMissions||[]});
}
