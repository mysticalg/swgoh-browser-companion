"""Original delay/Stagger graphs and native negative speed-fill bookkeeping."""
import unittest
from copy import deepcopy
import test_seeded_random_effects as fixture
import test_native_statistics_runtime as stats_fixture
import test_native_multiple_target_rules as multi_fixture
from test_journey_combat import allow
import journey_combat as combat

DELAY='generic_delay_self_tagged'
ENEMY_DELAY='leaderability_chiefnebit_delay_BASE'


class NativeSpeedRemovalRuntimeTests(unittest.TestCase):
 def runtime(self):return fixture.SeededRandomEffectTests().runtime()
 def child(self,r,id=DELAY,owner='caster'):
  context=[];tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units[owner],combat.Persistent('observed-parent',set(),source=owner),None,context,tape,None)
  return context

 def test_original_self_delay_resets_fill_and_overflow_with_actual_context(self):
  r=self.runtime();u=r.units['caster'];u.speed_fill=750;u.speed_overflow=900
  context=self.child(r)
  self.assertEqual((u.speed_fill,u.speed_overflow),(0,0))
  self.assertEqual(context,[{'caster':-750}])
  self.assertEqual(u.blackboard['RECENT_RECOVER_VALUE'],-750)
  self.assertEqual(u.blackboard_sources['RECENT_RECOVER_VALUE'],DELAY)
  self.assertEqual([row['event'] for row in r.trace if row.get('event') in (66,69)],[66,69])
  view=next(row for row in r.trace if row.get('action')=='native speed fill set')
  self.assertEqual(view['overflowAtViewNotification'],900)
  self.assertFalse(any(row.get('kind')=='resistanceRoll' for row in r.trace))

 def test_already_empty_meter_only_emits_attempt_and_preserves_old_blackboard(self):
  r=self.runtime();u=r.units['caster'];u.speed_overflow=99;u.blackboard['RECENT_RECOVER_VALUE']=7
  self.assertEqual(self.child(r),[{'caster':0}])
  self.assertEqual(u.speed_overflow,0);self.assertEqual(u.blackboard['RECENT_RECOVER_VALUE'],7)
  self.assertEqual([row['event'] for row in r.trace if row.get('event') in (66,69)],[66])

 def test_original_full_mara_special_and_followup_damage_trigger_stagger_reset(self):
  r,_=multi_fixture.NativeMultipleTargetRuleTests().mara();ability='specialability_marajade02'
  allow(r.units['caster'],ability,6,'special');r.units['caster'].cooldowns[ability]=0
  r.execute_seeded_character_ability('caster',ability,6,'x')
  self.assertEqual(r.criteria.effects['featcounter_shock_debuff'],3)
  self.assertEqual(r.criteria.effects['featcounter_stagger'],3)
  self.assertEqual(r.criteria.effects['featcounter_attack_debuff'],3)
  self.assertEqual(r.criteria.effects['featcounter_stealth_buff'],1)
  r.units['x'].speed_fill=750;r.units['x'].speed_overflow=900
  basic='basicability_zaalbar';allow(r.units['ally1'],basic,5,'basic')
  r.execute_seeded_character_ability('ally1',basic,5,'x')
  self.assertEqual((r.units['x'].speed_fill,r.units['x'].speed_overflow),(0,0))
  self.assertEqual(r.units['x'].blackboard['RECENT_RECOVER_VALUE'],-750)
  self.assertEqual([row['event'] for row in r.trace if row.get('event') in (66,69)],[66,69])
  self.assertFalse(r.full_encounter_ready)

 def test_existing_recent_recovery_key_is_clamped_without_generic_change_conditions(self):
  r=self.runtime();u=r.units['caster'];u.speed_fill=750;u.blackboard['RECENT_RECOVER_VALUE']=5
  bounds={id:{} for id in r.units};bounds['caster']['RECENT_RECOVER_VALUE']=(-100,50)
  r.configure_native_blackboards(bounds,epsilon=2**-149)
  self.assertEqual(self.child(r),[{'caster':-750}])
  self.assertEqual(u.blackboard['RECENT_RECOVER_VALUE'],-100)
  self.assertFalse(any(row.get('event') in (98,99,100,101) for row in r.trace))

 def stats_runtime(self):
  r=stats_fixture.NativeStatisticsRuntimeTests().runtime()
  r.configure_native_battle_statistics(r.native_statistics_units,original_basic_ids={'a':stats_fixture.BASIC,'b':stats_fixture.BASIC})
  return r

 def test_original_enemy_removal_accumulates_actual_delta_in_double_precision(self):
  r=self.stats_runtime();u=r.units['b'];u.speed_fill=25;u.speed_overflow=40
  context=[];r._effect(ENEMY_DELAY,'a','b',context,[],combat.DecisionTape())
  self.assertEqual(context,[{'b':-25}]);self.assertEqual(r.move_statistics.turn_meter_removed,25)
  u.speed_fill=100;u.speed_overflow=100
  r._effect(ENEMY_DELAY,'a','b',context,[],combat.DecisionTape())
  self.assertEqual(context[-1],{'b':-50});self.assertEqual(r.move_statistics.turn_meter_removed,75)
  rows=[row for row in r.trace if row.get('action')=='native player turn-meter removal recorded']
  self.assertEqual([row['amount'] for row in rows],[25,50])

 def test_opponent_removal_does_not_increment_player_statistic(self):
  r=self.stats_runtime();r.units['a'].speed_fill=100
  r._effect(ENEMY_DELAY,'b','a',[],[],combat.DecisionTape())
  self.assertEqual(r.units['a'].speed_fill,50)
  self.assertEqual(r.move_statistics.turn_meter_removed,0)

 def test_missing_statistics_rolls_back_whole_enemy_removal_move(self):
  r=stats_fixture.NativeStatisticsRuntimeTests().runtime();r.units['b'].speed_fill=100
  abilities=dict(r.data['ability']);abilities['negative-fixture']=dict(abilityType=7,effectReference=[dict(id=ENEMY_DELAY)])
  r.data=dict(r.data,ability=abilities);allow(r.units['a'],'negative-fixture')
  before=deepcopy((r.units,r.trace,r.criteria,r.native_rng.seed))
  with self.assertRaisesRegex(combat.UnsupportedCombat,'initialized statistics observers'):r.execute('a','negative-fixture',selected='b')
  self.assertEqual(before,(r.units,r.trace,r.criteria,r.native_rng.seed))

 def test_unverified_recovery_flag_combinations_still_fail(self):
  r=self.runtime();base=r.data['effect'][DELAY]
  for apply_type,param in ((2,['SPEED_FILL','UNRESISTABLE']),(1,['HEALTH','UNRESISTABLE'])):
   row=deepcopy(base);row['applyType']=apply_type;row['param']=param
   effects=dict(r.data['effect']);effects['unsupported-recovery']=row
   with self.assertRaises(combat.UnsupportedCombat):combat.validate_effect(effects,'unsupported-recovery')


if __name__=='__main__':unittest.main()
