"""Native rule-major selection and original multi-rule effect execution."""
import unittest
from copy import deepcopy
from types import SimpleNamespace
import test_seeded_random_effects as fixture
import journey_combat as combat
import journey_target_rules as rules
from journey_ability_targets import character_targets


class NativeMultipleTargetRuleTests(unittest.TestCase):
 def runtime(self):return fixture.SeededRandomEffectTests().runtime()
 def mara(self):
  r=self.runtime();r.units['caster'].categories.add('selftag_marajade')
  r.units['ally1'].categories.add('selftag_emperorpalpatine');r.units['ally1'].squad_role=2
  return r,'specialability_marajade02_quicken_debuff_u07'

 def test_original_mara_rule_order_precedes_candidate_order(self):
  r,id=self.mara();before=deepcopy((r.native_rng.seed,r.native_rng.calls,r.trace,r.criteria))
  self.assertEqual(r._native_qualify(id,'caster',['ally1','caster'],None,selection_seed=17),['caster','ally1'])
  self.assertEqual(before,(r.native_rng.seed,r.native_rng.calls,r.trace,r.criteria))

 def test_original_mara_child_gives_turn_meter_to_self_and_actual_palpatine_leader(self):
  r,id=self.mara();context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
  self.assertEqual(context,[{'caster':12.5,'ally1':12.5}])
  self.assertEqual([r.units[id].speed_fill for id in ('caster','ally1','ally2')],[12.5,12.5,0])
  self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),1)
  self.assertFalse(r.full_encounter_ready)

 def test_original_tusken_count_combines_disjoint_rules_and_ignores_base_marker(self):
  r=self.runtime();id='uniqueability_tuskenraider01_query_count_tuskens'
  r.units['ally1'].categories.add('species_tusken')
  r.units['ally2'].base_tags.add('leaderability_tuskenchieftain_omicron_marker');r.units['ally2'].refresh_tags()
  context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
  self.assertEqual(context,[{'ally1':1.0}])

 def test_shared_selector_retains_duplicate_occurrences_runtime_guards_execution(self):
  r,id=self.mara();row=deepcopy(r.data['effect'][id]['target'][0])
  context=SimpleNamespace(self_unit=r.units['caster'])
  result=rules.evaluate_preferred_rules(r,[row,row],(r.units['caster'],),context,0)
  self.assertEqual(result,(r.units['caster'],r.units['caster']))
  r.units['caster'].categories.add('selftag_emperorpalpatine');r.units['caster'].squad_role=2
  with self.assertRaisesRegex(combat.UnsupportedCombat,'repeated-target execution'):
   r._native_qualify(id,'caster',['caster'],None,selection_seed=0)

 def test_rules_share_saved_seed_without_extra_draws(self):
  r,id=self.mara();row=deepcopy(r.data['effect'][id]['target'][0]);row['unitSelect']=3;row['category']=None
  second=deepcopy(row);second['excludeSelf']=True
  pool=(r.units['caster'],r.units['ally1'],r.units['ally2']);context=SimpleNamespace(self_unit=r.units['caster'])
  for seed in (0,-1,2,-2147483648):
   expected=rules.evaluate_preferred_rule(r,row,pool,context,seed)+rules.evaluate_preferred_rule(r,second,pool,context,seed)
   self.assertEqual(rules.evaluate_preferred_rules(r,[row,second],pool,context,seed),expected)

 def test_character_prepass_accepts_explicit_rule_major_order_and_keeps_it(self):
  def qualify(index,pool):return list(reversed(pool))
  plan=character_targets([(0,1)],['leader','self'],['enemy1','enemy2'],qualify,rule_ordered=lambda index:True)
  self.assertEqual(plan.affected_candidates,['self','leader','enemy2','enemy1'])
  with self.assertRaises(ValueError):character_targets([(0,1)],['leader','self'],[],qualify)
  with self.assertRaises(ValueError):character_targets([(0,1)],['self'],[],lambda index,pool:['self','self'],rule_ordered=lambda index:True)

 def test_root_module_phase_preserves_order_through_evasion_and_application(self):
  r,id=self.mara()
  # Controlled root-module fixture: this is not the full Mara Jade ability.
  r.native_ability_context['allies']['caster']=('ally1','caster','ally2')
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._prepare_native_ability('caster','basicability_fulcrumahsoka',{'references':[{'id':id}]},'x',tape)
  self.assertEqual(tape.targets.ally.affected,['caster','ally1'])
  tape.root_effect=('caster',id,0);context=[]
  r._effect(id,'caster','x',context,[],tape)
  self.assertEqual(context,[{'caster':12.5,'ally1':12.5}])
  self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),1)

 def test_no_rules_controller_bypasses_selector_and_preserves_actual_pool(self):
  r=self.runtime();id='no-rules-query-fixture'
  definition=deepcopy(r.data['effect']['uniqueability_tuskenraider01_query_count_tuskens']);definition['target']=[]
  r.data=dict(r.data);r.data['effect']=dict(r.data['effect']);r.data['effect'][id]=definition
  self.assertEqual(r._native_qualify(id,'caster',['ally2','x','caster'],None),['ally2','x','caster'])
  context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,context,tape,None)
  self.assertEqual(context,[{key:1.0 for key in r.native_ability_context['main']}])

 def test_empty_rules_return_empty_and_unsupported_rule_is_not_silently_dropped(self):
  r,id=self.mara();context=SimpleNamespace(self_unit=r.units['caster'])
  self.assertEqual(rules.evaluate_preferred_rules(r,[],tuple(r.units.values()),context,0),())
  rows=deepcopy(r.data['effect'][id]['target']);rows[1]['unitSelect']=999
  with self.assertRaises(ValueError):rules.evaluate_preferred_rules(r,rows,tuple(r.units.values()),context,0)


if __name__=='__main__':unittest.main()
