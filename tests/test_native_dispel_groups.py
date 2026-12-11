"""Native dispel grouping, quotas and original special-type clear-buff module."""
import unittest
from types import SimpleNamespace
from copy import deepcopy
import test_native_multiple_target_rules as multi_fixture
from test_seeded_thermal_ability import configure
from test_journey_combat import allow,unit
import journey_combat as combat
import journey_dispel as dispel

DISPEL='specialability_marajade01_dispell_clearable_enemy_target_INSTANT_BASE'


class NativeDispelGroupTests(unittest.TestCase):
 def actor(self,id,kind,stat=0,tags=('purge',)):
  return SimpleNamespace(id=id,kind=kind,stat=stat,tags=set(tags))

 def test_original_mara_module_dispels_five_actual_buffs_in_group_order(self):
  r,_=multi_fixture.NativeMultipleTargetRuleTests().mara()
  for u in r.units.values():u.force_alignment=2
  for ability in ('specialability_royalguard01','specialability_anakinknight01','specialability_wampa01'):
   allow(r.units['x'],ability,0,'special');r.units['x'].cooldowns[ability]=0
   r.execute_seeded_character_ability('x',ability,0,'caster')
  before=[effect.id for effect in r.units['x'].effects if 'clearable_buff' in effect.tags]
  self.assertTrue(before[0].startswith('specialability_roaylguard01'))
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  # Original dispel module through a controlled root-module phase fixture;
  # this does not execute the whole Mara Jade first-special graph.
  r._prepare_native_ability('caster','basicability_fulcrumahsoka',{'references':[dict(id=DISPEL)]},'x',tape)
  tape.root_effect=('caster',DISPEL,0);context=[]
  r._effect(DISPEL,'caster','x',context,[],tape)
  self.assertEqual(context,[{'x':5}])
  removed=[row['effect'] for row in r.trace if row.get('action')=='dispelled' and row.get('target')=='x']
  self.assertEqual(removed,['specialability_anakinknight01_attack_buff_all','specialability_anakinknight01_ability_power_buff_all','specialability_roaylguard01_armor_buff_BASE','specialability_roaylguard01_suppression_buff_BASE','generic_taunt_1turn'])
  self.assertEqual([effect.id for effect in r.units['x'].effects],['specialability_wampa01_protection_buff_BASE'])
  self.assertFalse(any(row.get('kind')=='resistanceRoll' and row.get('effect')==DISPEL for row in r.trace))
  self.assertFalse(r.full_encounter_ready)

 def test_multiple_tags_are_union_and_quota_uses_native_type_order(self):
  effects=[self.actor('immunity',6,tags=('b',)),self.actor('attack',8,6,('a',)),self.actor('stun',3,tags=('a','b')),self.actor('unmatched',4,tags=('other',))]
  self.assertEqual([e.id for e in dispel.select_effects(effects,{'a','b'},2,{})],['stun','attack'])
  self.assertEqual([e.id for e in dispel.select_effects(effects,{'a','b'},2147483647,{})],['stun','attack','immunity'])

 def test_numeric_groups_use_native_stat_ids_not_protocol_order(self):
  effects=[self.actor('dodge',8,19),self.actor('tenacity',8,18),self.actor('avoidance',8,27)]
  self.assertEqual([e.id for e in dispel.select_effects(effects,{'purge'},3,{})],['tenacity','avoidance','dodge']) # Native19,24,26.

 def test_within_group_instance_order_and_identity_are_retained(self):
  first=self.actor('z',8,6);second=self.actor('a',8,6)
  selected=dispel.select_effects([first,second],{'purge'},1,{})
  self.assertIs(selected[0],first)
  self.assertEqual([e.id for e in dispel.select_effects([first,second],{'purge'},2,{})],['z','a'])

 def test_none_stat_is_last_and_recovery_is_not_a_comparison_key(self):
  self.assertEqual(sorted([0,255,1,62],key=dispel.stat_order),[1,62,255,0])
  a=self.actor('a',6);b=self.actor('b',6);a.recovery=0;b.recovery=255
  self.assertEqual(dispel.group_key(a,{}),dispel.group_key(b,{}))

 def test_bonus_protection_group_uses_actual_definition_stat(self):
  health=self.actor('h',18);shield=self.actor('s',18)
  definitions={'h':dict(type=18,param=['MAX_HEALTH']),'s':dict(type=18,param=['MAX_SHIELD'])}
  self.assertEqual([e.id for e in dispel.select_effects([shield,health],{'purge'},2,definitions)],['h','s'])
  with self.assertRaises(ValueError):dispel.group_key(health,{})

 def test_zero_quota_and_empty_tags_do_not_invent_removals(self):
  unknown=self.actor('unknown',33)
  self.assertEqual(dispel.select_effects([unknown],{'purge'},0,{}),[])
  self.assertEqual(dispel.select_effects([unknown],set(),1,{}),[])
  with self.assertRaises(ValueError):dispel.select_effects([unknown],{'purge'},1,{})

 def test_unresistable_special_dispel_can_still_be_evaded(self):
  r=configure(combat.CombatRuntime([unit('caster'),unit('x','opponent')]),allow_chance=True)
  r.units['x'].stats['13']=2400
  definition=r.data['effect']['specialability_anakinknight01_attack_buff_all']
  marker=combat.Persistent(definition['id'],combat.tags(definition),stat=6,multiplier=.5,kind=8,numeric_amount=500,is_buff=True,is_debuff=False)
  r.units['x'].effects.append(marker);r.units['x'].refresh_tags()
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._prepare_native_ability('caster','basicability_fulcrumahsoka',{'references':[dict(id=DISPEL)]},'x',tape)
  self.assertIn('x',tape.evasion_cache.evading[3])
  tape.root_effect=('caster',DISPEL,0);context=[];r._effect(DISPEL,'caster','x',context,[],tape)
  self.assertEqual(context,[{}]);self.assertIs(r.units['x'].effects[0],marker)
  self.assertFalse(any(row.get('kind')=='resistanceRoll' for row in r.trace))

 def test_excluded_tags_and_resistible_without_flag_remain_guarded(self):
  r,_=multi_fixture.NativeMultipleTargetRuleTests().mara();base=r.data['effect'][DISPEL]
  for changes in (dict(param=['DISPELL_ALL']),dict(effectedTag=[dict(tag='clearable_buff',exclude=True)])):
   e=deepcopy(base);e.update(changes);effects=dict(r.data['effect']);effects['unsupported-dispel']=e
   with self.assertRaises(combat.UnsupportedCombat):combat.validate_effect(effects,'unsupported-dispel')


if __name__=='__main__':unittest.main()
