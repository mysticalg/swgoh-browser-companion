import test from 'node:test';
import assert from 'node:assert/strict';
import {createPortraitRewardQueue} from '../portrait-reward-gains.js';
import {groupRewardRows} from '../reward-chip.js';
const a='111222333',b='444555666',accounts=[{allyCode:a,name:'One'},{allyCode:b,name:'Two'}];
const item={category:'Character shards',id:'unitshard_HANSOLO',name:'Han Solo shards',quantity:10};
const log=(id,extra={})=>({id,time:id,level:'success',category:'Rewards',accountName:'One',message:'Quest: claim verified',rewardItems:[item],...extra});
const status=logs=>({savedAccounts:accounts,operationLog:logs});

test('initial retained receipts and inventory baselines never animate; new confirmed gains do',()=>{
 const q=createPortraitRewardQueue({now:()=>10000});q.ingest({...status([log(1)]),profile:{inventoryItems:[item]}});assert.deepEqual(q.take(a),[]);
 q.ingest(status([log(1),log(2)]));assert.equal(q.take(a)[0].quantity,10);q.ingest(status([log(2)]));assert.deepEqual(q.take(a),[]);
});
test('receipts deduplicate across log IDs and reload, while accounts remain separate',()=>{
 const memory=new Map(),storage={getItem:k=>memory.get(k),setItem:(k,v)=>memory.set(k,v)},q=createPortraitRewardQueue({storage,now:()=>10000});q.ingest(status([]));
 const earned={...item,loggedClaims:[{id:'receipt-a',quantity:10}]};q.ingest(status([log(2,{rewardItems:[earned]}),log(3,{rewardItems:[earned]})]));assert.equal(q.take(a)[0].quantity,10);assert.deepEqual(q.take(a),[]);
 q.ingest(status([log(4,{accountName:'Two',rewardItems:[earned]})]));assert.equal(q.take(b)[0].quantity,10);
 const reloaded=createPortraitRewardQueue({storage,now:()=>10000});reloaded.ingest(status([log(4)]));reloaded.ingest(status([log(5,{rewardItems:[earned]})]));assert.deepEqual(reloaded.take(a),[]);
});
test('unverified, preview, resource, spent and ambiguous-account events are excluded',()=>{
 const q=createPortraitRewardQueue({now:()=>10000});q.ingest(status([]));
 q.ingest(status([log(1,{level:'warning'}),log(2,{message:'Reward preview'}),log(3,{rewardItems:[{...item,direction:'spent'}]}),log(4,{rewardItems:[{...item,category:'Currencies'}]}),log(5,{rewardItems:[{...item,quantity:-10}]}),log(6,{accountName:'Missing'})]));assert.deepEqual(q.take(a),[]);
 q.ingest({savedAccounts:[...accounts,{allyCode:'777888999',name:'One'}],operationLog:[log(7)]});assert.deepEqual(q.take(a),[]);
});
test('duplicate receipt proof rows count once; actual repeated drops within one event combine',()=>{
 const q=createPortraitRewardQueue({now:()=>10000});q.ingest(status([]));const proof={...item,loggedClaims:[{id:'receipt',quantity:10}]};
 q.ingest(status([log(1,{rewardItems:[proof,proof]})]));assert.equal(q.take(a)[0].quantity,10);
 q.ingest(status([log(2,{rewardItems:[item,{...item,quantity:5}]})]));assert.equal(q.take(a)[0].quantity,15);
 assert.equal(groupRewardRows([proof,proof])[0].quantity,10);assert.equal(groupRewardRows([item,{...item,quantity:5}])[0].quantity,15);
});
test('queued receipt batches stay readable and stale bursts expire',()=>{
 let now=10000;const q=createPortraitRewardQueue({now:()=>now,lifetime:20000});q.ingest(status([]));q.ingest(status([log(1,{rewardItems:Array.from({length:5},(_,i)=>({...item,id:`gear-${i}`}))})]));assert.equal(q.take(a,3).length,3);assert.equal(q.take(a,3).length,2);
 q.ingest(status([log(2)]));now=40000;assert.deepEqual(q.take(a),[]);
});
