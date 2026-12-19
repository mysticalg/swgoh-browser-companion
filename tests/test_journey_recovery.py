import gzip,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_recovery import speed_fill

class NativeSpeedRecoveryTests(unittest.TestCase):
 def test_current_zam_quicken_definitions_scale_context_by_maximum(self):
  with gzip.open(Path(__file__).resolve().parents[1]/'helper/ability-catalogue.json.gz','rt',encoding='utf8') as stream:effects=json.load(stream)['effect']
  for suffix,expected in [('BASE',200),('u01',250),('u02',300),('u03',400)]:
   e=effects['basicability_zamwesell_quicken_'+suffix]
   self.assertIn('CONTEXT_MAX_MULTIPLIER',e['param'])
   result=speed_fill(0,0,additive=int(e['additiveAmountDecimal'])/10000,multiplier=e['multiplierAmountDecimal']/10000,context_value=2,context_multiplier=e['contextMultiplierDecimal']/10000,context_max_multiplier=True)
   self.assertEqual(result.requested,expected);self.assertEqual(result.after,expected);self.assertEqual(result.actual,expected)
 def test_context_scaling_is_opt_in_and_modifier_follows_sum(self):
  result=speed_fill(100,100,additive=10,multiplier=.1,context_value=2,context_multiplier=.25,modifier=.5)
  self.assertEqual(result.requested,55.25);self.assertEqual(result.after,155.25)
 def test_full_meter_accumulates_only_positive_recovery_in_overflow(self):
  result=speed_fill(1000,1250,multiplier=.2)
  self.assertEqual((result.after,result.after_overflow,result.actual),(1000,1450,0))
  self.assertEqual((result.intended_condition,result.actual_condition),(65,None))
 def test_crossing_full_meter_adds_requested_to_previous_overflow(self):
  result=speed_fill(900,950,multiplier=.2)
  self.assertEqual((result.after,result.after_overflow,result.actual),(1000,1150,100))
  self.assertEqual((result.intended_condition,result.actual_condition),(65,68))
 def test_negative_recovery_below_full_resets_overflow(self):
  result=speed_fill(1000,1300,multiplier=-.2)
  self.assertEqual((result.after,result.after_overflow,result.actual),(800,800,-200))
  self.assertEqual((result.intended_condition,result.actual_condition),(66,69))
 def test_clamped_recovery_retains_intended_but_not_actual_event(self):
  result=speed_fill(0,0,multiplier=-.5)
  self.assertEqual((result.after,result.after_overflow,result.actual),(0,0,0))
  self.assertEqual((result.intended_condition,result.actual_condition),(66,None))
 def test_overfull_clock_meter_can_have_opposite_intended_actual_signs(self):
  result=speed_fill(1200,1400,multiplier=.1)
  self.assertEqual((result.after,result.after_overflow,result.actual),(1000,1500,-200))
  self.assertEqual((result.intended_condition,result.actual_condition),(65,69))
 def test_zero_at_full_preserves_overflow_and_emits_no_condition(self):
  result=speed_fill(1000,1250)
  self.assertEqual(result.after_overflow,1250);self.assertIsNone(result.intended_condition);self.assertIsNone(result.actual_condition)
 def test_unknown_nonfinite_or_invalid_maximum_is_not_applied(self):
  for kwargs in ({'modifier':float('nan')},{'context_value':float('inf')},{'maximum':0},{'context_max_multiplier':1}):
   with self.assertRaises(ValueError):speed_fill(0,0,**kwargs)

if __name__=='__main__':unittest.main()
