import test from 'node:test';
import assert from 'node:assert/strict';
import {createRewardLedger} from '../operation-log-rewards.js';

const gear={category:'Gear',id:'gun',name:'Stun Gun',quantity:2};
const unit={category:'Characters unlocked',id:'ROYALGUARD',name:'Royal Guard (1★)',quantity:1};

test('repeated and partial finished snapshots cannot replay old rewards',()=>{
 const delta=createRewardLedger();
 assert.deepEqual(delta('claim',[gear,unit]),[{...gear,bonus:0},{...unit,bonus:0}]);
 for(const snapshot of [[gear],[],[unit],[gear,unit],[unit],[gear]])assert.deepEqual(delta('claim',snapshot),[]);
});

test('same activity labels in different pass paths and accounts stay independent',()=>{
 const delta=createRewardLedger();
 const pass1=JSON.stringify(['row',['Smart Complete','Pass 1','Eligible events reward claims'],'Brill','BRONZIUM DATA CARD',0]);
 const pass2=JSON.stringify(['row',['Smart Complete','Pass 2','Eligible events reward claims'],'Brill','BRONZIUM DATA CARD',0]);
 assert.equal(delta(pass1,[gear]).length,1);assert.equal(delta(pass2,[unit]).length,1);
 for(let i=0;i<20;i++){assert.deepEqual(delta(pass1,[gear]),[]);assert.deepEqual(delta(pass2,[unit]),[]);}
 assert.equal(delta(pass1.replace('Brill','HandSolo'),[gear]).length,1);
});

test('genuine cumulative increases and bonuses are still emitted exactly once',()=>{
 const delta=createRewardLedger();delta('claim',[gear]);
 assert.deepEqual(delta('claim',[{...gear,quantity:5,bonus:1}]),[{...gear,quantity:3,bonus:1}]);
 assert.deepEqual(delta('claim',[{...gear,quantity:5,bonus:1}]),[]);
 assert.deepEqual(delta('claim',[{...gear,quantity:3}]),[]);
 assert.deepEqual(delta('claim',[{...gear,quantity:6,bonus:2}]),[{...gear,quantity:1,bonus:1}]);
});

test('duplicate items in one cumulative snapshot do not count twice',()=>{
 const delta=createRewardLedger();assert.equal(delta('claim',[gear,gear]).length,1);
 assert.deepEqual(delta('claim',[gear]),[]);
});
