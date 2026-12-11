"""Original Mara Jade graph: Vulnerable stats, attempt counter and expiry.

Seeded offline component evidence; no battle result or live counter submission.
"""
import unittest
import test_native_multiple_target_rules as multi_fixture
import journey_combat as combat
from test_seeded_thermal_ability import configure
from test_journey_combat import allow
from test_thermal_combat import CONSTANTS
from journey_damage import unit_critical_chance,critical_roll

ABILITY='specialability_marajade01'
TAG='featcounter_vulnerable_debuff'

class NativeVulnerableTests(unittest.TestCase):
 def runtime(self,seed=1):
  r,_=multi_fixture.NativeMultipleTargetRuleTests().mara()
  configure(r,state=seed,allow_chance=True)
  # An explicit existing bypass category isolates resistance and crit draws.
  for u in r.units.values():u.categories.add('cannot_evade')
  allow(r.units['caster'],ABILITY,6,'special');r.units['caster'].cooldowns[ABILITY]=0
  allow(r.units['caster'],'basicability_zaalbar',5)
  return r
 def apply(self,r):r.execute_seeded_character_ability('caster',ABILITY,6,'x')
 def test_full_original_graph_applies_both_halves_but_counts_one_attempt(self):
  r=self.runtime();self.apply(r)
  self.assertEqual(r.criteria.effects[TAG],1)
  self.assertEqual((r.units['x'].stat(35),r.units['x'].stat(36)),(-5000,-5000))
  ids={p.id for p in r.units['x'].effects}
  self.assertIn('generic_vulnerable_debuff_attack_mental',ids)
  self.assertIn('generic_vulnerable_abilitypower_debuff',ids)
  self.assertFalse(r.full_encounter_ready)
 def test_resisted_first_half_counts_attempt_without_applying_either_half(self):
  r=self.runtime(12345678);self.apply(r)
  self.assertEqual(r.criteria.effects[TAG],1)
  self.assertEqual((r.units['x'].stat(35),r.units['x'].stat(36)),(0,0))
  self.assertFalse(any('vulnerable' in p.id for p in r.units['x'].effects))
 def test_both_damage_families_query_vulnerable_and_actual_followup_crits(self):
  r=self.runtime();self.apply(r)
  for dtype,family in ((2,'physical'),(3,'special')):
   chance=unit_critical_chance(r.units['caster'],r.units['x'],dtype,CONSTANTS[family])
   self.assertGreater(chance,1)
   self.assertTrue(all(critical_roll(chance,roll) for roll in range(100)))
  r.execute_seeded_character_ability('caster','basicability_zaalbar',5,'x')
  hits=[row for row in r.trace if row.get('action')=='damage' and row['effect'].startswith('basicability_zaalbar')]
  self.assertTrue(hits);self.assertTrue(all(row['critical'] for row in hits))
  self.assertEqual(r.units['x'].stat(35),-5000)
 def test_full_target_turn_expires_both_modifiers_not_an_unpaired_end(self):
  r=self.runtime();self.apply(r)
  r.replay_seeded_lifecycle_checkpoint(32,'x')
  self.assertEqual((r.units['x'].stat(35),r.units['x'].stat(36)),(-5000,-5000))
  r.replay_seeded_lifecycle_checkpoint(25,'x');r.replay_seeded_lifecycle_checkpoint(32,'x')
  self.assertEqual((r.units['x'].stat(35),r.units['x'].stat(36)),(0,0))
  self.assertEqual(r.criteria.effects[TAG],1)
  self.assertFalse(any('vulnerable' in p.id for p in r.units['x'].effects))
 def test_native_general_avoidance_remains_additive_not_a_blanket_forced_crit(self):
  r=self.runtime();self.apply(r)
  # Original Guard module, isolated through the supported root phase. This
  # checks active alias contributions, not the whole Chewbacca unique.
  r.units['x'].categories.add('selftag_hansolo')
  id='uniqueability_chewbaccalegendary01_mark_hansolo'
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._prepare_native_ability('y','basicability_fulcrumahsoka',{'references':[{'id':id}]},'caster',tape)
  tape.root_effect=('y',id,0)
  r._effect(id,'y','caster',[],[],tape)
  self.assertEqual((r.units['x'].stat(35),r.units['x'].stat(36)),(94999,94999))
  for dtype,family in ((2,'physical'),(3,'special')):
   chance=unit_critical_chance(r.units['caster'],r.units['x'],dtype,CONSTANTS[family])
   self.assertFalse(any(critical_roll(chance,roll) for roll in range(100)))

if __name__=='__main__':unittest.main()
