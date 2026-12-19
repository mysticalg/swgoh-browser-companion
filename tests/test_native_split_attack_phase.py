"""Original ability graphs reach actual counter/death FSM boundaries locally."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_lifecycle as lifecycle
import journey_move_finish as finish
import journey_death_callbacks as death
import journey_death_scheduler as scheduler
import journey_results as results
import journey_update_runtime as update
import test_seeded_counter_phase as counter_fixture
from test_seeded_thermal_ability import configure
from test_thermal_combat import ABILITY
from test_journey_combat import unit,allow
BASIC=counter_fixture.BASIC

def frame(runtime):
 return dict(views={id:lifecycle.ViewState(True,id not in runtime.native_character_schedulers or runtime.native_character_schedulers[id].finished,False) for id in runtime.units},module='pve',time_ran_out=False,portrait_animating=False,encounter_over=False,is_pvp=False,prevent_before_move=True,check_queues=True)

class SplitNativeAttackTests(unittest.TestCase):
 def runtime(self,counter=0):
  r=counter_fixture.SeededCounterPhaseTests().runtime(counter)
  for u in r.units.values():u.death_required_for_encounter=True
  r.configure_native_move_callbacks(finish.OrdinaryPveSpecialProfile('BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule','NoOpAudioSystem'),finish.FreshAbilityObservers(True,0,0))
  r.configure_native_turn_state(lifecycle.TurnMachine('a',status=1))
  return r
 def opening(self,r):
  r.start_round();r.begin_turn('a',0);r.round_state.move_started=True
 def snapshot(self,r):
  return deepcopy((r.units,r.trace,r.native_rng.seed,r.criteria,r.action_states,r.round_state,r.turn_machine,r._counter_frame,r.native_move_callbacks,r.battle_tracking,r.move_statistics))
 def test_opening_preserves_counter_queue_until_actual_state35_and_then_end_of_turn(self):
  r=self.runtime(1);self.opening(r)
  r.execute_seeded_native_opening_move('a',BASIC,5,'b',evaluation=frame)
  self.assertEqual(r.turn_machine.next_state,35)
  self.assertEqual(r._counter_frame.queued,{'b':['a']})
  self.assertEqual(r.units['a'].health,10000)
  self.assertTrue(r.round_state.counter_pending)
  r.continue_seeded_native_counter_phase(evaluation=frame)
  self.assertLess(r.units['a'].health,10000)
  self.assertIsNone(r._counter_frame)
  self.assertEqual(r.turn_machine.next_state,38)
  self.assertFalse(r.round_state.counter_pending)
  self.assertTrue(r.round_state.end_reached)
 def test_original_thermal_special_attempts_and_special_callback_complete_before_counter_phase(self):
  r=self.runtime();allow(r.units['a'],ABILITY,-1,'special');r.units['a'].categories={'selftag_zamwesell','profession_scoundrel'}
  r.configure_native_headless_death_callbacks(death.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_battle_statistics({id:results.StatisticsUnit(id,id,0 if u.side=='player' else 1,tuple(sorted(u.categories))) for id,u in r.units.items()},original_basic_ids={'a':BASIC,'b':BASIC})
  self.opening(r);r.execute_seeded_native_opening_move('a',ABILITY,selected='b',evaluation=frame)
  self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],1)
  self.assertEqual(r.move_statistics.special_abilities,1)
  self.assertEqual(r.native_move_callbacks.performing,[])
  self.assertEqual([x['operation'] for x in r.native_move_callbacks.audio_calls],['first special registration','zero special registrations'])
  self.assertEqual(r.turn_machine.next_state,35)
  self.assertFalse(r.full_encounter_ready)
 def test_lethal_opening_waits_for_real_death_frames_before_requesting_terminal_stage(self):
  r=self.runtime();r.units['b'].health=1000
  r.configure_native_headless_death_callbacks(death.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_death_wait_profiles({'b':scheduler.WaitProfile(.15,.7,True,0)})
  r.configure_native_death_frame(now=0)
  self.opening(r);r.execute_seeded_native_opening_move('a',BASIC,5,'b',evaluation=frame)
  self.assertEqual(r.units['b'].health,0)
  self.assertEqual(r.turn_machine.status,1)
  self.assertIsNone(r.turn_machine.immediate_state)
  self.assertEqual(r.native_character_schedulers['b'].state,'Play Death')
  with self.assertRaises(j.UnsupportedCombat):r.continue_seeded_native_counter_phase(evaluation=frame)
  r.advance_native_character_death('b',now=1,scaled_delta=1,evaluation=frame(r),native_rolls=True)
  r.advance_native_character_death('b',now=2,scaled_delta=1,evaluation=frame(r),native_rolls=True)
  # The finish callback's supplied observation predates the new DeadIdle
  # boundary. A fresh actual view projection, not HP alone, permits status2.
  r.replay_turn_evaluation(**frame(r))
  self.assertEqual(r.turn_machine.status,2)
  self.assertEqual(r.turn_machine.immediate_state,42)
  self.assertTrue(death.callbacks_complete(r.native_death_units['b']))
  self.assertFalse(r.full_encounter_ready)
 def test_late_evaluator_failure_rolls_back_effects_rng_attempts_and_special_registration(self):
  r=self.runtime();allow(r.units['a'],ABILITY,-1,'special');self.opening(r);before=self.snapshot(r)
  with self.assertRaises(TypeError):r.execute_seeded_native_opening_move('a',ABILITY,selected='b',evaluation={})
  self.assertEqual(self.snapshot(r),before)
 def test_second_opening_is_rejected_without_consuming_or_repeating_the_first(self):
  r=self.runtime();self.opening(r);r.execute_seeded_native_opening_move('a',BASIC,5,'b',evaluation=frame);before=self.snapshot(r)
  with self.assertRaises(j.UnsupportedCombat):r.execute_seeded_native_opening_move('a',BASIC,5,'b',evaluation=frame)
  self.assertEqual(self.snapshot(r),before)

 def test_functional_death_evaluator_reads_dead_idle_inside_real_finish_callback(self):
  r=self.runtime();r.units['b'].health=1000
  r.configure_native_headless_death_callbacks(death.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_death_wait_profiles({'b':scheduler.WaitProfile(.15,.7,True,0)})
  r.configure_native_death_frame(now=0)
  observed=[]
  def actual_frame(runtime):
   value=frame(runtime)
   value['views']={id:lifecycle.view_from_fsm_state(fsm_present=True,state_name=runtime.native_character_schedulers[id].state if id in runtime.native_character_schedulers else 'Idle-Battle',destroyed=False,playing_hit=False) for id in runtime.units}
   if 'b' in runtime.native_character_schedulers:
    state=runtime.native_character_schedulers['b'];observed.append((state.state,state.finished))
   return value
  self.opening(r);r.execute_seeded_native_opening_move('a',BASIC,5,'b',evaluation=actual_frame)
  r.advance_native_character_death('b',now=1,scaled_delta=1,evaluation=actual_frame,native_rolls=True)
  self.assertEqual(r.turn_machine.status,1)
  r.advance_native_character_death('b',now=2,scaled_delta=1,evaluation=actual_frame,native_rolls=True)
  self.assertIn(('Dead Idle',False),observed)
  self.assertEqual(r.turn_machine.status,2)
  self.assertEqual(r.turn_machine.immediate_state,42)
  self.assertFalse(r._pending_death_lifecycle())
  previous=r.turn_machine.current_state
  update.enter_encounter_end(r)
  self.assertEqual(r.turn_machine.next_state,44)
  self.assertIsNone(r.turn_machine.immediate_state)
  self.assertEqual(r.turn_machine.current_state,previous)

 def test_idle_projection_preserves_playing_hit_gate_and_native_exact_names(self):
  for name in ('Idle-Battle','Dead Idle','Flee Idle'):
   self.assertTrue(lifecycle.view_from_fsm_state(fsm_present=True,state_name=name,destroyed=False,playing_hit=False).idle)
   self.assertFalse(lifecycle.view_from_fsm_state(fsm_present=True,state_name=name,destroyed=False,playing_hit=True).idle)
  self.assertFalse(lifecycle.view_from_fsm_state(fsm_present=True,state_name='dead idle',destroyed=False,playing_hit=False).idle)

if __name__=='__main__':unittest.main()
