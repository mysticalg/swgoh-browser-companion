"""Native original unit-value queries and retained damage contexts; no account I/O."""
import unittest
from copy import deepcopy
import test_native_multiple_target_rules as fixture
from test_journey_combat import allow
import journey_combat as j
import journey_unit_values as values
from journey_damage import f32

class NativeUnitValueTests(unittest.TestCase):
 def runtime(self):return fixture.NativeMultipleTargetRuleTests().runtime()
 def query(self,r,id,context=None):
  context=[] if context is None else context;tape=j.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],j.Persistent('controlled-parent',set(),source='caster'),None,context,tape,None)
  return context[-1]
 def test_original_health_query_returns_fraction_and_clamps_integer_maximum(self):
  r=self.runtime();u=r.units['caster'];u.health=5000;u.stats['1']=10000.75
  id='generic_query_health_current_percentage_self'
  self.assertEqual(self.query(r,id),{'caster':.5})
  u.health=20000;self.assertEqual(self.query(r,id),{'caster':1})
  u.health=-5;self.assertEqual(self.query(r,id),{'caster':0})
 def test_original_raider_special_uses_retained_fraction_in_damage(self):
  r=self.runtime();r.units['caster'].health=5000
  id='specialability_foraider02';allow(r.units['caster'],id,-1,'special')
  r.execute_seeded_character_ability('caster',id,-1,'x')
  rows=[x for x in r.trace if x.get('action')=='damage']
  self.assertEqual(len(rows),3)
  for row in rows:
   self.assertEqual(row['contextValue'],.5)
   value=f32(f32(f32(.5)*f32(.01)+1)*2000)
   spread=int(f32(value*f32(.05)))
   roll=next(x['roll'] for x in r.trace if x.get('effect')==row['effect'] and x.get('target')==row['target'] and x.get('kind')=='varianceRoll')
   self.assertEqual(row['damage'],f32(value+f32(roll-spread)))
  self.assertFalse(r.full_encounter_ready)
 def test_original_protection_query_includes_executed_bonus_shields(self):
  r=self.runtime();u=r.units['caster'];u.stats['28']=100;u.protection=50
  allow(u,'specialability_wampa01',0,'special');r.execute_seeded_character_ability('caster','specialability_wampa01',0,'x')
  pool=j.shields.UnitShieldPool(r.units['caster'])
  self.assertGreater(pool.bonus,0)
  self.assertEqual(self.query(r,'generic_query_protection_current_numerical_self_CE',[{'caster':1}]),{'caster':f32(50+pool.bonus)})
  self.assertEqual(self.query(r,'generic_query_protection_current_percentage_self'),{'caster':f32(f32(50+pool.bonus)/f32(100+pool.maximum_bonus))})
 def test_meter_is_raw_for_numerical_and_fraction_for_percentage(self):
  r=self.runtime();u=r.units['caster'];u.speed_fill=1250
  self.assertEqual(values.query(u,{'SPEED_FILL','CURRENT_NUMERICAL'}),1250)
  self.assertEqual(values.query(u,{'SPEED_FILL','CURRENT_PERCENTAGE'}),1.25)
  self.assertEqual(values.query(u,{'SPEED_FILL','MISSING_NUMERICAL'}),-250)
  self.assertEqual(values.query(u,{'SPEED_FILL','MISSING_PERCENTAGE'}),-.25)
 def test_missing_health_preserves_native_single_precision_order(self):
  u=self.runtime().units['caster'];u.health=3333;u.stats['1']=10000.75
  self.assertEqual(values.query(u,{'HEALTH','MISSING_NUMERICAL'}),6667)
  self.assertEqual(values.query(u,{'HEALTH','MISSING_PERCENTAGE'}),f32(1-f32(f32(3333)/f32(10000))))
 def test_zero_percentage_denominator_is_guarded_without_rng_or_state_commit(self):
  r=self.runtime();r.units['caster'].stats['1']=0
  id='specialability_foraider02';allow(r.units['caster'],id,-1,'special');before=deepcopy((r.units,r.trace,r.native_rng.seed,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'denominator'):r.execute_seeded_character_ability('caster',id,-1,'x')
  self.assertEqual((r.units,r.trace,r.native_rng.seed,r.criteria),before)
 def test_unsupported_level_queries_and_ambiguous_pool_modes_remain_guarded(self):
  r=self.runtime()
  for params in (['ABILITY_LEVEL'],['HEALTH','SHIELD','CURRENT_NUMERICAL'],['HEALTH','CURRENT_NUMERICAL','MISSING_NUMERICAL']):
   e=dict(r.data['effect']['generic_query_health_current_percentage_self'],param=params)
   with self.assertRaises(j.UnsupportedCombat):j.validate_effect({'fixture':e},'fixture')
 def test_chance_failure_returns_zero_without_querying_missing_stat(self):
  r=self.runtime();id='generic_query_health_current_percentage_self';es=dict(r.data['effect']);es[id]=dict(es[id],chance=0);r.data=dict(r.data,effect=es)
  del r.units['caster'].stats['1']
  self.assertEqual(self.query(r,id),{'caster':0})

if __name__=='__main__':unittest.main()
