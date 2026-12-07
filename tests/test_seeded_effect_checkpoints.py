"""Captured module-boundary RNG, not a seed-correct whole ability/encounter."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
import journey_combat as j
import journey_resistance as resistance
from journey_rng import JavaRandom
from test_thermal_combat import CONSTANTS,DAMAGE,HANDLER,ABILITY

QUERY='query_attackdamage_self_INSTANT'

def raw_rng(state):
 rng=JavaRandom(0);rng.seed=state;return rng

class SeededCheckpointTests(unittest.TestCase):
 def runtime(self,data=None):
  r=j.CombatRuntime([unit('zam'),unit('foe','opponent',**{'18':.5})],data=data)
  r.configure_native_random_state(12345678)
  r.configure_native_critical_constants(CONSTANTS,allow_chance_mechanics=True)
  return r
 def test_original_query100_consumes_its_native_chance_draw(self):
  r=self.runtime();expected=raw_rng(r.native_rng.seed);roll=expected.next_int(100)
  result=r.replay_seeded_effect_checkpoint(QUERY,'zam',qualified_targets=['zam'])
  self.assertEqual(result,[{'zam':1000}]);self.assertEqual(r.native_rng.seed,expected.seed)
  draws=[x for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual([(x['kind'],x['roll']) for x in draws],[('chanceRoll',roll)])
  self.assertFalse(r.native_draw_order_verified);self.assertFalse(r.full_encounter_ready)
 def test_query_failure_records_zero_and_still_advances_rng(self):
  original=j.catalogue();data=dict(original,effect=dict(original['effect']))
  data['effect'][QUERY]={**data['effect'][QUERY],'chance':0}
  r=self.runtime(data);expected=raw_rng(r.native_rng.seed);expected.next_int(100)
  self.assertEqual(r.replay_seeded_effect_checkpoint(QUERY,'zam',qualified_targets=['zam']),[{'zam':0}])
  self.assertEqual(r.native_rng.seed,expected.seed)
 def test_evasion_or_immunity_excluded_target_is_not_reintroduced(self):
  r=self.runtime();before=r.native_rng.seed
  self.assertEqual(r.replay_seeded_effect_checkpoint(QUERY,'zam',qualified_targets=[]),[{}])
  self.assertEqual(r.native_rng.seed,before)
 def test_percentage_damage_checkpoint_draws_chance_then_critical_and_returns_float_damage(self):
  r=self.runtime();expected=raw_rng(r.native_rng.seed);expected.next_int(100);roll=expected.next_int(100)
  result=r.replay_seeded_effect_checkpoint(DAMAGE,'foe',qualified_targets=['foe'],source='zam')
  critical=j.critical_roll(.1,roll);damage=2250 if critical else 1500
  self.assertEqual(result,[{'foe':damage}]);self.assertEqual(r.units['foe'].health,10000-damage)
  self.assertEqual(r.native_rng.seed,expected.seed)
  self.assertEqual([x['kind'] for x in r.trace if x.get('action')=='native random draw'],['chanceRoll','criticalRoll'])
 def test_battle_mode_disabled_skips_critical_draw_after_effect_chance(self):
  r=self.runtime();r.configure_native_critical_constants(CONSTANTS,allow_chance_mechanics=False)
  expected=raw_rng(r.native_rng.seed);expected.next_int(100)
  self.assertEqual(r.replay_seeded_effect_checkpoint(DAMAGE,'foe',qualified_targets=['foe'],source='zam'),[{'foe':1500}])
  self.assertEqual(r.native_rng.seed,expected.seed)
 def test_original_bomb_application_draws_chance_then_stat_derived_resistance(self):
  r=self.runtime();r.units['zam'].stats['17']=.4
  r.configure_native_resistance(resistance.BUILD_0411,allow_chance_mechanics=True,allies_by_unit={id:[] for id in r.units})
  expected=raw_rng(r.native_rng.seed);expected.next_int(100);roll=expected.next_int(100)
  chance=resistance.unit_resistance_chance(r.units['zam'],r.units['foe'],resistance.BUILD_0411)
  resisted=resistance.resisted_roll(chance,roll)
  r.replay_seeded_effect_checkpoint(HANDLER,'zam',qualified_targets=['foe'])
  self.assertEqual('bomb_debuff' in r.units['foe'].tags,not resisted)
  self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],1)
  self.assertEqual(r.native_rng.seed,expected.seed)
 def test_multitarget_chance_order_precedes_native_tie_reversing_application_sort(self):
  r=j.CombatRuntime([unit('zam'),unit('a','opponent'),unit('b','opponent'),unit('c','opponent')])
  for id,priority in [('a',1),('b',1),('c',0)]:r.units[id].squad_position_priority=priority
  r.configure_native_random_state(12345678)
  r.configure_native_resistance(resistance.BUILD_0411,allow_chance_mechanics=True,allies_by_unit={id:[] for id in r.units})
  expected=raw_rng(r.native_rng.seed)
  for _ in range(6):expected.next_int(100)
  r.replay_seeded_effect_checkpoint(HANDLER,'zam',qualified_targets=['a','b','c'])
  draws=[(x['target'],x['kind']) for x in r.trace if x.get('action')=='native random draw']
  self.assertEqual(draws,[('a','chanceRoll'),('b','chanceRoll'),('c','chanceRoll'),('c','resistanceRoll'),('b','resistanceRoll'),('a','resistanceRoll')])
  self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],3)
  self.assertEqual(r.native_rng.seed,expected.seed)
 def test_missing_configuration_rolls_back_rng_stats_and_trace(self):
  r=self.runtime();before=dict(units=deepcopy(r.units),trace=deepcopy(r.trace),seed=r.native_rng.seed)
  with self.assertRaisesRegex(j.UnsupportedCombat,'resisted'):
   r.replay_seeded_effect_checkpoint(HANDLER,'zam',qualified_targets=['foe'])
  self.assertEqual(r.units,before['units']);self.assertEqual(r.trace,before['trace']);self.assertEqual(r.native_rng.seed,before['seed'])
 def test_triggered_child_cannot_silently_skip_its_random_selection_checkpoint(self):
  r=self.runtime()
  r._effect('basicability_zamwesell_quicken_handler_BASE','zam','foe',[],[],j.DecisionTape())
  before=dict(units=deepcopy(r.units),trace=deepcopy(r.trace),seed=r.native_rng.seed)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Triggered-effect selection/evasion'):
   r.replay_seeded_effect_checkpoint(DAMAGE,'foe',qualified_targets=['foe'],source='zam')
  self.assertEqual(r.units,before['units']);self.assertEqual(r.trace,before['trace']);self.assertEqual(r.native_rng.seed,before['seed'])
 def test_whole_ability_and_lifecycle_cannot_bypass_missing_prepasses(self):
  r=self.runtime();allow(r.units['zam'],ABILITY,-1,'special');before=r.native_rng.seed
  with self.assertRaisesRegex(j.UnsupportedCombat,'selection/evasion random prepass'):r.execute('zam',ABILITY,native_rolls=True)
  with self.assertRaisesRegex(j.UnsupportedCombat,'selection/evasion random prepass'):r.dispatch_lifecycle(25,'foe',native_rolls=True)
  self.assertEqual(r.native_rng.seed,before)
 def test_ambiguous_or_unqualified_target_checkpoints_are_rejected(self):
  for targets in (['zam','foe'],['foe']):
   r=self.runtime();before=r.native_rng.seed
   with self.assertRaises(j.UnsupportedCombat):r.replay_seeded_effect_checkpoint(QUERY,'zam',qualified_targets=targets)
   self.assertEqual(r.native_rng.seed,before)
 def test_damage_context_is_float_damage_even_when_protection_absorbs_it(self):
  r=self.runtime();r.units['foe'].stats['28']=5000;r.units['foe'].protection=5000
  result=r.replay_seeded_effect_checkpoint(DAMAGE,'foe',qualified_targets=['foe'],source='zam')
  self.assertGreater(result[0]['foe'],0);self.assertEqual(r.units['foe'].health,10000)
  self.assertEqual(r.units['foe'].protection,5000-int(result[0]['foe']))

if __name__=='__main__':unittest.main()
