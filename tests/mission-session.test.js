import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ManualBattleSession} from '../manual-battle/state.js';
import {PRACTICE_MISSIONS} from '../manual-battle/missions.js';

test('all twelve missions beat the actual manual enemy AI with legal target and cooldown choices',()=>{
 for(const mission of PRACTICE_MISSIONS){
  const session=new ManualBattleSession();session.start(mission.id);let state=session.snapshot();
  while(state.phase!=='result'&&state.turn<500){
   if(state.phase==='enemy')session.enemyStep();
   else{session.selectTarget(state.enemies.filter(u=>u.hp>0).sort((a,b)=>a.hp-b.hp)[0].id);session.act(state.actor.cooldown===0?'special':'basic');}
   state=session.snapshot();
  }
  assert.equal(state.result,'victory',mission.name);assert.equal(state.wave,mission.waves);
  session.returnToSelection();assert.equal(session.snapshot().phase,'selection');session.start(mission.id);assert.equal(session.snapshot().wave,1);session.retreat();assert.equal(session.snapshot().result,'retreat');
 }
});
