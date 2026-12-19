"""Actual Zam evasion subgraph and context-filter source boundary cases."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure
import journey_combat as j
import journey_evasion as evasion


class NativeContextFilterTests(unittest.TestCase):
 def runtime(self):
  return configure(j.CombatRuntime([unit('zam'),unit('a','opponent'),unit('b','opponent')]),allow_chance=False)

 def test_full_original_zam_special02_changes_both_evasion_families(self):
  r=self.runtime();ability='specialability_zamwesell02';allow(r.units['zam'],ability,0,'special')
  r.execute_seeded_character_ability('zam',ability,0,selected='a')
  for id in ('a','b'):
   self.assertEqual((r.units[id].stat(19),r.units[id].stat(20)),(-.25,-.25))
   for kind in (2,3):
    self.assertAlmostEqual(evasion.unit_evasion_chance(r.units['zam'],r.units[id],kind,evasion.BUILD_0411),-.23,places=6)
  self.assertIn('evasion_down_part1',r.units['a'].tags)
  self.assertFalse(r.full_encounter_ready)

 def fixture(self,r,query_effects):
  effect=deepcopy(r.data['effect']['specialability_zamwesell02_deflectiondown_BASE'])
  effects=dict(r.data['effect']);effects[effect['id']]=effect
  abilities=dict(r.data['ability']);abilities['filter-fixture']=dict(abilityType=7,effectReference=[dict(id=effect['id'])])
  r.data=dict(r.data,effect=effects,ability=abilities);r.scripts.effects=effects
  tape=j.DecisionTape()
  r._effect(effect['id'],'zam','a',query_effects,[],tape)

 def test_context_filter_keeps_negative_nonzero_but_removes_missing_zero_and_tiny(self):
  for context,expected in [({'a':1,'b':0},('a',)),({'a':-1},('a',)),({'a':.0000005,'b':.000001},('b',)),({},())]:
   with self.subTest(context=context):
    r=self.runtime();self.fixture(r,[context])
    self.assertEqual(tuple(id for id in ('a','b') if r.units[id].stat(20)==-.25),expected)

 def test_context_filter_sums_selected_contexts_per_target_with_float32_rounding(self):
  r=self.runtime();effect=deepcopy(r.data['effect']['specialability_zamwesell02_deflectiondown_BASE'])
  effect['contextIndex']=[0,1]
  r.data=dict(r.data,effect=dict(r.data['effect'],**{effect['id']:effect}))
  r._effect(effect['id'],'zam','a',[{'a':1,'b':2},{'a':-1,'b':-1}],[],j.DecisionTape())
  self.assertEqual((r.units['a'].stat(20),r.units['b'].stat(20)),(0,-.25))

 def test_original_mon_mothma_marker_uses_common_per_target_context_filter(self):
  for context,expected in [({'zam':1},True),({'zam':-1},True),({'zam':0},False),({'zam':.0000005},False),({'a':1},False)]:
   with self.subTest(context=context):
    r=self.runtime();id='leaderability_monmothma01_opt_marker'
    j.validate_effect(r.data['effect'],id)
    r._effect(id,'zam','a',[context],[],j.DecisionTape())
    self.assertEqual(any(p.id==id for p in r.units['zam'].effects),expected)
    self.assertFalse(any(p.id==id for name in ('a','b') for p in r.units[name].effects))

 def test_original_contextual_shield_penetration_expires_after_the_move(self):
  r=self.runtime();effect='generic_shieldpen_1move_CE'
  r._effect(effect,'zam','a',[{'zam':1}],[],j.DecisionTape())
  self.assertEqual(r.units['zam'].stat(29),1)
  r._emit(10,'zam')
  self.assertEqual(r.units['zam'].stat(29),0)
  r=self.runtime();r._effect(effect,'zam','a',[{'zam':.0000005}],[],j.DecisionTape())
  self.assertEqual(r.units['zam'].effects,[])


if __name__=='__main__':unittest.main()
