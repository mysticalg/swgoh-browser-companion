import test from 'node:test';
import assert from 'node:assert/strict';
import {statisticsAccountScope} from '../statistics-account-scope.js';
import {createStatisticsChartColors} from '../statistics-chart-colors.js';

const saved=Array.from({length:8},(_,i)=>String(111222330+i));
const archived=Array.from({length:10},(_,i)=>String(444555660+i));
const codes=[...saved,...archived];
test('saved view limits charts and item ledgers to current saved accounts',()=>{
 const rows=codes.map(code=>({code})),ledgers=Object.fromEntries(codes.map(code=>[code,{total:1}]));
 const includes=statisticsAccountScope('all',saved);
 assert.deepEqual(rows.filter(row=>includes(row.code)).map(row=>row.code),saved);
 assert.deepEqual(Object.keys(Object.fromEntries(Object.entries(ledgers).filter(([code])=>includes(code)))),saved);
 assert.equal(rows.length,18);assert.equal(Object.keys(ledgers).length,18);
});
test('recorded view retains archived accounts and specific views normalize codes',()=>{
 assert.deepEqual(codes.filter(statisticsAccountScope('recorded',saved)),codes);
 assert.deepEqual(codes.filter(statisticsAccountScope('111-222-330',saved)),[saved[0]]);
 assert.deepEqual(codes.filter(statisticsAccountScope('444-555-660',saved)),[archived[0]]);
});
test('without a saved-account list, all history remains accessible',()=>{
 assert.deepEqual(codes.filter(statisticsAccountScope('all',[])),codes);
 assert.equal(statisticsAccountScope('all',['111-222-330'])(saved[0]),true);
});
test('scope changes keep each account and metric color identity',()=>{
 const colors=createStatisticsChartColors(saved,codes);
 const allSaved=codes.filter(statisticsAccountScope('all',saved));
 const recorded=codes.filter(statisticsAccountScope('recorded',saved));
 const identities=rows=>new Map(rows.map(code=>[code,[colors(code,'energy'),colors(code,'energySpent')]]));
 for(const [code,pair] of identities(allSaved))assert.deepEqual(pair,identities(recorded).get(code));
 assert.equal(new Set([...identities(allSaved).values()].flat()).size,16);
});
