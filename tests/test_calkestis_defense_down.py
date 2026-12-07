"""Original Cal ability graph under controlled component-test conditions.

These tests establish effect execution and local counters, never a live clear.
"""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure

class CalDefenseDownTests(unittest.TestCase):
 def runtime(self):
  # This catalogue context tier is the first with both defensive modifiers.
  # A durable target prevents lethal damage from removing effect targets.
  caster=unit('cal')
  enemy=unit('foe','opponent',health=1000000,**{'1':1000000,'8':1500,'9':600})
  allow(caster,'basicability_calkestis',2)
  return configure(combat.CombatRuntime([caster,enemy]),allow_chance=False)

 def test_original_overhead_slash_applies_both_modifiers_but_counts_one_attempt(self):
  runtime=self.runtime()
  runtime.execute_seeded_character_ability('cal','basicability_calkestis',2,'foe')
  enemy=runtime.units['foe']
  self.assertGreater(enemy.health,0)
  self.assertEqual((enemy.stat(8),enemy.stat(9)),(750,300))
  self.assertIn('armor_debuff',enemy.tags)
  self.assertIn('suppression_debuff',enemy.tags)
  self.assertEqual(runtime.criteria.effects['featcounter_armor_debuff'],1)
  self.assertEqual(runtime.criteria.abilities['basicability_calkestis'],1)

 def test_defensive_ratings_restore_when_original_one_turn_effects_expire(self):
  runtime=self.runtime()
  runtime.execute_seeded_character_ability('cal','basicability_calkestis',2,'foe')
  runtime.dispatch_lifecycle(32,'foe')
  self.assertEqual(runtime.units['foe'].stat(8),750)
  runtime.dispatch_lifecycle(25,'foe')
  runtime.dispatch_lifecycle(32,'foe')
  self.assertEqual((runtime.units['foe'].stat(8),runtime.units['foe'].stat(9)),(1500,600))
  self.assertNotIn('armor_debuff',runtime.units['foe'].tags)
  self.assertNotIn('suppression_debuff',runtime.units['foe'].tags)
  self.assertEqual(runtime.criteria.effects['featcounter_armor_debuff'],1)

if __name__=='__main__':unittest.main()
