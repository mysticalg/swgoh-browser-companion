"""Real normal clock selection connected to native opening and damage."""
import unittest
from copy import deepcopy
from dataclasses import replace
import test_journey_opening_runtime as opening
import journey_speed_stage as stage
import journey_speed_runtime as speed
import journey_death_turns as tail

class SpeedRuntimeTests(unittest.TestCase):
 def fixture(self):
  r=opening.OpeningRuntimeTests().fixture(30)
  speed.configure_speed_runtime(r,turn_order=[],version=0)
  return r
 def profile(self):
  return stage.SpeedStageProfile('NoOpBattleView','NoOpGameEventDispatch','BattleDomainSimulationController','BattleControllerCombatTypeCharacterModule','BattleSpotlightNoOpController','GameObjectHeadless',True,True,False)
 def snapshot(self,r):
  return deepcopy((r.units,r.action_states,r.round_state,r.turn_machine,r.trace,r.native_rng.seed,r.native_speed_turn_order))
 def test_speed_selects_actual_actor_then_executes_real_opening_graph(self):
  r=self.fixture();fixture=opening.OpeningRuntimeTests()
  receipt=speed.advance_speed_state(r,self.profile(),evaluation=fixture.evaluation)
  self.assertEqual(receipt,dict(selected='a',requestedState=31,resolution=False))
  self.assertEqual(r.round_state.selected_owner,'a')
  for _ in range(4):fixture.advance(r)
  self.assertEqual(r.turn_machine.next_state,35)
  self.assertLess(r.units['b'].health,10000)
  self.assertEqual(r.battle_statistics.player_turn_count,1)
  self.assertFalse(r.full_encounter_ready)
 def test_ordinary_tie_consumes_actual_seeded_draw(self):
  r=self.fixture();r.units['a'].speed_fill=0;r.units['a'].speed_overflow=0
  r.units['b'].speed_fill=0;r.units['b'].speed_overflow=0
  r.units['b'].stats['5']=r.units['a'].stats['5']
  speed.advance_speed_state(r,self.profile(),evaluation=opening.OpeningRuntimeTests().evaluation)
  draws=[row for row in r.trace if row.get('kind')=='turnTieIndex']
  self.assertEqual(len(draws),1);self.assertEqual(draws[0]['bound'],2)
  self.assertNotEqual(draws[0]['stateBefore'],draws[0]['stateAfter'])
 def test_unlocked_forecast_executes_noop_view_without_changing_clock_or_rng(self):
  locked=self.fixture();unlocked=self.fixture()
  evaluate=opening.OpeningRuntimeTests().evaluation
  expected=speed.advance_speed_state(locked,self.profile(),evaluation=evaluate)
  actual=speed.advance_speed_state(unlocked,replace(self.profile(),turn_order_feature_locked=False),evaluation=evaluate)
  self.assertEqual(actual,expected)
  self.assertEqual((unlocked.units,unlocked.action_states,unlocked.round_state,unlocked.turn_machine,unlocked.native_rng.seed),
                   (locked.units,locked.action_states,locked.round_state,locked.turn_machine,locked.native_rng.seed))
  self.assertTrue(unlocked.native_visual_turn_order_projected)
  view=next(row for row in unlocked.trace if row.get('action')=='native no-op SetTurnOrder called')
  self.assertIs(view['turnOrderFeatureLocked'],False)
  self.assertTrue(view['forecastContentsProjected'])
 def test_late_clock_guard_rolls_back_evaluator_and_list_mutation(self):
  r=self.fixture();r.turn_priority=['b','b'];before=self.snapshot(r)
  with self.assertRaisesRegex(ValueError,'priority'):
   speed.advance_speed_state(r,self.profile(),evaluation=opening.OpeningRuntimeTests().evaluation)
  self.assertEqual(self.snapshot(r),before)
 def test_two_full_nonlethal_turns_connect_clock_opening_counters_and_round_callbacks(self):
  r=self.fixture();fixture=opening.OpeningRuntimeTests()
  r.units['b'].stats['5']=r.units['a'].stats['5']*2
  boundary=tail.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',False,False,False,False)
  selected=[]
  for turn in range(2):
   selected.append(speed.advance_speed_state(r,self.profile(),evaluation=fixture.evaluation)['selected'])
   for _ in range(4):fixture.advance(r)
   r.continue_seeded_native_counter_phase(evaluation=fixture.evaluation)
   self.assertEqual(r.turn_machine.next_state,38)
   for _ in range(4):r.advance_native_turn_tail(native_rolls=True,boundary=boundary)
   self.assertEqual(r.turn_machine.next_state,29)
   speed.advance_round_start_state(r,self.profile(),subscribers=('BattleConditionPriorityController.OnRoundStarted',))
  self.assertEqual(selected,['a','b'])
  self.assertEqual(r.round_state.turn_count,2)
  self.assertLess(r.units['a'].health,10000);self.assertLess(r.units['b'].health,10000)
  self.assertEqual(r.battle_statistics.player_turn_count,1)
  self.assertFalse(r.full_encounter_ready)
 def test_round_start_rejects_registered_timer_and_pending_skip_frame(self):
  r=self.fixture();r.turn_machine.next_state=29;r.round_state.started=False
  before=self.snapshot(r)
  with self.assertRaisesRegex(speed.UnsupportedSpeedRuntime,'subscriber'):
   speed.advance_round_start_state(r,self.profile(),subscribers=('CountDownHeadlessTimer.OnRoundStarted',))
  self.assertEqual(self.snapshot(r),before)
  r.turn_machine.skip_frame_on_next_update=True
  with self.assertRaisesRegex(speed.UnsupportedSpeedRuntime,'frame skip'):
   speed.advance_round_start_state(r,self.profile(),subscribers=('BattleConditionPriorityController.OnRoundStarted',))

if __name__=='__main__':unittest.main()
