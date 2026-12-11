"""Verified CLR-type flags, native base fields and simple record wire forms."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_record_translation as records
from journey_results import EncounterEndedRecord,UnsupportedResult
from journey_round_end_stage import RoundIncrementRecord
from journey_wire import encode
from protocol import decode,first,text

class RecordTranslationTests(unittest.TestCase):
 def translate(self,rows,flags=None):
  return records.translate_records(tuple(rows),logging_flags={flag:True for flag in records.FLAGS.values()} if flags is None else flags,version=records.VERSION)
 def test_simple_input_records_preserve_native_types_values_and_source_order(self):
  rows=(records.AutoToggleRecord(True,8,4),records.ManualSelectRecord(None,3,-1),records.ManualAbilityRecord('owned-id','actual-ability',1,0),records.AbilityRecord('npc-id','actual-basic',1,1))
  result=self.translate(rows)
  self.assertEqual([row['recordType'] for row in result],[7,9,8,1])
  self.assertEqual([row['timestamp'] for row in result],[8,3,1,1])
  self.assertNotIn('sourceUnitId',result[1]);self.assertEqual(result[2]['abilityId'],'actual-ability')
  self.assertEqual(result[3]['sourceUnitId'],'npc-id');self.assertNotIn('targetUnitIds',result[3])
  wire=decode(encode('BattleRecord',result[0]));self.assertEqual(first(wire,1),7);self.assertEqual(first(wire,11),1)
 def test_diagnostic_encounter_result_and_round_details_are_not_invented_wire_fields(self):
  rows=(EncounterEndedRecord('2:3','PLAYER_VICTORY',-4,9,True),RoundIncrementRecord('unit',1,99,10,7,True),records.ConditionRecord(8,11))
  result=self.translate(rows)
  self.assertEqual(result[0],dict(recordType=12,timestamp=-4,recordIndex=9,encounterIndex=3))
  self.assertEqual(result[1],dict(recordType=16,timestamp=7,recordIndex=10))
  self.assertEqual(result[2],dict(recordType=2,timestamp=8,recordIndex=11))
  self.assertNotIn('result',result[0]);self.assertNotIn('sourceUnitId',result[1])
  wire=decode(encode('BattleRecord',result[0]));self.assertEqual(first(wire,12),3)
 def test_filter_runs_before_field_translation_and_disabled_unsupported_records_skip(self):
  rows=(records.AutoToggleRecord(None,'not read',True),records.UntranslatedRecord('BattleDamageRecordDO'))
  self.assertEqual(self.translate(rows,{'LogPlayerAutoToggleRecordsToServer':False,'LogDamageRecordsToServer':False}),())
  with self.assertRaisesRegex(UnsupportedResult,'not implemented'):self.translate((rows[1],),{'LogDamageRecordsToServer':True})
 def test_missing_or_nonboolean_flags_and_unknown_native_types_do_not_default_false(self):
  row=records.AutoToggleRecord(True,1,0)
  for flags in ({},{'LogDamageRecordsToServer':False},{'LogPlayerAutoToggleRecordsToServer':0},{'unknown':False}):
   with self.subTest(flags=flags),self.assertRaises(UnsupportedResult):self.translate((row,),flags)
  with self.assertRaises(UnsupportedResult):self.translate(({'recordType':7},))
  with self.assertRaises(UnsupportedResult):self.translate((records.UntranslatedRecord('unknown-native-type'),))
 def test_enabled_records_reject_unknown_identity_flags_and_integer_width(self):
  for row in (records.AutoToggleRecord(None,1,0),records.AutoToggleRecord(True,1<<63,0),records.ManualAbilityRecord(None,'ability',1,0),records.ManualSelectRecord('',1,0),records.ConditionRecord(1,1<<31)):
   with self.subTest(row=row),self.assertRaises(UnsupportedResult):self.translate((row,))
 def test_exact_concrete_type_filter_does_not_promote_an_unmapped_subclass(self):
  class Other(records.AutoToggleRecord):pass
  with self.assertRaises(UnsupportedResult):self.translate((Other(True,1,0),))

if __name__=='__main__':unittest.main()
