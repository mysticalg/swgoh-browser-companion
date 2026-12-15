import test from 'node:test';
import assert from 'node:assert/strict';
import {renderGrandArena} from '../grand-arena-ui.js';
import {activityRequest,scopedAccountData} from '../account-scope.js';

class Element {
 constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.text='';this.disabled=false;}
 set textContent(value){this.text=String(value);this.children=[];}
 get textContent(){return this.text+this.children.map(n=>n.textContent).join(' ');}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.text='';this.children=[...nodes];}
}
function fixture(){return {busy:false,connected:true,accountScopedActions:true,viewAccountCode:'129887768',profile:{allyCode:'129887768',name:'Brill Adrien'},savedAccounts:[{allyCode:'129887768',name:'Brill Adrien'},{allyCode:'227215368',name:'Shahnit Sleemo'}],actionResults:{}};}
function withView(data,check){
 const previous=globalThis.document,activities=new Element('section');activities.id='activities';const calls=[];
 const find=(node,id)=>node.id===id?node:node.children.map(n=>find(n,id)).find(Boolean);
 globalThis.document={createElement:tag=>new Element(tag),querySelector:selector=>find(activities,selector.slice(1))||null};
 const render=value=>{renderGrandArena(value,(...args)=>calls.push(args));return find(activities,'grandarenacontrols');};
 try{check(render(data),calls,render);}finally{if(previous===undefined)delete globalThis.document;else globalThis.document=previous;}
}
const button=(box,start)=>box.children.find(n=>n.tagName==='BUTTON'&&n.textContent.startsWith(start));
const smartReport=stage=>({'smart.run':{running:false,details:{'Grand Arena setup and attack quests':stage}}});

test('automatic and optional manual actions bind the rendered selected account before dispatch',()=>{
 const data=fixture();data.actionResults['grandArena.attack-status']={baselineAvailable:true};
 withView(data,(box,calls)=>{
  assert.match(box.textContent,/Actions run only for Brill Adrien/);
  for(const name of ['Run current phase','Check phase','Verify played'])button(box,name).onclick();
  assert.deepEqual(calls,[
   ['/api/accounts/action',{allyCode:'129887768',path:'/api/action/grandArena.auto',payload:{}},false],
   ['/api/accounts/action',{allyCode:'129887768',path:'/api/action/grandArena.attack-status',payload:{}},false],
   ['/api/accounts/action',{allyCode:'129887768',path:'/api/action/grandArena.attack-status',payload:{verify:true}},false]
  ]);
  for(const [path,payload] of calls)assert.deepEqual(activityRequest(path,payload,true,true,'227215368'),{path,payload});
 });
});

test('explicit all-alts action stays aggregate and never displays a foreground account report',()=>{
 const data=fixture();data.allAccounts=true;data.actionResults['grandArena.auto']={results:[{activity:'Foreign account secret',status:'progress verified'}]};
 data.foregroundActionResults=data.actionResults;
 withView(data,(box,calls)=>{
  button(box,'Run current phase').onclick();
  assert.deepEqual(calls,[['/api/accounts/run',{path:'/api/action/grandArena.auto',payload:{}},false]]);
  assert.match(box.textContent,/Select an account to review its reports/);
  assert.doesNotMatch(box.textContent,/Foreign account secret|progress verified/);
 });
});

test('busy and unidentified views cannot send automatic or manual actions, including programmatic clicks',()=>{
 for(const data of [{...fixture(),busy:true},{...fixture(),viewAccountCode:'',profile:{}}])withView(data,(box,calls)=>{
  for(const name of ['Run current phase','Check phase']){const control=button(box,name);assert.equal(control.disabled,true);control.onclick();}
  assert.deepEqual(calls,[]);
 });
 const data=fixture();withView(data,(box,calls)=>{data.busy=true;button(box,'Run current phase').onclick();assert.deepEqual(calls,[]);});
});

test('Smart reports phase, deadline, entry count and pending server confirmation without claiming completion',()=>{
 const data=fixture();data.actionResults=smartReport({automaticPhase:'Attack',phaseEvidence:{round:1,joined:true,endsAt:4102444800},battleLimit:1,battles:1,results:[{activity:'Win with Vader',status:'pending final account verification',before:0,current:0,pendingFinalSnapshot:true,method:'client-reported Grand Arena result'}]});
 withView(data,box=>{
  assert.match(box.textContent,/Reported phase: Attack · Round 2 · Joined · ends/);
  assert.match(box.textContent,/1 entry started · limit 1 per run/);
  assert.match(box.textContent,/Win with Vader: pending final account verification · 0 → 0 · final account verification pending · client-reported Grand Arena result/);
  assert.doesNotMatch(box.textContent,/Win with Vader: progress verified|reward claimed|attack completed|reported deadline passed/);
 });
});

test('verified quest progress and final Smart reward grant receipts appear with their actual confirmation',()=>{
 const data=fixture();data.actionResults=smartReport({automaticPhase:'Attack',battles:1,results:[{activity:'Win with Vader',status:'progress verified',before:0,current:1,savedAfter:{current:1,target:1,claimed:false},method:'client-reported Grand Arena result'}]});
 data.actionResults['smart.run'].grandArenaRewardPickup={results:[{questId:'vader',status:'claimed',confirmation:'ready in final account snapshot; native inventory grant receipt',rewards:[{name:'Credits',quantity:1200}]}]};
 withView(data,box=>{
  assert.match(box.textContent,/Win with Vader: progress verified · 0 → 1/);
  assert.match(box.textContent,/Reward vader: claimed · ready in final account snapshot; native inventory grant receipt/);
  assert.match(box.textContent,/Credits × 1,200/);
 });
});

test('blocked, missing and expired outcomes remain explicit and never become a generic success',()=>{
 const data=fixture();data.actionResults['grandArena.auto']={automaticPhase:'Attack',phaseEvidence:{endsAt:1},battles:0,results:[{activity:'Quest attack',status:'waiting',reason:'No available locked-roster squad'}],error:'Previous entry needs reconciliation'};
 withView(data,(box,calls,render)=>{
  assert.match(box.textContent,/reported deadline passed/);
  assert.match(box.textContent,/0 entries started/);
  assert.match(box.textContent,/Quest attack: waiting · No available locked-roster squad/);
  assert.match(box.textContent,/Needs attention: Previous entry needs reconciliation/);
  data.actionResults['grandArena.auto']={automaticPhase:'Attack',phaseEvidence:null,results:[]};
  const missing=render(data).textContent;
  assert.match(missing,/deadline not returned/);
  assert.match(missing,/Entry count not returned/);
  assert.match(missing,/No verified attack or quest outcome was returned/);
  assert.doesNotMatch(missing,/Invalid Date|NaN|completed|progress verified/);
 });
});

test('direct and Smart reports are source-labelled rather than ordered using invented timestamps',()=>{
 const data=fixture();data.actionResults={...smartReport({automaticPhase:'Attack',battles:1,results:[{activity:'Smart quest',status:'no quest progress'}]}),'grandArena.auto':{battles:0,results:[{activity:'Direct phase',status:'waiting'}]}};
 withView(data,box=>{
  assert.match(box.textContent,/Last direct helper report/);
  assert.match(box.textContent,/Last Smart Complete Grand Arena report/);
  assert.match(box.textContent,/Smart quest: no quest progress/);
  assert.match(box.textContent,/Direct phase: waiting/);
 });
});

test('changing account clears old reports and a mismatched foreground profile cannot leak them',()=>{
 const raw=fixture();raw.actionResults['grandArena.auto']={results:[{activity:'Brill-only quest',status:'progress verified'}]};
 withView(raw,(box,calls,render)=>{
  assert.match(box.textContent,/Brill-only quest/);
  const selected=scopedAccountData(raw,{code:'227215368'});
  assert.doesNotMatch(render(selected).textContent,/Brill-only quest|progress verified/);
  assert.doesNotMatch(render({...raw,viewAccountCode:'227215368'}).textContent,/Brill-only quest|progress verified/);
 });
});

test('manual verification remains available and renders only returned quest and reward changes',()=>{
 const data=fixture();data.actionResults['grandArena.attack-status']={baselineAvailable:true,matches:[{phase:'Attack',round:0,joined:true,endsAt:4102444800}],verification:{status:'unverified',reason:'No changed native battle result',questDeltas:[{questId:'quest',before:{current:0},current:{current:0},newlyClaimed:false}]}};
 withView(data,box=>{
  assert.ok(button(box,'Verify played'));
  assert.match(box.textContent,/unverified: No changed native battle result/);
  assert.match(box.textContent,/quest: 0 → 0/);
  assert.doesNotMatch(box.textContent,/reward claimed/);
 });
});

test('inspecting the connected account still displays its foreground Smart and Grand Arena reports',()=>{
 const raw=fixture();raw.actionResults={...smartReport({automaticPhase:'Attack',battles:1,results:[{activity:'Prestigious quest',status:'progress verified',before:7,current:8}]}),'grandArena.auto':{automaticPhase:'Attack',battles:1,results:[{activity:'Connected participation',status:'participation verified'}]}};
 raw.actionResults['smart.run'].grandArenaRewardPickup={results:[{questId:'prestigious',status:'claimed',confirmation:'native inventory grant receipt',rewards:[{name:'Credits',quantity:25}]}]};
 const inspected=scopedAccountData(raw,{code:'129887768',cached:{allyCode:'129887768',name:'Brill Adrien'}});
 withView(inspected,box=>{
  assert.match(box.textContent,/Last Smart Complete Grand Arena report · Connected account/);
  assert.match(box.textContent,/Last direct helper report · Connected account/);
  assert.match(box.textContent,/Prestigious quest: progress verified · 7 → 8/);
  assert.match(box.textContent,/Connected participation: participation verified/);
  assert.match(box.textContent,/Reward prestigious: claimed · native inventory grant receipt/);
 });
});

test('matching foreground and selected-account actions remain separate histories without choosing a newer result',()=>{
 const raw=fixture();raw.actionResults['grandArena.auto']={battles:1,results:[{activity:'Foreground quest',status:'progress verified'}]};
 raw.accountRuns={'129887768':{path:'/api/action/grandArena.auto',updatedAt:999,accounts:[{allyCode:'129887768',result:{battles:0,results:[{activity:'Selected job',status:'waiting'}]}}]}};
 const inspected=scopedAccountData(raw,{code:'129887768',cached:{allyCode:'129887768'}});
 withView(inspected,box=>{
  assert.match(box.textContent,/Last direct helper report · Selected account/);
  assert.match(box.textContent,/Last direct helper report · Connected account/);
  assert.match(box.textContent,/Selected job: waiting/);
  assert.match(box.textContent,/Foreground quest: progress verified/);
  assert.equal(box.children.filter(node=>node.tagName==='H4'&&node.textContent.startsWith('Last direct helper report')).length,2);
 });
});

test('the active fast path does not display the same foreground object or its reward receipt twice',()=>{
 const raw=fixture();raw.actionResults['grandArena.auto']={battles:1,results:[{activity:'Only one report',status:'progress verified'}],rewardClaims:{results:[{questId:'one',status:'claimed',rewards:[{name:'Unique reward',quantity:1}]}]}};
 const view=scopedAccountData(raw,{code:'129887768'});
 assert.equal(view.foregroundActionResults,view.actionResults);
 withView(view,box=>{
  assert.equal(box.children.filter(node=>node.tagName==='H4'&&node.textContent.startsWith('Last direct helper report')).length,1);
  assert.equal(box.children.filter(node=>node.textContent.startsWith('Reward one: claimed')).length,1);
  assert.equal(box.children.filter(node=>node.textContent.startsWith('Unique reward ×')).length,1);
 });
});
