import test from 'node:test';
import assert from 'node:assert/strict';
import {cantinaResourceModel,CANTINA_RESOURCES} from '../cantina-resource-hud.js';
const one='111222333',two='444555666',savedAccounts=[{allyCode:one},{allyCode:two}];
const profile=(allyCode,extra={})=>({allyCode,syncedAt:1800000000,currencies:[{type:2,quantity:50},{type:15,quantity:200}],energy:[{type:3,current:100,maximum:119},{type:5,current:40,maximum:100}],...extra});
const resource=(model,key)=>model.resources.find(row=>row.key===key);
test('all alts ignore selected account and sum only confirmed balances and verified caps',()=>{
 const status={savedAccounts,profile:profile(one),accountBalances:{accounts:[profile(two,{energy:[{type:3,current:20,maximum:144},{type:5,current:30,maximum:144}]})]}};
 const model=cantinaResourceModel(status,{all:true,accountCode:one});assert.equal(model.accountCode,'');assert.equal(model.expectedAccounts,2);assert.equal(resource(model,'crystals').amount,100);assert.equal(resource(model,'fleet').amount,120);assert.equal(resource(model,'fleet').maximum,263);assert.equal(resource(model,'cantina').maximum,244);assert.equal(resource(model,'tickets').maximum,null);assert.equal(resource(model,'tickets').capStatus,'not-applicable');
});
test('single selected account never leaks the foreground account balance',()=>{
 const status={savedAccounts,profile:profile(one),accountBalances:{accounts:[profile(two,{currencies:[{type:2,quantity:7}]})]}};
 const model=cantinaResourceModel(status,{all:false,accountCode:two});assert.equal(model.expectedAccounts,1);assert.equal(resource(model,'crystals').amount,7);assert.equal(resource(model,'tickets').amount,null);
});
test('freshest confirmed field wins, and missing currency entries remain unknown rather than zero',()=>{
 const status={savedAccounts,profile:profile(one,{syncedAt:1800000010,currencies:[{type:2,quantity:9}]}),accountBalances:{accounts:[profile(one)]}};
 const model=cantinaResourceModel(status,{accountCode:one});assert.equal(resource(model,'crystals').amount,9);assert.equal(resource(model,'tickets').amount,null);assert.equal(resource(model,'tickets').complete,false);
});
test('mixed or missing caps suppress the combined denominator and expose coverage',()=>{
 const status={savedAccounts,profile:profile(one),accountBalances:{accounts:[profile(two,{energy:[{type:3,current:20}]})]}};
 const model=cantinaResourceModel(status,{all:true});assert.equal(resource(model,'fleet').amount,120);assert.equal(resource(model,'fleet').maximum,null);assert.equal(resource(model,'fleet').capStatus,'mixed');assert.equal(resource(model,'cantina').amount,40);assert.equal(resource(model,'cantina').knownAccounts,1);assert.equal(resource(model,'cantina').expectedAccounts,2);assert.equal(resource(model,'cantina').maximum,null);
});
test('errors and unconfirmed account labels cannot supply resource amounts',()=>{
 const status={savedAccounts,profile:profile(one,{error:'Session expired'}),accountBalances:{accounts:[{allyCode:two,currencies:[{type:2,quantity:999}]}]}};
 const row=resource(cantinaResourceModel(status,{all:true}),'crystals');assert.equal(row.amount,null);assert.equal(row.knownAccounts,0);assert.equal(row.expectedAccounts,2);
});
test('zero amounts and over-cap energy are retained without inventing caps',()=>{
 const status={profile:profile(one,{energy:[{type:3,current:200,maximum:119}],currencies:[{type:2,quantity:0}]})};
 const model=cantinaResourceModel(status);assert.equal(resource(model,'crystals').amount,0);assert.equal(resource(model,'fleet').amount,200);assert.equal(resource(model,'fleet').maximum,119);
});
test('unknown or malformed feeds remain unavailable and never mutate the status',()=>{
 const status={savedAccounts,profile:profile(one,{currencies:[null,{type:2,quantity:-10}],energy:[{type:3,current:'100',maximum:119}]})},before=JSON.stringify(status);
 const model=cantinaResourceModel(status,{all:true});assert.equal(resource(model,'crystals').amount,null);assert.equal(resource(model,'fleet').amount,null);assert.equal(JSON.stringify(status),before);assert.equal(cantinaResourceModel({savedAccounts:{},accountBalances:{accounts:{}}},{all:true}).expectedAccounts,0);assert.equal(CANTINA_RESOURCES.find(row=>row.key==='tickets').id,15);
});
