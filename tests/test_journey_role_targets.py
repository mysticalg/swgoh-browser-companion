"""Native role selection and original preferred/query metadata, no account IO."""
import unittest
from copy import deepcopy
import test_journey_target_rules as target_fixture
import test_seeded_random_effects as effect_fixture
import test_journey_npc_adapter as adapter_fixture
import journey_target_rules as rules
import journey_combat as combat
import journey_npc_adapter as adapter
from journey_targeting_data import catalogue


class NativeRoleTargetTests(unittest.TestCase):
 def runtime(self):
  return target_fixture.NativePreferredTargetTests().runtime()

 def test_leader_returns_first_qualified_native_role_in_pool_order(self):
  r,context=self.runtime();rule=catalogue()['battleTargetingRule']['target_leaders']
  for u in r.units.values():u.squad_role=2
  for ids in (('a','npc','b'),('b','a','npc')):
   pool=tuple(r.units[id] for id in ids)
   self.assertEqual(rules.evaluate_preferred_rule(r,rule,pool,context,1),(pool[0],))
  # No inference from physical position or HP when the role is ordinary.
  for u in r.units.values():u.squad_role=1
  self.assertEqual(rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,1),())

 def test_support_can_return_multiple_qualified_units_in_current_pool_order(self):
  r,context=self.runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_leaders']);rule['unitSelect']=10
  r.units['a'].squad_role=r.units['b'].squad_role=4;r.units['npc'].squad_role=2
  self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['b'],r.units['npc'],r.units['a']),context,-1),(r.units['b'],r.units['a']))

 def test_native_leader_exclusions_apply_before_first_match(self):
  r,context=self.runtime();rule=catalogue()['battleTargetingRule']['target_leader_enemy_excluding_GL']
  r.units['a'].squad_role=r.units['b'].squad_role=2;r.units['a'].categories.add('galactic_legend')
  self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,1),(r.units['b'],))
  r.units['b'].unit_class=1
  self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,1),())

 def test_missing_role_is_guarded_and_unused_class_is_not_invented(self):
  r,context=self.runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_leader_enemy']);rule['unitClass']=[]
  r.units['a'].squad_role=2;r.units['b'].squad_role=1
  r.units['a'].unit_class=r.units['b'].unit_class=None
  self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,1),(r.units['a'],))
  r.units['a'].squad_role=None
  with self.assertRaises(ValueError):rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,1)

 def test_leader_stops_before_reading_later_roles_support_keeps_reading(self):
  r,context=self.runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_leaders'])
  r.units['a'].squad_role=2;r.units['b'].squad_role=None
  self.assertEqual(rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,1),(r.units['a'],))
  rule['unitSelect']=10;r.units['a'].squad_role=4
  with self.assertRaises(ValueError):rules.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,1)

 def test_darth_revan_original_ai_preference_chooses_actual_enemy_leader(self):
  fixture=adapter_fixture.NativeNpcAdapterTests();fixture.data=combat.catalogue()
  r,primary,hooks,writes=fixture.runtime('basicability_darthrevan')
  r.units['a'].squad_role=1;r.units['b'].squad_role=2;r.units['npc'].squad_role=1
  move,trace=adapter.select_runtime_move(r,'npc',primary=primary,specials=(),battle_type=1,target_hooks=hooks)
  self.assertIs(move['enemy'],r.units['b']);self.assertEqual(writes,[r.units['b']])
  self.assertEqual([row['operation'] for row in trace],['AI targeting rule seed','AI ally choice'])
  self.assertEqual(r.native_random_streams.opponent_ability.calls,2)
  self.assertEqual(r.native_random_streams.opponent_target.calls,0)
  self.assertEqual(r.native_random_streams.battle.calls,0)

 def test_original_jabba_leader_query_uses_actual_role_category_and_side(self):
  r=effect_fixture.SeededRandomEffectTests().runtime();id='query_is_jabba_my_leader'
  r.units['ally1'].squad_role=2;r.units['ally1'].categories.add('selftag_jabbathehutt')
  r.units['x'].squad_role=2;r.units['x'].categories.add('selftag_jabbathehutt')
  context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
  self.assertEqual(context,[{'ally1':1.0}])
  self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),1)
  r.units['ally1'].squad_role=1
  self.assertEqual(r._native_qualify(id,'caster',list(r.units),None,selection_seed=0),[])

 def test_unseeded_role_query_also_limits_leader_to_first_qualified_match(self):
  r=effect_fixture.SeededRandomEffectTests().runtime();e=deepcopy(r.data['effect']['query_is_jabba_my_leader']);e['target'][0]['battleSide']=1
  for id in ('ally1','x'):
   r.units[id].squad_role=2;r.units[id].categories.add('selftag_jabbathehutt')
  self.assertEqual(r._targets(e,'caster',None),['ally1'])
  e['target'].append(deepcopy(e['target'][0]))
  self.assertEqual(r._targets(e,'caster',None),['ally1'])
  r.units['ally1'].squad_role=None
  with self.assertRaises(combat.UnsupportedCombat):r._targets(e,'caster',None)


if __name__=='__main__':unittest.main()
