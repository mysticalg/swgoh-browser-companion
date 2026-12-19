"""Original General Kenobi conversion graph and real periodic recovery."""
import unittest
from copy import deepcopy
import test_native_healing_runtime as heal_fixture
import test_journey_player_policy as player_fixture
from test_seeded_thermal_ability import configure
from test_journey_combat import allow
import journey_combat as combat
import journey_move_finish as finish
import journey_lifecycle as lifecycle

ABILITY='specialability_generalkenobi01'
HOT='specialability_generalkenobi01_hot'
TAG='featcounter_heal_over_time'
BASIC='basicability_zaalbar'

class NativeHealOverTimeTests(unittest.TestCase):
 def runtime(self):
  r=configure(heal_fixture.NativeHealingRuntimeTests().runtime(ally=True,health=5000),allow_chance=False)
  r.units['b'].health=5000
  for u in r.units.values():
   u.unit_class=0;u.action_count_min=u.action_count_max=1;u.death_required_for_encounter=True
   allow(u,BASIC,5);u.cooldowns[BASIC]=0
  allow(r.units['a'],ABILITY,0,'special');r.units['a'].cooldowns[ABILITY]=0
  r.configure_native_move_callbacks(finish.OrdinaryPveSpecialProfile('BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule','NoOpAudioSystem'),finish.FreshAbilityObservers(True,0,0))
  return r
 def afflict(self,r,ability='basicability_nightsisterinitiate',target='a'):
  allow(r.units['c'],ability,0,'special' if ability.startswith('special') else 'basic')
  r.units['c'].cooldowns[ability]=0
  r.execute_seeded_character_ability('c',ability,0,target)
 def convert(self,r):r.execute_seeded_character_ability('a',ABILITY,0,'c')
 def hot_count(self,r,id):return sum(p.id==HOT for p in r.units[id].effects)
 def test_no_matching_debuffs_does_not_invent_heal_over_time(self):
  r=self.runtime();self.convert(r)
  self.assertEqual(r.criteria.effects.get(TAG,0),0)
  self.assertFalse(any(self.hot_count(r,id) for id in r.units))
 def test_original_targeted_dot_becomes_hot_only_on_the_afflicted_controller(self):
  r=self.runtime();self.afflict(r)
  self.assertIn('dot_debuff',r.units['a'].tags);self.assertNotIn('dot_debuff',r.units['b'].tags)
  self.convert(r)
  self.assertEqual((self.hot_count(r,'a'),self.hot_count(r,'b')),(1,0))
  self.assertNotIn('dot_debuff',r.units['a'].tags)
  self.assertEqual(r.criteria.effects[TAG],1)
  self.assertFalse(r.full_encounter_ready)
 def test_ticks_heal_at_holder_start_twice_then_expire_and_stop(self):
  r=self.runtime();self.afflict(r);self.convert(r);before=r.units['a'].health
  r.replay_seeded_lifecycle_checkpoint(25,'b')
  self.assertEqual(r.units['a'].health,before)
  for index in (1,2):
   r.replay_seeded_lifecycle_checkpoint(25,'a')
   self.assertEqual(r.units['a'].health,before+1000*index)
  self.assertEqual(self.hot_count(r,'a'),0)
  r.replay_seeded_lifecycle_checkpoint(25,'a')
  self.assertEqual(r.units['a'].health,before+2000)
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,2000)
  self.assertEqual(r.criteria.effects[TAG],1)
 def test_multiple_removed_dot_instances_create_multiple_real_hot_instances(self):
  r=self.runtime();self.afflict(r,'basicability_gamorreanguard');self.convert(r)
  self.assertEqual(self.hot_count(r,'a'),2)
  self.assertEqual(r.criteria.effects[TAG],2)
  before=r.units['a'].health;r.replay_seeded_lifecycle_checkpoint(25,'a')
  self.assertEqual(r.units['a'].health,before+2000)
 def test_original_aoe_dot_conversion_preserves_each_holders_healing_and_creator(self):
  r=self.runtime();self.afflict(r,'specialability_vader02');self.convert(r)
  self.assertEqual((self.hot_count(r,'a'),self.hot_count(r,'b')),(2,2))
  self.assertEqual(r.criteria.effects[TAG],4)
  first,second=r.units['a'].health,r.units['b'].health
  r.replay_seeded_lifecycle_checkpoint(25,'b')
  self.assertEqual((r.units['a'].health,r.units['b'].health),(first,second+2000))
  self.assertEqual(r.battle_statistics.unit_stats['b'].healing_dealt,2000)
  self.assertTrue(any(row.get('action')=='native triggered module initialized' and row['owner']=='b' and row['creator']=='a' for row in r.trace))
 def test_context_filter_sums_by_controller_and_does_not_replace_target_rules(self):
  r=self.runtime();tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  # Controlled original module fixture, not a claimed full General Kenobi cast.
  r._prepare_native_ability('a',BASIC,{'references':[{'id':HOT}]},'c',tape)
  tape.root_effect=('a',HOT,0)
  context=[{'a':1,'b':-1,'c':1},{'a':-1,'b':0,'c':1}]
  r._effect(HOT,'a','c',context,[0,1],tape)
  self.assertEqual((self.hot_count(r,'a'),self.hot_count(r,'b'),self.hot_count(r,'c')),(0,1,0))
  self.assertEqual(r.criteria.effects[TAG],1)
 def test_objective_provider_executes_conversion_and_reports_only_actual_local_counter(self):
  r=self.runtime();self.afflict(r,target='b')
  r.configure_native_turn_state(lifecycle.TurnMachine('a',status=1))
  r.native_opening_targets={'a':'c','b':'c','c':'a'}
  r.start_round();r.begin_turn('a',0);r.round_state.move_started=True
  choice=player_fixture.ObjectivePlayerPolicyTests().provider(TAG)(r,'a',lambda move:None)
  self.assertEqual(choice.ability,ABILITY)
  self.assertEqual(r.criteria.effects[TAG],1)
  row=next(row for row in r.trace if row.get('action')=='objective player move executed')
  self.assertEqual(row['actualLocalCounterChanges'],[1])
  self.assertFalse(row['accountProgressVerified']);self.assertFalse(r.full_encounter_ready)

 def test_equal_stack_conditions_are_distinct_and_shared_instances_remain_guarded(self):
  r=self.runtime();self.afflict(r,'basicability_gamorreanguard');self.convert(r)
  holders=[p for p in r.units['a'].effects if p.id==HOT]
  self.assertEqual(len(holders),2)
  self.assertIsNot(holders[0].trigger_states[0],holders[1].trigger_states[0])
  # An explicitly malformed shared tracker is not mistaken for two clones.
  holders[1].trigger_states[0]=holders[0].trigger_states[0]
  before=deepcopy((r.units,r.criteria,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(combat.UnsupportedCombat,'Shared native condition-instance registration'):
   r.replay_seeded_lifecycle_checkpoint(25,'a')
  self.assertEqual((r.units,r.criteria,r.trace,r.native_rng.seed),before)

if __name__=='__main__':unittest.main()
