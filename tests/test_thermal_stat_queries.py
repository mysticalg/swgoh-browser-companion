import unittest
from test_journey_combat import unit
import journey_combat as j

class ThermalStatQueryTests(unittest.TestCase):
 def test_original_thermal_queries_return_target_stats_into_result_context(self):
  r=j.CombatRuntime([unit('a',**{'6':123.5,'7':77.25}),unit('b','opponent')]);context=[]
  for id in ('query_attackdamage_self_INSTANT','query_abilitypower_self_INSTANT'):
   j.validate_effect(r.data['effect'],id);r._effect(id,'a',None,context,[],j.DecisionTape())
  self.assertEqual(context,[{'a':123.5},{'a':77.25}]);self.assertEqual(r.units['a'].health,10000)
 def test_absent_native_target_is_not_fabricated(self):
  r=j.CombatRuntime([unit('a')]);r.units['a'].deployed=False;context=[]
  r._effect('query_attackdamage_self_INSTANT','a',None,context,[],j.DecisionTape())
  self.assertEqual(context,[{}])
