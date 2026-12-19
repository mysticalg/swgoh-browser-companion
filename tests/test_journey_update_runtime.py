"""Queued update pump with real connected graph/turn callbacks."""
import unittest
from copy import deepcopy
import test_journey_speed_runtime as speed_fixture
import test_journey_opening_runtime as opening
import journey_speed_runtime as speed
import journey_update_runtime as update
import journey_death_turns as tail
import journey_encounter_end_runtime as round_end
import journey_round_end_stage as round_stage

class UpdateRuntimeTests(unittest.TestCase):
 def fixture(self):
  r=speed_fixture.SpeedRuntimeTests().fixture()
  r.turn_machine.next_state=29;r.round_state.started=False
  r.units['b'].stats['5']=r.units['a'].stats['5']*2
  return r
 def dispatcher(self,r,state):
  fixture=opening.OpeningRuntimeTests();profile=speed_fixture.SpeedRuntimeTests().profile()
  if state==29:speed.advance_round_start_state(r,profile,subscribers=('BattleConditionPriorityController.OnRoundStarted',))
  elif state==30:speed.advance_speed_state(r,profile,evaluation=fixture.evaluation)
  elif state in (31,32,33,34):fixture.advance(r)
  elif state==35:r.continue_seeded_native_counter_phase(evaluation=fixture.evaluation)
  elif state==39:
   round_end.advance_character_round_end(r,round_stage.RoundEndProfile(False,True,1,('BattleConditionPriorityController.OnRoundEnded',)),record_index=getattr(r,'native_round_record_index',0),recording=False)
  elif state in (38,40,41):
   r.advance_native_turn_tail(native_rolls=True,boundary=tail.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',False,False,False,True))
  else:raise update.UnsupportedUpdate('Actual native state is not implemented')
 def snapshot(self,r):
  return deepcopy((r.units,r.action_states,r.round_state,r.turn_machine,r.trace,r.native_rng.seed,r.criteria,r.battle_statistics))
 def test_two_headless_updates_execute_two_full_turns_with_real_frame_yields(self):
  r=self.fixture()
  for _ in range(2):
   result=update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=self.dispatcher)
   self.assertEqual(result['states'],[29,30,31,32,33,34,35,38,39,40,41])
   self.assertTrue(result['yieldedFrame']);self.assertEqual(result['nextState'],29)
   self.assertFalse(r.turn_machine.skip_frame_on_next_update)
   self.assertIsNone(r.turn_machine.processing_state)
   self.assertEqual(r.turn_machine.current_state,41)
  self.assertEqual(r.round_state.turn_count,2)
  self.assertEqual(r.native_round_record_index,2)
  self.assertFalse(any(row.get('action')=='native PvE OnEncounterFinish executed' for row in r.trace))
  self.assertLess(r.units['a'].health,10000);self.assertLess(r.units['b'].health,10000)
  self.assertFalse(r.full_encounter_ready)
 def test_source_wait_sentinel_is_visible_during_handler_and_async_request_stays_idle(self):
  r=self.fixture();observed=[]
  def wait(shadow,state):observed.append((state,shadow.turn_machine.current_state,shadow.turn_machine.next_state))
  result=update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=wait)
  self.assertEqual(observed,[(29,29,1)]);self.assertEqual(result['nextState'],1)
 def test_suspended_update_runs_no_state_and_does_not_clear_pending_skip(self):
  r=self.fixture();r.turn_machine.skip_frame_on_next_update=True
  result=update.advance_update(r,loop_suspended=True,diagnostics_enabled=False,process_state=lambda *args:self.fail('suspended state ran'))
  self.assertEqual(result['states'],[]);self.assertTrue(r.turn_machine.skip_frame_on_next_update)
 def test_callback_can_suspend_next_dispatch_without_losing_queued_state(self):
  r=self.fixture()
  def pause(shadow,state):shadow.turn_machine.next_state=30;shadow.turn_machine.loop_suspended=True
  result=update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=pause)
  self.assertEqual(result['states'],[29]);self.assertEqual(result['nextState'],30)
 def test_late_unsupported_state_rolls_back_entire_update_including_damage(self):
  r=self.fixture();before=self.snapshot(r)
  def dispatch(shadow,state):
   if state==39:raise update.UnsupportedUpdate('unsupported actual round reaction')
   self.dispatcher(shadow,state)
  with self.assertRaisesRegex(update.UnsupportedUpdate,'round reaction'):
   update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=dispatch)
  self.assertEqual(self.snapshot(r),before)
 def test_explicit_inspection_boundary_preserves_pending_state_without_native_frame_yield(self):
  r=self.fixture()
  result=update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=self.dispatcher,stop_before_states=(30,))
  self.assertEqual(result,dict(states=[29],yieldedFrame=False,nextState=30,inspectionBoundary=30))
  self.assertEqual(r.turn_machine.current_state,29);self.assertEqual(r.turn_machine.next_state,30)
  self.assertIsNone(r.turn_machine.processing_state);self.assertFalse(r.turn_machine.skip_frame_on_next_update)
  self.assertTrue(r.round_state.started)
 def test_invalid_inspection_boundaries_do_not_change_runtime(self):
  for boundary in ([30],(True,),(1,),(30,30),(1<<31,)):
   r=self.fixture();before=self.snapshot(r)
   with self.subTest(boundary=boundary),self.assertRaises(update.UnsupportedUpdate):
    update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=self.dispatcher,stop_before_states=boundary)
   self.assertEqual(self.snapshot(r),before)
 def test_missing_progress_hits_dispatch_limit_without_committing(self):
  r=self.fixture();before=self.snapshot(r)
  with self.assertRaisesRegex(update.UnsupportedUpdate,'dispatch limit'):
   update.advance_update(r,loop_suspended=False,diagnostics_enabled=False,process_state=lambda shadow,state:setattr(shadow.turn_machine,'next_state',state),max_states=3)
  self.assertEqual(self.snapshot(r),before)
 def test_immediate_end_cannot_turn_an_in_progress_encounter_into_victory(self):
  r=self.fixture();r.turn_machine.immediate_state=42;before=self.snapshot(r)
  with self.assertRaisesRegex(update.UnsupportedUpdate,'real terminal status'):update.enter_encounter_end(r)
  self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
