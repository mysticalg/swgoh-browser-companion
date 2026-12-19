import test from 'node:test';
import assert from 'node:assert/strict';
import {accountCode,scopedAccountData,activityRequest,liveControlRequest,viewActivityRequest,activityViewScope} from '../account-scope.js';
const fixture=()=>({connected:true,busy:true,accountScopedActions:true,profile:{name:'First',allyCode:'123456789',roster:[{definition:'FIRST'}],currencies:[{type:2,quantity:999}],objectives:[{id:'first'}],legendGoals:[{id:'goal',name:'Goal',met:8,requirements:[{name:'First only'}]}]},savedAccounts:[{name:'First',allyCode:'123456789'},{name:'Second',allyCode:'987654321'}],actionResults:{'quests.complete':{account:'First'}},accountBalances:{accounts:[{name:'Second',allyCode:'987654321',currencies:[{type:2,quantity:42}],energy:[{type:1,current:80}],roster:[{definition:'SECOND'}]}]}});
test('all-alts summary contains no selected-player balances, roster, quest list or results',()=>{
 const data=fixture(),view=scopedAccountData(data,{all:true});
 assert.equal(view.profile.name,'All saved accounts');assert.deepEqual(view.profile.roster,[]);assert.deepEqual(view.profile.currencies,[]);assert.deepEqual(view.profile.objectives,[]);assert.deepEqual(view.actionResults,{});
 assert.deepEqual(view.profile.legendGoals,[{id:'goal',name:'Goal',requirements:[],note:''}]);assert.equal(data.profile.name,'First');
});
test('all-account job payload has shared settings and no selected-account dependency',()=>{
 const payload={crystalLimit:300,autoUpgrades:true,autoFarming:false};
 assert.deepEqual(activityRequest('/api/action/smart.run',payload,true),{path:'/api/accounts/run',payload:{path:'/api/action/smart.run',payload}});
 assert.deepEqual(activityRequest('/api/action/quests.complete',payload,true).payload.payload,payload);
});
test('selected Smart and quest actions remain bound when the shared dispatcher sees a stale all-alts toggle',()=>{
 const raw=fixture();raw.busy=false;raw.profile.allyCode='227215368';raw.profile.name='Shahnit Sleemo';raw.savedAccounts=[{allyCode:'227215368',name:'Shahnit Sleemo'},{allyCode:'129887768',name:'Brill Adrien'}];
 const view=scopedAccountData(raw,{code:'129887768',cached:{allyCode:'129887768',name:'Brill Adrien'}}),payload={crystalLimit:123,autoFarming:true};
 for(const path of ['/api/action/smart.run','/api/action/quests.complete']){
  const bound=viewActivityRequest(path,payload,view);assert.deepEqual(bound,{path:'/api/accounts/action',payload:{allyCode:'129887768',path,payload}});
  // The generic request dispatcher may still read a checked global All alts
  // control. An already scoped request must never be widened or switched.
  assert.deepEqual(activityRequest(bound.path,bound.payload,true,true,raw.profile.allyCode),bound);
 }
});
test('explicit all-alts Smart summary still starts a group even if an unrelated checkbox is cleared',()=>{
 const payload={crystalLimit:75},view=scopedAccountData(fixture(),{all:true});
 const bound=viewActivityRequest('/api/action/smart.run',payload,view);assert.deepEqual(bound,{path:'/api/accounts/run',payload:{path:'/api/action/smart.run',payload}});
 assert.deepEqual(activityRequest(bound.path,bound.payload,false,true,'987654321'),bound);
});
test('view identity wins over a stale profile and absent identity fails closed instead of using the foreground session',()=>{
 const path='/api/action/smart.run';assert.equal(viewActivityRequest(path,{}, {allAccounts:false,viewAccountCode:'129887768',profile:{allyCode:'227215368'}}).payload.allyCode,'129887768');
 assert.equal(activityViewScope({viewAccountCode:'129887768',profile:{name:'Shahnit Sleemo',allyCode:'227215368'},savedAccounts:[{name:'Brill Adrien',allyCode:'129887768'}]}).name,'Brill Adrien');
 for(const view of [{},{allAccounts:false,profile:{}},{allAccounts:false,viewAccountCode:'invalid',profile:{allyCode:'invalid'}},{viewAccountCode:'',profile:{allyCode:'227215368'}},{viewAccountCode:'invalid',profile:{allyCode:'227215368'}}])assert.equal(viewActivityRequest(path,{},view),null);
 assert.equal(viewActivityRequest(path,{}, {profile:{allyCode:'legacy'}}).payload.allyCode,'legacy');
});
test('single-account jobs and global cancellation are not dispatched across alts',()=>{
 assert.equal(activityRequest('/api/action/smart.run',{},false).path,'/api/action/smart.run');
 assert.equal(activityRequest('/api/cancel',{jobId:'job'},true,false).path,'/api/cancel');
 assert.equal(activityRequest('/api/accounts/switch',{allyCode:'987654321'},true).path,'/api/accounts/switch');
});
test('individual inspection uses that account snapshot and its live balance updates',()=>{
 const data=fixture(),cached={name:'Second',allyCode:'987654321',objectives:[{id:'second'}],inventoryItems:[{id:'second-gear'}],currencies:[{type:2,quantity:50}]};
 const view=scopedAccountData(data,{code:'987654321',cached});
 assert.equal(view.allAccounts,false);assert.equal(view.profile.name,'Second');assert.equal(view.profile.currencies[0].quantity,42);assert.equal(view.profile.roster[0].definition,'SECOND');assert.deepEqual(view.profile.objectives,[{id:'second'}]);assert.deepEqual(view.actionResults,{});assert.equal(view.profile.inspectionCached,true);
});
test('new native guild membership overrides a stale inspected leader role, including an explicit guild leave',()=>{
 const data=fixture(),cached={allyCode:'987654321',guild:'Old guild',guildId:'old',guildMemberLevel:4};
 data.accountBalances.accounts[0]={...data.accountBalances.accounts[0],guild:'New guild',guildId:'new',guildMemberLevel:2};
 const member=scopedAccountData(data,{code:'987654321',cached});assert.equal(member.profile.guildId,'new');assert.equal(member.profile.guildMemberLevel,2);
 data.accountBalances.accounts[0]={...data.accountBalances.accounts[0],guild:'',guildId:'',guildMemberLevel:null};
 const left=scopedAccountData(data,{code:'987654321',cached});assert.equal(left.profile.guildId,'');assert.equal(left.profile.guildMemberLevel,null);
});

test('running Smart daily and roster projections replace an older inspected snapshot and keep pending markers',()=>{
 const data=fixture();data.multiRun={running:true,accounts:[{allyCode:'987654321',balanceSyncedAt:100,roster:[{definition:'SECOND',gear:8}],dailies:[{id:'energy',current:600,target:600}],snapshotRevision:'smart-local:1',snapshotSource:'action-updates',pendingReconciliation:true}]};
 const cached={allyCode:'987654321',roster:[{definition:'SECOND',gear:1}],dailies:[{id:'energy',current:0,target:600}]};
 const projected=scopedAccountData(data,{code:'987654321',cached});
 assert.equal(projected.profile.dailies[0].current,600);assert.equal(projected.profile.roster[0].gear,8);
 assert.equal(projected.profile.pendingReconciliation,true);assert.equal(projected.profile.snapshotSource,'action-updates');
 data.multiRun.accounts[0]={...data.multiRun.accounts[0],pendingReconciliation:false,snapshotSource:'account-snapshot',snapshotRevision:'final:2'};
 const confirmed=scopedAccountData(data,{code:'987654321',cached});
 assert.equal(confirmed.profile.pendingReconciliation,false);assert.equal(confirmed.profile.snapshotRevision,'final:2');
});
test('inspection without a full cache shows only the matching alt summary, not the active profile',()=>{
 const view=scopedAccountData(fixture(),{code:'987654321'});
 assert.equal(view.profile.name,'Second');assert.equal(view.profile.inspectionPartial,true);assert.deepEqual(view.profile.objectives,[]);assert.equal(view.profile.currencies[0].quantity,42);
});
test('individual jobs become actionable through explicit account routing without a foreground switch',()=>{
 const data=fixture();data.busy=false;
 assert.equal(scopedAccountData(data,{code:'987654321'}).busy,false);assert.equal(scopedAccountData(data,{code:'123456789'}).busy,false);
});
test('all-alts summary remains safe without a connected foreground profile',()=>{
 const data=fixture();data.connected=false;data.busy=false;data.profile=null;
 const view=scopedAccountData(data,{all:true});assert.equal(view.profile.name,'All saved accounts');assert.equal(view.busy,false);assert.equal(view.connected,true);assert.equal(view.savedAccounts.length,2);
});
test('legacy saved-account IDs remain selectable until native migration completes',()=>{
 assert.equal(activityRequest('/api/refresh',{},false,true,'legacy').payload.allyCode,'legacy');assert.equal(accountCode('legacy'),'legacy');assert.equal(accountCode('123-456-789'),'123456789');
});

test('two windows bind identical jobs to their own account while all-alts remains independent',()=>{
 const payload={crystalLimit:37,autoFarming:false};
 for(const code of ['123456789','987654321'])assert.deepEqual(activityRequest('/api/action/smart.run',payload,false,true,code),{path:'/api/accounts/action',payload:{allyCode:code,path:'/api/action/smart.run',payload}});
 assert.equal(activityRequest('/api/action/smart.run',payload,true,true,'987654321').path,'/api/accounts/run');
 for(const path of ['/api/session/link','/api/helper/reload','/api/cancel'])assert.equal(activityRequest(path,{},false,true,'987654321').path,path);
});
test('individual results and balances belong to that account and never replace group history',()=>{
 const data=fixture();data.busy=false;data.accountRuns={'987654321':{path:'/api/action/quests.complete',accounts:[{result:{completed:3}}]}};
 const view=scopedAccountData(data,{code:'987654321'});assert.equal(view.actionResults['quests.complete'].completed,3);assert.equal(view.profile.currencies[0].quantity,42);assert.equal(view.busy,false);
 assert.deepEqual(scopedAccountData(data,{code:'123456789'}).actionResults,{'quests.complete':{account:'First'}});
});

test('inspecting the foreground account retains its exact Grand Arena and Smart reports',()=>{
 const data=fixture();data.busy=false;
 data.actionResults={'smart.run':{details:{'Grand Arena setup and attack quests':{battles:1,results:[{status:'progress verified'}]}}},'grandArena.auto':{battles:1},'grandArena.attack-status':{matches:[{phase:'Attack'}]}};
 const cached={allyCode:'123456789',name:'First',objectives:[{id:'cached-quest'}]};
 const inspected=scopedAccountData(data,{code:'123-456-789',cached});
 assert.deepEqual(inspected.actionResults,{});
 assert.equal(inspected.foregroundActionResults,data.actionResults);
 assert.deepEqual(inspected.profile.objectives,cached.objectives);
 assert.deepEqual(scopedAccountData(data,{all:true,cached}).actionResults,{});
 assert.deepEqual(scopedAccountData(data,{all:true,cached}).foregroundActionResults,{});
 assert.deepEqual(scopedAccountData(data,{code:'987654321',cached:{allyCode:'987654321'}}).actionResults,{});
 assert.deepEqual(scopedAccountData(data,{code:'987654321',cached:{allyCode:'987654321'}}).foregroundActionResults,{});
 assert.deepEqual(scopedAccountData({...data,profile:{}}).foregroundActionResults,{});
 assert.deepEqual(scopedAccountData({...data,profile:{allyCode:'123'}}).foregroundActionResults,{});
});

test('a cached foreground inspection cannot replace explicit action reports with old group history',()=>{
 const data=fixture();data.actionResults={'smart.run':{source:'foreground',details:{'Grand Arena setup and attack quests':{battles:1}}}};
 data.multiRun={path:'/api/action/smart.run',accounts:[{allyCode:'123456789',result:{source:'old-group',battles:0}}]};
 const cached={allyCode:'123456789'};
 let inspected=scopedAccountData(data,{code:'123456789',cached});
 assert.equal(inspected.foregroundActionResults,data.actionResults);
 assert.equal(inspected.actionResults['smart.run'].source,'old-group');
 data.multiRun.path='/api/action/grandArena.auto';
 inspected=scopedAccountData(data,{code:'123456789',cached});
 assert.equal(inspected.foregroundActionResults,data.actionResults);
 assert.equal(inspected.actionResults['grandArena.auto'].source,'old-group');
});

test('foreground inspection keeps separate selected-account reports without inventing collision chronology',()=>{
 const data=fixture();data.actionResults={'smart.run':{source:'foreground'}};
 data.accountRuns={'123456789':{path:'/api/action/grandArena.auto',updatedAt:999,accounts:[{allyCode:'123456789',result:{source:'selected-account',battles:1}}]}};
 const inspected=scopedAccountData(data,{code:'123456789',cached:{allyCode:'123456789'}});
 assert.deepEqual(inspected.actionResults,{'grandArena.auto':{source:'selected-account',battles:1}});
 assert.equal(inspected.foregroundActionResults,data.actionResults);
 data.accountRuns['123456789'].path='/api/action/smart.run';
 const collision=scopedAccountData(data,{code:'123456789',cached:{allyCode:'123456789'}});
 assert.equal(collision.actionResults['smart.run'].source,'selected-account');
 assert.equal(collision.foregroundActionResults['smart.run'].source,'foreground');
 assert.equal(scopedAccountData(data,{code:'123456789'}).foregroundActionResults,data.actionResults);
});


test('live controls queue refreshes and single-account refills without starting a second job',()=>{
 const context={supported:true,busy:true,all:true,codes:['123-456-789','987654321'],target:'123456789',requestId:'one'};
 const refresh=liveControlRequest('/api/refresh',{},context);
 assert.deepEqual(refresh.payload.allyCodes,['123456789','987654321']);assert.equal(refresh.payload.kind,'refresh');
 const refill=liveControlRequest('/api/action/energy.refill',{energyType:5,expectedPrice:100},context);
 assert.deepEqual(refill.payload.allyCodes,['123456789']);assert.equal(refill.payload.payload.expectedPrice,100);
 assert.equal(liveControlRequest('/api/action/smart.run',{},context),null);
 assert.equal(liveControlRequest('/api/refresh',{}, {...context,supported:false}),null);
});
