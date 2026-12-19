"""Native standard/commander filters in ordinary and seeded effect paths."""
import unittest
from copy import deepcopy
from types import SimpleNamespace
import test_seeded_random_effects as fixture
import journey_combat as combat
import journey_target_rules as rules


class NativeClassTargetTests(unittest.TestCase):
 def runtime(self):return fixture.SeededRandomEffectTests().runtime()
 def effect(self,r,classes,selector=1):
  e=deepcopy(r.data['effect']['generic_target_lock_all_unavoidable'])
  e['target'][0]['unitClass']=classes;e['target'][0]['unitSelect']=selector
  return e

 def test_original_all_target_lock_validates_and_excludes_commander(self):
  r=self.runtime();id='generic_target_lock_all_unavoidable';r.units['y'].unit_class=1
  combat.validate_effect(r.data['effect'],id)
  self.assertEqual(r._native_qualify(id,'caster',['z','y','x'],None),['z','x'])
  context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
  self.assertEqual({id for id,u in r.units.items() if 'target_lock' in u.tags},{'x','z'})
  self.assertEqual(r.criteria.effects['featcounter_target_lock'],2)
  self.assertFalse(r.full_encounter_ready)

 def test_standard_commander_and_union_filters_keep_pool_order(self):
  r=self.runtime();r.units['y'].unit_class=1
  for classes,expected in (([6],['x','z']),([7],['y']),([6,7],['x','y','z'])):
   with self.subTest(classes=classes):
    e=self.effect(r,classes)
    self.assertEqual(r._targets(e,'caster',None),expected)
    rule=e['target'][0];context=SimpleNamespace(self_unit=r.units['caster'])
    self.assertEqual([u.id for u in rules.evaluate_preferred_rule(r,rule,tuple(r.units.values()),context,123)],expected)

 def test_selected_filter_checks_selected_controller_not_squad_role(self):
  r=self.runtime();e=self.effect(r,[6],2);r.units['x'].unit_class=1;r.units['x'].squad_role=1
  self.assertEqual(r._targets(e,'caster','x'),[])
  r.units['x'].unit_class=0;r.units['x'].squad_role=2
  self.assertEqual(r._targets(e,'caster','x'),['x'])

 def test_self_filter_checks_actual_owner_class(self):
  r=self.runtime();e=self.effect(r,[7],4);e['target'][0]['battleSide']=2
  self.assertEqual(r._targets(e,'caster',None),[])
  r.units['caster'].unit_class=1
  self.assertEqual(r._targets(e,'caster',None),['caster'])

 def test_empty_filter_reads_no_class_and_needed_missing_class_is_guarded(self):
  r=self.runtime();r.units['x'].unit_class=None
  self.assertEqual(r._targets(self.effect(r,[]),'caster',None),['x','y','z'])
  with self.assertRaises(combat.UnsupportedCombat):r._targets(self.effect(r,[6]),'caster',None)
  # A player outside this enemy-side pool requires no class read.
  r.units['x'].unit_class=0;r.units['ally1'].unit_class=None
  self.assertEqual(r._targets(self.effect(r,[6]),'caster',None),['x','y','z'])

 def test_unknown_protocol_and_controller_classes_are_not_guessed(self):
  r=self.runtime()
  for classes in ([0],[1],[5],[8],[True],None):
   with self.subTest(classes=classes):
    e=self.effect(r,classes)
    data=dict(r.data['effect']);data['unknown-class-fixture']=e
    with self.assertRaises(combat.UnsupportedCombat):combat.validate_effect(data,'unknown-class-fixture')
    with self.assertRaises(combat.UnsupportedCombat):r._targets(e,'caster',None)
  for value in (None,True,6,7):
   r.units['x'].unit_class=value
   with self.assertRaises(combat.UnsupportedCombat):r._targets(self.effect(r,[6]),'caster',None)

 def test_qualification_preserves_rng_and_state(self):
  r=self.runtime();r.units['y'].unit_class=1
  before=deepcopy((r.units,r.native_rng.seed,r.native_rng.calls,r.trace,r.criteria))
  self.assertEqual(r._native_qualify('generic_target_lock_all_unavoidable','caster',list(r.units),None),['x','z'])
  self.assertEqual(before,(r.units,r.native_rng.seed,r.native_rng.calls,r.trace,r.criteria))


if __name__=='__main__':unittest.main()
