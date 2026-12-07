import unittest
from test_journey_combat import unit
import journey_combat as j
import journey_damage as damage

class ThermalStatQueryTests(unittest.TestCase):
 def test_critical_query_uses_physical_or_special_protocol_family(self):
  a=unit('a',**{'14':50,'15':80,'21':.1,'22':.2})
  b=unit('b','opponent',**{'39':10,'40':20,'35':.05,'36':.1})
  constants=dict(rating_mod=100,level_min=0,level_max=0,per_level=0,base_chance=0)
  self.assertAlmostEqual(damage.unit_critical_chance(a,b,2,constants),.45,places=6)
  self.assertAlmostEqual(damage.unit_critical_chance(a,b,3,constants),.7,places=6)
  self.assertIsNone(damage.unit_critical_chance(a,b,1,{}))
 def test_runtime_percentage_damage_truncates_native_max_health(self):
  r=j.CombatRuntime([unit('a'),unit('b','opponent',health=1000,**{'1':1003.75})])
  e=dict(id='percentage-test',param=['DAMAGE_HEALTH_PERCENTAGE','NO_COUNTER_ATTACK','NO_HEALTH_STEAL'],multiplierAmountDecimal=5000)
  r._damage(e,r.units['a'],r.units['b'],j.DecisionTape())
  self.assertEqual(r.units['b'].health,499)
  self.assertEqual(next(row['damage'] for row in r.trace if row.get('action')=='damage'),501.5)
 def test_original_thermal_queries_return_target_stats_into_result_context(self):
  r=j.CombatRuntime([unit('a',**{'6':123.5,'7':77.25}),unit('b','opponent')]);context=[]
  for id in ('query_attackdamage_self_INSTANT','query_abilitypower_self_INSTANT'):
   j.validate_effect(r.data['effect'],id);r._effect(id,'a',None,context,[],j.DecisionTape())
  self.assertEqual(context,[{'a':123.5},{'a':77.25}]);self.assertEqual(r.units['a'].health,10000)
 def test_absent_native_target_is_not_fabricated(self):
  r=j.CombatRuntime([unit('a')]);r.units['a'].deployed=False;context=[]
  r._effect('query_attackdamage_self_INSTANT','a',None,context,[],j.DecisionTape())
  self.assertEqual(context,[{}])
