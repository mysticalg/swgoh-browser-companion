import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_damage as damage

class NativeDamageScalarTests(unittest.TestCase):
 def test_percentage_branch_replaces_source_damage_and_truncates_health(self):
  self.assertEqual(damage.contextual_source_damage(999999,1000.75,.25,0,0,True),250)
  self.assertEqual(damage.contextual_source_damage(1,1000,.25,.5,.5,True),500)
 def test_ordinary_context_multiplies_source_damage(self):
  self.assertEqual(damage.contextual_source_damage(200,1000,.25,.5,.5),250)
  self.assertEqual(damage.contextual_source_damage(200,1000,.25,0,0),200)
 def test_native_character_mitigation_uses_attacker_level(self):
  # Read native instruction order: armor / (armor + attackerLevel*7.5).
  self.assertAlmostEqual(damage.mitigation(2,60,53),450/503,places=7)
  self.assertGreater(damage.mitigation(2,85,53),damage.mitigation(2,60,53))
 def test_target_percent_penetration_combines_with_flat_before_clamp(self):
  self.assertEqual(damage.mitigation(2,60,100,100),1)
  self.assertEqual(damage.mitigation(2,60,100,50,.5),1)
  self.assertAlmostEqual(damage.mitigation(3,60,100,0,.5),450/500,places=6)
  self.assertEqual(damage.mitigation(2,60,-20),1)
 def test_native_ship_level_offset_and_mitigation_cap(self):
  self.assertAlmostEqual(damage.mitigation(2,60,100,combat_type=2),600/700,places=7)
  self.assertAlmostEqual(damage.mitigation(2,60,1000000),.1,places=6)
  self.assertEqual(damage.mitigation(1,60,1000000),1)
 def test_critical_bonus_is_distinct_from_displayed_base(self):
  self.assertEqual(damage.critical_multiplier(),1.5)
  self.assertEqual(damage.critical_multiplier(.5,.25),1.75)
  self.assertEqual(damage.critical_multiplier(0,5),1)
 def test_unknown_inputs_are_not_executed(self):
  with self.assertRaises(ValueError):damage.mitigation(0,60,100)
  with self.assertRaises(ValueError):damage.mitigation(2,60,float('nan'))
  with self.assertRaises(ValueError):damage.critical_multiplier(float('inf'))

if __name__=='__main__':unittest.main()
