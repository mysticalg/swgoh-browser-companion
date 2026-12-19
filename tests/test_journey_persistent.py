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
  data=dict(r.data,ability=dict(r.data['ability']),effect=dict(r.data['effect']))
  data['ability']['unsupported']=dict(abilityType=8,effectReference=[dict(id='unknown_opcode')]);data['effect']['unknown_opcode']=dict(id='unknown_opcode',type=999)
  r.data=data;r.scripts.effects=data['effect'];allow(r.units['caster'],'unsupported',-1,'unique');before=deepcopy(r.units)
  with self.assertRaises(j.UnsupportedCombat):r.initialize_passives()
  self.assertEqual(r.units,before);self.assertFalse(r.opening_applied)
 def test_complete_native_zaalbar_second_unique_uses_ally_health_crossing_and_full_turn_expiry(self):
  a=unit('zaalbar');a.categories={'selftag_zaalbar'};allow(a,'uniqueability_zaalbar02',4,'unique')
  mission=unit('mission');mission.categories={'selftag_missionvao'}
  r=j.CombatRuntime([a,mission,unit('foe','opponent')],self.data);r.initialize_passives()
  self.assertAlmostEqual(r.units['zaalbar'].stat(54),.22,places=6);self.assertAlmostEqual(r.units['mission'].stat(35),.22,places=6);self.assertAlmostEqual(r.units['mission'].stat(36),.22,places=6)
  self.assertEqual(r.units['foe'].stat(54),0);self.assertEqual(r.units['zaalbar'].stat(59),0)
  r.update_health(r.units['zaalbar'],-2);self.assertEqual(r.units['zaalbar'].stat(59),0) # excludes owner
  r.update_health(r.units['mission'],-1);self.assertEqual(r.units['zaalbar'].stat(59),0) # equality is not a crossing
  r.update_health(r.units['mission'],1)
  r.update_health(r.units['mission'],-2);self.assertEqual(r.units['zaalbar'].stat(59),1);self.assertEqual(r.units['zaalbar'].stat(58),1)
  self.assertIn('featcounter_retribution',r.units['zaalbar'].tags)
  r.dispatch_lifecycle(32,'zaalbar');self.assertEqual(r.units['zaalbar'].stat(58),1)
  for _ in range(2):r.dispatch_lifecycle(25,'zaalbar');r.dispatch_lifecycle(32,'zaalbar')
  self.assertEqual(r.units['zaalbar'].stat(58),0);self.assertEqual(r.units['zaalbar'].stat(59),0)
  # An already injured ally does not cross the near-full-health threshold again.
  r.update_health(r.units['mission'],-100);self.assertEqual(r.units['zaalbar'].stat(58),0)
  r.update_health(r.units['mission'],10000);r.update_health(r.units['mission'],-2);self.assertEqual(r.units['zaalbar'].stat(58),1)
  self.assertFalse(r.full_encounter_ready)
 def test_all_four_unique_graphs_combine_with_explicit_native_counter_phase_inputs(self):
  a=unit('mission');a.categories={'selftag_missionvao'};allow(a,'uniqueability_missionvao01',3,'unique');allow(a,'uniqueability_missionvao02',3,'unique')
  b=unit('zaalbar');b.categories={'selftag_zaalbar'};allow(b,'uniqueability_zaalbar01',4,'unique');allow(b,'uniqueability_zaalbar02',4,'unique')
  allow(b,'basicability_zaalbar',5)
  foe=unit('foe','opponent');allow(foe,'basicability_zaalbar',5)
  r=j.CombatRuntime([a,b,foe],self.data);r.initialize_passives();self.assertEqual(len(r.opening_applied),4)
  r.execute('foe','basicability_zaalbar',5,'mission',[hit('basicability_zaalbar_damage_u06','mission')])
  self.assertEqual(r.units['zaalbar'].stat(58),1);self.assertEqual(r.units['zaalbar'].stat(59),1)
  before=deepcopy(r.units);trace=deepcopy(r.trace)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Counterattack'):r.execute('foe','basicability_zaalbar',5,'zaalbar',[hit('basicability_zaalbar_damage_u06','zaalbar')])
  self.assertEqual(r.units,before);self.assertEqual(r.trace,trace);self.assertFalse(r.full_encounter_ready)
  r.replay_attack_phase('foe','basicability_zaalbar',5,'zaalbar',[hit('basicability_zaalbar_damage_u06','zaalbar',counterRoll=0,counterTargetIndex=0),hit('basicability_zaalbar_damage_u06','foe')],target_pools={'mission':['foe'],'zaalbar':['foe'],'foe':['mission','zaalbar']},enemy_order=['mission','zaalbar'])
  self.assertEqual((r.units['foe'].health,r.units['zaalbar'].health),(7760,9400))
  self.assertEqual([t['unit'] for t in r.trace if t.get('action')=='counter executed'],['zaalbar'])
  self.assertEqual(r.units['mission'].stat(6),1500);self.assertFalse(r.full_encounter_ready)
 def test_complete_native_mission_second_unique_changes_damage_heals_and_expires_stacks(self):
  mission=unit('mission');mission.categories={'selftag_missionvao'}
  zaalbar=unit('zaalbar',health=5000);zaalbar.categories={'selftag_zaalbar'}
  leader=unit('leader',health=5000);leader.squad_role=2
  foe=unit('foe','opponent');allow(foe,'basicability_zaalbar',5)
  allow(mission,'uniqueability_missionvao02',3,'unique');allow(mission,'basicability_missionvao',3)
  r=j.CombatRuntime([mission,zaalbar,leader,foe],self.data);r.initialize_passives()
  self.assertEqual(r.opening_applied,{('mission','uniqueability_missionvao02')})
  self.assertEqual((r.units['mission'].stat(6),r.units['mission'].stat(7),r.units['zaalbar'].stat(6),r.units['leader'].stat(6)),(1400,1400,1400,1000))
  # Zaalbar taking physical damage creates independent two-full-turn stacks
  # on Mission. This uses the native incoming-hit event from execute().
  for _ in range(2):r.execute('foe','basicability_zaalbar',5,'zaalbar',[hit('basicability_zaalbar_damage_u06','zaalbar')])
  self.assertEqual(r.units['zaalbar'].health,1800);self.assertEqual(r.units['mission'].stat(6),1600)
  stacks=[p for p in r.units['mission'].effects if p.id=='uniqueability_missionvao02_offense_stacking']
  self.assertEqual(len(stacks),2);self.assertEqual(len({p.stacking_line for p in stacks}),2)
  r.execute('mission','basicability_missionvao',3,'foe',[dict(effect='basicability_missionvao_daze_part1',target='foe',chance=False),hit('basicability_missionvao_damage_u04','foe')])
  self.assertEqual(r.units['zaalbar'].health,2800);self.assertEqual(r.units['leader'].health,5000)
  damage=next(t['damage'] for t in reversed(r.trace) if t.get('effect')=='basicability_missionvao_damage_u04' and t.get('action')=='damage')
  self.assertEqual(damage,j.f32(j.f32(1600)*j.f32(1.846)))
  r.dispatch_lifecycle(32,'mission');self.assertEqual(r.units['mission'].stat(6),1600) # no start: not a full turn
  for _ in range(2):r.dispatch_lifecycle(25,'mission');r.dispatch_lifecycle(32,'mission')
  self.assertEqual(r.units['mission'].stat(6),1400);self.assertFalse(any(p.id=='uniqueability_missionvao02_offense_stacking' for p in r.units['mission'].effects))
  before=deepcopy(r.units);r.initialize_passives();self.assertEqual(r.units,before)
  self.assertFalse(r.full_encounter_ready)
 def test_native_mission_marked_healing_and_explicit_role_bonuses_are_distinct(self):
  markers={'uniqueability_missionvao02_battle_is_TW_Marker','uniqueability_missionvao02_consider_leader_as_zaalbar_marker'}
  for role,marked,expected in [(1,markers,1000),(2,set(),1000),(2,{next(iter(markers))},1000),(2,markers,1400),(4,markers,1000)]:
   with self.subTest(role=role,markers=len(marked)):
    a=unit('mission');a.categories={'selftag_missionvao'};allow(a,'uniqueability_missionvao02',3,'unique')
    leader=unit('leader',health=5000);leader.squad_role=role;leader.base_tags=set(marked);leader.refresh_tags()
    r=j.CombatRuntime([a,leader,unit('foe','opponent')],self.data);r.initialize_passives()
    self.assertEqual(r.units['leader'].stat(6),expected)
    r._emit(71,'mission',associated='foe')
    # The native heal uses SELECT_ALL plus both markers. Its name says leader,
    # but unlike the offense definition it does not impose SELECT_LEADER.
    self.assertEqual(r.units['leader'].health,6000 if marked==markers else 5000)
    r._emit(48,'leader','physical_damage',associated='foe')
    self.assertEqual(r.units['mission'].stat(6),1500 if role==2 and marked==markers else 1400)
 def test_native_mission_cleanup_and_reapply_graphs_follow_controlled_notifications(self):
  a=unit('mission');a.categories={'selftag_missionvao'};allow(a,'uniqueability_missionvao02',3,'unique')
  b=unit('zaalbar');b.categories={'selftag_zaalbar'}
  r=j.CombatRuntime([a,b],self.data);r.initialize_passives();self.assertEqual(r.units['zaalbar'].stat(6),1400)
  r._emit(21,'mission');self.assertEqual(r.units['zaalbar'].stat(6),1000)
  r._emit(18,'mission');self.assertEqual(r.units['zaalbar'].stat(6),1400)
  # These graphs are verified under explicit notifications; the automatic
  # death/revive order remains blocked and cannot be replaced with these calls.
  self.assertFalse(r.full_encounter_ready)
 def test_native_category_any_required_all_and_tag_filters(self):
  r=self.runtime([]);u=r.units['target'];u.categories={'role_tank','species_wookiee'};u.base_tags={'a','b'};u.refresh_tags()
  target=dict(unitSelect=1,battleSide=3,category=dict(category=[dict(categoryId='role_tank'),dict(categoryId='role_attacker')]),requiredCategory=dict(category=[dict(categoryId='role_tank'),dict(categoryId='species_wookiee')]),activeEffectTagCriteria=[dict(tag='missing'),dict(tag='a')],requiredActiveEffectTagCriteria=[dict(tag='a'),dict(tag='b')])
  self.assertEqual(r._targets(dict(target=[target]),'caster',None),['target'])
  target['requiredCategory']['category'].append(dict(categoryId='missing'));self.assertEqual(r._targets(dict(target=[target]),'caster',None),[])
  target['requiredCategory']=None;target['requiredActiveEffectTagCriteria'].append(dict(tag='missing'));self.assertEqual(r._targets(dict(target=[target]),'caster',None),[])

if __name__=='__main__':unittest.main()
