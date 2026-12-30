import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {newCantinaEventStore,readCantinaEventStore,ingestCantinaActivity,eventTableView,tableForActivity} from '../cantina-event-data.js';

const code='111222333';
const frame=(details,extra={})=>({savedAccounts:[{allyCode:code,name:'Player',alias:'alt@example.test'}],multiRun:{path:'/api/action/smart.run',accounts:[{allyCode:code,name:'Player',ok:true,result:{running:false,error:null,details,...extra}}]}});

test('native station catalogue retains all twelve original props, anchors and localization keys',()=>{
 const data=JSON.parse(fs.readFileSync(new URL('../assets/cantina-event-tables/catalogue.json',import.meta.url)));
 const spec=JSON.parse(fs.readFileSync(new URL('../assets/cantina-modern/scene-spec.json',import.meta.url)));
 const nodes=new Map(spec.nodes.map(node=>[node.id,node]));
 assert.deepEqual(data.stations.map(row=>row.prop),Array.from({length:12},(_,i)=>i+1));
 for(const station of data.stations){
  assert.equal(nodes.get(station.nodeId).parentId,station.pickRootNodeId);
  assert.deepEqual(nodes.get(station.titleMarkerNodeId).worldMatrix.slice(12,15),station.anchorNative);
  assert.ok(station.title&&station.titleKey&&station.features.length);
  for(const identity of [...station.presentationLockedNodeIds,...station.presentationUnlockedNodeIds]){
   assert.ok(nodes.has(identity));let parent=nodes.get(identity);while(parent&&parent.id!==station.nodeId)parent=nodes.get(parent.parentId);assert.equal(parent?.id,station.nodeId);
  }
 }
 assert.equal(data.stations.find(row=>row.prop===7).pickRootNodeId,data.stations.find(row=>row.prop===8).pickRootNodeId);
});

test('actual table routing keeps separate native Arena, Coliseum and Galactic Battles stations',()=>{
 for(const [name,id] of [['Coliseum free battles','7'],['Territory Battles deployment','2'],['Era Arena free attempts','4'],['Grand Arena setup','4'],['Conquest','11'],['Galactic War','11'],['Eligible events','10'],['Marquee event','8'],['Campaign three-star clears','9'],['Shop purchases','5']])assert.equal(tableForActivity(name),id,name);
});

test('terminal account results retain actual scores, player aliases and drill-down rows without duplication',()=>{
 const store=newCantinaEventStore(),status=frame({'Coliseum free battles':{earnedScore:4321,battles:2,results:[{status:'finished',title:'Merrick squad',reason:'Saved score confirmed'}]}});
 assert.equal(ingestCantinaActivity(store,status,1000),true);
 assert.equal(ingestCantinaActivity(store,status,2000),false);
 const data=eventTableView(store,'7');assert.equal(data.records.length,1);assert.equal(data.playedAccounts.length,1);
 assert.equal(data.accounts[0].alias,'alt@example.test');assert.equal(data.accounts[0].activities[0].metrics.find(row=>row.key==='earnedScore').value,4321);
 assert.equal(data.accounts[0].activities[0].rows[0].reason,'Saved score confirmed');
 assert.deepEqual(readCantinaEventStore(JSON.stringify(store)),store);
});

test('plans, quotes, simulations, failed stages and unconfirmed accounts cannot become scored participation',()=>{
 const sources=[
  frame({'Conquest':{quote:{score:9999},results:[{status:'planned',score:8000,results:[{score:7000}]}]}}),
  frame({'Grand Arena simulation':{score:9999,battles:20}}),
  frame({'Coliseum free battles':{error:'Unconfirmed result',score:9999}}),
  frame({'Coliseum free battles':{score:9999}},{reconciliationNeeded:true}),
 ];
 for(const status of sources){const store=newCantinaEventStore();ingestCantinaActivity(store,status,1000);
  assert.ok(store.records.every(row=>row.activities.every(item=>item.metrics.length===0)));
  assert.ok(store.records.every(row=>row.played===false));
 }
});

test('later checks do not erase previously recorded participation and selected-account rows stay owned',()=>{
 const store=newCantinaEventStore();ingestCantinaActivity(store,frame({'Grand Arena setup':{banners:120,battles:1}}),1000);
 ingestCantinaActivity(store,frame({'Grand Arena setup':{results:[{status:'skipped',reason:'Already played'}]}}),2000);
 assert.equal(eventTableView(store,'4').playedAccounts.length,1);
 const status={accountRuns:{[code]:{path:'/api/action/coliseum.run',accounts:[{allyCode:code,name:'Player',ok:true,result:{running:false,earnedScore:55,battles:1}}]}}};
 ingestCantinaActivity(store,status,3000);assert.equal(eventTableView(store,'7').accounts[0].code,code);
});

test('confirmed shipment purchases count as activity while unverified receipts remain excluded',()=>{
 const store=newCantinaEventStore();ingestCantinaActivity(store,frame({'Arena shards and low-balance shipment resources':{results:[{activity:'Ship building materials',status:'purchased'}]}}),1000);
 assert.equal(eventTableView(store,'5').playedAccounts.length,1);
 const pending=newCantinaEventStore();ingestCantinaActivity(pending,frame({'Arena shards and low-balance shipment resources':{results:[{activity:'Ship building materials',status:'unverified'}]}}),1000);
 assert.equal(eventTableView(pending,'5').playedAccounts.length,0);
});

test('a source-confirmed completed battle keeps its score when a later tier blocks the run',()=>{
 const status=frame({'Coliseum free battles':{error:'Next tier is unsupported',results:[{status:'score entry verified',savedAccountConfirmed:true,dailyScore:12345,boss:'DRYAX',tier:5,rawEarnedScore:12345,turns:30,outcome:'defeat'},{status:'blocked',reason:'Next tier is unsupported'}]}});
 status.multiRun.accounts[0].ok=false;status.multiRun.accounts[0].result.reconciliationNeeded=true;
 const store=newCantinaEventStore();ingestCantinaActivity(store,status,1000);
 const row=eventTableView(store,'7').accounts[0];assert.equal(row.status,'Needs attention');assert.equal(row.played,true);
 assert.equal(row.activities[0].metrics.find(item=>item.key==='dailyScore').value,12345);
 assert.ok(row.activities[0].rows.some(row=>row.reason.includes('DRYAX · Tier 5 · defeat · 12,345 points · 30 turns')));
});

test('running, skipped and unidentified accounts are ignored; missing scores are never invented',()=>{
 const status=frame({'Eligible events':{results:[{status:'finished',title:'Three-star clear'}]}}),store=newCantinaEventStore();
 status.multiRun.accounts.push({allyCode:'222333444',ok:true,skipped:true,result:{details:{Coliseum:{score:100}}}});
 status.multiRun.accounts.push({allyCode:'333444555',ok:true,result:{running:true,details:{Coliseum:{score:100}}}});
 status.multiRun.accounts.push({allyCode:'',ok:true,result:{details:{Coliseum:{score:100}}}});
 ingestCantinaActivity(store,status,1000);assert.equal(store.records.length,1);
 assert.deepEqual(store.records[0].activities[0].metrics,[]);
 for(const raw of ['bad','{}',null,{schema:1,records:[{code,tableId:'7',name:'Player',recordedAt:1,activities:[{}]}],seen:[]}])assert.deepEqual(readCantinaEventStore(raw).records,[]);
});

test('history retention stays bounded and distinct newer saved outcomes remain accessible',()=>{
 const store=newCantinaEventStore();for(let i=1;i<=270;i++)ingestCantinaActivity(store,frame({'Coliseum free battles':{earnedScore:i,battles:1}}),i);
 assert.equal(store.records.length,240);assert.equal(eventTableView(store,'7').records[0].activities[0].metrics[0].value,270);
});
