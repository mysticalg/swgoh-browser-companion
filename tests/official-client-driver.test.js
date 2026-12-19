import test from 'node:test';
import assert from 'node:assert/strict';
import {OfficialClientDriver} from '../official-client-driver.mjs';

test('driver requires an observed official ally code before connecting',async()=>{
 const driver=new OfficialClientDriver({});let sent;
 driver.request=async(a,p)=>{sent={a,p};return {connected:true};};
 await assert.rejects(driver.connect(),/ally code/);
 await driver.connect('411-234-815');
 assert.deepEqual(sent,{a:'heartbeat',p:{driver:'codex-sky-v1',observedAllyCode:'411234815'}});
});
test('native driver requires fresh observations and one-use energy tickets',async()=>{
 let clicks=0;const state={window:{id:1},screenshots:[{id:'fresh'}]};const sky={list_apps:async()=>[{id:'process:C:\\Games\\SWGoH.exe',windows:[{id:1,app:'game'}]}],get_window:async w=>w,get_window_state:async()=>state,click:async()=>{clicks++;}};
 const driver=new OfficialClientDriver(sky);await assert.rejects(driver.act({kind:'click',x:1,y:1}),/fresh/);
 await driver.observe();await assert.rejects(driver.act({kind:'click',x:1,y:1,spendsEnergy:true}),/permit/);assert.equal(clicks,0);
 await driver.observe();driver.energyPermit={ticket:'one',consumed:false};await driver.act({kind:'click',x:1,y:1,spendsEnergy:true});assert.equal(clicks,1);
 await assert.rejects(driver.act({kind:'click',x:1,y:1,spendsEnergy:true}),/permit/);assert.equal(clicks,1);
});
test('native driver refuses premium, upgrades, claims and unsafe keys',async()=>{
 const driver=new OfficialClientDriver({});
 for(const decision of [{kind:'click',premium:true},{kind:'click',upgrade:true},{kind:'click',claim:true},{kind:'key',key:'Super+r'}]){
  driver.observation={window:{id:1},screenshots:[{id:'fresh'}]};await assert.rejects(driver.act(decision));
 }
});
