import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mergeEnergyDisplay,energyRefillLabel} from '../energy-display-state.js';
import {scopedAccountData} from '../account-scope.js';
import {accountRenderKeys} from '../account-render-state.js';

test('new compact balances preserve known regeneration details for their own energy type',()=>{
 const old=[{type:1,current:100,regenSeconds:360,fullAt:200},{type:5,regenSeconds:720}];
 assert.deepEqual(mergeEnergyDisplay(old,[{type:1,current:14,maximum:144},{type:7,current:264}]),[{type:1,current:14,regenSeconds:360,fullAt:200,maximum:144},{type:7,current:264}]);
 assert.equal(old[0].current,100);
});

test('selected account retains refill prices and regeneration when compact balance rows arrive',()=>{
 const code='111222333',other='999888777';
 const d=scopedAccountData({accountScopedActions:true,savedAccounts:[{allyCode:code}],profile:{allyCode:other,energy:[{type:7,regenSeconds:999}]},accountBalances:{accounts:[{allyCode:code,energy:[{type:1,current:14,maximum:144}],balanceSyncedAt:200}]}},{code,cached:{allyCode:code,energy:[{type:1,current:10,regenSeconds:360}],energyRefillQuotes:{1:{price:100,purchases:3}}}});
 assert.equal(d.profile.energy[0].regenSeconds,360);assert.equal(d.profile.energy[0].current,14);assert.equal(d.profile.energyRefillQuotes[1].price,100);
 assert.equal(energyRefillLabel(d.profile.energyRefillQuotes,1),'Refill · 100 crystals');
});

test('missing prices are distinguished from a native unavailable offer',()=>{
 assert.equal(energyRefillLabel(undefined,1),'Refresh to load refill price');
 assert.equal(energyRefillLabel({1:null},1),'No refill offer returned');
 assert.equal(energyRefillLabel({5:{price:200}},5),'Refill · 200 crystals');
});

test('a newly loaded refill offer updates the wallet without changing balances or rebuilding quest panels',()=>{
 const d={profile:{allyCode:'111222333',snapshotRevision:'saved:1',energy:[{type:7,current:264,maximum:144}],energyRefillQuotes:{7:null}}};
 const before=accountRenderKeys(d);d.profile.energyRefillQuotes[7]={price:50};const after=accountRenderKeys(d);
 assert.notEqual(before.balances,after.balances);assert.equal(before.panels,after.panels);assert.equal(energyRefillLabel(d.profile.energyRefillQuotes,7),'Refill · 50 crystals');
});
