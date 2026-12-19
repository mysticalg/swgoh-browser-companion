import test from 'node:test';
import assert from 'node:assert/strict';
import {progressMetrics,statisticsInRange,recordAccountStatistics,statisticsHistory} from '../statistics-ui.js';
import {createStatisticsIdb} from './fixtures/statistics-idb.mjs';

test('progress metrics keep confirmed account values and derive tracked totals',()=>{
 const metrics=progressMetrics({level:42,highestGalacticPower:123456,rosterCount:17,currencies:[{type:1,quantity:900},{type:2,quantity:40},{type:19,quantity:800}],energy:[{type:1,current:90},{type:5,current:30}],objectives:[{tasks:[{current:3},{current:5}]}],wars:[{battlesCompleted:4}],conquest:{completedBattles:6}});
 assert.deepEqual(metrics,{level:42,galacticPower:123456,rosterCount:17,credits:900,crystals:40,shipMaterials:800,energy:120,questProgress:8,battles:10});
});

test('unknown progression fields stay unknown instead of becoming false zeroes',()=>{
 const metrics=progressMetrics({level:1,currencies:[]});
 assert.equal(metrics.galacticPower,null);
 assert.equal(metrics.energy,null);
 assert.equal(metrics.questProgress,null);
 assert.equal(metrics.battles,null);
});

test('time ranges retain recent samples and all history has no cutoff',()=>{
 const now=1800000000000,rows=[{t:now-40*86400000},{t:now-8*86400000},{t:now-2*86400000},{t:now-60000}];
 assert.deepEqual(statisticsInRange(rows,'24h',now),rows.slice(-1));
 assert.deepEqual(statisticsInRange(rows,'7d',now),rows.slice(-2));
 assert.deepEqual(statisticsInRange(rows,'30d',now),rows.slice(-3));
 assert.deepEqual(statisticsInRange(rows,'all',now),rows);
});

test('single-account view records all cached alts without erasing detailed metrics',()=>{
 const values=new Map();let writes=0;
 globalThis.localStorage={getItem:key=>values.get(key),setItem:(key,value)=>{writes++;values.set(key,value);}};
 try{
  recordAccountStatistics({profile:{allyCode:'111-222-333',name:'One',level:41,objectives:[{tasks:[{current:7}]}]},accountBalances:{accounts:[{allyCode:'444555666',name:'Two',level:35}]}});
  assert.equal(statisticsHistory('111222333')[0].metrics.questProgress,7);
  assert.equal(statisticsHistory('444555666')[0].metrics.level,35);
  assert.equal(writes,1);
  recordAccountStatistics({accountBalances:{accounts:[{allyCode:'111222333',name:'One',level:42},{allyCode:'444555666',name:'Two',level:35}]}});
  assert.equal(statisticsHistory('111222333').at(-1).metrics.questProgress,7);
  assert.equal(statisticsHistory('111222333').at(-1).metrics.level,42);
  assert.equal(writes,2);
  recordAccountStatistics({accountBalances:{accounts:[{allyCode:'444555666',name:'Two',level:35}]}});
  assert.equal(writes,2);
 }finally{delete globalThis.localStorage;}
});

test('UI chart reads use hydrated memory and durable reducers without reparsing or rewriting legacy caches',async()=>{
 const fixture=createStatisticsIdb(),before={storage:globalThis.localStorage,idb:globalThis.indexedDB};let legacyReads=0,writes=0;
 globalThis.indexedDB=fixture.indexedDB;
 globalThis.localStorage={getItem(key){if(key==='swgoh-progress-history-v1'||key==='swgoh-confirmed-telemetry-v1')legacyReads++;return null;},setItem(){writes++;},removeItem(){}};
 try{
  recordAccountStatistics({profile:{allyCode:'111222333',name:'One',snapshotRevision:'r1',syncedAt:1800000000,currencies:[{type:1,quantity:100}]}});
  assert.equal(statisticsHistory('111222333').at(-1).metrics.credits,100);await fixture.controls.flush();
  recordAccountStatistics({profile:{allyCode:'111222333',name:'One',snapshotRevision:'r2',syncedAt:1800000001,currencies:[{type:1,quantity:150}]}});await fixture.controls.flush();
  assert.equal(fixture.controls.inspect('progress').value.accounts['111222333'].totals.creditsGained,50);
  for(let i=0;i<30;i++)assert.equal(statisticsHistory('111222333').at(-1).metrics.credits,150);
  assert.equal(legacyReads,2);assert.equal(writes,0);
 }finally{
  if(before.storage===undefined)delete globalThis.localStorage;else globalThis.localStorage=before.storage;
  if(before.idb===undefined)delete globalThis.indexedDB;else globalThis.indexedDB=before.idb;
  statisticsHistory();
 }
});
