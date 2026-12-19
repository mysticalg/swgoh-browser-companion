"""Native terminal state routing from real local lethal/recovery fixtures."""
import unittest
from copy import deepcopy
import test_journey_encounter_route_runtime as route_fixture
import journey_encounter_route_runtime as route
import journey_battle_end_runtime as ending

class BattleEndRuntimeTests(unittest.TestCase):
 def runtime(self,status=2,*,capture_state=False,record_round=False):
  source=route_fixture.EncounterRouteRuntimeTests();r=source.runtime(capture_state=capture_state,record_round=record_round);options=source.options(1)
  if status!=2:
   def override(shadow):shadow.turn_machine.override=status;return True
   options['callbacks']['hide_current_unit_messaging']=override
  route.advance_encounter_route(r,**options);route.advance_terminal_outcome(r)
  return r
 def profile(self,headless=True):return ending.PveOutcomeProfile('BattleControllerPveModule',False,headless)
 def snapshot(self,r):return deepcopy((r.units,r.turn_machine,r.round_state,r.trace,r.native_rng.seed))
 def test_real_terminal_outcomes_route_to_their_exact_headless_send_boundaries(self):
  for status,start,send in ((2,90,93),(3,114,116),(4,108,110)):
   r=self.runtime(status);before_health=r.units['a'].health
   for expected in (135,start,send):
    result=ending.advance_battle_outcome(r,self.profile())
    self.assertEqual(result['nextState'],expected);self.assertFalse(result['resultSubmitted'])
   self.assertEqual(r.units['a'].health,before_health)
   self.assertFalse(r.full_encounter_ready)
   before=self.snapshot(r)
   with self.assertRaisesRegex(ending.UnsupportedBattleEnd,'outcome-start'):ending.advance_battle_outcome(r,self.profile())
   self.assertEqual(self.snapshot(r),before)
 def test_nonheadless_branch_retains_real_presentation_stages(self):
  for status,expected in ((2,91),(3,115),(4,109)):
   r=self.runtime(status)
   for _ in range(3):ending.advance_battle_outcome(r,self.profile(False))
   self.assertEqual(r.turn_machine.next_state,expected)
 def test_unknown_core_and_mismatched_route_cannot_manufacture_a_finish(self):
  for change in ('unknown core','mismatched core','missing route','wrong start'):
   r=self.runtime()
   if change=='unknown core':r.turn_machine.core_status=0
   if change=='mismatched core':r.turn_machine.core_status=2
   if change=='missing route':del r.native_encounter_route_status
   if change=='wrong start':r.turn_machine.next_state=114
   before=self.snapshot(r)
   with self.subTest(change=change),self.assertRaises(ending.UnsupportedBattleEnd):ending.advance_battle_outcome(r,self.profile())
   self.assertEqual(self.snapshot(r),before)
 def test_unknown_headless_or_different_module_is_not_silently_pve(self):
  for profile in (ending.PveOutcomeProfile('BattleControllerPveModule',False,None),ending.PveOutcomeProfile('BattleControllerPvpModule',True,True)):
   r=self.runtime();before=self.snapshot(r)
   with self.assertRaises(ending.UnsupportedBattleEnd):ending.advance_battle_outcome(r,profile)
   self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
