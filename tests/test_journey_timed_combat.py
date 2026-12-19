"""Timed helper steps drive real graphs/death waits/FSM; offline fixture inputs."""
import unittest
from copy import deepcopy
import test_journey_combat_update as connected
import test_native_split_attack_phase as attacks
import test_journey_encounter_end_runtime as ending
import journey_timed_combat as timed
import journey_encounter_recovery as recovery
import journey_battle_end_runtime as battle_end
import test_journey_encounter_route_runtime as routing

class TimedCombatTests(unittest.TestCase):
 def runtime(self):
  r=connected.ConnectedCombatUpdateTests().runtime()
  r.units['b'].health=1000
  r.configure_native_death_wait_profiles({'a':attacks.scheduler.WaitProfile(.15,.7,True,0),'b':attacks.scheduler.WaitProfile(.15,.7,True,0)})
  return r
 def evaluation(self,r):
  result=attacks.frame(r)
  result['views']={id:attacks.lifecycle.view_from_fsm_state(fsm_present=True,state_name=r.native_character_schedulers[id].state if id in r.native_character_schedulers else 'Idle-Battle',destroyed=False,playing_hit=False) for id in r.units}
  return result
 def move(self,r,actor,on_move_type):
  r.execute_seeded_native_opening_move(actor,'basicability_zaalbar',5,r.native_opening_targets[actor],evaluation=self.evaluation)
  on_move_type(0)
 def options(self):
  options=connected.ConnectedCombatUpdateTests().options();options.update(evaluation=self.evaluation,player_move_provider=self.move,encounter_finish_profile=ending.EncounterEndRuntimeTests().module(),stop_before_states=(47,))
  return options
 def step(self,r,index,now,**changes):
  options=dict(frame_index=index,now=now,scaled_delta=1,phase_order=('characters','combat'),character_order=('a','b'),combat_options=self.options());options.update(changes)
  return r.advance_timed_combat(**options)
 def snapshot(self,r):return deepcopy((r.units,r.native_rng.seed,r.trace,r.criteria,r.turn_machine,r.round_state,r.native_character_schedulers,r.native_death_units,r.battle_statistics,r.native_death_frame_time,getattr(r,'native_timed_combat_frame',None),getattr(r,'native_timed_combat_time',None)))
 def test_turns_and_lethal_death_waits_continue_without_manual_death_calls(self):
  r=self.runtime();receipts=[]
  for index in range(10):
   receipts.append(self.step(r,index,index))
   if r.turn_machine.next_state==47:break
  self.assertEqual(r.units['b'].health,0)
  self.assertTrue(attacks.death.callbacks_complete(r.native_death_units['b']))
  self.assertEqual(r.turn_machine.status,2);self.assertEqual(r.turn_machine.next_state,47)
  self.assertTrue(any(row['pendingDeaths'] for row in receipts))
  self.assertTrue(any(row['characterUpdates'] for row in receipts))
  self.assertFalse(r.full_encounter_ready)
 def test_first_encounter_runs_from_live_hp_through_headless_send_boundary_without_sending(self):
  r=self.runtime();r.native_route_callbacks=[]
  mode=recovery.RecoveryMode(1,'BattleUnitControllerPvePlayerModule','NoOpBattleView',1,.1,0,'RECENT_RECOVER_VALUE')
  r.configure_native_encounter_recovery(mode,{'a':recovery.UnitAdmission(0,0,(),(),'a')},{'a':(None,None)})
  route=routing.EncounterRouteRuntimeTests().options(1);route.pop('finish_profile')
  options=self.options();options.update(post_encounter_observer=lambda shadow:route,battle_end_profile=battle_end.PveOutcomeProfile('BattleControllerPveModule',False,True),stop_before_states=(93,))
  for index in range(8):
   receipt=self.step(r,index,index,combat_options=options)
   if r.turn_machine.next_state==93:break
  self.assertEqual(r.turn_machine.next_state,93);self.assertEqual(r.turn_machine.core_status,1)
  self.assertEqual(r.units['b'].health,0)
  self.assertTrue(attacks.death.callbacks_complete(r.native_death_units['b']))
  self.assertEqual(receipt['combat']['inspectionBoundary'],93)
  self.assertTrue(all(not row['resultSubmitted'] for row in r.trace if 'resultSubmitted' in row))
  self.assertFalse(r.full_encounter_ready)
 def test_explicit_combat_before_character_order_preserves_deferred_terminal_work(self):
  r=self.runtime()
  for index in range(10):
   self.step(r,index,index,phase_order=('combat','characters'))
   if r.turn_machine.next_state==47:break
  self.assertEqual(r.turn_machine.next_state,47)
  self.assertTrue(attacks.death.callbacks_complete(r.native_death_units['b']))
 def test_nonlethal_steps_keep_native_turn_yields_and_need_no_death_updates(self):
  r=self.runtime();r.units['b'].health=10000
  for index in range(2):
   row=self.step(r,index,index)
   self.assertTrue(row['combat']['yieldedFrame']);self.assertEqual(row['characterUpdates'],[])
  self.assertEqual(r.round_state.turn_count,2)
  self.assertEqual(r.native_round_record_index,2)
  self.assertTrue(any(row.get('action')=='native opponent move selected' for row in r.trace))

 def test_duplicate_frame_is_rejected_without_extra_turn_rng_or_death_callback(self):
  r=self.runtime();self.step(r,0,0);before=self.snapshot(r)
  with self.assertRaisesRegex(timed.UnsupportedTimedCombat,'already processed'):self.step(r,0,0)
  self.assertEqual(self.snapshot(r),before)
 def test_backward_time_and_missing_controller_order_do_not_mutate(self):
  r=self.runtime();self.step(r,0,2);before=self.snapshot(r)
  for changes in (dict(now=1),dict(character_order=('a',)),dict(character_order=('a','a'))):
   options=dict(frame_index=1,now=3,scaled_delta=1,phase_order=('characters','combat'),character_order=('a','b'),combat_options=self.options());options.update(changes)
   with self.assertRaises(timed.UnsupportedTimedCombat):timed.advance_timed_combat(r,**options)
   self.assertEqual(self.snapshot(r),before)
 def test_invalid_observations_do_not_start_or_advance_a_turn(self):
  r=self.runtime();before=self.snapshot(r)
  for changes in (dict(frame_index=True),dict(now=float('nan')),dict(scaled_delta=-1),dict(phase_order=('combat',)),dict(now=1e100)):
   options=dict(frame_index=0,now=0,scaled_delta=1,phase_order=('characters','combat'),character_order=('a','b'),combat_options=self.options());options.update(changes)
   with self.assertRaises(timed.UnsupportedTimedCombat):timed.advance_timed_combat(r,**options)
   self.assertEqual(self.snapshot(r),before)

 def test_late_combat_failure_rolls_back_prior_death_frame_and_time_commit(self):
  r=self.runtime()
  for index in range(5):
   self.step(r,index,index)
   if r._pending_death_lifecycle():break
  self.assertTrue(r._pending_death_lifecycle());before=self.snapshot(r)
  options=self.options();options['round_end_observer']=lambda r:dict(record_index=0)
  # Drive the two death phases before reaching the late malformed observer.
  self.step(r,index+1,index+1);before=self.snapshot(r)
  with self.assertRaises(ValueError):self.step(r,index+2,index+2,combat_options=options)
  self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
