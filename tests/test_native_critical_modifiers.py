"""Original critical damage/chance effect graphs, no live result submission."""
import unittest
import test_native_multiple_target_rules as multi_fixture
import test_journey_player_policy as player_fixture
from test_journey_combat import allow
from test_seeded_thermal_ability import configure
from journey_damage import critical_multiplier

BIGGS='basicability_biggsdarklighter'
B2='basicability_b2superbattledroid'
UP='featcounter_crit_damage_buff'
DOWN='featcounter_crit_damage_debuff'
CHANCE='featcounter_attack_crit_buff'

class NativeCriticalModifierTests(unittest.TestCase):
 def runtime(self,seed=None):
  r=multi_fixture.NativeMultipleTargetRuleTests().runtime()
  if seed is not None:
   configure(r,state=seed,allow_chance=True)
   for u in r.units.values():u.categories.add('cannot_evade')
  return r
 def execute(self,r,ability,owner='caster',target='x'):
  allow(r.units[owner],ability,0)
  r.execute_seeded_character_ability(owner,ability,0,target)
 def test_objective_provider_executes_leias_whole_special_and_observes_real_buff(self):
  f=player_fixture.ObjectivePlayerPolicyTests();r=f.runtime('specialability_princessleia01',0,2)
  choice=f.provider(UP)(r,'a',lambda move:None)
  self.assertEqual(choice.ability,'specialability_princessleia01')
  self.assertEqual(r.criteria.effects[UP],1)
  self.assertEqual(r.units['a'].stat(16),.5)
  self.assertEqual(critical_multiplier(r.units['a'].stat(16),0),2)
  self.assertFalse(r.full_encounter_ready)
 def test_biggs_real_critical_triggers_one_random_ally_damage_buff(self):
  r=self.runtime(1);r.units['caster'].stats['21']=1
  self.execute(r,BIGGS)
  self.assertEqual(r.criteria.effects[UP],1)
  holders=[u.id for u in r.units.values() if u.stat(16)==.5]
  self.assertEqual(holders,['ally1'])
  self.assertEqual(r.units['caster'].stat(16),0)
  self.assertTrue(next(row for row in r.trace if row.get('action')=='damage')['critical'])
 def test_noncritical_biggs_hit_does_not_invent_triggered_critical_damage_reward(self):
  r=self.runtime();self.execute(r,BIGGS)
  self.assertEqual(r.criteria.effects.get(UP,0),0)
  self.assertFalse(any(u.stat(16) for u in r.units.values()))
 def test_biggs_chance_success_applies_alias_to_both_damage_families(self):
  r=self.runtime(0x123456789abc);r.units['caster'].stats['21']=1
  self.execute(r,BIGGS)
  self.assertEqual(r.criteria.effects[CHANCE],1)
  self.assertEqual((r.units['caster'].stat(21),r.units['caster'].stat(22)),(1.25,.25))
  # An unpaired end cannot consume a full-turn duration.
  r.replay_seeded_lifecycle_checkpoint(32,'caster')
  self.assertEqual(r.units['caster'].stat(22),.25)
  for _ in range(2):r.replay_seeded_lifecycle_checkpoint(25,'caster');r.replay_seeded_lifecycle_checkpoint(32,'caster')
  self.assertEqual((r.units['caster'].stat(21),r.units['caster'].stat(22)),(1,0))
 def test_biggs_failed_buff_chance_is_still_an_attempt_without_stat_change(self):
  r=self.runtime(1);r.units['caster'].stats['21']=1
  self.execute(r,BIGGS)
  self.assertEqual(r.criteria.effects[CHANCE],1)
  self.assertEqual((r.units['caster'].stat(21),r.units['caster'].stat(22)),(1,0))
  self.assertFalse(any(p.stat==53 for p in r.units['caster'].effects))
 def test_b2_without_target_lock_skips_conditional_debuff_instead_of_counting_it(self):
  r=self.runtime();self.execute(r,B2)
  self.assertEqual(r.criteria.effects.get(DOWN,0),0)
  self.assertEqual(r.units['x'].stat(16),0)
 def test_b2_after_actual_target_lock_reduces_critical_multiplier_then_expires(self):
  r=self.runtime();self.execute(r,'basicability_magnaguard')
  self.assertIn('target_lock',r.units['x'].tags)
  self.execute(r,B2)
  self.assertEqual(r.criteria.effects[DOWN],1)
  self.assertEqual(r.units['x'].stat(16),-.5)
  self.assertEqual(critical_multiplier(r.units['x'].stat(16),0),1)
  self.assertEqual(r.units['y'].stat(16),0)
  for _ in range(2):r.replay_seeded_lifecycle_checkpoint(25,'x');r.replay_seeded_lifecycle_checkpoint(32,'x')
  self.assertEqual(r.units['x'].stat(16),0)
  self.assertEqual(critical_multiplier(r.units['x'].stat(16),0),1.5)
  self.assertEqual(r.criteria.effects[DOWN],1)

if __name__=='__main__':unittest.main()
