"""Native PREVIOUS selector uses last result keys; no account requests."""
import unittest
from copy import deepcopy
from types import SimpleNamespace
import test_seeded_random_effects as random_fixture
import journey_combat as combat
import journey_target_rules as targeting

PREVIOUS='specialability_foresight_amilynholdo_deflection_lowest'
ABILITY='basicability_amilynholdo'


class SeededPreviousTargetTests(unittest.TestCase):
 def runtime(self,tier=0):
  r=random_fixture.SeededRandomEffectTests().runtime(ABILITY)
  r.units['caster'].abilities[ABILITY]['tier']=tier
  r.units['ally1'].health=1000;r.units['ally1'].protection=7000;r.units['ally1'].stats['28']=7000
  r.units['ally2'].health=3000
  return r

 def test_original_holdo_basic_keeps_dodge_and_deflection_on_same_lowest_ally(self):
  for tier in (0,6):
   with self.subTest(tier=tier):
    r=self.runtime(tier);r.execute_seeded_character_ability('caster',ABILITY,tier,'x')
    target=r.units['ally2']
    self.assertEqual((target.stat(19),target.stat(20)),(9999,9999))
    self.assertEqual((r.units['ally1'].stat(19),r.units['ally1'].stat(20)),(0,0))
    self.assertIn('foresight',target.tags);self.assertIn('foresight_deflection',target.tags)
    self.assertEqual(r.criteria.effects['featcounter_foresight'],1)
    rows=[row for row in r.trace if row.get('action')=='native ability module qualified' and row['effect']==PREVIOUS]
    self.assertEqual([row['targets'] for row in rows],[['ally2']])
    self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),len(combat.ability_plan(ABILITY,tier,r.data)['references']))
    self.assertFalse(r.full_encounter_ready)

 def test_prepass_has_no_previous_targets_and_never_uses_current_enemy(self):
  r=self.runtime();before=deepcopy((r.units,r.trace,r.native_rng.seed))
  self.assertEqual(r._native_qualify(PREVIOUS,'caster',['ally1','ally2'],'x',selection_seed=1),[])
  self.assertEqual(before,(r.units,r.trace,r.native_rng.seed))

 def test_execution_uses_last_dictionary_keys_including_zero_not_earlier_indices(self):
  r=self.runtime();context=[{'ally2':1.0},{'ally1':0.0}]
  previous=r._native_previous_targets(context)
  self.assertEqual(previous,('ally1',))
  self.assertEqual(r._native_qualify(PREVIOUS,'caster',['ally2','ally1'],'x',selection_seed=1,previous_targets=previous),['ally1'])
  self.assertEqual(r._native_previous_targets([{'ally1':1.0},{}]),())
  self.assertEqual(r._native_previous_targets([]),())

 def test_previous_zero_keys_qualify_but_original_context_gate_still_applies(self):
  for value in (0.0,1.0):
   with self.subTest(value=value):
    r=self.runtime();context=[{'ally1':value}];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
    self.assertEqual(r._native_qualify(PREVIOUS,'caster',['ally1','ally2'],None,selection_seed=1,previous_targets=r._native_previous_targets(context)),['ally1'])
    r._seeded_triggered_child({'id':PREVIOUS},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
    # Holdo's actual deflection module is CONTEXTUAL_EXECUTE: zero result
    # values qualify by identity but do not bypass its separate numeric gate.
    self.assertEqual(r.units['ally1'].stat(20),9999 if value else 0)
    self.assertEqual(r.units['ally2'].stat(20),0)
    self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),1)
    self.assertIsNone(tape.target_checkpoint)

 def test_previous_targets_preserve_current_pool_order_and_native_filters(self):
  r=self.runtime();pool=['ally2','ally1','x'];previous=('ally1','x','ally2')
  self.assertEqual(r._native_qualify(PREVIOUS,'caster',pool,'x',selection_seed=-1,previous_targets=previous),['ally2','ally1'])
  r.units['ally1'].health=0
  self.assertEqual(r._native_qualify(PREVIOUS,'caster',pool,'x',selection_seed=-1,previous_targets=previous),['ally2'])
  self.assertEqual(r._native_qualify(PREVIOUS,'caster',['ally2'],'x',selection_seed=1,previous_targets=('ally1',)),[])

 def test_unknown_and_stale_previous_context_are_guarded(self):
  r=self.runtime();rule=r.data['effect'][PREVIOUS]['target'][0];pool=(r.units['ally1'],r.units['ally2'])
  for previous in ('missing',[r.units['ally1']],(deepcopy(r.units['ally1']),)):
   context=SimpleNamespace(self_unit=r.units['caster'])
   if previous!='missing':context.previous_targets=previous
   with self.subTest(previous=type(previous).__name__),self.assertRaises(ValueError):targeting.evaluate_preferred_rule(r,rule,pool,context,1)
  for context in ([None],[{'unknown-controller':0.0}],None):
   with self.assertRaises(combat.UnsupportedCombat):r._native_previous_targets(context)

 def test_objective_provider_executes_holdo_for_foresight(self):
  import test_journey_player_policy as fixture
  helper=fixture.ObjectivePlayerPolicyTests();r=helper.runtime(ABILITY,0,extra_allies=2)
  for id in ('ally0','ally1'):r.units[id].categories.add('affiliation_resistance')
  r.units['ally0'].health=1000;r.units['ally0'].protection=7000;r.units['ally0'].stats['28']=7000;r.units['ally1'].health=3000
  before=helper.snapshot(r);choice=helper.choose(r,'featcounter_foresight')
  self.assertEqual(choice.ability,ABILITY);self.assertEqual(helper.snapshot(r),before)
  helper.provider('featcounter_foresight')(r,'a',lambda move:None)
  self.assertEqual(r.criteria.effects['featcounter_foresight'],1)
  self.assertEqual((r.units['ally1'].stat(19),r.units['ally1'].stat(20)),(9999,9999))


if __name__=='__main__':unittest.main()
