import test from 'node:test';
import assert from 'node:assert/strict';
import {applyTelemetryPage,emptyTelemetryStore} from '../statistics-telemetry.js';
import {progressMetrics} from '../statistics-ui.js';
const code='111222333',time=1800000000;
const snapshot=(sequence,revision,quantity)=>({sequence,eventId:'s'+sequence,allyCode:code,occurredAt:time+sequence,kind:'snapshot',source:'confirmed-snapshot',profile:{allyCode:code,name:'One',snapshotRevision:revision,currencies:[{type:1,quantity:100+quantity}],inventoryItems:[{id:'a',category:'Gear',quantity}]}});
test('helper history replay reconciles causal receipts, deduplicates pages and labels retention gaps',()=>{
 const store=emptyTelemetryStore(),events=[snapshot(1,'r1',10),snapshot(2,'r2',20),{sequence:3,eventId:'grant-a',allyCode:code,occurredAt:time+3,kind:'item-grant',source:'verified-receipt',receiptId:'receipt-a',verifiedRevision:'r2',items:[{id:'a',category:'Gear',quantity:10}]}];
 assert.equal(applyTelemetryPage(store,{version:1,events,retentionGap:true},progressMetrics),true);assert.equal(store.rows.at(-1).metrics.itemsGained,10);assert.equal(store.rows.at(-1).metrics.creditsGained,10);assert.equal(store.retentionGap,true);assert.equal(store.telemetryCursor,3);
 const restored=JSON.parse(JSON.stringify(store));assert.equal(applyTelemetryPage(restored,{version:1,events},progressMetrics),false);assert.equal(restored.rows.at(-1).metrics.itemsGained,10);
});
test('receipt-only confirmed history can start without inventing an inventory balance',()=>{
 const store=emptyTelemetryStore();applyTelemetryPage(store,{version:1,events:[{sequence:1,eventId:'grant-b',allyCode:code,occurredAt:time,kind:'item-grant',source:'verified-receipt',receiptId:'receipt-b',items:[{id:'unknown',category:'Materials',quantity:4}]}]},progressMetrics);assert.equal(store.rows.at(-1).metrics.itemsGained,4);assert.equal(store.rows.at(-1).metrics.creditsGained,null);
});
