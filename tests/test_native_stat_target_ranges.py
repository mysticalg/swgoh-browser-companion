"""Native range-factory precedence and actual health/turn-meter predicates."""
import unittest
from copy import deepcopy
import test_seeded_random_effects as effect_fixture
from test_journey_combat import allow
import journey_combat as combat
import journey_target_rules as ranges


class NativeStatTargetRangeTests(unittest.TestCase):
 def runtime(self):return effect_fixture.SeededRandomEffectTests().runtime()
 def row(self,stat=1,battle=1,low=None,high=None,inclusive=True):
  return dict(stat=stat,battleStat=battle,min=None if low is None else dict(value=low,inclusive=inclusive),max=None if high is None else dict(value=high,inclusive=inclusive))

 def test_recognized_battle_query_wins_over_unit_stat_field(self):
  r=self.runtime();u=r.units['ally1'];u.health=5000;u.stats['2']=999
  row=self.row(stat=2,battle=3,low=400000,high=600000)
  self.assertTrue(ranges.passes_stat_ranges(u,ranges.stat_ranges([row])))
  self.assertEqual(ranges.stat_range_value(u,'battle',3),50)
  self.assertEqual(ranges._health_ranges([row]),[( (40.0,True),(60.0,True) )])
  row['battleStat']=1
  self.assertFalse(ranges.passes_stat_ranges(u,ranges.stat_ranges([row]))) # Strength999, not HP50%.

 def test_unit_query_uses_protocol_stat_ids_not_native_enum_ordinals(self):
  r=self.runtime();u=r.units['caster'];u.stats['28']=750;u.stats['25']=9
  self.assertEqual(ranges.stat_range_value(u,'unit',28),750) # MAX_SHIELD protocol28/native25.
  self.assertTrue(ranges.passes_stat_ranges(u,ranges.stat_ranges([self.row(stat=28,low=7500000,high=7500000)])))

 def test_current_hp_is_clamped_integer_count_not_percent(self):
  r=self.runtime();u=r.units['caster']
  for hp,expected in ((-10,0),(1,1),(2,2),(15000,10000)):
   u.health=hp
   self.assertEqual(ranges.stat_range_value(u,'battle',2),expected)
  u.health=2
  predicate=ranges.stat_ranges([self.row(battle=2,high=10000)])
  self.assertFalse(ranges.passes_stat_ranges(u,predicate)) # 2HP exceeds1HP despite0.02% health.

 def test_original_dark_trooper_one_hp_query_obeys_native_count_threshold(self):
  id='uniqueability_darktrooper01_1_health_query'
  for hp,expected in ((1,{'caster':1.0}),(2,{}),(0,{})):
   with self.subTest(hp=hp):
    r=self.runtime();r.units['caster'].health=hp;r.units['caster'].alive=hp>0
    context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
    r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
    self.assertEqual(context[-1],expected)

 def test_original_wat_handler_qualifies_raw_turn_meter_without_health_proxy(self):
  r=self.runtime();id='uniqueability_wattambor01_bonusturn_handler';r.units['x'].categories.add('selftag_hansolo')
  for fill,expected in ((0,[]),(99,[]),(100,['x']),(1000,['x'])):
   r.units['x'].speed_fill=fill
   self.assertEqual(r._native_qualify(id,'caster',list(r.units),None),expected)

 def test_current_stat_query_includes_real_executed_offense_up(self):
  r=self.runtime();ability='specialability_anakinknight01';allow(r.units['caster'],ability,0,'special');r.units['caster'].cooldowns[ability]=0
  row=self.row(stat=6,low=14000000,high=16000000);parsed=ranges.stat_ranges([row])
  self.assertFalse(ranges.passes_stat_ranges(r.units['caster'],parsed))
  r.execute_seeded_character_ability('caster',ability,0,'x')
  self.assertEqual(r.units['caster'].stat(6),1500)
  self.assertTrue(ranges.passes_stat_ranges(r.units['caster'],parsed))

 def test_ranges_are_anded_and_inclusive_boundaries_are_preserved(self):
  r=self.runtime();u=r.units['caster'];u.speed_fill=100
  rows=[self.row(battle=4,low=1000000),self.row(battle=4,high=1000000)]
  self.assertTrue(ranges.passes_stat_ranges(u,ranges.stat_ranges(rows)))
  rows[1]['max']['inclusive']=False
  self.assertFalse(ranges.passes_stat_ranges(u,ranges.stat_ranges(rows)))

 def test_unknown_queries_nonfinite_values_and_bad_unit_stats_are_guarded(self):
  for row in (self.row(battle=0),self.row(battle=7),self.row(stat=0),self.row(stat=63),self.row(stat=True)):
   with self.assertRaises(ValueError):ranges.stat_ranges([row])
  r=self.runtime();u=r.units['caster'];u.speed_fill=float('nan')
  with self.assertRaises(ValueError):ranges.stat_range_value(u,'battle',4)
  u.stats['6']=float('inf')
  with self.assertRaises(ValueError):ranges.stat_range_value(u,'unit',6)

 def test_turn_meter_percentage_uses_fill_not_overflow_and_does_not_clamp(self):
  r=self.runtime();u=r.units['caster'];u.speed_overflow=9999
  for fill,expected in ((0,0),(250,25),(500,50),(1000,100),(1500,150)):
   u.speed_fill=fill
   self.assertEqual(ranges.stat_range_value(u,'battle',5),expected)
  id='generic_query_below_25pct_turnmeter'
  for fill,expected in ((249,['x']),(250,[]),(1000,[])):
   r.units['x'].speed_fill=fill
   self.assertEqual(r._native_qualify(id,'caster',list(r.units),'x'),expected)

 def test_protection_percentage_counts_real_executed_bonus_grants(self):
  r=self.runtime();u=r.units['caster'];u.stats['28']=10000;u.protection=0
  self.assertEqual(ranges.stat_range_value(u,'battle',6),0)
  query='aimarker_needprotection_ally_check'
  self.assertEqual(r._native_qualify(query,'caster',['caster'],None),['caster'])
  ability='specialability_wampa01';allow(u,ability,0,'special')
  r.execute_seeded_character_ability('caster',ability,0,'x')
  u=r.units['caster'] # Execution commits a validated replacement state.
  self.assertEqual(len(u.bonus_shields),1)
  self.assertEqual(ranges.stat_range_value(u,'battle',6),50)
  self.assertEqual(r._native_qualify(query,'caster',['caster'],None),[]) # Strictly below50%, not permanent protection alone.
  self.assertTrue(ranges.passes_stat_ranges(u,ranges.stat_ranges([self.row(battle=6,low=0,inclusive=False)])))
  u.protection=10000
  self.assertEqual(ranges.stat_range_value(u,'battle',6),100)

 def test_protection_zero_maximum_overfull_and_signed_overflow(self):
  r=self.runtime();u=r.units['caster'];u.protection=100
  for maximum,expected in ((0,0),(-1,0),(50,100),(200,50),(2147483648,0)):
   u.stats['28']=maximum
   self.assertEqual(ranges.stat_range_value(u,'battle',6),expected)
  u.stats['28']=float('nan')
  with self.assertRaises(ValueError):ranges.stat_range_value(u,'battle',6)

 def test_empty_ranges_never_query_unneeded_stats(self):
  class Unit:
   def stat(self,id):raise AssertionError('No native query should occur')
  self.assertTrue(ranges.passes_stat_ranges(Unit(),ranges.stat_ranges([])))


if __name__=='__main__':unittest.main()
