"""Original Zam graphs with controlled decisions, not live quest submissions."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
import journey_combat as j
import journey_resistance as resistance
from journey_damage import f32

ABILITY='specialability_zamwesell01'
HANDLER=ABILITY+'_bomb_handler_BASE'
DAMAGE=ABILITY+'_bomb_damage_BASE'
SPEED=ABILITY+'_speed_buff_BASE'
CONSTANTS={family:dict(rating_mod=2400.,level_min=0.,level_max=f32(.15),per_level=f32(.01),base_chance=f32(.1)) for family in ('physical','special')}

class ThermalCombatTests(unittest.TestCase):
 def runtime(self,foes=None,data=None):
  r=j.CombatRuntime([unit('zam'),*(foes or [unit('foe','opponent')])],data=data)
  allow(r.units['zam'],ABILITY,-1,'special');r.configure_native_critical_constants(CONSTANTS,allow_chance_mechanics=True)
  return r
 def apply(self,r,resisted=(),speed=True):
  decisions=[dict(effect=HANDLER,target=u.id,resisted=u.id in resisted) for u in r.units.values() if u.side=='opponent']
  decisions.append(dict(effect=SPEED,target='zam',chance=speed))
  r.execute('zam',ABILITY,decisions=decisions)
 def test_every_native_zam_thermal_tier_validates(self):
  for tier in range(-1,len(j.catalogue()['ability'][ABILITY]['tier'])):
   with self.subTest(tier=tier):self.assertEqual(j.ability_plan(ABILITY,tier)['id'],ABILITY)
 def test_original_aoe_counts_attempts_including_resisted_targets(self):
  r=self.runtime([unit('a','opponent'),unit('b','opponent'),unit('c','opponent')]);self.apply(r,{'b'})
  self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],3)
  self.assertIn('bomb_debuff',r.units['a'].tags);self.assertNotIn('bomb_debuff',r.units['b'].tags)
  self.assertIn('bomb_debuff',r.units['c'].tags)
  self.assertEqual(r.criteria.abilities[ABILITY],1)
  self.assertFalse(r.criteria.snapshot()['complete']);self.assertFalse(r.full_encounter_ready)
 def test_target_chance_flags_are_prepared_before_resistance_checks(self):
  class ObservedTape(j.DecisionTape):
   def __init__(self):super().__init__();self.calls=[]
   def boolean(self,effect,target,key):self.calls.append((target,key));return key=='chance'
  r=self.runtime([unit('a','opponent'),unit('b','opponent')])
  data=dict(r.data,effect=dict(r.data['effect']));effect=deepcopy(data['effect'][HANDLER]);effect['chance']=50;data['effect'][HANDLER]=effect;r.data=data
  tape=ObservedTape();r._effect(HANDLER,'zam',None,[],[],tape)
  self.assertEqual(tape.calls,[('a','chance'),('b','chance'),('a','resisted'),('b','resisted')])
 def test_native_resistance_uses_both_temporary_potency_modifiers(self):
  r=self.runtime([unit('a','opponent',**{'18':.5}),unit('b','opponent',**{'18':.5})])
  r.configure_native_resistance(resistance.BUILD_0411,allow_chance_mechanics=True,allies_by_unit={id:[] for id in r.units})
  r.execute('zam',ABILITY,decisions=[dict(effect=HANDLER,target='a',resistanceRoll=0),dict(effect=HANDLER,target='b',resistanceRoll=99),dict(effect=SPEED,target='zam',chance=False)])
  rolls=[x for x in r.trace if x.get('action')=='native resistance roll']
  self.assertEqual(len(rolls),2)
  for row in rolls:self.assertAlmostEqual(row['chance'],.25,places=6)
  self.assertNotIn('bomb_debuff',r.units['a'].tags);self.assertIn('bomb_debuff',r.units['b'].tags)
  self.assertEqual(r.criteria.effects['featcounter_bomb_debuff'],2)
  self.assertEqual(r.units['zam'].stat(17),0) # Temporary potency expires on PERFORMMOVE.
 def test_native_resistance_bypasses_do_not_require_a_roll(self):
  for allow_chance,allies in [(False,[]),(True,['zam'])]:
   with self.subTest(allow_chance=allow_chance):
    r=self.runtime();membership={id:[] for id in r.units};membership['foe']=allies
    r.configure_native_resistance(resistance.BUILD_0411,allow_chance_mechanics=allow_chance,allies_by_unit=membership)
    r.execute('zam',ABILITY,decisions=[dict(effect=SPEED,target='zam',chance=False)])
    self.assertIn('bomb_debuff',r.units['foe'].tags)
    self.assertFalse(any(x.get('action')=='native resistance roll' for x in r.trace))
 def test_original_detonates_on_second_target_turn_then_expires(self):
  r=self.runtime();self.apply(r)
  r.dispatch_lifecycle(25,'foe');self.assertEqual(r.units['foe'].health,10000)
  r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=DAMAGE,target='foe',criticalRoll=99)])
  self.assertEqual(r.units['foe'].health,8500);self.assertNotIn('bomb_debuff',r.units['foe'].tags)
  r.dispatch_lifecycle(25,'foe');self.assertEqual(r.units['foe'].health,8500)
  actions=[x.get('action') for x in r.trace if x.get('effect') in (HANDLER,DAMAGE)]
  self.assertLess(actions.index('triggered'),actions.index('damage'))
  self.assertLess(actions.index('damage'),actions.index('expired'))
 def test_native_critical_roll_and_mitigation_apply_to_percentage_bomb(self):
  r=self.runtime([unit('foe','opponent',protection=2000,**{'8':375})]);self.apply(r)
  r.dispatch_lifecycle(25,'foe')
  r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=DAMAGE,target='foe',criticalRoll=0)])
  # 15% * 10k HP * 1.5 critical * .5 mitigation =1125, absorbed by protection.
  self.assertEqual((r.units['foe'].health,r.units['foe'].protection),(10000,875))
  row=next(x for x in r.trace if x.get('action')=='native critical roll')
  self.assertTrue(row['critical']);self.assertEqual(row['roll'],0)
 def test_battle_mode_without_chance_mechanics_consumes_no_critical_roll(self):
  r=self.runtime();self.apply(r)
  r.configure_native_critical_constants(CONSTANTS,allow_chance_mechanics=False)
  r.dispatch_lifecycle(25,'foe');r.dispatch_lifecycle(25,'foe')
  self.assertEqual(r.units['foe'].health,8500)
  self.assertFalse(any(x.get('action')=='native critical roll' for x in r.trace))
 def test_predamage_reaction_changes_stats_before_native_critical_query(self):
  original=j.catalogue();data=dict(original,effect=dict(original['effect']))
  data['effect']['predamage-avoidance']=dict(id='predamage-avoidance',type=8,param=['CRITICAL_NEGATE_CHANCE_PERCENT_ADDITIVE'],additiveAmountDecimal=5000,target=[dict(unitSelect=4,battleSide=2)])
  data['effect']['predamage-handler']=dict(id='predamage-handler',type=9,target=[dict(unitSelect=4,battleSide=2)],triggerCondition=[dict(conditionType=71,conditionValue='')],effectReference=[dict(id='predamage-avoidance')])
  r=self.runtime(data=data);self.apply(r);r.install_script(dict(effectRefs=['predamage-handler']),'foe')
  r.dispatch_lifecycle(25,'foe');r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=DAMAGE,target='foe',criticalRoll=0)])
  row=next(x for x in r.trace if x.get('action')=='native critical roll')
  self.assertAlmostEqual(row['chance'],-.4,places=6);self.assertFalse(row['critical'])
  self.assertEqual(r.units['foe'].health,8500)
 def test_unflagged_detonation_uses_holder_stats_not_original_applier(self):
  r=self.runtime();r.units['zam'].stats['14']=2400;self.apply(r)
  r.dispatch_lifecycle(25,'foe');r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=DAMAGE,target='foe',criticalRoll=50)])
  row=next(x for x in r.trace if x.get('action')=='damage')
  self.assertEqual((row['source'],row['statAttacker']),('foe','foe'))
  self.assertFalse(row['critical']);self.assertEqual(r.units['foe'].health,8500)
 def test_critical_callback_runs_after_source_amount_is_captured(self):
  original=j.catalogue();data=dict(original,effect=dict(original['effect']))
  data['effect']['on-crit-offense']=dict(id='on-crit-offense',type=8,param=['OFFENSE_PERCENT_ADDITIVE'],additiveAmountDecimal=10000,target=[dict(unitSelect=4,battleSide=2)])
  data['effect']['on-crit-handler']=dict(id='on-crit-handler',type=9,target=[dict(unitSelect=4,battleSide=2)],triggerCondition=[dict(conditionType=8,conditionValue='')],effectReference=[dict(id='on-crit-offense')])
  r=self.runtime(data=data);allow(r.units['zam'],'basicability_zamwesell')
  r.install_script(dict(effectRefs=['on-crit-handler']),'zam')
  r.execute('zam','basicability_zamwesell',selected='foe',decisions=[dict(effect='basicability_zamwesell_damage_BASE',target='foe',hit=True,criticalRoll=0,variance=0)])
  damage=next(x for x in r.trace if x.get('action')=='damage')
  self.assertEqual(r.units['zam'].stat(6),2000)
  self.assertEqual(damage['damage'],1848);self.assertTrue(damage['critical'])
 def test_recent_damage_and_received_critical_conditions_follow_native_order(self):
  original=j.catalogue();data=dict(original,effect=dict(original['effect']))
  target=[dict(unitSelect=4,battleSide=2)]
  data['effect']['read-recent']=dict(id='read-recent',type=22,blackboardName='RECENT_DAMAGE_VALUE',target=target)
  data['effect']['capture-recent']=dict(id='capture-recent',type=8,param=['ACCURACY'],contextMultiplierDecimal=10000,target=target)
  for name,event in [('source-watch',58),('crit-watch',9),('receive-watch',13)]:
   data['effect'][name]=dict(id=name,type=9,target=target,triggerCondition=[dict(conditionType=event,conditionValue='')],effectReference=[dict(id='read-recent'),dict(id='capture-recent')])
  r=self.runtime(data=data);allow(r.units['zam'],'basicability_zamwesell')
  r.units['foe'].blackboard['RECENT_DAMAGE_VALUE']=-1
  r.install_script(dict(effectRefs=['source-watch']),'zam')
  r.install_script(dict(effectRefs=['crit-watch','receive-watch']),'foe')
  r.execute('zam','basicability_zamwesell',selected='foe',decisions=[dict(effect='basicability_zamwesell_damage_BASE',target='foe',hit=True,criticalRoll=0,variance=0)])
  self.assertEqual([p.numeric_amount for p in r.units['zam'].effects if p.id=='capture-recent'],[1848])
  self.assertEqual([p.numeric_amount for p in r.units['foe'].effects if p.id=='capture-recent'],[-1,1848])
  self.assertEqual(r.units['foe'].blackboard['RECENT_DAMAGE_VALUE'],1848)
  events=[x['event'] for x in r.trace if not x.get('action') and x.get('event') in (8,9,13,58)]
  self.assertEqual(events,[8,58,9,13])
 def test_original_raid_and_resistant_damage_branches_follow_target_filters(self):
  for mode,damage,suffix in [('normal',1500,''),('raid',3,'_raidboss'),('resistant',30,'_percenthealthresistant')]:
   with self.subTest(mode=mode):
    foe=unit('foe','opponent')
    if mode=='raid':foe.categories.add('role_raidboss')
    if mode=='resistant':foe.base_tags.add('percent_health_resistant');foe.refresh_tags()
    r=self.runtime([foe]);self.apply(r);r.dispatch_lifecycle(25,'foe')
    id=ABILITY+'_bomb_damage'+suffix+'_BASE'
    r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=id,target='foe',criticalRoll=99)])
    self.assertEqual(r.units['foe'].health,10000-damage)
    self.assertEqual([x['effect'] for x in r.trace if x.get('action')=='damage'],[id])
 def test_original_overlapping_boss_and_resistant_filters_apply_both_branches(self):
  foe=unit('foe','opponent');foe.categories.add('role_raidboss');foe.base_tags.add('percent_health_resistant');foe.refresh_tags()
  r=self.runtime([foe]);self.apply(r);r.dispatch_lifecycle(25,'foe')
  ids=[ABILITY+'_bomb_damage'+suffix+'_BASE' for suffix in ('_raidboss','_percenthealthresistant')]
  r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=id,target='foe',criticalRoll=99) for id in ids])
  self.assertEqual(r.units['foe'].health,9967)
  self.assertEqual([x['effect'] for x in r.trace if x.get('action')=='damage'],ids)
 def test_native_thermal_detonation_damage_tag_triggers_existing_bomb_early(self):
  r=self.runtime();self.apply(r)
  r.units['zam'].categories.update(('profession_scoundrel','selftag_zamwesell'))
  basic_damage='basicability_zamwesell_damage_BASE'
  allow(r.units['zam'],'basicability_zamwesell')
  r.execute('zam','basicability_zamwesell',selected='foe',decisions=[dict(effect=basic_damage,target='foe',hit=True,criticalRoll=99,variance=0),dict(effect=DAMAGE,target='foe',criticalRoll=99)])
  self.assertNotIn('bomb_debuff',r.units['foe'].tags)
  damages=[x for x in r.trace if x.get('action')=='damage']
  self.assertEqual([x['effect'] for x in damages],[DAMAGE,basic_damage])
  self.assertEqual(r.units['foe'].health,10000-sum(x['hpDamage'] for x in damages))
  self.assertEqual((r.units['zam'].speed_fill,r.units['zam'].speed_overflow),(100,100))
  self.assertEqual(r.units['zam'].blackboard['RECENT_RECOVER_VALUE'],100)
  self.assertEqual(r.units['zam'].blackboard_sources['RECENT_RECOVER_VALUE'],'basicability_zamwesell_quicken_BASE')
  self.assertEqual([x['event'] for x in r.trace if x.get('event') in (65,68)],[65,68])
 def test_unproven_damage_modifiers_are_not_ignored(self):
  for configured,reason in [(False,'damage-modifier profile is absent'),(True,'damage tracker definition is unavailable')]:
   with self.subTest(configured=configured):
    r=self.runtime();self.apply(r);r.dispatch_lifecycle(25,'foe')
    if configured:r.configure_native_damage_modifiers(epsilon=2**-149)
    r.units['foe'].effects.append(j.Persistent('unknown-damage-modifier',set(),kind=29))
    before=deepcopy(r.units)
    with self.assertRaisesRegex(j.UnsupportedCombat,reason):
     r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=DAMAGE,target='foe',criticalRoll=99)])
    self.assertEqual(r.units,before)
 def test_full_meter_quicken_adds_overflow_without_inventing_actual_gain(self):
  r=self.runtime();r.units['zam'].categories.add('selftag_zamwesell')
  r.units['zam'].speed_fill=1000;r.units['zam'].speed_overflow=1250
  r.units['zam'].blackboard['RECENT_RECOVER_VALUE']=7
  context=[{'observedScoundrelCount':2}]
  r._effect('basicability_zamwesell_quicken_BASE','foe',None,context,[],j.DecisionTape())
  self.assertEqual((r.units['zam'].speed_fill,r.units['zam'].speed_overflow),(1000,1450))
  self.assertEqual(context[-1],{'zam':0})
  self.assertEqual(r.units['zam'].blackboard['RECENT_RECOVER_VALUE'],7)
  self.assertEqual([x['event'] for x in r.trace if x.get('event') in (65,68)],[65])
 def test_missing_detonation_decision_rolls_back_trigger_and_expiration(self):
  r=self.runtime();self.apply(r);r.dispatch_lifecycle(25,'foe');before=dict(units=deepcopy(r.units),trace=deepcopy(r.trace))
  with self.assertRaisesRegex(j.UnsupportedCombat,'criticalRoll'):r.dispatch_lifecycle(25,'foe')
  self.assertEqual(r.units,before['units']);self.assertEqual(r.trace,before['trace'])
  r.dispatch_lifecycle(25,'foe',decisions=[dict(effect=DAMAGE,target='foe',criticalRoll=99)])
  self.assertEqual(r.units['foe'].health,8500)
 def test_original_speed_up_uses_numeric_stack_and_full_turn_expiration(self):
  r=self.runtime();self.apply(r);self.assertEqual(r.units['zam'].stat(5),125)
  for _ in range(2):r.dispatch_lifecycle(25,'zam');r.dispatch_lifecycle(32,'zam')
  self.assertEqual(r.units['zam'].stat(5),100);self.assertNotIn('speed_buff',r.units['zam'].tags)
 def test_incomplete_or_invalid_critical_constants_cannot_replace_valid_config(self):
  r=self.runtime();before=deepcopy(r.native_critical_constants)
  for value in ({},dict(physical=CONSTANTS['physical']),dict(physical={**CONSTANTS['physical'],'rating_mod':0},special=CONSTANTS['special'])):
   with self.assertRaises(j.UnsupportedCombat):r.configure_native_critical_constants(value,allow_chance_mechanics=True)
   self.assertEqual(r.native_critical_constants,before)

if __name__=='__main__':unittest.main()
