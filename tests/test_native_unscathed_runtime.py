"""Unscathed is an executed damage latch, not a health-based star shortcut."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
import test_native_healing_runtime as healing
from test_journey_combat import allow,hit

BASIC='basicability_zaalbar';DAMAGE='basicability_zaalbar_damage_u06'

class NativeUnscathedRuntimeTests(unittest.TestCase):
 def test_no_kill_zero_pool_change_still_clears_latch_after_pre_damage(self):
  class Observe(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event==48:self.trace.append(dict(preDamageUnscathed=self.native_unscathed_latches[recipient].value))
    return super()._emit(event,recipient,*args,**kwargs)
  r=healing.NativeHealingRuntimeTests().runtime(Observe)
  r.configure_native_unscathed(fresh_units=True)
  r.units['b'].health=1;allow(r.units['a'],BASIC,5)
  r.data=dict(r.data,effect=dict(r.data['effect']))
  r.data['effect'][DAMAGE]=dict(r.data['effect'][DAMAGE],param=r.data['effect'][DAMAGE]['param']+['NO_KILL'])
  r.scripts.effects=r.data['effect']
  r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')])
  self.assertEqual(r.units['b'].health,1)
  self.assertTrue(next(x['preDamageUnscathed'] for x in r.trace if 'preDamageUnscathed' in x))
  self.assertFalse(r.native_unscathed_latches['b'].value)
  self.assertTrue(r.native_unscathed_latches['a'].value)
 def test_healing_to_full_never_restores_damage_latch(self):
  r=healing.NativeHealingRuntimeTests().runtime();r.configure_native_unscathed(fresh_units=True)
  allow(r.units['b'],BASIC,5);r.units['a'].health=5000
  r.execute('b',BASIC,5,'a',[hit(DAMAGE,'a')])
  self.assertFalse(r.native_unscathed_latches['a'].value)
  r.apply_native_heal('a','a',10000,0,track_healing_stat=True,resolve_heal_triggers=True)
  self.assertEqual(r.units['a'].health,10000)
  self.assertFalse(r.native_unscathed_latches['a'].value)
 def test_miss_and_failed_late_callback_do_not_commit_false_damage_latches(self):
  r=healing.NativeHealingRuntimeTests().runtime();r.configure_native_unscathed(fresh_units=True);allow(r.units['a'],BASIC,5)
  r.execute('a',BASIC,5,'b',[dict(effect=DAMAGE,target='b',hit=False)])
  self.assertTrue(r.native_unscathed_latches['b'].value)
  class Fail(j.CombatRuntime):
   def _emit(self,event,recipient=None,*args,**kwargs):
    if event==13:raise j.UnsupportedCombat('late receive damage')
    return super()._emit(event,recipient,*args,**kwargs)
  r=healing.NativeHealingRuntimeTests().runtime(Fail);r.configure_native_unscathed(fresh_units=True);allow(r.units['a'],BASIC,5)
  before=deepcopy((r.native_unscathed_latches,r.units,r.trace,r.battle_statistics))
  with self.assertRaisesRegex(j.UnsupportedCombat,'late receive damage'):r.execute('a',BASIC,5,'b',[hit(DAMAGE,'b')])
  self.assertEqual((r.native_unscathed_latches,r.units,r.trace,r.battle_statistics),before)
 def test_checkpoint_requires_actual_values_and_fresh_flag_cannot_reset_history(self):
  r=healing.NativeHealingRuntimeTests().runtime()
  r.configure_native_unscathed(fresh_units=False,observations={'a':False,'b':True})
  self.assertFalse(r.native_unscathed_latches['a'].value)
  r.apply_native_heal('a','a',1,0,track_healing_stat=False,resolve_heal_triggers=True)
  with self.assertRaisesRegex(j.UnsupportedCombat,'precede all combat'):r.configure_native_unscathed(fresh_units=True)
  self.assertFalse(r.native_unscathed_latches['a'].value)

if __name__=='__main__':unittest.main()
