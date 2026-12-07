"""Unmodified native effect graphs exercised with controlled lifecycle inputs."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
from test_journey_combat import unit,allow,hit

class NativePersistentTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.data=j.catalogue()
 def runtime(self,effects):
  data=dict(self.data,ability=dict(self.data['ability']))
  data['ability']['fixture']=dict(abilityType=7,effectReference=[dict(id=id) for id in effects])
  a=unit('caster');b=unit('target','opponent');allow(a,'fixture')
  return j.CombatRuntime([a,b],data)
 def test_native_dot_ticks_twice_before_expiring(self):
  r=self.runtime(['generic_dot_SOT02']);r.execute('caster','fixture',-1,'target')
  self.assertEqual(r.units['target'].health,10000);self.assertIn('dot_debuff',r.units['target'].tags)
  r.dispatch_lifecycle(25,'target');self.assertEqual(r.units['target'].health,9500)
  r.dispatch_lifecycle(32,'target');r.dispatch_lifecycle(25,'target')
  self.assertEqual(r.units['target'].health,9000);self.assertNotIn('dot_debuff',r.units['target'].tags)
  r.dispatch_lifecycle(32,'target');r.dispatch_lifecycle(25,'target');self.assertEqual(r.units['target'].health,9000)
  self.assertEqual(sum(x.get('action')=='triggered' for x in r.trace),2)
 def test_repeated_native_dots_keep_independent_instances(self):
  r=self.runtime(['generic_dot_SOT02']);r.execute('caster','fixture',-1,'target');r.execute('caster','fixture',-1,'target')
  r.dispatch_lifecycle(25,'target');self.assertEqual(r.units['target'].health,9000)
  self.assertEqual(len(r.units['target'].effects),2)
  r.dispatch_lifecycle(32,'target');r.dispatch_lifecycle(25,'target');self.assertEqual(r.units['target'].health,8000)
  self.assertFalse(r.units['target'].effects)
 def test_overlapping_native_daze_keeps_counter_block_until_last_expiry(self):
  r=self.runtime(['basicability_missionvao_daze_part1','generic_daze_part2'])
  decisions=[dict(effect='basicability_missionvao_daze_part1',target='target',chance=True,resisted=False)]
  r.execute('caster','fixture',-1,'target',decisions);r.dispatch_lifecycle(25,'target');r.dispatch_lifecycle(32,'target')
  r.execute('caster','fixture',-1,'target',decisions);r.dispatch_lifecycle(25,'target');r.dispatch_lifecycle(32,'target')
  self.assertIn('daze_debuff',r.units['target'].tags);self.assertIn('daze_part2',r.units['target'].tags)
  r.dispatch_lifecycle(25,'target');r.dispatch_lifecycle(32,'target')
  self.assertFalse(r.units['target'].effects);self.assertEqual(r.units['target'].stat(58),0)
 def test_native_raidboss_and_percent_health_resistant_dot_coefficients(self):
  for mode,expected in (('raid',9999),('resistant',9990)):
   r=self.runtime(['generic_dot_SOT02'])
   if mode=='raid':r.units['target'].categories.add('role_raidboss')
   else:r.units['target'].base_tags.add('percent_health_resistant');r.units['target'].refresh_tags()
   r.execute('caster','fixture',-1,'target');r.dispatch_lifecycle(25,'target')
   self.assertEqual(r.units['target'].health,expected)
 def test_native_mission_daze_and_linked_counter_effect_expire_together(self):
  r=self.runtime(['basicability_missionvao_daze_part1','generic_daze_part2'])
  r.execute('caster','fixture',-1,'target',[dict(effect='basicability_missionvao_daze_part1',target='target',chance=True,resisted=False)])
  self.assertIn('daze_debuff',r.units['target'].tags);self.assertIn('daze_part2',r.units['target'].tags)
  self.assertLess(r.units['target'].stat(58),0)
  # An end without a start is not a completed turn, and cannot expire daze.
  r.dispatch_lifecycle(32,'target');self.assertIn('daze_debuff',r.units['target'].tags)
  for _ in range(2):r.dispatch_lifecycle(25,'target');r.dispatch_lifecycle(32,'target')
  self.assertNotIn('daze_debuff',r.units['target'].tags);self.assertNotIn('daze_part2',r.units['target'].tags)
  self.assertEqual(r.units['target'].stat(58),0)
 def test_resisted_native_daze_does_not_apply_linked_modifier(self):
  r=self.runtime(['basicability_missionvao_daze_part1','generic_daze_part2'])
  r.execute('caster','fixture',-1,'target',[dict(effect='basicability_missionvao_daze_part1',target='target',chance=True,resisted=True)])
  self.assertFalse(r.units['target'].effects)
 def test_new_effect_does_not_consume_the_installing_event(self):
  data=dict(self.data,effect=dict(self.data['effect']))
  data['effect']['test_handler']=dict(id='test_handler',type=9,target=[dict(unitSelect=4,battleSide=2)],triggerCondition=[dict(conditionType=25,conditionValue='')],effectReference=[dict(id='generic_taunt_3turn')])
  r=j.CombatRuntime([unit('owner')],data);r.install_script(dict(effectRefs=['test_handler']),'owner')
  r.dispatch_lifecycle(25,'owner');p=next(p for p in r.units['owner'].effects if p.id=='generic_taunt_3turn')
  self.assertEqual(p.expiry_states[0].count,0);self.assertFalse(p.expiry_states[0].start_armed)
  r.dispatch_lifecycle(32,'owner');p=next(p for p in r.units['owner'].effects if p.id=='generic_taunt_3turn');self.assertEqual(p.expiry_states[0].count,0)
 def test_priority_can_expire_before_a_trigger(self):
  r=self.runtime(['generic_dot_SOT02']);data=dict(r.data,effect=dict(r.data['effect']))
  effect=deepcopy(data['effect']['generic_dot_SOT02']);effect['expirationCondition'][1]['priority']=200000;effect['expirationCondition'][1]['conditionValue']='1'
  data['effect'][effect['id']]=effect
  r.data=data;r.scripts.effects=data['effect']
  r.execute('caster','fixture',-1,'target');r.dispatch_lifecycle(25,'target')
  self.assertEqual(r.units['target'].health,10000);self.assertFalse(r.units['target'].effects)
 def test_trigger_failure_rolls_back_lifecycle_counts_and_health(self):
  r=self.runtime(['generic_dot_SOT02']);r.execute('caster','fixture',-1,'target')
  # Existing unknown counter reaction must not partially consume the DOT tick.
  damage=deepcopy(r.data['effect']['basic_dot_damage']);damage['param'].remove('NO_COUNTER_ATTACK')
  data=dict(r.data,effect=dict(r.data['effect']));data['effect'][damage['id']]=damage;r.data=data;r.scripts.effects=data['effect'];r.units['target'].stats['58']=1
  before=deepcopy(r.units)
  with self.assertRaises(j.UnsupportedCombat):r.dispatch_lifecycle(25,'target')
  self.assertEqual(r.units,before)
 def test_complete_native_mission_first_unique_registers_potency_and_dot(self):
  r=self.runtime(['basicability_missionvao_daze_part1','generic_daze_part2'])
  allow(r.units['caster'],'uniqueability_missionvao01',3,'unique')
  r.initialize_passives();self.assertAlmostEqual(r.units['caster'].stat(17),.7,places=6)
  r.execute('caster','fixture',-1,'target',[dict(effect='basicability_missionvao_daze_part1',target='target',chance=False)])
  self.assertIn('dot_debuff',r.units['target'].tags)
  r.dispatch_lifecycle(25,'target');self.assertEqual(r.units['target'].health,9500)
  before=deepcopy(r.units);r.initialize_passives();self.assertEqual(r.units,before)
 def test_opening_preflights_every_unique_before_applying_any(self):
  r=self.runtime([]);allow(r.units['caster'],'uniqueability_missionvao01',3,'unique')
  allow(r.units['caster'],'uniqueability_missionvao02',0,'unique');before=deepcopy(r.units)
  with self.assertRaises(j.UnsupportedCombat):r.initialize_passives()
  self.assertEqual(r.units,before);self.assertFalse(r.opening_applied)
 def test_native_category_any_required_all_and_tag_filters(self):
  r=self.runtime([]);u=r.units['target'];u.categories={'role_tank','species_wookiee'};u.base_tags={'a','b'};u.refresh_tags()
  target=dict(unitSelect=1,battleSide=3,category=dict(category=[dict(categoryId='role_tank'),dict(categoryId='role_attacker')]),requiredCategory=dict(category=[dict(categoryId='role_tank'),dict(categoryId='species_wookiee')]),activeEffectTagCriteria=[dict(tag='missing'),dict(tag='a')],requiredActiveEffectTagCriteria=[dict(tag='a'),dict(tag='b')])
  self.assertEqual(r._targets(dict(target=[target]),'caster',None),['target'])
  target['requiredCategory']['category'].append(dict(categoryId='missing'));self.assertEqual(r._targets(dict(target=[target]),'caster',None),[])
  target['requiredCategory']=None;target['requiredActiveEffectTagCriteria'].append(dict(tag='missing'));self.assertEqual(r._targets(dict(target=[target]),'caster',None),[])

if __name__=='__main__':unittest.main()
