"""Original random-target character graphs, retained module rolls, no account calls."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure,raw_rng
import journey_combat as combat


class SeededRandomEffectTests(unittest.TestCase):
 def runtime(self,ability='basicability_fulcrumahsoka',enemies=('x','y','z')):
  actors=[unit('caster'),unit('ally1'),unit('ally2'),*(unit(id,'opponent',health=1000000,**{'1':1000000}) for id in enemies)]
  for u in actors:u.unit_class=0;u.categories.add('affiliation_resistance')
  allow(actors[0],ability,0,'special' if ability.startswith('special') else 'basic')
  return configure(combat.CombatRuntime(actors),allow_chance=False)

 def test_original_fulcrum_random_protection_grants_one_other_ally(self):
  ability='basicability_fulcrumahsoka';r=self.runtime(ability)
  plan=combat.ability_plan(ability,0,r.data)
  reference=raw_rng(r.native_rng.seed)
  seeds={row['id']:reference.next(32) for row in plan['references']}
  random_id='basicability_fulcrumahsoka_protection_buff_other_BASE'
  chosen=['ally1','ally2'][abs(seeds[random_id])%2]
  r.execute_seeded_character_ability('caster',ability,0,'x')
  self.assertEqual({id for id,u in r.units.items() if 'shield_buff' in u.tags},{'caster',chosen})
  self.assertEqual(r.criteria.effects['featcounter_shield_buff'],2)
  rolls=[row for row in r.trace if row.get('kind')=='moduleSelectionRoll']
  self.assertEqual([(row['effect'],row['roll']) for row in rolls],list(seeds.items()))
  self.assertEqual(len(rolls),len(plan['references']))
  self.assertFalse(r.full_encounter_ready)

 def test_original_rose_random_tenacity_buff_applies_once_to_resistance(self):
  ability='basicability_rosetico';r=self.runtime(ability)
  r.units['ally1'].categories.clear()
  r.execute_seeded_character_ability('caster',ability,0,'x')
  recipients=[id for id,u in r.units.items() if 'tenacity_buff' in u.tags]
  self.assertEqual(len(recipients),1)
  self.assertIn(recipients[0],('caster','ally2'))
  self.assertEqual(r.criteria.effects['featcounter_tenacity_buff'],1)

 def test_original_magmatrooper_secondary_damage_is_one_random_hit(self):
  ability='basicability_magmatrooper';r=self.runtime(ability)
  r.execute_seeded_character_ability('caster',ability,0,'x')
  damage=[row for row in r.trace if row.get('action')=='damage']
  self.assertEqual(len(damage),2)
  self.assertEqual(r.criteria.effects['physical_damage'],2)
  self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),len(combat.ability_plan(ability,0,r.data)['references']))

 def test_immunity_filters_before_random_index_and_no_extra_draw(self):
  r=self.runtime();id='generic_target_lock_random_unresistable'
  immune_id=next(id for id,row in r.data['effect'].items() if row['type']==6 and 'target_lock' in combat.tags(row,'effectedTag') and not row['triggerCondition'] and not row['effectReference'])
  native=r.data['effect'][immune_id]
  r.units['y'].effects.append(combat.Persistent(immune_id,combat.tags(native),affected=combat.tags(native,'effectedTag'),kind=6))
  before=deepcopy((r.native_rng.seed,r.native_rng.calls,r.trace,r.criteria))
  self.assertEqual(r._native_qualify(id,'caster',['x','y','z'],'x',selection_seed=-1),['z'])
  self.assertEqual(before,(r.native_rng.seed,r.native_rng.calls,r.trace,r.criteria))

 def test_unseeded_random_and_unknown_class_fail_without_mutating_runtime(self):
  r=self.runtime();id='generic_target_lock_random_unresistable'
  with self.assertRaises(combat.UnsupportedCombat):r._targets(r.data['effect'][id],'caster','x')
  with self.assertRaises(combat.UnsupportedCombat):r._native_qualify(id,'caster',['x','y','z'],'x')
  r.units['y'].unit_class=None;before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaises(combat.UnsupportedCombat):r.execute_seeded_character_ability('caster','basicability_fulcrumahsoka',0,'x')
  self.assertEqual(before,(r.units,r.trace,r.native_rng.seed))

 def test_triggered_random_child_consumes_one_fresh_battle_selection_roll(self):
  r=self.runtime();id='generic_target_lock_random_unresistable'
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  before=r.native_rng.calls
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-handler',set(),source='caster'),None,[],tape,None)
  self.assertEqual(len([u for u in r.units.values() if 'target_lock' in u.tags]),1)
  self.assertEqual(r.criteria.effects['featcounter_target_lock'],1)
  self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),1)
  self.assertEqual(r.native_rng.calls-before,2) # selection then chance; unresistable
  self.assertIsNone(tape.target_checkpoint)
  self.assertFalse(tape.in_triggered)

 def test_objective_policy_chooses_and_executes_actual_random_buff(self):
  import test_journey_player_policy as fixture
  ability='basicability_fulcrumahsoka'
  helper=fixture.ObjectivePlayerPolicyTests();r=helper.runtime(ability,0,extra_allies=2)
  before=helper.snapshot(r)
  choice=helper.choose(r,'featcounter_shield_buff')
  self.assertEqual(choice.ability,ability)
  self.assertEqual(choice.potential,(2,))
  self.assertEqual(helper.snapshot(r),before)
  helper.provider('featcounter_shield_buff')(r,'a',lambda move:None)
  self.assertEqual(r.criteria.effects['featcounter_shield_buff'],2)
  self.assertEqual(len([u for u in r.units.values() if 'shield_buff' in u.tags]),2)

 def test_original_dooku_marks_other_enemy_then_attempts_shock_and_stun(self):
  ability='specialability_countdooku01'
  for republic in (False,True):
   with self.subTest(republic=republic):
    r=self.runtime(ability)
    if republic:r.units['x'].categories.add('affiliation_republic')
    r.execute_seeded_character_ability('caster',ability,0,'x')
    marker=[id for id,u in r.units.items() if 'specialability_countdooku01_marker' in u.tags]
    self.assertEqual(len(marker),1);self.assertNotEqual(marker[0],'x')
    path='republic' if republic else 'nonrepublic'
    for effect in ('stun','shock'):
     rolls=[row for row in r.trace if row.get('kind')=='chanceRoll' and row.get('effect')==f'specialability_countdooku01_{effect}_{path}_followup_BASE']
     self.assertEqual([row['target'] for row in rolls],marker)
    self.assertEqual(r.criteria.effects['featcounter_shock_debuff'],2)
    self.assertEqual(r.criteria.effects['featcounter_paralysis_debuff'],2)
    self.assertFalse(r.full_encounter_ready)

 def test_objective_policy_executes_dooku_for_actual_shock_counter(self):
  import test_journey_player_policy as fixture
  helper=fixture.ObjectivePlayerPolicyTests();r=helper.runtime('specialability_countdooku01',0)
  # The objective still has a useful selected-target attempt with only one foe.
  before=helper.snapshot(r)
  choice=helper.choose(r,'featcounter_shock_debuff')
  self.assertEqual(choice.ability,'specialability_countdooku01')
  self.assertEqual(helper.snapshot(r),before)
  helper.provider('featcounter_shock_debuff')(r,'a',lambda move:None)
  self.assertEqual(r.criteria.effects['featcounter_shock_debuff'],1)

 def test_dooku_with_only_selected_enemy_never_invents_followup_target(self):
  ability='specialability_countdooku01';r=self.runtime(ability,enemies=('x',))
  r.execute_seeded_character_ability('caster',ability,0,'x')
  self.assertFalse(any('specialability_countdooku01_marker' in u.tags for u in r.units.values()))
  self.assertEqual(r.criteria.effects['featcounter_shock_debuff'],1)
  self.assertEqual(r.criteria.effects['featcounter_paralysis_debuff'],1)

 def test_repeated_random_modules_remain_guarded_and_atomic(self):
  ability='specialability_dengar02';r=self.runtime(ability)
  before=deepcopy((r.units,r.trace,r.native_rng.seed))
  with self.assertRaisesRegex(combat.UnsupportedCombat,'distinct native instance identities'):
   r.execute_seeded_character_ability('caster',ability,0,'x')
  self.assertEqual(before,(r.units,r.trace,r.native_rng.seed))


if __name__=='__main__':unittest.main()
