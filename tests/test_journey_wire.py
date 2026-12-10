import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_wire import encode
from protocol import decode,first,text

class NativeWireTests(unittest.TestCase):
 def test_nested_effect_statistics_follow_original_field_numbers(self):
  wire=encode('BattleCriteriaStats',{'effectStat':[{'effectDescriptiveTag':'thermal_detonator','executionCount':3}]})
  from journey_wire import SCHEMA
  tag=next(row['tag'] for row in SCHEMA['messages']['BattleCriteriaStats'] if row['name']=='effect_stat')
  nested=decode(first(decode(wire),tag));self.assertEqual(text(nested,1),'thermal_detonator');self.assertEqual(first(nested,2),3)
 def test_unknown_duplicate_wrong_type_and_overflow_fail(self):
  for values in ({'unknown':1},{'executionCount':True},{'executionCount':2**63},{'execution_count':1,'executionCount':2}):
   with self.subTest(values=values),self.assertRaises(ValueError):encode('BattleEffectExecutionStat',values)
 def test_signed_integer_encoding_uses_native_twos_complement(self):
  self.assertEqual(first(decode(encode('BattleEffectExecutionStat',{'executionCount':-1})),2),2**64-1)
 def test_invalid_enum_is_not_admitted(self):
  with self.assertRaises(ValueError):encode('BattleFinishRequest',{'battleOutcome':999})
