"""Executed terminal graph/stat/state captures; never a transport-admitted win."""
import unittest
from copy import deepcopy
import test_journey_battle_end_runtime as end_fixture
import test_journey_quit_runtime as state_fixture
import journey_battle_end_runtime as ending
from journey_finish_request import preview_terminal_finish
from journey_statistics_capture import CaptureInputs
from journey_results import UnsupportedResult
from protocol import decode,first
from journey_wire import SCHEMA,normalized

class TerminalFinishPreviewTests(unittest.TestCase):
 def runtime(self,status=2,*,record_round=False):
  source=end_fixture.BattleEndRuntimeTests();r=source.runtime(status,capture_state=True,record_round=record_round)
  for _ in range(3):ending.advance_battle_outcome(r,source.profile())
  r.initialization_blockers=['Controlled component fixture is not a fully verified captured encounter']
  return r
 def options(self):
  def state(r):
   value=state_fixture.QuitRuntimeTests().state_inputs(r)
   value.update(encounter_id=r.native_current_encounter_id,battle_data_encounter_id=r.native_battle_data_encounter_id,battle_seed=r.native_battle_seed)
   return value
  return dict(profile=end_fixture.BattleEndRuntimeTests().profile(),capture_state_inputs=state,
   capture_statistics_inputs=lambda r:CaptureInputs(tuple(key for key,u in r.native_statistics_units.items() if u.owner==0),1,1,0,{},()),
   capture_metadata=lambda r:dict(rounds=(),records=(),raid_scores=(),progress=1,timed_out=False,is_editor=False,crash_recovery=False,pending_operations=()))
 def snapshot(self,r):return deepcopy((r.units,r.trace,r.turn_machine,r.criteria,r.battle_statistics,r.battle_tracking,r.move_statistics))
 def test_terminal_preview_uses_real_units_and_counters_but_cannot_submit(self):
  r=self.runtime();before=self.snapshot(r)
  preview=preview_terminal_finish(r,**self.options());wire=decode(preview.payload)
  self.assertEqual((preview.native_outcome,preview.protocol_outcome,preview.send_state),(0,1,93))
  self.assertFalse(preview.can_submit);self.assertTrue(preview.blockers)
  self.assertEqual(first(wire,3),1)
  state=decode(first(wire,2))
  self.assertEqual(first(state,3),1) # actual mode2 minus win offset1
  self.assertEqual(first(decode(first(state,6)),8),7000)
  self.assertEqual(first(decode(first(state,5)),8),0)
  count_tag=next(row['tag'] for row in SCHEMA['messages']['BattleCriteriaStats'] if normalized(row['name'])==normalized('playerMostEnemiesDefeatedPerTurn'))
  self.assertEqual(first(decode(first(wire,10)),count_tag),1)
  self.assertEqual(self.snapshot(r),before)
  self.assertNotIn('payload=',repr(preview))
 def test_each_actual_terminal_outcome_uses_its_native_protocol_mapping(self):
  for status,proto in ((2,1),(3,2),(4,4)):
   r=self.runtime(status);preview=preview_terminal_finish(r,**self.options())
   self.assertEqual(first(decode(preview.payload),3),proto);self.assertFalse(preview.can_submit)
 def test_stale_factory_seed_or_encounter_capture_cannot_be_encoded(self):
  for key,value in (('battle_seed',999),('encounter_id','99'),('battle_data_encounter_id','99')):
   r=self.runtime();options=self.options();capture=options['capture_state_inputs']
   options['capture_state_inputs']=lambda shadow:dict(capture(shadow),**{key:value})
   before=self.snapshot(r)
   with self.subTest(key=key),self.assertRaisesRegex(UnsupportedResult,'retained native'):preview_terminal_finish(r,**options)
   self.assertEqual(self.snapshot(r),before)
 def test_incomplete_statistics_and_nonempty_record_translation_are_guarded(self):
  for change in ('statistics','records','pending'):
   r=self.runtime();options=self.options()
   if change=='statistics':options['capture_statistics_inputs']=lambda shadow:CaptureInputs(('a',),1,1,0,{},('unimplemented counter',))
   else:
    capture=options['capture_metadata'];options['capture_metadata']=lambda shadow:dict(capture(shadow),**({'records':({'invented':1},)} if change=='records' else {'pending_operations':('callback',)}))
   with self.subTest(change=change),self.assertRaises(UnsupportedResult):preview_terminal_finish(r,**options)
 def test_actual_round_end_record_is_filtered_and_translated_into_record_field(self):
  r=self.runtime(record_round=True);options=self.options();capture=options['capture_metadata']
  options['capture_metadata']=lambda shadow:dict(capture(shadow),records=tuple(shadow.native_round_records))
  options['capture_record_logging_flags']=lambda shadow:{'LogRoundIncrementedRecordsToServer':True}
  preview=preview_terminal_finish(r,**options);wire=decode(preview.payload)
  self.assertEqual(len(wire.get(8,[])),1)
  record=decode(first(wire,8));self.assertEqual(first(record,1),16);self.assertEqual(first(record,2),1)
  self.assertNotIn(3,record);self.assertNotIn(1,wire) # no invented source-unit or BattleRound
  self.assertFalse(preview.can_submit)
  options['capture_record_logging_flags']=lambda shadow:{'LogRoundIncrementedRecordsToServer':False}
  self.assertNotIn(8,decode(preview_terminal_finish(r,**options).payload))
 def test_inprogress_or_inconsistent_outcome_is_not_converted_to_desired_win(self):
  for change in ('ongoing','conflicting outcome','unknown blockers'):
   r=self.runtime()
   if change=='ongoing':r.turn_machine.next_state=34;r.turn_machine.status=1
   if change=='conflicting outcome':r.turn_machine.override=3
   if change=='unknown blockers':del r.initialization_blockers
   with self.subTest(change=change),self.assertRaises(UnsupportedResult):preview_terminal_finish(r,**self.options())

if __name__=='__main__':unittest.main()
