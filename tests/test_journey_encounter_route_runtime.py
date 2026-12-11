"""Runtime recovery/carryover plus native route decisions; offline model hooks."""
import unittest
from copy import deepcopy
import test_journey_encounter_end_runtime as ending_fixture
import journey_encounter_end_runtime as ending
import journey_encounter_route_runtime as routing
import journey_encounter_recovery as recovery
import journey_death_turns as boundary
import journey_opening_runtime as opening

class EncounterRouteRuntimeTests(unittest.TestCase):
 def runtime(self,*,capture_state=False,record_round=False):
  fixture=ending_fixture.EncounterEndRuntimeTests();r=fixture.fixture(capture_state=capture_state)
  if record_round:
   r.native_round_records=[]
   ending.advance_encounter_round_end(r,fixture.profile(),fixture.module(),record_index=0,recording=True,battle_start_time=100,read_timestamp=lambda:101,add_round_record=lambda shadow,record:shadow.native_round_records.append(record))
  else:ending.advance_encounter_round_end(r,fixture.profile(),fixture.module(),record_index=0,recording=False)
  profile=boundary.TurnBoundaryProfile('BattleCinematicNoOpController','BattleLayout',False,False,False,True)
  ending.advance_encounter_presentation(r,profile);ending.advance_encounter_presentation(r,profile)
  r.units['a'].health=5000
  mode=recovery.RecoveryMode(1,'BattleUnitControllerPvePlayerModule','NoOpBattleView',1,.1,0,'RECENT_RECOVER_VALUE')
  r.configure_native_encounter_recovery(mode,{'a':recovery.UnitAdmission(0,0,(),(),'a')},{'a':(None,None)})
  opening.configure_opening_runtime(r,targets={'a':None,'b':None},queues={'a':[],'b':[]},all_unit_version=2)
  r.native_route_callbacks=[]
  return r
 def options(self,count=2):
  def operation(name):
   def execute(r):r.native_route_callbacks.append((name,r.native_current_encounter_id));return True
   return execute
  return dict(encounter_id='1',encounter_ids=tuple(str(i) for i in range(1,count+1)),number_of_encounters=count,encounter_over=False,
   finish_profile=ending_fixture.EncounterEndRuntimeTests().module(),recently_summoned={'a':False},callbacks={name:operation(name) for name in routing.ALLOWED})
 def snapshot(self,r):return deepcopy((r.units,r.round_state,r.turn_machine,r.trace,r.action_states,r.native_opening_queues,r.native_route_callbacks,r.native_rng.seed,getattr(r,'native_current_encounter_id',None)))
 def test_continuing_victory_recovers_real_health_and_carries_over_actual_players(self):
  r=self.runtime();before_cooldowns=dict(r.units['a'].cooldowns);r.units['a'].speed_fill=345;r.units['a'].bonus_moves_given={'real-bonus':2}
  result=routing.advance_encounter_route(r,**self.options())
  self.assertEqual(result,dict(state=47,nextState=51,encounterId='2',continuing=True))
  self.assertEqual(r.units['a'].health,6000);self.assertEqual(r.units['a'].cooldowns,before_cooldowns)
  self.assertEqual(r.units['a'].speed_fill,345);self.assertEqual(r.units['a'].bonus_moves_given,{})
  self.assertEqual((r.action_states['a'].actions,r.action_states['a'].maximum,r.action_states['a'].move_state),(0,0,0))
  self.assertIsNone(r.turn_machine.current_unit);self.assertEqual(r.round_state.turn_count,0)
  self.assertEqual([value for name,value in r.native_route_callbacks if name=='record_encounter_result'],['2'])
  self.assertEqual(sum(row.get('action')=='native PvE OnEncounterFinish executed' for row in r.trace),2)
  self.assertFalse(r.full_encounter_ready)
 def test_recently_summoned_player_preserves_actions_and_bonus_but_clears_its_queue(self):
  r=self.runtime();options=self.options();options['recently_summoned']={'a':True}
  r.units['a'].recently_summoned=True;r.units['a'].bonus_moves_given={'actual-bonus':2}
  r.native_opening_queues['a'].append('actual-queued-move')
  from dataclasses import replace
  r.action_states['a']=replace(r.action_states['a'],queued=1)
  before=r.action_states['a']
  routing.advance_encounter_route(r,**options)
  after=r.action_states['a']
  self.assertEqual((after.actions,after.maximum,after.move_state),(before.actions,before.maximum,before.move_state))
  self.assertEqual(r.units['a'].bonus_moves_given,{'actual-bonus':2})
  self.assertEqual(after.queued,0);self.assertEqual(r.native_opening_queues['a'],[])
 def test_final_victory_increments_mode_id_but_does_not_set_core_win_or_submit_result(self):
  r=self.runtime();result=routing.advance_encounter_route(r,**self.options(1))
  self.assertEqual((result['nextState'],result['encounterId'],result['continuing']),(50,'2',False))
  self.assertEqual(r.turn_machine.core_status,0);self.assertEqual(r.units['a'].health,6000)
 def test_override_is_read_after_common_callbacks_and_prevents_victory_recovery(self):
  r=self.runtime();options=self.options()
  def override(shadow):shadow.turn_machine.override=3;return True
  options['callbacks']['hide_current_unit_messaging']=override
  result=routing.advance_encounter_route(r,**options)
  self.assertEqual((result['nextState'],result['encounterId']),(49,'1'))
  self.assertEqual(r.units['a'].health,5000)
 def test_late_record_failure_rolls_back_healing_carryover_and_mode_id(self):
  r=self.runtime();before=self.snapshot(r);options=self.options();options['callbacks']['record_encounter_result']=lambda shadow:False
  with self.assertRaisesRegex(routing.UnsupportedEncounterRoute,'record_encounter_result'):routing.advance_encounter_route(r,**options)
  self.assertEqual(self.snapshot(r),before)
 def test_final_outcome_executes_second_recovery_after_setting_core_victory(self):
  from unittest.mock import patch
  import journey_combat as combat
  r=self.runtime();routing.advance_encounter_route(r,**self.options(1))
  original=combat.CombatRuntime._emit
  def observe(shadow,event,*args,**kwargs):
   if event in (27,14,70):shadow.trace.append(dict(terminalCoreObserved=shadow.turn_machine.core_status,recoveryEvent=event))
   return original(shadow,event,*args,**kwargs)
  with patch.object(combat.CombatRuntime,'_emit',observe):result=routing.advance_terminal_outcome(r)
  self.assertEqual(result,dict(state=50,nextState=134,coreStatus=1,resultSubmitted=False))
  self.assertEqual(r.units['a'].health,7000);self.assertEqual(r.native_current_encounter_id,'2')
  self.assertEqual(sum(row.get('action')=='native encounter recovery executed' for row in r.trace),2)
  self.assertTrue(all(row['terminalCoreObserved']==1 for row in r.trace if 'terminalCoreObserved' in row))
  self.assertEqual([row['recoveryEvent'] for row in r.trace if 'terminalCoreObserved' in row],[27,14,70])
  self.assertFalse(r.full_encounter_ready)
 def test_defeat_and_draw_do_not_run_victory_recovery(self):
  for status,state,core in ((3,49,2),(4,48,3)):
   r=self.runtime();options=self.options()
   def override(shadow):shadow.turn_machine.override=status;return True
   options['callbacks']['hide_current_unit_messaging']=override
   routing.advance_encounter_route(r,**options)
   self.assertEqual(r.turn_machine.next_state,state)
   routing.advance_terminal_outcome(r)
   self.assertEqual(r.turn_machine.core_status,core);self.assertEqual(r.turn_machine.next_state,134)
   self.assertEqual(r.units['a'].health,5000)
   self.assertFalse(any(row.get('action')=='native encounter recovery executed' for row in r.trace))
 def test_late_second_recovery_failure_rolls_back_core_status_and_state(self):
  r=self.runtime();routing.advance_encounter_route(r,**self.options(1));r.native_recovery_mode=None
  before=self.snapshot(r)
  with self.assertRaisesRegex(ValueError,'recovery'):routing.advance_terminal_outcome(r)
  self.assertEqual(self.snapshot(r),before)
 def test_terminal_stage_cannot_be_requested_as_a_desired_win_or_continuing_boundary(self):
  for change in ('missing route','continuing','wrong route'):
   r=self.runtime()
   if change=='missing route':r.turn_machine.next_state=50
   else:
    routing.advance_encounter_route(r,**self.options(2));r.turn_machine.next_state=50
    if change=='wrong route':r.native_encounter_route_status=3
   before=self.snapshot(r)
   with self.subTest(change=change),self.assertRaises(ValueError):routing.advance_terminal_outcome(r)
   self.assertEqual(self.snapshot(r),before)
 def test_incomplete_bucket_and_missing_callbacks_are_not_treated_as_completion(self):
  for change in ('metadata','callback','recovery'):
   r=self.runtime();options=self.options()
   if change=='metadata':options['number_of_encounters']=3
   if change=='callback':del options['callbacks']['reset_time_scale']
   if change=='recovery':r.native_recovery_mode=None
   before=self.snapshot(r)
   with self.subTest(change=change),self.assertRaises(ValueError):routing.advance_encounter_route(r,**options)
   self.assertEqual(self.snapshot(r),before)

if __name__=='__main__':unittest.main()
