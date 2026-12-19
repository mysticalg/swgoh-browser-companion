"""Native graphs with explicit decisions: component tests, never battle clears."""
import json,sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as combat
import journey_clock as clock
from journey_rng import JavaRandom
from protocol import field
import journey_state

def unit(id,side='player',health=10000,protection=0,**stats):
 values={str(i):0 for i in range(1,63)};values.update({'1':10000,'28':protection,'6':1000,'7':1000,'5':100},**stats)
 return combat.CombatUnit(id=id,side=side,health=health,protection=protection,level=50,stats=values)

def allow(u,id,tier=-1,kind='basic'):u.abilities[id]=dict(tier=tier,kind=kind)
def hit(effect,target,**extra):return dict(effect=effect,target=target,hit=True,critical=False,variance=0,**extra)

class NativeRngTests(unittest.TestCase):
 def test_native_leaf_vectors_and_internal_state(self):
  fixture=json.loads((Path(__file__).parent/'fixtures/native-journey-rng.json').read_text())
  for row in fixture['vectors']:
   rng=JavaRandom(row['seed'])
   for call in row['calls']:
    self.assertEqual(rng.next_int(call['bound']),call['result']);self.assertEqual(rng.seed,call['state'])
 def test_bounds_and_rejection_draws(self):
  for bound in (0,-1,1<<31,True):
   with self.assertRaises(ValueError):JavaRandom(0).next_int(bound)
  r=JavaRandom(0);self.assertEqual(r.next_int(1073741825),516548029);self.assertEqual(r.calls,3)

class NativeAbilityTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.data=combat.catalogue()
 def zaalbar(self,health=1000,protection=500):
  a=unit('zaalbar',health=health,**{'27':.2});b=unit('rancor','opponent',protection=protection)
  allow(a,'basicability_zaalbar',5);allow(a,'specialability_zaalbar01',4,'special')
  return combat.CombatRuntime([a,b],self.data)
 def test_native_mission_heal_requires_the_directed_enemy_not_selected_target(self):
  handler='uniqueability_missionvao02_missionvao_recover_zaalbar_handler'
  for associated,selected,alive,deployed,expected in [
   ('foe','friend',True,True,2000),('friend','foe',True,True,1000),
   (None,'foe',True,True,1000),('foe','other-foe',False,True,1000),
   ('foe','other-foe',True,False,1000)]:
   with self.subTest(associated=associated,selected=selected,alive=alive,deployed=deployed):
    mission=unit('mission');zaalbar=unit('zaalbar',health=1000);friend=unit('friend')
    zaalbar.categories={'selftag_zaalbar'};foe=unit('foe','opponent',health=10000 if alive else 0);foe.alive=alive;foe.deployed=deployed
    r=combat.CombatRuntime([mission,zaalbar,friend,foe,unit('other-foe','opponent')],self.data)
    r.install_script(dict(effectRefs=[handler]),'mission')
    r._emit(71,'mission',associated=associated,selected=selected)
    self.assertEqual(r.units['zaalbar'].health,expected);self.assertFalse(r.full_encounter_ready)
    # This is one unmodified native handler, not Mission's full unique/opening set.
    self.assertEqual(r.opening_applied,set())
 def test_directed_associate_survives_nested_untriggered_effect_references(self):
  data=dict(self.data,effect=dict(self.data['effect']))
  original='uniqueability_missionvao02_missionvao_recover_zaalbar_handler'
  nested=deepcopy(data['effect'][original]);nested.update(id='nested',triggerCondition=[])
  outer=deepcopy(data['effect'][original]);outer.update(id='outer',effectReference=[dict(id='nested')])
  data['effect'].update(nested=nested,outer=outer)
  a=unit('mission');b=unit('zaalbar',health=1000);b.categories={'selftag_zaalbar'}
  r=combat.CombatRuntime([a,b,unit('foe','opponent')],data)
  r.install_script(dict(effectRefs=['outer']),'mission')
  r._emit(71,'mission',associated='foe',selected='zaalbar')
  self.assertEqual(r.units['zaalbar'].health,2000)
 def test_native_role_targets_preserve_side_state_categories_and_selection_exclusions(self):
  owner=unit('first');leader=unit('last');leader.squad_role=2;leader.categories={'required'}
  enemy=unit('enemy','opponent');enemy.squad_role=2
  support=unit('support');support.squad_role=4
  r=combat.CombatRuntime([owner,enemy,support,leader],self.data)
  target=dict(unitSelect=9,battleSide=2,healthState=2,battleDeploymentState=2,category=dict(category=[dict(categoryId='required')]))
  effect=dict(id='query',type=11,target=[target]);combat.validate_effect({'query':effect},'query')
  self.assertEqual(r._targets(effect,'first',None),['last'])
  target['excludeSelectedTarget']=True;self.assertEqual(r._targets(effect,'first','last'),[])
  target['excludeSelectedTarget']=False;r.units['last'].deployed=False;self.assertEqual(r._targets(effect,'first',None),[])
  r.units['last'].deployed=True;r.units['last'].alive=False;self.assertEqual(r._targets(effect,'first',None),[])
  target.update(unitSelect=10,category=None);self.assertEqual(r._targets(effect,'first',None),['support'])
  self.assertFalse(r.full_encounter_ready)
 def test_invalid_native_roles_are_not_reinterpreted_as_default_or_leader(self):
  for role in (0,6,True,None):
   u=unit('unit');u.squad_role=role
   with self.subTest(role=role),self.assertRaises(combat.UnsupportedCombat):combat.CombatRuntime([u],self.data)
 def test_real_captured_tier_damage_lifesteal_and_self_recovery(self):
  r=self.zaalbar();r.execute('zaalbar','basicability_zaalbar',5,'rancor',[hit('basicability_zaalbar_damage_u06','rancor')])
  self.assertEqual(r.units['rancor'].protection,0);self.assertEqual(r.units['rancor'].health,8900)
  self.assertEqual(r.units['zaalbar'].health,2320) # 1600 hit, 320 steal, 1000 ability heal
  self.assertIs(r.units['rancor'],r.scripts.units['rancor']);self.assertIs(r.data,self.data)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.native_draw_order_verified)
  self.assertEqual([t['event'] for t in r.trace if 'event' in t][:2],[36,35])
  self.assertEqual([t['event'] for t in r.trace if 'event' in t][-2:],[11,10])
 def test_preflight_and_mid_execution_failures_are_transactional(self):
  r=self.zaalbar();before=deepcopy(r.units)
  # The taunt is earlier than damage: missing hit decisions must roll it back.
  with self.assertRaises(combat.UnsupportedCombat):r.execute('zaalbar','specialability_zaalbar01',4,'rancor',[])
  self.assertEqual(r.units,before);self.assertEqual(r.trace,[])
  allow(r.units['zaalbar'],'basicability_zaalbar',6)
  with self.assertRaises(combat.UnsupportedCombat):r.execute('zaalbar','basicability_zaalbar',6,'rancor',[])
  self.assertEqual(r.trace,[])
 def test_taunt_native_conditional_damage_and_lifetime(self):
  r=self.zaalbar(health=10000,protection=0)
  r.execute('zaalbar','specialability_zaalbar01',4,'rancor',[hit('specialability_zaalbar01_damage_u05','rancor')])
  self.assertIn('taunt_buff',r.units['zaalbar'].tags);self.assertEqual(r.units['zaalbar'].stat(59),1)
  self.assertEqual(r.units['zaalbar'].cooldowns['specialability_zaalbar01'],3)
  allow(r.units['rancor'],'basicability_rancor')
  r.execute('rancor','basicability_rancor',-1,'zaalbar',[
   dict(effect='basicability_rancor_antiheal_BASE',target='zaalbar',chance=False),
   dict(effect='basicability_rancor_stun_healthy_BASE',target='zaalbar',chance=False),
   hit('basicability_rancor_damage_taunt_BASE','zaalbar')])
  self.assertEqual(r.units['zaalbar'].health,9300)
  for _ in range(2):r.dispatch_lifecycle(49,'zaalbar')
  self.assertIn('taunt_buff',r.units['zaalbar'].tags)
  r.dispatch_lifecycle(49,'zaalbar');self.assertNotIn('taunt_buff',r.units['zaalbar'].tags)
  r.execute('rancor','basicability_rancor',-1,'zaalbar',[
   dict(effect='basicability_rancor_antiheal_BASE',target='zaalbar',chance=False),
   dict(effect='basicability_rancor_stun_healthy_BASE',target='zaalbar',chance=False),
   hit('basicability_rancor_damage_nontaunt_BASE','zaalbar')])
  self.assertEqual(r.units['zaalbar'].health,8300)
 def test_rancor_immunity_blocks_ability_heal_and_lifesteal(self):
  r=self.zaalbar(health=6000,protection=0);allow(r.units['rancor'],'basicability_rancor')
  r.execute('rancor','basicability_rancor',-1,'zaalbar',[
   dict(effect='basicability_rancor_antiheal_BASE',target='zaalbar',chance=True,resisted=False),
   dict(effect='basicability_rancor_stun_healthy_BASE',target='zaalbar',chance=False),
   hit('basicability_rancor_damage_nontaunt_BASE','zaalbar')])
  self.assertEqual(r.units['zaalbar'].health,5000)
  r.execute('zaalbar','basicability_zaalbar',5,'rancor',[hit('basicability_zaalbar_damage_u06','rancor')])
  self.assertEqual(r.units['zaalbar'].health,5000)
  r.dispatch_lifecycle(24);self.assertFalse(r.units['zaalbar'].effects)
 def test_rancor_half_health_boundary_and_stun_guard(self):
  for health,effect in ((5000,'basicability_rancor_stun_healthy_BASE'),(4999,'basicability_rancor_stun_bloodied_BASE')):
   r=self.zaalbar(health=health,protection=0);allow(r.units['rancor'],'basicability_rancor')
   r.execute('rancor','basicability_rancor',-1,'zaalbar',[
    dict(effect='basicability_rancor_antiheal_BASE',target='zaalbar',chance=False),
    dict(effect=effect,target='zaalbar',chance=True,resisted=False),hit('basicability_rancor_damage_nontaunt_BASE','zaalbar')])
   self.assertIn('paralysis_debuff',r.units['zaalbar'].tags)
   with self.assertRaisesRegex(combat.UnsupportedCombat,'stunned'):r.execute('zaalbar','basicability_zaalbar',5,'rancor',[])
 def test_chance_resistance_and_bool_decisions_are_explicit(self):
  r=self.zaalbar(health=6000,protection=0);allow(r.units['rancor'],'basicability_rancor');before=deepcopy(r.units)
  with self.assertRaises(combat.UnsupportedCombat):r.execute('rancor','basicability_rancor',-1,'zaalbar',[dict(effect='basicability_rancor_antiheal_BASE',target='zaalbar',chance=1)])
  self.assertEqual(r.units,before)
 def test_native_health_limits_crossing_does_not_heal_or_snap_down(self):
  u=unit('u',health=2000);u.effects=[combat.Persistent('floor',set(),stat=1,multiplier=.1,kind=20)]
  r=combat.CombatRuntime([u],self.data);r.update_health(u,-5000);self.assertEqual(u.health,1000)
  u.health=500;r.update_health(u,-100);self.assertEqual(u.health,400)
  u.effects=[combat.Persistent('ceiling',set(),stat=2,multiplier=.5,kind=20)]
  u.health=4000;r.update_health(u,3000);self.assertEqual(u.health,5000)
  u.health=6000;r.update_health(u,100);self.assertEqual(u.health,6000)
 def test_protection_bypass_crit_and_no_kill(self):
  r=self.zaalbar(health=10000,protection=2000);r.units['zaalbar'].stats.update({'29':.5,'16':.5})
  decisions=[dict(effect='basicability_zaalbar_damage_u06',target='rancor',hit=True,critical=True,variance=0)]
  r.execute('zaalbar','basicability_zaalbar',5,'rancor',decisions)
  self.assertEqual((r.units['rancor'].health,r.units['rancor'].protection),(8400,400))
  data=dict(self.data,effect=dict(self.data['effect']));e=deepcopy(data['effect']['basicability_zaalbar_damage_u06']);e['param']+=['NO_KILL'];data['effect'][e['id']]=e
  r=combat.CombatRuntime([unit('a'),unit('b','opponent',health=50)],data);allow(r.units['a'],'basicability_zaalbar',5)
  r.execute('a','basicability_zaalbar',5,'b',[hit(e['id'],'b')]);self.assertEqual(r.units['b'].health,1)
 def test_unknown_reactions_passives_and_tiers_are_guarded(self):
  r=self.zaalbar();r.units['rancor'].stats['58']=1
  with self.assertRaisesRegex(combat.UnsupportedCombat,'Counterattack'):r.execute('zaalbar','basicability_zaalbar',5,'rancor',[hit('basicability_zaalbar_damage_u06','rancor')])
  with self.assertRaises(combat.UnsupportedCombat):combat.ability_plan('uniqueability_zaalbar01',-1,self.data)
  with self.assertRaises(combat.UnsupportedCombat):r.execute('zaalbar','basicability_zaalbar',4,'rancor',[])
  with self.assertRaises(combat.UnsupportedCombat):r.dispatch_lifecycle(21,'rancor')
 def test_native_adapter_connects_owned_skills_categories_and_enemy_stats(self):
  stat=lambda id,value:field(19,field(3,id)+field(6,value*100000000))
  replacement=stat(1,250000)+stat(5,100)+stat(6,825)
  enemy=field(1,'enemy')+field(2,'PVE_RANCOR:JOURNEY_REVAN')+field(11,1)+field(6,field(7,replacement)+field(8,50)+field(9,4))
  refs=field(59,field(1,'basicability_rancor'))
  definition=field(1,'PVE_RANCOR:JOURNEY_REVAN')+field(19,1)+field(33,'standard-stat-table')+field(65,2)+field(79,7)+refs
  raw=field(1,'owned')+field(2,'ZAALBAR:FOUR_STAR')+field(8,4)+field(9,70)+field(19,8)+field(16,field(1,'basicskill_ZAALBAR')+field(2,5))+field(16,field(1,'specialskill_ZAALBAR01')+field(2,4))
  state=journey_state.adapt(field(11,definition)+field(4,field(3,'stage')+field(1,field(1,enemy))),field(1,field(1,'owned')+field(2,'ZAALBAR:FOUR_STAR')+field(12,2)))
  r=combat.from_native_inputs(state,{5:[field(1,raw)]},self.data)
  self.assertEqual(r.units['owned'].abilities['basicability_zaalbar']['tier'],5)
  self.assertIn('species_wookiee',r.units['owned'].categories);self.assertEqual(r.units['enemy'].health,250000)
  self.assertEqual(r.units['enemy'].stat(6),825);self.assertTrue(r.native_input_connected)
  self.assertEqual((r.units['owned'].squad_role,r.units['enemy'].squad_role),(2,1))
  self.assertEqual((r.units['owned'].squad_position_priority,r.units['enemy'].squad_position_priority),(0,7))
  old_priority=deepcopy(state);del old_priority['definitions'][0]['squadPositionPriority']
  self.assertIsNone(combat.from_native_inputs(old_priority,{5:[field(1,raw)]},self.data).units['enemy'].squad_position_priority)
  self.assertEqual((r.units['owned'].death_required_for_encounter,r.units['enemy'].death_required_for_encounter),(False,True))
  legacy=deepcopy(state);del legacy['playerCells'][0]['deathRequiredForEncounter']
  self.assertIsNone(combat.from_native_inputs(legacy,{5:[field(1,raw)]},self.data).units['owned'].death_required_for_encounter)
  self.assertEqual((r.units['owned'].action_count_min,r.units['owned'].action_count_max),(1,1))
  self.assertEqual((r.units['enemy'].action_count_min,r.units['enemy'].action_count_max),(0,0)) # Absent native fields are not invented as1.
  self.assertTrue(any('uniqueability_zaalbar' in b for b in r.initialization_blockers));self.assertFalse(r.full_encounter_ready)
  self.assertIsNone(r.native_targeting)
  # Player's packet tactic is not its active auto tactic. The known PvE
  # context uses the verified GameConstants configuration and native enemy
  # protocol mapping; old snapshots do not silently gain missing metadata.
  state['battleType']=1
  configured=combat.from_native_inputs(state,{5:[field(1,raw)]},self.data)
  self.assertEqual(configured.native_targeting.tactics,dict(player=4,opponent=0))
  self.assertEqual(configured.native_targeting.pool(configured.units,'owned'),['enemy'])
  old=deepcopy(state);del old['encounters'][0]['targeting']
  self.assertIsNone(combat.from_native_inputs(old,{5:[field(1,raw)]},self.data).native_targeting)
  r.execute('owned','basicability_zaalbar',5,'enemy',[hit('basicability_zaalbar_damage_u06','enemy')])
  self.assertLess(r.units['enemy'].health,250000)
  preview=combat.input_preview(state,{5:[field(1,raw)]});self.assertTrue(preview['initialized'])
  self.assertEqual(preview['abilitiesExecuted'],0);self.assertFalse(preview['fullCombatReady'])
  # A real NPC skill dictionary can be empty. Native AbilityContext's default
  # is0 for an ability with tiers; baseline only when the tier list is absent.
  state['definitions'][0]['abilityReferences'][0]['id']='basicability_bb8'
  r=combat.from_native_inputs(state,{5:[field(1,raw)]},self.data)
  self.assertEqual(r.units['enemy'].abilities['basicability_bb8']['tier'],0)
  self.assertEqual(r.units['enemy'].abilities['basicability_bb8']['tierSource'],'native AbilityContext default')
 def test_health_limit_event_runs_script_using_updated_unit_state(self):
  data=dict(self.data,effect=dict(self.data['effect']))
  target=dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)
  data['effect'].update({
   'watch_floor':dict(id='watch_floor',type=9,target=[target],triggerCondition=[dict(conditionType=63,conditionValue='')],effectReference=[dict(id='count_survivor'),dict(id='finish',contextIndex=[0])]),
   'count_survivor':dict(id='count_survivor',type=11,target=[target]),
   'finish':dict(id='finish',type=27,param=['VICTORY','CONTEXTUAL_EXECUTE'],target=[])})
  r=self.zaalbar(health=10000,protection=0);r.data=data;r.scripts.effects=data['effect']
  r.units['rancor'].effects.append(combat.Persistent('floor',set(),stat=1,multiplier=.9,kind=20))
  r.install_script(dict(effectRefs=['watch_floor']),'rancor')
  self.assertIs(r.scripts.units['rancor'],r.units['rancor'])
  r.execute('zaalbar','basicability_zaalbar',5,'rancor',[hit('basicability_zaalbar_damage_u06','rancor')])
  self.assertEqual(r.units['rancor'].health,9000);self.assertEqual(r.outcome,'VICTORY')
  # Resolution is an offline script signal. There is no submit or clear method.
  self.assertFalse(r.full_encounter_ready);self.assertTrue(any(t.get('event')==63 for t in r.trace))
 def test_missing_stats_and_inconsistent_pools_are_rejected(self):
  with self.assertRaises(combat.UnsupportedCombat):combat.CombatRuntime([combat.CombatUnit(id='x',side='player')],self.data)
  u=unit('u');u.health=-1
  with self.assertRaises(combat.UnsupportedCombat):combat.CombatRuntime([u],self.data)

class NativeClockTests(unittest.TestCase):
 def test_source_tick_fill_and_unclamped_meter_advance(self):
  a=unit('a',**{'5':200});b=unit('b','opponent',**{'5':100})
  r=clock.choose_next([a,b]);self.assertEqual((r['unit'],r['ticks']),('a',5))
  clock.advance([a,b],r);self.assertEqual((a.speed_fill,b.speed_fill),(1000,500))
  a.speed_fill=1200;a.speed_overflow=1200
  r=clock.choose_next([a,b]);self.assertEqual(r['ticks'],0);self.assertEqual(r['projectedFill']['a'],1200)
 def test_overflow_then_speed_then_explicit_tie(self):
  a=unit('a',**{'5':200});b=unit('b','opponent',**{'5':100})
  a.speed_fill=b.speed_fill=1000;a.speed_overflow=1000;b.speed_overflow=1100
  self.assertEqual(clock.choose_next([a,b])['unit'],'b')
  b.speed_overflow=1000;self.assertEqual(clock.choose_next([a,b])['unit'],'a')
  b.stats['5']=200
  with self.assertRaises(clock.UnsupportedClock):clock.choose_next([a,b])
  self.assertEqual(clock.choose_next([a,b],1)['unit'],'b')
 def test_death_deployment_zero_speed_and_priority_guards(self):
  a=unit('a');b=unit('b','opponent',**{'5':200});b.alive=False
  self.assertEqual(clock.choose_next([a,b])['unit'],'a');b.alive=True;b.deployed=False
  self.assertEqual(clock.choose_next([a,b])['unit'],'a');a.stats['5']=0
  with self.assertRaises(clock.UnsupportedClock):clock.choose_next([a,b])
  with self.assertRaises(clock.UnsupportedClock):clock.choose_next([a,b],priority=['a'])
 def test_native_approximate_float_threshold(self):
  self.assertTrue(clock.approximately(5,5.000001));self.assertFalse(clock.approximately(5,5.00001))
  self.assertTrue(clock.approximately(0,0));self.assertFalse(clock.approximately(0,1e-10))

if __name__=='__main__':unittest.main()
