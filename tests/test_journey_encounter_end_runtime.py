"""Original lethal graph, death callbacks, State42 and real State44 cleanup."""
import unittest
from copy import deepcopy
import test_native_split_attack_phase as attacks
import journey_lifecycle as lifecycle
import journey_update_runtime as update
import journey_encounter_end_runtime as finish
import journey_round_end_stage as end
import journey_death_turns as tail

class EncounterEndRuntimeTests(unittest.TestCase):
 def fixture(self,*,enter=True,capture_state=False):
  source=attacks.SplitNativeAttackTests();r=source.runtime();r.units['b'].health=1000
  r.configure_native_headless_death_callbacks(attacks.death.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_battle_statistics({id:attacks.results.StatisticsUnit(id,'native-unit-'+id,0 if u.side=='player' else 1,tuple(sorted(u.categories))) for id,u in r.units.items()},**({'original_basic_ids':{id:attacks.BASIC for id in r.units}} if capture_state else {}))
  r.configure_native_death_wait_profiles({'b':attacks.scheduler.WaitProfile(.15,.7,True,0)})
  r.configure_native_death_frame(now=0)
  def frame(runtime):
   data=attacks.frame(runtime)
   data['views']={id:lifecycle.view_from_fsm_state(fsm_present=True,state_name=runtime.native_character_schedulers[id].state if id in runtime.native_character_schedulers else 'Idle-Battle',destroyed=False,playing_hit=False) for id in runtime.units}
   return data
  if capture_state:
   r.configure_native_unscathed(fresh_units=True)
   for unit in r.units.values():unit.unit_class=0;unit.summoned=False;unit.transformed=False
   r.native_battle_seed=123;r.native_battle_data_encounter_id='1'
  source.opening(r);r.execute_seeded_native_opening_move('a',attacks.BASIC,5,'b',evaluation=frame)
  r.advance_native_character_death('b',now=1,scaled_delta=1,evaluation=frame,native_rolls=True)
  r.advance_native_character_death('b',now=2,scaled_delta=1,evaluation=frame,native_rolls=True)
  if enter:update.enter_encounter_end(r)
  return r
 def profile(self):return end.RoundEndProfile(False,True,1,('BattleConditionPriorityController.OnRoundEnded',))
 def module(self,source=1):return finish.PveFinishProfile('BattleControllerPveModule','NoOpBattleView',source,False)
 def snapshot(self,r):return deepcopy((r.units,r.round_state,r.turn_machine,r.trace,r.native_rng.seed,r.criteria))
 def test_terminal_attack_completes_actual_round_without_requiring_normal_turn_tail(self):
  r=self.fixture();self.assertIsNone(r.round_state.pending_owner)
  result=finish.advance_encounter_round_end(r,self.profile(),self.module(),record_index=0,recording=False)
  self.assertEqual((r.round_state.turn_count,r.round_state.player_turn_count),(1,1))
  self.assertEqual(result['recordIndex'],1);self.assertEqual(r.turn_machine.next_state,45)
  self.assertEqual(r.units['b'].health,0);self.assertFalse(r.round_state.move_started)
  events=[row['event'] for row in r.trace if 'event' in row]
  self.assertEqual(events[-2:],[2,1]);self.assertFalse(r.full_encounter_ready)
  boundary=tail.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',False,False,False,True)
  finish.advance_encounter_presentation(r,boundary)
  self.assertEqual(r.turn_machine.next_state,46)
  finish.advance_encounter_presentation(r,boundary)
  self.assertEqual(r.turn_machine.next_state,47)
  self.assertFalse(r.turn_machine.skip_frame_on_next_update)
 def test_encounter_timer_path_requires_real_stop_before_label_hide(self):
  r=self.fixture();before=self.snapshot(r)
  with self.assertRaisesRegex(finish.UnsupportedEncounterEnd,'StopTimer'):
   finish.advance_encounter_round_end(r,self.profile(),self.module(2),record_index=0,recording=False)
  self.assertEqual(self.snapshot(r),before)
  finish.advance_encounter_round_end(r,self.profile(),self.module(2),record_index=0,recording=False,stop_timer=lambda shadow:setattr(shadow,'native_timer_stopped',True))
  self.assertTrue(r.native_timer_stopped)
  self.assertEqual([x['action'] for x in r.trace[-3:]],['native no-op HideTimerLabel','native PvE OnEncounterFinish executed','native encounter State44 executed'])
 def test_round_record_contains_actual_actor_and_source_counter_before_conditions(self):
  r=self.fixture();r.native_round_records=[]
  result=finish.advance_encounter_round_end(r,self.profile(),self.module(),record_index=7,recording=True,battle_start_time=100,read_timestamp=lambda:130,add_round_record=lambda shadow,record:shadow.native_round_records.append(record))
  self.assertEqual((r.native_round_records[0].unit,r.native_round_records[0].turn_count,r.native_round_records[0].elapsed_time),('native-unit-a',1,30))
  self.assertEqual(result['recordIndex'],8)
 def test_late_timer_failure_rolls_back_round_records_counters_and_callbacks(self):
  r=self.fixture();r.native_round_records=[];before=self.snapshot(r)
  def stop(shadow):raise finish.UnsupportedEncounterEnd('Actual timer cancellation is unsupported')
  with self.assertRaisesRegex(finish.UnsupportedEncounterEnd,'timer cancellation'):
   finish.advance_encounter_round_end(r,self.profile(),self.module(2),record_index=0,recording=True,battle_start_time=0,read_timestamp=lambda:10,add_round_record=lambda shadow,record:shadow.native_round_records.append(record),stop_timer=stop)
  self.assertEqual(self.snapshot(r),before);self.assertEqual(r.native_round_records,[])
 def test_real_panned_camera_never_becomes_a_fake_finished_callback(self):
  r=self.fixture();r.turn_machine.next_state=46;before=self.snapshot(r)
  with self.assertRaisesRegex(finish.UnsupportedEncounterEnd,'asynchronous'):
   finish.advance_encounter_presentation(r,tail.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',True,True,True,True))
  self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
