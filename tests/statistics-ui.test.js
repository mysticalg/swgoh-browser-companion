import test from 'node:test';
import assert from 'node:assert/strict';
import {progressMetrics} from '../statistics-ui.js';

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
