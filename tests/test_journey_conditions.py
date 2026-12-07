import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_conditions as conditions
from journey_conditions import Status,Event,int32

def state(kind,value='',priority=0):return Status(dict(conditionType=kind,conditionValue=value,priority=priority))

class NativeConditionStateTests(unittest.TestCase):
 def test_native_int_parse_and_string_filter_are_distinct(self):
  for value,expected in (('2',2),(' +2 ',2),('-1',-1),('0',0),('2147483647',2147483647),('2147483648',None),('0.5',None),('daze_debuff',None),('',None)):
   self.assertEqual(int32(value),expected)
  s=state(28,'2');self.assertFalse(s.consume(Event(28,('different_tag',))))
  self.assertTrue(s.consume(Event(28,('another_tag',))))
 def test_count_reports_once_and_trigger_reset_rearms_it(self):
  s=state(13,'2');self.assertFalse(s.consume(Event(13)));self.assertTrue(s.consume(Event(13)))
  self.assertFalse(s.consume(Event(13)));self.assertEqual(s.count,3)
  s.reset();self.assertFalse(s.consume(Event(13)));self.assertTrue(s.consume(Event(13)))
 def test_full_turn_requires_matching_start_then_end(self):
  s=state(49,'2');self.assertFalse(s.consume(Event(32)));self.assertEqual(s.count,0)
  self.assertFalse(s.consume(Event(25)));self.assertFalse(s.consume(Event(32)));self.assertEqual(s.count,1)
  self.assertFalse(s.consume(Event(32)));self.assertEqual(s.count,1)
  s.consume(Event(25));self.assertTrue(s.consume(Event(32)))
 def test_reset_preserves_native_start_latch(self):
  s=state(49);s.consume(Event(25));s.reset();self.assertTrue(s.consume(Event(32)))
 def test_typed_tag_events_and_simple_category_events(self):
  s=state(29,'daze_debuff');self.assertFalse(s.consume(Event(29,('other',))))
  self.assertTrue(s.consume(Event(29,('daze_debuff','other'))))
  s=state(21,'role_tank');self.assertFalse(s.consume(Event(21,categories=frozenset({'role_attacker'}))))
  self.assertTrue(s.consume(Event(21,categories=frozenset({'role_tank'}))))
  self.assertTrue(state(13,'role_tank').consume(Event(13,('physical_damage',),frozenset({'role_tank'}),directed=True)))
  self.assertFalse(state(13,'role_tank').consume(Event(13,('physical_damage',),frozenset({'role_tank'}))))
 def test_health_thresholds_require_strict_crossing(self):
  self.assertTrue(state(26,'0.5').consume(Event(26,before=60,after=40,maximum=100)))
  self.assertFalse(state(26,'0.5').consume(Event(26,before=60,after=50,maximum=100)))
  self.assertFalse(state(26,'0.5').consume(Event(26,before=50,after=40,maximum=100)))
  self.assertTrue(state(27,'0.5').consume(Event(27,before=40,after=60,maximum=100)))
  with self.assertRaises(conditions.UnsupportedCondition):state(26,'0.5').consume(Event(26))
 def test_chance_uses_strict_native_percent_comparison(self):
  s=state(5,'50')
  with self.assertRaises(conditions.UnsupportedCondition):s.met()
  s.reset(50);self.assertFalse(s.consume(Event(5)))
  s.reset(49);self.assertTrue(s.consume(Event(5)))
 def test_native_priorities_and_signed_count_wrap(self):
  self.assertEqual(state(25).priority,100000);self.assertEqual(state(25,priority=-10).priority,-10)
  s=state(13,'2');s.count=2147483647;self.assertFalse(s.consume(Event(13)));self.assertEqual(s.count,-2147483648)
  with self.assertRaises(conditions.UnsupportedCondition):state(6)

if __name__=='__main__':unittest.main()
