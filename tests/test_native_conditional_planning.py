"""Read-only root-context forecasts; actual counters still come from execution."""
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from copy import deepcopy
import journey_lifecycle as lifecycle
import journey_player_policy as policy
import journey_combat as combat
import test_native_heal_over_time as hot_fixture
import test_journey_player_policy as player_fixture

HOT=hot_fixture.TAG

class NativeConditionalPlanningTests(unittest.TestCase):
 def runtime(self,affliction=None):
  fixture=hot_fixture.NativeHealOverTimeTests();r=fixture.runtime()
  if affliction:fixture.afflict(r,affliction,target='b')
  r.configure_native_turn_state(lifecycle.TurnMachine('a',status=1))
  r.native_opening_targets={'a':'c','b':'c','c':'a'}
  r.start_round();r.begin_turn('a',0);r.round_state.move_started=True
  return r
 def snapshot(self,r):return player_fixture.ObjectivePlayerPolicyTests().snapshot(r)+deepcopy((r.battle_statistics,r.native_rng.calls))
 def choose(self,r,**options):return player_fixture.ObjectivePlayerPolicyTests().choose(r,HOT,**options)
 def forecast(self,r,refs):return policy._root_counter_potential(r,'a','c',r.native_ability_context,refs)
 def test_clean_squad_does_not_advertise_impossible_hot_or_spend_a_special(self):
  r=self.runtime();before=self.snapshot(r)
  with self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'No ready'):self.choose(r)
  self.assertEqual(self.snapshot(r),before)
  choice=self.choose(r,allow_basic_fallback=True)
  self.assertEqual(choice.ability,hot_fixture.BASIC);self.assertTrue(choice.basic_fallback)
  self.assertEqual(choice.potential,(0,));self.assertEqual(self.snapshot(r),before)
 def test_one_actual_dot_has_one_potential_then_one_executed_application(self):
  r=self.runtime('basicability_nightsisterinitiate');before=self.snapshot(r)
  choice=self.choose(r);self.assertEqual(choice.potential,(1,));self.assertEqual(self.snapshot(r),before)
  player_fixture.ObjectivePlayerPolicyTests().provider(HOT)(r,'a',lambda move:None)
  self.assertEqual(r.criteria.effects[HOT],1)
 def test_repeated_dispel_roots_do_not_count_the_same_removed_dot_twice(self):
  r=self.runtime('basicability_gamorreanguard');before=self.snapshot(r)
  choice=self.choose(r);self.assertEqual(choice.potential,(2,));self.assertEqual(self.snapshot(r),before)
  player_fixture.ObjectivePlayerPolicyTests().provider(HOT)(r,'a',lambda move:None)
  self.assertEqual(r.criteria.effects[HOT],2)
 def test_unknown_damage_result_does_not_become_known_zero_context(self):
  r=self.runtime();before=self.snapshot(r)
  refs=[{'id':'basicability_zaalbar_damage_u06'},{'id':hot_fixture.HOT}]
  potential=self.forecast(r,refs)
  self.assertEqual(potential[HOT],2) # Conservative potential, not promised hits.
  self.assertEqual(self.snapshot(r),before)
 def test_chance_dispel_does_not_become_a_guaranteed_forecast(self):
  r=self.runtime();r.units['c'].categories.add('selftag_zamwesell');before=self.snapshot(r)
  refs=[{'id':'contractability_zamwesell_dispel'},{'id':hot_fixture.HOT}]
  self.assertEqual(self.forecast(r,refs)[HOT],2)
  self.assertEqual(self.snapshot(r),before)
 def test_unfiltered_active_tag_count_stays_unknown_after_a_possible_added_buff(self):
  r=self.runtime()
  # Controlled native-shape query fixture; no account/ability outcome claim.
  query='planning-unfiltered-tag-query'
  r.data=dict(r.data,effect=dict(r.data['effect']))
  r.data['effect'][query]=dict(id=query,type=11,param=['COUNT_ACTIVE_EFFECTS'],target=[dict(unitSelect=1,battleSide=2,healthState=2,battleDeploymentState=2)])
  before=self.snapshot(r)
  refs=[{'id':'generic_accuracy_buff_self'},{'id':query},{'id':hot_fixture.HOT}]
  self.assertEqual(self.forecast(r,refs)[HOT],2)
  self.assertEqual(self.snapshot(r),before)
 def test_missing_context_indices_stop_planning_without_any_runtime_mutation(self):
  r=self.runtime();before=self.snapshot(r)
  with self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'context index'):
   self.forecast(r,[{'id':hot_fixture.HOT,'contextIndex':[99]}])
  self.assertEqual(self.snapshot(r),before)
 def test_b2_conditional_debuff_is_not_ready_until_actual_target_lock_exists(self):
  fixture=player_fixture.ObjectivePlayerPolicyTests();r=fixture.runtime('basicability_b2superbattledroid',0)
  before=self.snapshot(r)
  with self.assertRaisesRegex(policy.UnsupportedPlayerPolicy,'No ready'):
   fixture.choose(r,'featcounter_crit_damage_debuff')
  self.assertEqual(self.snapshot(r),before)
  refs=combat.ability_plan('basicability_b2superbattledroid',0,r.data)['references']
  options=dict(objective_provider=lambda r,owner:(policy.ObjectiveCounter('effects','featcounter_crit_damage_debuff',100),),evaluation=player_fixture.opening_fixture.frame,auto_status=1,allow_basic_fallback=True,context_provider=player_fixture.captures)
  choice=policy.objective_player_provider(**options)(r,'a',lambda move:None)
  self.assertTrue(choice.basic_fallback)
  self.assertIn('target_lock',r.units['b'].tags)
  self.assertEqual(r.criteria.effects.get('featcounter_crit_damage_debuff',0),0)
  forecast=policy._root_counter_potential(r,'a','b',r.native_ability_context,refs)
  self.assertEqual(forecast['featcounter_crit_damage_debuff'],1)
  self.assertFalse(r.full_encounter_ready)

if __name__=='__main__':unittest.main()
