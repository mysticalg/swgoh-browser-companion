import test from 'node:test';
import assert from 'node:assert/strict';
import {createStatisticsCache,STATISTICS_LEGACY_KEYS,STATISTICS_CLEAR_KEY} from '../statistics-cache.js';
import {newStatisticsStore,ingestStatistics} from '../statistics-model.js';
import {emptyTelemetryStore,applyTelemetryPage} from '../statistics-telemetry.js';
import {progressMetrics} from '../statistics-ui.js';
import {createStatisticsIdb} from './fixtures/statistics-idb.mjs';

const code='111222333',other='444555666',at=1800000000000;
function observation(credits=100,quantity=10,account=code,t=at){const profile={allyCode:account,name:account,syncedAt:t/1000,snapshotRevision:String(t),currencies:[{type:1,quantity:credits}],inventoryItems:[{category:'Gear',id:'gear',quantity}]};return {code:account,profile,metrics:progressMetrics(profile)};}
function store(rows=[observation()]){const value=newStatisticsStore();ingestStatistics(value,rows,[],at);return value;}
function storage(initial={}){const values=new Map(Object.entries(initial));return {values,writes:0,quota:false,removeFails:false,getItem:key=>values.get(key)??null,setItem(key,value){this.writes++;if(this.quota)throw new DOMException('Full','QuotaExceededError');values.set(key,value);},removeItem(key){if(this.removeFails)throw Error('Denied');values.delete(key);}};}
function create(idb,local){return createStatisticsCache({indexedDB:idb,storage:local,metricsForProfile:progressMetrics,channel:null,eventTarget:null});}
const snapshot=(sequence,quantity,revision='r'+sequence)=>({sequence,eventId:'s'+sequence,allyCode:code,occurredAt:at/1000+sequence,kind:'snapshot',source:'confirmed-snapshot',profile:{allyCode:code,name:'One',snapshotRevision:revision,currencies:[{type:1,quantity:100}],inventoryItems:[{category:'Gear',id:'gear',quantity}]}});

test('both large legacy caches migrate atomically without writing or clearing their backups',async()=>{
 const fixture=createStatisticsIdb(),progress=store(),telemetry=emptyTelemetryStore();progress.padding='p'.repeat(2100000);telemetry.padding='t'.repeat(2100000);
 const raw={ [STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(progress),[STATISTICS_LEGACY_KEYS.telemetry]:JSON.stringify(telemetry)},local=storage(raw);local.quota=true;
 const cache=create(fixture.indexedDB,local);assert.equal(cache.read('progress').rows.length,1);await cache.ready;
 assert.deepEqual(fixture.controls.inspect('progress').value,progress);assert.deepEqual(fixture.controls.inspect('telemetry').value,telemetry);
 assert.equal(local.writes,0);for(const [key,value] of Object.entries(raw))assert.equal(local.getItem(key),value);
 cache.close();const reopened=create(fixture.indexedDB,local);await reopened.ready;assert.deepEqual(reopened.read('progress'),progress);reopened.close();
});

test('cursor-only telemetry pages persist; duplicate receipts and interleaved clients do not double count',async()=>{
 const fixture=createStatisticsIdb(),local=storage(),a=create(fixture.indexedDB,local),b=create(fixture.indexedDB,local);await Promise.all([a.ready,b.ready]);
 const baseline={version:1,events:[snapshot(1,10)]};a.telemetry(baseline);await a.whenSettled();await b.refresh();
 const repeated={version:1,events:[snapshot(2,10)]};a.telemetry(repeated);await a.whenSettled();assert.equal(fixture.controls.inspect('telemetry').value.telemetryCursor,2);
 const grant={sequence:3,eventId:'g3',allyCode:code,occurredAt:at/1000+3,kind:'item-grant',source:'verified-receipt',receiptId:'receipt3',items:[{category:'Gear',id:'gear',quantity:3}]};
 const page={version:1,events:[grant,snapshot(4,13)]};a.telemetry(page);b.telemetry(page);await Promise.all([a.whenSettled(),b.whenSettled()]);
 const saved=fixture.controls.inspect('telemetry').value;assert.equal(saved.telemetryCursor,4);assert.equal(saved.rows.at(-1).metrics.itemsGained,3);a.close();b.close();
});

test('two browser reducers start from latest durable ledgers, retaining both accounts and gross flows',async()=>{
 const fixture=createStatisticsIdb(),initial=store([observation(),observation(200,10,other)]),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(initial)});
 const a=create(fixture.indexedDB,local),b=create(fixture.indexedDB,local);await Promise.all([a.ready,b.ready]);
 a.observe([observation(150,12,code,at+1000)],[],at+1000);b.observe([observation(180,8,other,at+2000)],[],at+2000);await Promise.all([a.whenSettled(),b.whenSettled()]);
 const saved=fixture.controls.inspect('progress').value;assert.equal(saved.accounts[code].totals.creditsGained,50);assert.equal(saved.accounts[other].totals.creditsSpent,20);assert.equal(saved.rows.findLast(row=>row.code===code).metrics.itemsGained,2);assert.equal(saved.rows.length,4);a.close();b.close();
});

test('late hydration rebases captured observations without changing timestamps or rolling back optimistic memory',async()=>{
 const fixture=createStatisticsIdb(),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(store())});
 const first=create(fixture.indexedDB,local);await first.ready;first.observe([observation(110,11,code,at+1000)],[],at+1000);await first.whenSettled();first.close();
 fixture.controls.pauseHydration();const cache=create(fixture.indexedDB,local);cache.observe([observation(150,15,code,at+2000)],[],at+2000);
 assert.equal(cache.read('progress').rows.at(-1).metrics.credits,150);fixture.controls.resumeHydration();await cache.whenSettled();
 const saved=cache.read('progress');assert.equal(saved.rows.at(-1).metrics.credits,150);assert.equal(saved.accounts[code].totals.creditsGained,50);assert.equal(saved.rows.at(-1).t,at+2000);assert.equal(saved.rows.length,3);cache.close();
});

test('put success followed by transaction abort retains memory and retries exactly once',async()=>{
 const fixture=createStatisticsIdb(),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(store())}),cache=create(fixture.indexedDB,local);await cache.ready;
 fixture.controls.abortAfterNextPut();cache.observe([observation(150,12,code,at+1000)],[],at+1000);await cache.whenSettled();
 assert.equal(cache.read('progress').rows.at(-1).metrics.credits,150);assert.equal(fixture.controls.inspect('progress').value.rows.at(-1).metrics.credits,100);assert.notEqual(cache.status().mode,'durable');
 await cache.retry();assert.equal(fixture.controls.inspect('progress').value.accounts[code].totals.creditsGained,50);cache.close();
});

test('IDB absent keeps bounded memory and working legacy persistence; quota failures retain newest data without repeated writes',async()=>{
 const local=storage(),cache=create(null,local);await cache.ready;cache.observe([observation()],[],at);assert.equal(local.writes,1);cache.close();
 const reopened=create(null,local);await reopened.ready;assert.equal(reopened.read('progress').rows.at(-1).metrics.credits,100);local.quota=true;
 for(let i=1;i<=90;i++)reopened.observe([observation(100+i,10,code,at+i*1000)],[],at+i*1000);
 assert.equal(reopened.read('progress').rows.at(-1).metrics.credits,190);assert.equal(reopened.status().pending,0);assert.equal(local.writes,2);assert.equal(reopened.status().mode,'memory');reopened.close();
});

test('pending capacity freezes this tab without overwriting a newer durable base',async()=>{
 const fixture=createStatisticsIdb(),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(store())});local.quota=true;
 const cache=create(fixture.indexedDB,local);await cache.ready;
 for(let i=1;i<=90;i++)cache.observe([observation(100+i,10,code,at+i*1000)],[],at+i*1000);
 await cache.whenSettled();assert.equal(cache.read('progress').rows.at(-1).metrics.credits,190);assert.equal(cache.status().pending,0);assert.equal(cache.status().frozen,true);assert.equal(fixture.controls.inspect('progress').value.rows.at(-1).metrics.credits,100);cache.close();
});

test('explicit clear tombstone prevents old durable or legacy data returning after an IDB failure',async()=>{
 const fixture=createStatisticsIdb(),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(store())}),cache=create(fixture.indexedDB,local);await cache.ready;
 fixture.controls.abortAfterNextPut();assert.equal(await cache.clear(),true);assert.equal(cache.read('progress').rows.length,0);assert(local.getItem(STATISTICS_CLEAR_KEY));cache.close();
 const reopened=create(fixture.indexedDB,local);await reopened.ready;assert.equal(reopened.read('progress').rows.length,0);assert.equal(fixture.controls.inspect('progress').value.rows.length,0);reopened.close();
});

test('clear revokes pre-clear queued work and retained legacy backups cannot reseed after reopening',async()=>{
 const fixture=createStatisticsIdb(),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(store())}),a=create(fixture.indexedDB,local),b=create(fixture.indexedDB,local);await Promise.all([a.ready,b.ready]);
 fixture.controls.abortAfterNextPut();b.observe([observation(160,10,code,at+1000)],[],at+1000);await b.whenSettled();local.removeFails=true;
 await a.clear();await b.retry();assert.equal(fixture.controls.inspect('progress').value.rows.length,0);a.close();b.close();
 const reopened=create(fixture.indexedDB,local);await reopened.ready;assert.equal(reopened.read('progress').rows.length,0);reopened.close();
});

test('unchanged progress records do not write large values, versionchange closes handles, and inputs are captured',async()=>{
 const fixture=createStatisticsIdb(),local=storage(),cache=create(fixture.indexedDB,local);await cache.ready;
 const value=observation();cache.observe([value],[],at);value.profile.currencies[0].quantity=999;value.metrics.credits=999;await cache.whenSettled();
 assert.equal(fixture.controls.inspect('progress').value.rows.at(-1).metrics.credits,100);const revision=cache.status().revision;
 cache.observe([observation()],[],at+1000);await cache.whenSettled();assert.equal(cache.status().revision,revision);
 fixture.controls.versionChange();assert(fixture.controls.connections.every(connection=>connection.closed));assert.notEqual(cache.status().mode,'durable');cache.close();
});

test('a successful reducer retry acknowledges its own fallback copy before reopening',async()=>{
 const fixture=createStatisticsIdb(),local=storage({[STATISTICS_LEGACY_KEYS.progress]:JSON.stringify(store([observation(),observation(200,10,other)]))});
 const a=create(fixture.indexedDB,local),b=create(fixture.indexedDB,local);await Promise.all([a.ready,b.ready]);
 fixture.controls.abortAfterNextPut();a.observe([observation(150,12,code,at+1000)],[],at+1000);await a.whenSettled();assert(JSON.parse(local.getItem(STATISTICS_LEGACY_KEYS.progress))._statisticsFallback);
 b.observe([observation(180,8,other,at+2000)],[],at+2000);await b.whenSettled();await a.retry();assert.equal(JSON.parse(local.getItem(STATISTICS_LEGACY_KEYS.progress))._statisticsFallback,undefined);a.close();b.close();
 const reopened=create(fixture.indexedDB,local);await reopened.ready;assert.equal(reopened.status().frozen,false);assert.equal(reopened.read('progress').accounts[other].totals.creditsSpent,20);assert.equal(reopened.read('progress').accounts[code].totals.creditsGained,50);reopened.close();
});

test('a second remote clear is not replayed over later fallback observations',async()=>{
 const fixture=createStatisticsIdb(),local=storage(),first=create(fixture.indexedDB,local);await first.ready;await first.clear();first.close();
 const legacy=create(null,local);await legacy.ready;legacy.observe([observation()],[],at);legacy.close();
 const frozen=create(fixture.indexedDB,local),otherCache=create(fixture.indexedDB,local);await Promise.all([frozen.ready,otherCache.ready]);assert.equal(frozen.read('progress').rows.at(-1).metrics.credits,100);
 await otherCache.clear();await frozen.refresh();assert.equal(frozen.read('progress').rows.length,0);frozen.observe([observation(200,10,code,at+1000)],[],at+1000);await frozen.whenSettled();await frozen.refresh();assert.equal(frozen.read('progress').rows.at(-1).metrics.credits,200);assert.equal(frozen.status().frozen,false);frozen.close();otherCache.close();
});

test('blocked and denied opens settle, retain fallback data and do not reopen on each observation',async()=>{
 let opens=0;const blocked={open(){opens++;const request={};queueMicrotask(()=>request.onblocked());return request;}},local=storage();
 const cache=create(blocked,local);await cache.ready;for(let i=0;i<20;i++)cache.observe([observation(100+i,10,code,at+i*1000)],[],at+i*1000);
 await cache.whenSettled();assert.equal(opens,1);assert.equal(cache.status().pending,0);assert.equal(cache.read('progress').rows.at(-1).metrics.credits,119);cache.close();
 const fixture=createStatisticsIdb();fixture.controls.failNextOpen(new DOMException('Denied','SecurityError'));const denied=create(fixture.indexedDB,storage());await denied.ready;denied.observe([observation()],[],at);await denied.whenSettled();assert.equal(denied.status().pending,0);assert.equal(denied.status().frozen,true);denied.close();
});
