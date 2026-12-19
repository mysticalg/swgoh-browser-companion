import test from 'node:test';
import assert from 'node:assert/strict';
import {newStatisticsStore,ingestStatistics,statisticsPlotPoints} from '../statistics-model.js';
import {progressMetrics} from '../statistics-ui.js';
import {accumulateItems,itemIdentity} from '../statistics-items.js';
import {confirmedCombatEvent,accumulateCombat} from '../statistics-combat.js';
const code='111222333',base=1800000000000;
const observation=(extra={},account=code)=>{const profile={allyCode:account,name:account,level:41,currencies:[{type:1,quantity:100},{type:2,quantity:20},{type:19,quantity:5}],energy:[{type:1,current:100},{type:6,current:100}],objectives:[{id:'q',tasks:[{id:'task',current:5}]}],...extra};return {code:account,profile,metrics:progressMetrics(profile)};};
const latest=store=>store.rows.at(-1).metrics;

test('plot sampling preserves original continuity and exact samples within the point bound',()=>{
 const rows=Array.from({length:181},(_,i)=>({t:base+i*600000,metrics:{energy:i}})),plot=statisticsPlotPoints(rows,'energy');
 assert.equal(plot.length,180);assert.equal(new Set(plot.map(point=>point.segment)).size,1);
 assert.ok(plot.some((point,index)=>index&&point.t-plot[index-1].t>900000),'fixture skips an original timestamp');
 for(const point of plot){const original=rows.find(row=>row.t===point.t);assert.equal(point.value,original.metrics.energy);}
 assert.equal(plot[0].t,rows[0].t);assert.equal(plot.at(-1).t,rows.at(-1).t);
});

test('a null metric omitted by sampling still separates its surrounding segments',()=>{
 const rows=Array.from({length:181},(_,i)=>({t:base+i*600000,metrics:{energy:i,credits:i}}));rows[90].metrics.energy=null;
 const energy=statisticsPlotPoints(rows,'energy'),credits=statisticsPlotPoints(rows,'credits');
 assert.equal(energy.length,180);assert.ok(energy.every(point=>point.t!==rows[90].t),'missing metric itself was omitted');
 assert.notEqual(energy.find(point=>point.t===rows[89].t).segment,energy.find(point=>point.t===rows[91].t).segment);
 assert.equal(new Set(credits.map(point=>point.segment)).size,1);
});

test('genuine intervals over fifteen minutes survive sampling and exact fifteen-minute intervals connect',()=>{
 const rows=Array.from({length:181},(_,i)=>({t:base+i*600000+(i>=90?1200000:0),metrics:{energy:i}})),plot=statisticsPlotPoints(rows,'energy');
 assert.equal(plot.length,180);assert.notEqual(plot.find(point=>point.t===rows[89].t).segment,plot.find(point=>point.t===rows[91].t).segment);
 const boundary=statisticsPlotPoints([{t:base,metrics:{energy:1}},{t:base+900000,metrics:{energy:2}},{t:base+1800001,metrics:{energy:3}}],'energy');
 assert.equal(boundary[0].segment,boundary[1].segment);assert.notEqual(boundary[1].segment,boundary[2].segment);
});
test('baselines are not earnings; currency and per-energy gains/spending remain separate',()=>{
 const store=newStatisticsStore();ingestStatistics(store,[observation()],[],base);assert.equal(latest(store).creditsGained,0);assert.equal(latest(store).questProgressGained,0);
 ingestStatistics(store,[observation({currencies:[{type:1,quantity:90},{type:2,quantity:25},{type:19,quantity:15}],energy:[{type:1,current:80},{type:6,current:110}],objectives:[{id:'q',tasks:[{id:'task',current:7}]}]})],[],base+20000);
 assert.equal(latest(store).creditsGained,0);assert.equal(latest(store).crystalsGained,5);assert.equal(latest(store).shipMaterialsGained,10);assert.equal(latest(store).energySpent,20);assert.equal(latest(store).energyGained,10);assert.equal(latest(store).questProgressGained,2);
 ingestStatistics(store,[observation({objectives:[],level:90})],[],base+40000);assert.equal(latest(store).questProgressGained,2);assert.equal(latest(store).level,85);
});
test('confirmed structured balance deltas retain gross flows and reconcile the resulting snapshot once',()=>{
 const store=newStatisticsStore();ingestStatistics(store,[observation()],[],base);
 const log=(id,time,direction,balance,quantity)=>({id,time:(base+time)/1000,accountName:code,message:`Account balance ${direction==='gained'?'increased':'decreased'} · confirmed after refresh`,rewardItems:[{category:'Currencies',id:'1',direction,balance,quantity}]});
 const logs=[log(1,1000,'gained',200,100),log(2,2000,'spent',120,80)],next=observation({currencies:[{type:1,quantity:120}]});ingestStatistics(store,[next],logs,base+3000);assert.equal(latest(store).creditsGained,100);assert.equal(store.accounts[code].totals.creditsSpent,80);
 const restored=JSON.parse(JSON.stringify(store));ingestStatistics(restored,[next],logs,base+4000);assert.equal(latest(restored).creditsGained,100);
});
test('account switching, absent fields and stale snapshots do not reset or mix totals',()=>{
 const store=newStatisticsStore(),other='444555666';ingestStatistics(store,[observation({syncedAt:base/1000}),observation({},other)],[],base);
 ingestStatistics(store,[observation({syncedAt:(base+20000)/1000,currencies:[{type:1,quantity:150}]}),observation({currencies:[{type:1,quantity:700}]},other)],[],base+20000);assert.equal(store.accounts[code].totals.creditsGained,50);assert.equal(store.accounts[other].totals.creditsGained,600);
 ingestStatistics(store,[observation({syncedAt:base/1000,currencies:[{type:1,quantity:1000}]})],[],base+40000);assert.equal(store.rows.findLast(row=>row.code===code).metrics.credits,150);assert.equal(store.rows.findLast(row=>row.code===code).metrics.creditsGained,50);
 const rows=Array.from({length:1000},(_,i)=>({t:base+i*i,metrics:{creditsGained:i}})),plot=statisticsPlotPoints(rows,'creditsGained');assert.equal(plot.length,180);assert.equal(plot.at(-1).t,rows.at(-1).t);
});
const item=(quantity,id='gear-a')=>({category:'Gear',id,quantity});
const claim=(quantity,time=base+1000)=>({time:time/1000,level:'success',message:'Gift: claim verified',rewardItems:[{...item(quantity),loggedClaims:[{id:'receipt-a',quantity}]}]});
test('items exclude starting inventory, reconcile verified receipts, and retain item identities',()=>{
 const ledger={};accumulateItems(ledger,{inventoryItems:[item(100)]},[],base);const result=accumulateItems(ledger,{inventoryItems:[item(110)]},[claim(10)],base+2000);assert.equal(result.itemsGained,10);assert.equal(result.itemCollectionRate,2);
 assert.equal(accumulateItems(ledger,{inventoryItems:[item(110)]},[claim(10)],base+3000).itemsGained,10);
 const restored=JSON.parse(JSON.stringify(ledger));assert.equal(accumulateItems(restored,{inventoryItems:[item(90),item(3,'unknown-id')]},[claim(10)],base+4000).itemsGained,13);const key=itemIdentity(item(3,'unknown-id'));assert.equal(restored.items.metadata[key].name,'Item unknown-id');
 assert.equal(accumulateItems(restored,{},[],base+300001).itemCollectionRate,0);assert.equal(accumulateItems(restored,{},[],base+300002).itemsGained,13);
});
test('late receipts do not duplicate an already observed inventory increase',()=>{
 const ledger={};accumulateItems(ledger,{inventoryItems:[item(10)]},[],base);accumulateItems(ledger,{inventoryItems:[item(20)]},[],base+3000);accumulateItems(ledger,{inventoryItems:[item(20)]},[],base+4000);assert.equal(accumulateItems(ledger,{},[claim(10)],base+5000).itemsGained,10);
});
test('combat accepts only identified confirmed events, rejects malformed values and survives reload',()=>{
 const row={source:'confirmed-battle-result',confirmed:true,eventId:'battle-a',allyCode:code,occurredAt:(base+1000)/1000,metrics:{kills:3,damageDealt:125.5,healing:0}};
 assert.equal(confirmedCombatEvent({...row,confirmed:false}),null);assert.equal(confirmedCombatEvent({...row,metrics:{kills:-1}}),null);assert.equal(confirmedCombatEvent({...row,metrics:{damageDealt:NaN}}),null);
 let ledger={};accumulateCombat(ledger,[],code,base);accumulateCombat(ledger,[row,row],code,base+2000);assert.equal(ledger.combat.totals.kills,3);assert.equal(ledger.combat.totals.damageTaken,undefined);ledger=JSON.parse(JSON.stringify(ledger));accumulateCombat(ledger,[row],code,base+3000);assert.equal(ledger.combat.totals.kills,3);const other={};accumulateCombat(other,[], '444555666',base);accumulateCombat(other,[row],'444555666',base+3000);assert.deepEqual(other.combat.totals,{});
});
