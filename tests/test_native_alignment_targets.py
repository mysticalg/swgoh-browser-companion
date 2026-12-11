"""Native public/protobuf alignment provenance and original filtered effects."""
import unittest
from copy import deepcopy
import test_journey_target_rules as target_fixture
import test_seeded_random_effects as effect_fixture
import test_journey_input_unlocks as input_fixture
import journey_combat as combat
import journey_state
import journey_target_rules as targeting
from journey_targeting_data import catalogue
from protocol import field


class NativeAlignmentTests(unittest.TestCase):
 def test_protocol_native_mapping_and_invalid_inputs(self):
  self.assertEqual([targeting.force_alignment_from_protocol(v) for v in (1,2,3)],[0,1,2])
  for value in (None,True,0,4,'2'):
   with self.assertRaises(ValueError):targeting.force_alignment_from_protocol(value)

 def test_catalogue_retains_actual_unit_alignment(self):
  D=combat.catalogue()
  self.assertEqual(D['unit']['ZAMWESELL:FOUR_STAR']['forceAlignment'],3)
  self.assertEqual(D['unit']['COMMANDERLUKESKYWALKER:SEVEN_STAR']['forceAlignment'],2)
  self.assertTrue(all(type(row.get('forceAlignment')) is int and row['forceAlignment'] in (1,2,3) for row in D['unit'].values()))

 def test_native_unitdef_field13_and_declared_neutral_default_are_decoded(self):
  for wire,expected in ((b'',1),(field(13,2),2),(field(13,3),3)):
   state=journey_state.adapt(field(11,field(1,'event-unit')+wire))
   self.assertEqual(state['definitions'][0]['forceAlignment'],expected)

 def test_live_input_adapter_retains_owned_and_event_alignment(self):
  fixture=input_fixture.NativeInputUnlockTests();fixture.data=combat.catalogue()
  state,initial=fixture.inputs();r=combat.from_native_inputs(state,initial,fixture.data)
  self.assertEqual((r.units['owned'].force_alignment,r.units['enemy'].force_alignment),(2,0))
  self.assertEqual(r.native_input_units['owned']['forceAlignment'],2)
  state['definitions'][0]['forceAlignment']=2
  r=combat.from_native_inputs(state,initial,fixture.data)
  self.assertEqual(r.units['enemy'].force_alignment,1)
  self.assertFalse(r.full_encounter_ready)
  state['definitions'][0]['forceAlignment']=4
  with self.assertRaises(combat.UnsupportedCombat):combat.from_native_inputs(state,initial,fixture.data)

 def test_alignment_union_filters_before_survivability_without_category_guess(self):
  r,context=target_fixture.NativePreferredTargetTests().runtime()
  r.units['a'].force_alignment=1;r.units['b'].force_alignment=2
  r.units['a'].categories.add('affiliation_darkside')
  rule=deepcopy(catalogue()['battleTargetingRule']['target_lowest_enemy'])
  for wanted,expected in (([2],('a',)),([3],('b',)),([1],()),([2,3],('b',))):
   rule['forceAlignment']=wanted
   self.assertEqual(tuple(u.id for u in targeting.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0)),expected)

 def test_unknown_required_alignment_is_not_inferred_or_mutated(self):
  r,context=target_fixture.NativePreferredTargetTests().runtime();rule=deepcopy(catalogue()['battleTargetingRule']['target_lowest_enemy'])
  rule['forceAlignment']=[2];r.units['a'].categories.add('affiliation_lightside')
  before=deepcopy((r.units,r.trace,r.criteria))
  with self.assertRaises(ValueError):targeting.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0)
  self.assertEqual(before,(r.units,r.trace,r.criteria))
  rule['forceAlignment']=[]
  self.assertEqual(tuple(u.id for u in targeting.evaluate_preferred_rule(r,rule,(r.units['a'],r.units['b']),context,0)),('b',))

 def test_original_royal_guard_special_applies_defense_up_only_to_dark_ally(self):
  ability='specialability_royalguard01';r=effect_fixture.SeededRandomEffectTests().runtime(ability)
  for id,u in r.units.items():u.force_alignment=1 if id in ('caster','ally1') else 2
  for id in ('ally1','ally2'):r.units[id].stats['8']=500;r.units[id].stats['9']=600
  r.execute_seeded_character_ability('caster',ability,0,'x')
  self.assertIn('armor_buff',r.units['ally2'].tags);self.assertIn('suppression_buff',r.units['ally2'].tags)
  self.assertNotIn('armor_buff',r.units['ally1'].tags);self.assertNotIn('armor_buff',r.units['caster'].tags)
  self.assertEqual(r.criteria.effects['featcounter_armor_buff'],1)
  self.assertGreater(r.units['ally2'].stat(8),500);self.assertEqual(r.units['ally1'].stat(8),500)
  self.assertGreater(r.units['ally2'].stat(9),600);self.assertEqual(r.units['ally1'].stat(9),600)
  self.assertFalse(r.full_encounter_ready)

 def test_missing_alignment_rolls_back_original_special_and_rng(self):
  r=effect_fixture.SeededRandomEffectTests().runtime('specialability_royalguard01')
  for u in r.units.values():u.force_alignment=2
  r.units['ally1'].force_alignment=None
  before=deepcopy((r.units,r.trace,r.criteria,r.native_rng.seed))
  with self.assertRaises(combat.UnsupportedCombat):r.execute_seeded_character_ability('caster','specialability_royalguard01',0,'x')
  self.assertEqual(before,(r.units,r.trace,r.criteria,r.native_rng.seed))

 def test_objective_provider_executes_original_alignment_filtered_buff(self):
  import test_journey_player_policy as fixture
  helper=fixture.ObjectivePlayerPolicyTests();ability='specialability_royalguard01';r=helper.runtime(ability,0,extra_allies=2)
  for id,u in r.units.items():u.force_alignment=2 if id=='ally1' else 1
  before=helper.snapshot(r);choice=helper.choose(r,'featcounter_armor_buff')
  self.assertEqual(choice.ability,ability);self.assertEqual(helper.snapshot(r),before)
  helper.provider('featcounter_armor_buff')(r,'a',lambda move:None)
  self.assertIn('armor_buff',r.units['ally1'].tags);self.assertNotIn('armor_buff',r.units['ally0'].tags)
  self.assertEqual(r.criteria.effects['featcounter_armor_buff'],1)


if __name__=='__main__':unittest.main()
