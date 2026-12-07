"""Recovery connected to actual combat state, reactions and transactions."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import journey_encounter_recovery as e
from test_journey_combat import unit

class NativeEncounterRecoveryRuntimeTests(unittest.TestCase):
 def runtime(self,kind=j.CombatRuntime):
  a=unit('a',health=1000,protection=50,**{'28':1000,'30':.05})
  b=unit('b',health=1000,protection=0,**{'28':1000})
  c=unit('c','opponent',health=1000)
  for u in (a,b,c):u.combat_type=1
  r=kind([a,b,c]);r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1),dict(id='b',slot=1,role=1)],opponent=[dict(id='c',slot=0,role=1)]),dict(player=4,opponent=0))
  mode=e.RecoveryMode(1,'BattleUnitControllerPvePlayerModule','NoOpBattleView',1,.1,.2,'RECENT_RECOVER_VALUE')
  r.configure_native_encounter_recovery(mode,{id:e.UnitAdmission(0,0,(),(),id) for id in ('a','b')},{id:(None,None) for id in ('a','b')})
  return r
 def snapshot(self,r):return deepcopy((r.units,r.trace,r.criteria,r.deaths,r.outcome))
 def test_real_state_changes_and_reactions_preserve_native_order_and_permanent_shield_rule(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event in (27,14,70):self.trace.append(dict(recoveryObserved=event,unit=recipient,health=self.units[recipient].health,blackboard=dict(self.units[recipient].blackboard)))
    return super()._emit(event,recipient,*args,**kwargs)
  r=self.runtime(Observe);r.process_native_encounter_recovery()
  self.assertEqual((r.units['a'].health,r.units['a'].protection),(2500,250))
  self.assertEqual((r.units['b'].health,r.units['b'].protection),(2000,0))
  self.assertEqual((r.units['c'].health,r.units['c'].protection),(1000,0))
  rows=[x for x in r.trace if x.get('unit')=='a' and 'recoveryObserved' in x]
  self.assertEqual([x['recoveryObserved'] for x in rows],[27,14,70])
  self.assertNotIn('RECENT_RECOVER_VALUE',rows[1]['blackboard'])
  self.assertEqual(rows[2]['blackboard']['RECENT_RECOVER_VALUE'],1500)
  self.assertIsNone(r.units['a'].blackboard_sources['RECENT_RECOVER_VALUE'])
  self.assertFalse(r.full_encounter_ready);self.assertIsNone(r.outcome)
 def test_direct_encounter_heal_bypasses_effect_recovery_immunity(self):
  r=self.runtime();r.units['a'].effects.append(j.Persistent('immunity',set(),affected={'health_recovery','health_steal_recovery'},kind=6))
  r.process_native_encounter_recovery();self.assertEqual(r.units['a'].health,2500)
  self.assertFalse(any(x.get('action')=='recovery immune' for x in r.trace))
 def test_late_reaction_failure_rolls_back_prior_players_and_statistics(self):
  class Fail(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event==70 and recipient=='b':raise j.UnsupportedCombat('unimplemented reaction')
    return super()._emit(event,recipient,*args,**kwargs)
  r=self.runtime(Fail);before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'unimplemented reaction'):r.process_native_encounter_recovery()
  self.assertEqual(self.snapshot(r),before)
 def test_dead_and_fled_players_are_skipped_and_positive_dead_latch_is_guarded(self):
  r=self.runtime();r.units['a'].health=0;r.units['a'].alive=False;r.units['b'].fled=True
  r.process_native_encounter_recovery();self.assertEqual((r.units['a'].health,r.units['b'].health),(0,1000))
  r=self.runtime();r.deaths['a']=j.DeathLatch('c','observed',());before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'death latch'):r.process_native_encounter_recovery()
  self.assertEqual(self.snapshot(r),before)
 def test_existing_recent_value_obeys_actual_registered_bounds_and_null_source(self):
  r=self.runtime();r.native_recovery_blackboard_bounds['a']=(None,20)
  r.units['a'].blackboard['RECENT_RECOVER_VALUE']=5
  r.units['a'].blackboard_sources['RECENT_RECOVER_VALUE']='old-effect'
  r.process_native_encounter_recovery()
  self.assertEqual(r.units['a'].blackboard['RECENT_RECOVER_VALUE'],20)
  self.assertIsNone(r.units['a'].blackboard_sources['RECENT_RECOVER_VALUE'])
 def test_missing_native_collections_and_missing_cap_epsilon_remain_explicit(self):
  r=self.runtime();r.native_recovery_admissions['b']=e.UnitAdmission(0,0,('bonus',),(),'b');before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Bonus shields'):r.process_native_encounter_recovery()
  self.assertEqual(self.snapshot(r),before)
  r=self.runtime();r.units['a'].effects.append(j.Persistent('cap',set(),stat=2,multiplier=.5,kind=20));before=self.snapshot(r)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Mathf.Epsilon'):r.process_native_encounter_recovery()
  self.assertEqual(self.snapshot(r),before)
 def test_native_half_health_cap_and_cap_reaction_are_connected_with_verified_epsilon(self):
  r=self.runtime();r.configure_native_health_limit_epsilon(2**-149)
  r.units['a'].health=4500
  r.install_script(dict(effectRefs=['web_of_descent_health_limiter_50pct']),'a')
  r.process_native_encounter_recovery()
  self.assertEqual(r.units['a'].health,5000)
  self.assertEqual(r.units['a'].blackboard['RECENT_RECOVER_VALUE'],500)
  self.assertEqual(r._limits(r.units['a']),(None,5000))
  events=[x['event'] for x in r.trace if x.get('recipient')=='a' and 'event' in x]
  self.assertIn(62,events)
  self.assertLess(events.index(27),events.index(62));self.assertLess(events.index(62),events.index(14))

 def test_stage_recovery_with_executed_bonus_grant_recovers_permanent_shield_only(self):
  from test_native_healing_runtime import NativeHealingRuntimeTests
  r=NativeHealingRuntimeTests().bonus_runtime();r.update_health(r.units['a'],0,-400)
  r.configure_native_encounter_recovery(e.RecoveryMode(1,'BattleUnitControllerPvePlayerModule','NoOpBattleView',1,.1,.2,'RECENT_RECOVER_VALUE'),{id:e.UnitAdmission(0,0,(),(),id) for id in ('a','b')},{id:(None,None) for id in ('a','b')})
  r.process_native_encounter_recovery()
  self.assertEqual((r.units['a'].health,r.units['a'].protection),(2000,250))
  self.assertEqual(j.shields.UnitShieldPool(r.units['a']).bonus,600)
  self.assertEqual(r.units['a'].blackboard['RECENT_RECOVER_VALUE'],1000)

if __name__=='__main__':unittest.main()
