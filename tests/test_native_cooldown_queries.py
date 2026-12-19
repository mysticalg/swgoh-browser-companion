"""Original cooldown-query effects, retained context and read-only semantics."""
import sys,unittest
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_cooldown_recovery as c
from journey_damage import f32
import test_native_multiple_target_rules as fixture
from test_journey_combat import allow

class NativeCooldownQueryTests(unittest.TestCase):
 def runtime(self):
  r=fixture.NativeMultipleTargetRuleTests().runtime();r.configure_native_blackboards({id:{} for id in r.units},epsilon=2**-149);return r
 def query(self,r,id,context=None):
  context=[] if context is None else context;tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],j.Persistent('controlled-parent',set(),source='caster'),None,context,tape,None)
  return context
 def test_all_specials_and_uniques_are_included_without_recovery_unique_tag(self):
  rows=(c.CooldownContext('s','special',5,3,('x',)),c.CooldownContext('u','unique',1000,750,('x',)),c.CooldownContext('other','special',5,4,('other',)))
  self.assertEqual(c.query(rows,('x',)),753)
  self.assertEqual(c.query(rows,('x','x')),1506)
  self.assertEqual(c.query(rows,('absent',)),0)
 def test_signed_integer_sum_precedes_each_tag_float_conversion(self):
  rows=(c.CooldownContext('a','special',5,2147483647,('x',)),c.CooldownContext('b','unique',5,1,('x',)))
  self.assertEqual(c.query(rows,('x',)),-2147483648)
  rows=(c.CooldownContext('a','special',5,16777216,('x',)),c.CooldownContext('b','unique',5,1,('y',)),c.CooldownContext('c','unique',5,-16777216,('z',)))
  self.assertEqual(c.query(rows,('x','y','z')),0)
  self.assertEqual(c.query(rows,('x','z','y')),1)
 def test_original_slkr_query_sums_only_actual_matching_owned_contexts(self):
  r=self.runtime();u=r.units['caster']
  for id,value in (('specialability_supremeleaderkyloren01',3),('specialability_generalhux01',2),('specialability_supremeleaderkyloren02',4)):
   allow(u,id,-1,'special');u.cooldowns[id]=value
  before=deepcopy((r.units,r.criteria))
  values=self.query(r,'hiddenability_supremeleaderkyloren01_self_s1_cooldown_query')
  self.assertEqual(values,[{'caster':5.0}]);self.assertEqual((r.units,r.criteria),before)
  self.assertFalse(r.full_encounter_ready)
 def test_original_stance_query_context_updates_original_blackboard_followup(self):
  r=self.runtime();u=r.units['caster'];id='specialability_kiadimundi01'
  allow(u,id,0,'special');u.cooldowns[id]=2
  context=self.query(r,'hiddenability_stance_change_query_cooldown')
  self.query(r,'hiddenability_stance_change_blackboard_set',context)
  self.assertEqual(u.blackboard['stance_change_ability_cooldown'],2)
  self.assertEqual(u.cooldowns[id],2)
 def test_original_stance_unique_and_special_execute_the_real_perform_move_query(self):
  from journey_rng import BattleRandomStreams,JavaRandom
  r=self.runtime();u=r.units['caster'];special='specialability_kiadimundi01';unique='hiddenability_stance_change_handler'
  allow(u,special,0,'special');allow(u,unique,-1,'unique')
  r.native_random_streams=BattleRandomStreams(*(JavaRandom(123) for _ in range(5)));r.native_rng=r.native_random_streams.battle
  r.initialize_seeded_passives(['caster'])
  self.assertIn(('caster',unique),r.opening_applied)
  r.execute_seeded_character_ability('caster',special,0,'x')
  self.assertEqual(r.units['caster'].cooldowns[special],2)
  self.assertEqual(r.units['caster'].blackboard['stance_change_ability_cooldown'],2)
  self.assertTrue(any(x.get('action')=='native ability cooldown queried' for x in r.trace))
  self.assertFalse(r.full_encounter_ready)
 def test_unique_raw_speed_counter_is_not_normalized_or_clamped(self):
  r=self.runtime();u=r.units['caster'];id='controlled-unique'
  definitions=dict(r.data['ability']);definitions[id]=dict(cooldownType=2,cooldown=100,descriptiveTag=[dict(tag='uniqueability_kraytdragon01')],tier=[])
  r.data=dict(r.data,ability=definitions);allow(u,id,-1,'unique');u.cooldowns[id]=1250
  self.assertEqual(self.query(r,'uniqueability_kraytdragon01_enrage_cooldown_query'),[{'caster':1250.0}])
 def test_chance_failure_returns_zero_without_reading_invalid_counter(self):
  r=self.runtime();id='hiddenability_supremeleaderkyloren01_self_s1_cooldown_query'
  effects=dict(r.data['effect']);effects[id]=dict(effects[id],chance=0);r.data=dict(r.data,effect=effects)
  allow(r.units['caster'],'specialability_supremeleaderkyloren01',-1,'special');r.units['caster'].cooldowns['specialability_supremeleaderkyloren01']='unknown'
  self.assertEqual(self.query(r,id),[{'caster':0}])
 def test_unknown_counter_stops_without_seed_or_runtime_commit(self):
  r=self.runtime();id='specialability_supremeleaderkyloren01';allow(r.units['caster'],id,-1,'special');r.units['caster'].cooldowns[id]='unknown'
  ability='query-fixture';definitions=dict(r.data['ability']);definitions[ability]=dict(abilityType=7,effectReference=[dict(id='hiddenability_supremeleaderkyloren01_self_s1_cooldown_query')])
  r.data=dict(r.data,ability=definitions);allow(r.units['caster'],ability)
  before=deepcopy((r.units,r.trace,r.criteria,r.native_rng.seed,r.native_rng.calls))
  with self.assertRaisesRegex(j.UnsupportedCombat,'signed32'):r.execute_seeded_character_ability('caster',ability,-1,'x')
  self.assertEqual((r.units,r.trace,r.criteria,r.native_rng.seed,r.native_rng.calls),before)
 def test_all_pinned_query_definitions_pass_supported_leaf_validation(self):
  r=self.runtime();ids=[id for id,e in r.data['effect'].items() if e.get('type')==25]
  self.assertEqual(len(ids),23)
  for id in ids:j.validate_effect(r.data['effect'],id)
 def test_affected_tag_exclusion_flag_is_not_a_negative_lookup(self):
  r=self.runtime();u=r.units['caster'];ability='specialability_supremeleaderkyloren01';allow(u,ability,-1,'special');u.cooldowns[ability]=2
  id='hiddenability_supremeleaderkyloren01_self_s1_cooldown_query';effects=dict(r.data['effect'])
  effects[id]=dict(effects[id],effectedTag=[dict(tag=ability,exclude=True)]);r.data=dict(r.data,effect=effects)
  self.assertEqual(self.query(r,id),[{'caster':2.0}])
 def test_context_execute_query_skips_when_context_is_zero(self):
  r=self.runtime();id='datacron_character_darthnihilus_002_s2_cooldown_query_CE';context=[{'caster':0.0}]
  before=deepcopy((r.units,r.criteria));self.query(r,id,context)
  self.assertFalse(any(x.get('action')=='native ability cooldown queried' for x in r.trace));self.assertEqual((r.units,r.criteria),before)

 def test_empty_tags_return_zero_and_invalid_input_is_rejected(self):
  self.assertEqual(c.query((),()),0)
  with self.assertRaises(c.UnsupportedCooldownRecovery):c.query((),('',))

if __name__=='__main__':unittest.main()
