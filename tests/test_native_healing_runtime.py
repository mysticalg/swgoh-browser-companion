"""Actual recovery effects and ApplyHeal callbacks connected to battle state."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_encounter_recovery as e
import journey_death_callbacks as d
import journey_results as results
from test_journey_combat import unit,allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'

class NativeHealingRuntimeTests(unittest.TestCase):
 def runtime(self,kind=j.CombatRuntime,*,maximum=10000,health=1000,ally=False):
  units=[unit('a',health=health,protection=50,**{'1':maximum,'28':1000}),unit('b','player' if ally else 'opponent')]
  if ally:units.append(unit('c','opponent'))
  for u in units:u.combat_type=1
  r=kind(units);r.configure_native_targeting({side:[dict(id=u.id,slot=n,role=1) for n,u in enumerate(units) if u.side==side] for side in ('player','opponent')},dict(player=4,opponent=0))
  r.configure_native_headless_death_callbacks(d.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  r.configure_native_battle_statistics({id:results.StatisticsUnit(id,'native-'+id,0 if u.side=='player' else 1,()) for id,u in r.units.items()})
  r.configure_native_healing(e.HealMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule','NoOpBattleView',1,'RECENT_RECOVER_VALUE'),{id:e.UnitAdmission(0 if u.side=='player' else 1,0,(),(),id) for id,u in r.units.items()},{id:(None,None) for id in r.units})
  return r
 def damage_only(self,r):
  r.data=dict(r.data,ability=dict(r.data['ability'],**{'health-steal-native-shape':dict(abilityType=7,effectReference=[dict(id=DAMAGE)])}))
  allow(r.units['a'],'health-steal-native-shape')
 def snapshot(self,r):return deepcopy((r.units,r.trace,r.criteria,r.deaths,r.battle_statistics,None if r.native_rng is None else r.native_rng.seed))
 def fixture(self,r,*,shield=False,additive=0,multiplier=5000,follow=False):
  data=dict(r.data,effect=dict(r.data['effect']),ability=dict(r.data['ability']))
  target=[dict(unitSelect=4,battleSide=2,healthState=2,battleDeploymentState=2)]
  data['effect']['native-shape-recovery']=dict(id='native-shape-recovery',type=2,param=['SHIELD' if shield else 'HEALTH'],target=target,additiveAmountDecimal=additive,multiplierAmountDecimal=multiplier,descriptiveTag=[dict(tag='health_recovery')])
  refs=[dict(id='native-shape-recovery')]
  if follow:
   data['effect']['after-positive-context']=dict(id='after-positive-context',type=21,param=['BLACKBOARD_OVERRIDE','CONTEXTUAL_EXECUTE'],target=target,blackboardName='native-context-observed',additiveAmountDecimal=10000)
   refs.append(dict(id='after-positive-context'))
  data['ability']['recovery-fixture']=dict(abilityType=7,effectReference=refs)
  r.data=data;r.scripts.effects=data['effect'];allow(r.units['a'],'recovery-fixture')
 def test_normal_effect_truncates_maximum_then_rounds_request_nearest_even_and_keeps_raw_context(self):
  r=self.runtime(maximum=101.9,health=1);self.fixture(r)
  r.execute('a','recovery-fixture')
  self.assertEqual(r.units['a'].health,51)
  observed=next(x for x in r.trace if x.get('action')=='native recovery effect')
  self.assertEqual((observed['contextResult'],observed['requested'],observed['actualHealth']),(50.5,50,50))
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,50)
  self.assertEqual(r.units['a'].blackboard_sources['RECENT_RECOVER_VALUE'],'native-shape-recovery')
 def test_full_health_has_positive_native_module_context_without_fabricated_healing(self):
  r=self.runtime(maximum=101.9,health=101);self.fixture(r,follow=True)
  r.execute('a','recovery-fixture')
  self.assertEqual(r.units['a'].health,101)
  self.assertEqual(r.units['a'].blackboard['native-context-observed'],1)
  self.assertEqual(r.battle_statistics.unit_stats,{})
  self.assertNotIn('RECENT_RECOVER_VALUE',r.units['a'].blackboard)
 def test_protection_intended_actual_and_statistics_precede_source_tagged_conditions(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event in (64,67):self.trace.append(dict(healObserved=event,associated=kwargs.get('associated'),tags=tuple(kwargs.get('event_tags') or ()),tracked=self.battle_statistics.unit_stats['a'].healing_dealt))
    return super()._emit(event,recipient,*args,**kwargs)
  r=self.runtime(Observe);r.apply_native_heal('a','a',0,200,source_effect=DAMAGE,track_healing_stat=True,resolve_heal_triggers=False)
  self.assertEqual(r.units['a'].protection,250)
  rows=[x for x in r.trace if 'healObserved' in x]
  tags=tuple(x['tag'] for x in r.data['effect'][DAMAGE]['descriptiveTag'])
  self.assertEqual([(x['healObserved'],x['associated'],x['tags'],x['tracked']) for x in rows],[(64,'a',tags,200),(67,'a',tags,200)])
 def test_health_steal_uses_actual_damage_tags_and_does_not_count_normal_healing(self):
  r=self.runtime();r.units['a'].stats['27']=.25;self.damage_only(r)
  r.execute('a','health-steal-native-shape',-1,'b',[hit(DAMAGE,'b')])
  self.assertEqual(r.units['a'].health,1400)
  self.assertEqual(r.units['a'].blackboard_sources['RECENT_RECOVER_VALUE'],DAMAGE)
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,0)
  self.assertEqual(r.battle_statistics.unit_stats['a'].damage_dealt,1600)
 def test_health_steal_respects_source_proven_health_recovery_immunity_tag(self):
  r=self.runtime();r.units['a'].stats['27']=.25;self.damage_only(r)
  r.units['a'].effects.append(j.Persistent('observed-immunity',set(),affected={'health_recovery'},kind=6))
  r.execute('a','health-steal-native-shape',-1,'b',[hit(DAMAGE,'b')])
  self.assertEqual(r.units['a'].health,1000)
  self.assertTrue(any(x.get('action')=='native health steal immune' for x in r.trace))
 def test_dead_target_heal_is_noop_while_dead_healer_can_heal_living_ally(self):
  r=self.runtime();r.units['b'].health=0;r.units['b'].alive=False
  r.deaths['b']=j.DeathLatch('a',DAMAGE,())
  before=deepcopy(r.units['b']);r.apply_native_heal('b','a',50,0,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(r.units['b'],before);self.assertEqual(r.battle_statistics.unit_stats,{})
  r=self.runtime(ally=True);r.units['a'].health=0;r.units['a'].alive=False;r.deaths['a']=j.DeathLatch('c',DAMAGE,())
  r.units['b'].health=1000;r.apply_native_heal('b','a',50,0,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(r.units['b'].health,1050);self.assertEqual(r.units['a'].health,0)
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,50)
 def test_player_healing_opponent_is_not_counted_and_late_failure_rolls_back_stats(self):
  r=self.runtime();r.units['b'].health=1000
  r.apply_native_heal('b','a',100,0,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(r.units['b'].health,1100);self.assertEqual(r.battle_statistics.unit_stats,{})
  class Fail(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event==70:raise j.UnsupportedCombat('unsupported actual-heal reaction')
    return super()._emit(event,recipient,*args,**kwargs)
  r=self.runtime(Fail);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'actual-heal reaction'):r.apply_native_heal('a','a',100,0,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(self.snapshot(r),before)
 def test_unknown_recovery_modifier_is_not_silently_ignored(self):
  r=self.runtime();self.fixture(r)
  r.units['a'].effects.append(j.Persistent('unknown-modifier',set(),kind=33));before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'recovery[- ]modifier'):r.execute('a','recovery-fixture')
  self.assertEqual(self.snapshot(r),before)

 def test_unrelated_unit_recovery_modifier_does_not_enter_source_target_query(self):
  r=self.runtime();self.fixture(r)
  r.units['b'].effects.append(j.Persistent('unknown-modifier',set(),kind=33))
  before=r.units['a'].health
  r.execute('a','recovery-fixture')
  self.assertGreater(r.units['a'].health,before)

 def consular_fixture(self,r,recovery):
  # Original effects in their original query->recovery order. This deliberately
  # isolates the healing subgraph; it does not admit the full assist ability.
  r.data=dict(r.data,ability=dict(r.data['ability'],**{'consular-healing-subgraph':dict(abilityType=7,effectReference=[dict(id='query_health_self_INSTANT'),dict(id=recovery,contextIndex=[0])])}))
  allow(r.units['a'],'consular-healing-subgraph')

 def test_original_consular_self_max_health_query_heals_all_allies_from_source_maximum(self):
  r=self.runtime(maximum=101.9,health=1,ally=True);r.units['b'].health=100
  recovery='specialability_jediknightconsular01_recover_health_all'
  self.consular_fixture(r,recovery);r.execute('a','consular-healing-subgraph')
  queried=next(x for x in r.trace if x.get('action')=='native stat queried')
  self.assertEqual((queried['target'],queried['stat']),('a',1))
  self.assertAlmostEqual(queried['value'],101.9,places=4)
  # 25% of the healer's queried maximum, not either recipient's maximum.
  self.assertEqual((r.units['a'].health,r.units['b'].health),(26,125))
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,50)
  rows=[x for x in r.trace if x.get('action')=='native recovery effect']
  self.assertEqual([x['requested'] for x in rows],[25,25])
  self.assertFalse(r.full_encounter_ready)

 def test_contextual_recovery_requires_native_healing_and_rolls_back_query_on_failure(self):
  r=self.runtime();self.consular_fixture(r,'specialability_jediknightconsular01_recover_health_all')
  r.native_heal_mode=None;before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'requires native healing'):r.execute('a','consular-healing-subgraph')
  self.assertEqual(self.snapshot(r),before)

 def test_health_context_max_multiplier_uses_each_recipient_truncated_maximum(self):
  r=self.runtime(maximum=101.9,health=1,ally=True);r.units['b'].health=1;r.units['b'].stats['1']=50.9
  self.fixture(r,additive=20000,multiplier=2500)
  effect=r.data['effect']['native-shape-recovery']
  effect.update(param=['HEALTH','CONTEXT_MAX_MULTIPLIER'],contextMultiplierDecimal=1000,target=[dict(unitSelect=1,battleSide=2)])
  query='query_health_self_INSTANT'
  r.data['ability']['recovery-fixture']['effectReference'].insert(0,dict(id=query))
  r.execute('a','recovery-fixture')
  rows=[x for x in r.trace if x.get('action')=='native recovery effect']
  for row,maximum in zip(rows,(101,50)):
   value=e.recovery_value(maximum,additive=2,multiplier=.25,modifier=1,context=j.f32(101.9),context_multiplier=.1,context_max_multiplier=True)
   self.assertEqual(row['contextResult'],value)
   self.assertEqual(row['requested'],e.recovery_request(value,health=True,definition_multiplier=.25))

 def bonus_runtime(self,kind=j.CombatRuntime):
  from test_seeded_thermal_ability import configure
  r=configure(self.runtime(kind,ally=True))
  for id in ('a','b'):r.units[id].categories.add('affiliation_republic')
  r.units['a'].categories.add('selftag_anakinknight');r.units['a'].stats['21']=1.0
  r.configure_native_battle_statistics({id:results.StatisticsUnit(id,'native-'+id,0 if u.side=='player' else 1,tuple(sorted(u.categories))) for id,u in r.units.items()})
  r.units['c'].health=1000000;r.units['c'].stats['1']=1000000
  ability='specialability_anakinknight01';allow(r.units['a'],ability,6,'special')
  r.execute_seeded_character_ability('a',ability,6,'c')
  self.assertEqual(j.shields.UnitShieldPool(r.units['a']).bonus,1000)
  return r

 def test_heal_fills_permanent_then_generated_bonus_but_statistics_use_permanent(self):
  r=self.bonus_runtime();r.update_health(r.units['a'],0,-400)
  r.apply_native_heal('a','a',0,1200,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(r.units['a'].protection,1000)
  self.assertEqual(j.shields.UnitShieldPool(r.units['a']).bonus,850)
  checkpoint=next(row for row in reversed(r.trace) if row.get('action')=='native healing executed')
  self.assertEqual(checkpoint['actualShield'],950)
  self.assertEqual(r.battle_statistics.unit_stats['a'].healing_dealt,950)

 def test_bonus_only_heal_does_not_invent_permanent_shield_healing_statistics(self):
  r=self.bonus_runtime();r.units['a'].protection=1000
  r.update_health(r.units['a'],0,-400)
  before=r.battle_statistics.unit_stats.get('a')
  before_healing=0 if before is None else before.healing_dealt
  r.apply_native_heal('a','a',0,200,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(j.shields.UnitShieldPool(r.units['a']).bonus,800)
  self.assertEqual(r.units['a'].protection,1000)
  after=r.battle_statistics.unit_stats.get('a')
  self.assertEqual(0 if after is None else after.healing_dealt,before_healing)
  self.assertEqual(r.trace[-1]['actualShield'],0)

 def test_generated_bonus_is_removed_by_negative_heal_before_permanent_loss(self):
  r=self.bonus_runtime();r.units['a'].protection=500
  r.apply_native_heal('a','a',0,-1200,track_healing_stat=False,resolve_heal_triggers=False)
  self.assertEqual(r.units['a'].bonus_shields,[])
  self.assertNotIn('shield_buff',r.units['a'].tags)
  self.assertIn('attack_buff',r.units['a'].tags)
  self.assertEqual(r.units['a'].protection,300)
  self.assertEqual(j.shields.UnitShieldPool(r.units['b']).bonus,1000)

 def test_late_heal_reaction_rolls_back_generated_pool_and_tracker_together(self):
  class Fail(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event==67:raise j.UnsupportedCombat('unsupported protection-heal reaction')
    return super()._emit(event,recipient,*args,**kwargs)
  r=self.bonus_runtime(Fail);r.update_health(r.units['a'],0,-400);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'protection-heal reaction'):
   r.apply_native_heal('a','a',0,1200,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(self.snapshot(r),before)

 def test_unowned_bonus_tracker_is_still_rejected(self):
  r=self.runtime();r.units['a'].bonus_shields.append(j.shields.Shield(j.Persistent('unowned',set(),kind=18),100,100))
  before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'tracker is absent'):
   r.apply_native_heal('a','a',0,50,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
