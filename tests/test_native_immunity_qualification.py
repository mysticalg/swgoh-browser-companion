"""Native tag-indexed immunity qualifies each incoming effect independently."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure
import journey_combat as j

ABILITY='specialability_zamwesell01'


class NativeImmunityQualificationTests(unittest.TestCase):
 def runtime(self,affected):
  r=configure(j.CombatRuntime([unit('zam'),unit('enemy','opponent')]),allow_chance=False)
  effect=dict(id='observed-immunity',type=6,param=['UNRESISTABLE'],effectedTag=[dict(tag=tag) for tag in affected],descriptiveTag=[dict(tag='immunity-marker')],target=[dict(unitSelect=4,battleSide=2)])
  r.data=dict(r.data,effect=dict(r.data['effect'],**{effect['id']:effect}));r.scripts.effects=r.data['effect']
  r.units['enemy'].effects.append(j.Persistent(effect['id'],{'immunity-marker'},set(affected),kind=6))
  r.units['enemy'].refresh_tags();allow(r.units['zam'],ABILITY,-1,'special')
  return r

 def test_matching_immunity_filters_bomb_effect_but_preserves_other_ability_effects(self):
  r=self.runtime(('bomb_debuff',));r.execute_seeded_character_ability('zam',ABILITY)
  self.assertNotIn('bomb_debuff',r.units['enemy'].tags)
  self.assertEqual(r.criteria.effects.get('featcounter_bomb_debuff',0),0)
  self.assertTrue(any(row.get('action')=='native stat queried' for row in r.trace))
  self.assertFalse(r.full_encounter_ready)

 def test_unrelated_and_empty_immunity_tags_do_not_block_bomb_application(self):
  for affected in ((),('unrelated-native-tag',)):
   with self.subTest(affected=affected):
    r=self.runtime(affected);r.execute_seeded_character_ability('zam',ABILITY)
    self.assertIn('bomb_debuff',r.units['enemy'].tags)
    self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],1)

 def test_unknown_immunity_tracker_never_guesses_absence_or_changes_rng(self):
  r=self.runtime(('bomb_debuff',));r.units['enemy'].effects[0].affected.clear()
  before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'immunity tracker provenance'):
   r.execute_seeded_character_ability('zam',ABILITY)
  self.assertEqual((r.units,r.trace,r.native_rng.seed),before)


if __name__=='__main__':unittest.main()
