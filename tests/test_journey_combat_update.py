"""Shared dispatcher over actual native target/ability/FSM components; offline."""
import unittest
from copy import deepcopy
import test_journey_update_runtime as update_fixture
import test_journey_opening_runtime as opening_fixture
import test_journey_speed_runtime as speed_fixture
import journey_combat_update as connected
import journey_death_turns as tail
import journey_round_end_stage as ending
import journey_npc_adapter as npc
import test_journey_encounter_end_runtime as end_fixture
import test_journey_encounter_route_runtime as route_fixture
import journey_battle_end_runtime as battle_end
from journey_rng import BattleRandomStreams
from journey_targeting_data import weight_set
from journey_target_selection import WeightQueries
from journey_final_state import health_percent

class ConnectedCombatUpdateTests(unittest.TestCase):
 def runtime(self):
  r=update_fixture.UpdateRuntimeTests().fixture()
  r.native_random_streams=BattleRandomStreams.fresh(r.data['version'],77)
  r.native_rng=r.native_random_streams.battle
  r.native_round_record_index=0
  return r
 def options(self):
  fixture=opening_fixture.OpeningRuntimeTests()
  return dict(speed_profile=speed_fixture.SpeedRuntimeTests().profile(),opening_profile=fixture.profile(),
   round_profile=ending.RoundEndProfile(False,True,1,('BattleConditionPriorityController.OnRoundEnded',)),
   boundary_profile=tail.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',False,False,False,True),
   opening_options=dict(auto_status=1,encounter_start_leader_delay=.2,suppress_death_by_unit={'a':False,'b':False},leader_contexts=(),spotlight_type='BattleSpotlightNoOpController'),
   evaluation=fixture.evaluation,player_move_provider=fixture.move,
   round_start_subscribers=('BattleConditionPriorityController.OnRoundStarted',),
   round_end_observer=lambda r:dict(record_index=r.native_round_record_index,recording=False),
   npc_context_provider=lambda r,owner:(npc.ContextSnapshot(owner+'/primary','basicability_zaalbar',5,r.units[owner].cooldowns.get('basicability_zaalbar',0),True,0),()),
   weight_set=weight_set('default_pve',version='0.41.1:e3_sd4ruRxmH3SwIiNsItA'),
   weight_queries=WeightQueries(lambda unit,category:category in unit.categories,lambda unit:health_percent(unit.health,unit.stat(1),unit.stat(1))),
   loop_suspended=False,diagnostics_enabled=False)
 def snapshot(self,r):
  return deepcopy((r.units,r.action_states,r.round_state,r.turn_machine,r.trace,r.criteria,r.native_opening_targets,tuple((s.seed,s.calls) for s in (r.native_random_streams.battle,r.native_random_streams.player_ability,r.native_random_streams.opponent_ability,r.native_random_streams.player_target,r.native_random_streams.opponent_target))))
 def test_two_turns_use_real_clock_native_opponent_choice_effects_and_frame_yields(self):
  r=self.runtime()
  for _ in range(2):
   receipt=connected.advance_combat_update(r,**self.options())
   self.assertEqual(receipt['states'],[29,30,31,32,33,34,35,38,39,40,41])
   self.assertTrue(receipt['yieldedFrame']);self.assertEqual(receipt['nextState'],29)
  self.assertEqual(r.round_state.turn_count,2)
  self.assertEqual(r.native_round_record_index,2)
  self.assertLess(r.units['a'].health,10000);self.assertLess(r.units['b'].health,10000)
  selected=[row for row in r.trace if row.get('action')=='native opponent move selected']
  self.assertEqual([(row['unit'],row['enemy']) for row in selected],[('b','a')])
  self.assertFalse(r.full_encounter_ready)
 def test_unavailable_contexts_roll_back_the_entire_npc_turn(self):
  r=self.runtime();connected.advance_combat_update(r,**self.options());before=self.snapshot(r)
  options=self.options();options['npc_context_provider']=None
  with self.assertRaises(ValueError):connected.advance_combat_update(r,**options)
  self.assertEqual(self.snapshot(r),before)
 def test_late_round_record_failure_does_not_commit_damage_or_rng(self):
  r=self.runtime();before=self.snapshot(r);options=self.options()
  options['round_end_observer']=lambda r:dict(record_index=0)
  with self.assertRaisesRegex(connected.UnsupportedCombatUpdate,'round-record'):connected.advance_combat_update(r,**options)
  self.assertEqual(self.snapshot(r),before)
 def test_unsupported_terminal_state_is_preserved_without_a_fabricated_clear(self):
  r=self.runtime();r.turn_machine.next_state=44;before=self.snapshot(r)
  with self.assertRaisesRegex(connected.UnsupportedCombatUpdate,'44'):connected.advance_combat_update(r,**self.options())
  self.assertEqual(self.snapshot(r),before)
 def test_real_weight_configuration_is_required_even_for_single_target(self):
  r=self.runtime();before=self.snapshot(r);options=self.options();options['weight_set']=None
  with self.assertRaisesRegex(ValueError,'Weighted-switch'):connected.advance_combat_update(r,**options)
  self.assertEqual(self.snapshot(r),before)
 def terminal(self):
  source=end_fixture.EncounterEndRuntimeTests();r=source.fixture(enter=False)
  r.native_round_record_index=0
  options=self.options();options.update(encounter_finish_profile=source.module(),stop_before_states=(47,))
  return r,options
 def test_actual_lethal_death_completion_runs_cleanup_and_stops_before_unimplemented_stage(self):
  r,options=self.terminal()
  self.assertEqual(r.turn_machine.immediate_state,42);self.assertEqual(r.units['b'].health,0)
  result=connected.advance_combat_update(r,**options)
  self.assertEqual(result['immediateStateExecuted'],42);self.assertEqual(result['states'],[44,45,46])
  self.assertEqual(result['inspectionBoundary'],47);self.assertFalse(result['yieldedFrame'])
  self.assertEqual(r.turn_machine.next_state,47);self.assertEqual(r.turn_machine.status,2)
  self.assertEqual(r.round_state.turn_count,1);self.assertEqual(r.native_round_record_index,1)
  self.assertFalse(r.full_encounter_ready)
 def test_late_panned_camera_keeps_original_terminal_state_and_round_counters(self):
  r,options=self.terminal()
  options['boundary_profile']=tail.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',True,True,True,True)
  before=deepcopy((r.units,r.round_state,r.turn_machine,r.trace,r.native_round_record_index))
  with self.assertRaisesRegex(ValueError,'asynchronous'):connected.advance_combat_update(r,**options)
  self.assertEqual(deepcopy((r.units,r.round_state,r.turn_machine,r.trace,r.native_round_record_index)),before)
 def test_suspended_update_does_not_consume_pending_immediate_encounter_end(self):
  r,options=self.terminal();options['loop_suspended']=True
  before=deepcopy((r.round_state,r.turn_machine,r.trace))
  with self.assertRaisesRegex(ValueError,'unsuspended'):connected.advance_combat_update(r,**options)
  self.assertEqual((r.round_state,r.turn_machine,r.trace),before)
 def test_shared_update_routes_actual_completed_encounter_after_recovery(self):
  source=route_fixture.EncounterRouteRuntimeTests();r=source.runtime();options=self.options()
  route_options=source.options(2);route_options.pop('finish_profile')
  options.update(encounter_finish_profile=end_fixture.EncounterEndRuntimeTests().module(),post_encounter_observer=lambda shadow:route_options,stop_before_states=(51,))
  result=connected.advance_combat_update(r,**options)
  self.assertEqual(result['states'],[47]);self.assertEqual(result['inspectionBoundary'],51)
  self.assertEqual(r.native_current_encounter_id,'2');self.assertEqual(r.units['a'].health,6000)
  self.assertFalse(r.full_encounter_ready)
 def test_shared_final_outcome_stops_before_result_handling_without_submission(self):
  source=route_fixture.EncounterRouteRuntimeTests();r=source.runtime();options=self.options()
  route_options=source.options(1);route_options.pop('finish_profile')
  options.update(encounter_finish_profile=end_fixture.EncounterEndRuntimeTests().module(),post_encounter_observer=lambda shadow:route_options,stop_before_states=(134,))
  result=connected.advance_combat_update(r,**options)
  self.assertEqual(result['states'],[47,50]);self.assertEqual(result['inspectionBoundary'],134)
  self.assertEqual(r.turn_machine.next_state,134);self.assertEqual(r.turn_machine.core_status,1)
  self.assertEqual(r.units['a'].health,7000);self.assertEqual(r.native_current_encounter_id,'2')
  terminal=[row for row in r.trace if row.get('action')=='native terminal outcome stage executed']
  self.assertEqual(len(terminal),1);self.assertFalse(terminal[0]['resultSubmitted'])
  self.assertFalse(r.full_encounter_ready)
 def test_shared_headless_victory_reaches_send_boundary_without_sending(self):
  source=route_fixture.EncounterRouteRuntimeTests();r=source.runtime();options=self.options()
  route_options=source.options(1);route_options.pop('finish_profile')
  options.update(encounter_finish_profile=end_fixture.EncounterEndRuntimeTests().module(),post_encounter_observer=lambda shadow:route_options,battle_end_profile=battle_end.PveOutcomeProfile('BattleControllerPveModule',False,True),stop_before_states=(93,))
  result=connected.advance_combat_update(r,**options)
  self.assertEqual(result['states'],[47,50,134,135,90]);self.assertEqual(result['inspectionBoundary'],93)
  self.assertEqual(r.units['a'].health,7000);self.assertEqual(r.turn_machine.core_status,1)
  self.assertFalse(r.full_encounter_ready)
  self.assertTrue(all(not row['resultSubmitted'] for row in r.trace if 'resultSubmitted' in row))
 def test_player_policy_and_real_subscribers_cannot_be_omitted(self):
  for field,value in (('player_move_provider',None),('round_start_subscribers',None),('round_start_subscribers',('CountDownHeadlessTimer.OnRoundStarted',))):
   r=self.runtime();before=self.snapshot(r);options=self.options();options[field]=value
   with self.subTest(field=field),self.assertRaises(ValueError):connected.advance_combat_update(r,**options)
   self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
