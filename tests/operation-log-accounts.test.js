import test from 'node:test';
import assert from 'node:assert/strict';
import {logAccountName,logAccountOptions,matchesLogAccount,readLogAccounts,toggleLogAccount} from '../operation-log-accounts.js';
const data={profile:{name:'Doughpot Slimo'},savedAccounts:[{name:'Shahnit Sleemo'},{name:'HandSolo'}],multiRun:{accounts:[{name:'Doughpot Slimo'},{name:'Shahnit Sleemo'}]}};
test('one or several accounts retain both request and response rows, independently of categories',()=>{
 const rows=['HandSolo','Shahnit Sleemo','Doughpot Slimo'].flatMap(accountName=>['requesting','response received'].map(message=>({accountName,message,category:'Account'})));
 let selection=new Set(['Shahnit Sleemo']);
 assert.deepEqual(rows.filter(row=>matchesLogAccount(row,selection,data)).map(row=>row.message),['requesting','response received']);
 selection=toggleLogAccount(selection,logAccountOptions(data,rows),'HandSolo',true);
 assert.equal(rows.filter(row=>matchesLogAccount(row,selection,data)).length,4);
 assert.equal(rows.filter(row=>matchesLogAccount(row,selection,data)&&new Set(['Rewards']).has(row.category)).length,0);
 assert.equal(rows.filter(row=>matchesLogAccount(row,null,data)).length,6);
});
test('new accounts appear under All but stay excluded from a saved subset; none means none',()=>{
 const row={accountName:'New alt'};
 assert.equal(matchesLogAccount(row,null,data),true);
 assert.equal(matchesLogAccount(row,new Set(['HandSolo']),data),false);
 assert.equal(matchesLogAccount(row,new Set(),data),false);
 assert.deepEqual([...toggleLogAccount(null,['HandSolo','Shahnit Sleemo'],'HandSolo',false)],['Shahnit Sleemo']);
});
test('discover named accounts and retained log scopes without additional requests',()=>{
 assert.deepEqual(logAccountOptions(data,[{accountName:'Archived alt'},{}]),['All alts','Archived alt','Doughpot Slimo','HandSolo','Shahnit Sleemo']);
 assert.equal(logAccountName({},{}),'General');
 assert.equal(logAccountName({},{profile:{name:'HandSolo'}}),'HandSolo');
 assert.equal(matchesLogAccount({},new Set(['Shahnit Sleemo']),data),false);
});
test('selection survives serialization, handles corrupt storage, and keeps unusual names literal',()=>{
 const load=value=>readLogAccounts({getItem:()=>value},'key');
 assert.equal(load(null),null);assert.equal(load('null'),null);assert.equal(load('oops'),null);assert.equal(load('[5]'),null);
 assert.deepEqual([...load('[]')],[]);
 const names=['Shahnit Sleemo','Alt <2> "test"'];assert.deepEqual([...load(JSON.stringify(names))],names);
 assert.equal(readLogAccounts({getItem:()=>{throw Error('disabled')}},'key'),null);
});
