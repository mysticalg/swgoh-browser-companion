import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_resistance as resistance
from journey_rng import JavaRandom


class Unit:
 def __init__(self,level,stats):self.level=level;self.stats=stats
 def stat(self,id):return self.stats[id]


class NativeResistanceTests(unittest.TestCase):
 def test_native_base_is_added_after_stat_term_clamp(self):
  kw=resistance.BUILD_0411
  self.assertAlmostEqual(resistance.resistance_chance(.5,.2,85,85,**kw),.45,places=6)
  self.assertAlmostEqual(resistance.resistance_chance(.1,.9,85,85,**kw),.15,places=6)
  self.assertGreater(resistance.resistance_chance(2,0,85,85,**kw),1)
 def test_level_term_uses_target_minus_attacker_and_caps_before_addition(self):
  kw=resistance.BUILD_0411
  self.assertAlmostEqual(resistance.resistance_chance(.2,.1,85,1,**kw),.55,places=6)
  self.assertAlmostEqual(resistance.resistance_chance(.2,.1,1,85,**kw),.25,places=6)
 def test_roll_uses_strict_greater_than(self):
  self.assertTrue(resistance.resisted_roll(.5,49));self.assertFalse(resistance.resisted_roll(.5,50))
  # Native float32 .15*100 exceeds15 slightly; preserve that boundary too.
  self.assertTrue(resistance.resisted_roll(.15,15));self.assertFalse(resistance.resisted_roll(.15,16))
  with self.assertRaises(ValueError):resistance.resisted_roll(.15,True)
 def test_effect_chance_extremes_still_consume_draw(self):
  rng=JavaRandom(123);before=rng.calls
  self.assertFalse(resistance.failed_chance_roll(100,rng));self.assertEqual(rng.calls,before+1)
  self.assertTrue(resistance.failed_chance_roll(0,rng));self.assertEqual(rng.calls,before+2)
 def test_native_stat_mapping_and_bypasses(self):
  a=Unit(85,{17:.2});b=Unit(85,{18:.5});rng=JavaRandom(0)
  kw=dict(allow_chance_mechanics=True,allied=False,is_buff=False,unresistable=False,constants=resistance.BUILD_0411)
  self.assertAlmostEqual(resistance.unit_resistance_chance(a,b,resistance.BUILD_0411),.45,places=6)
  for flag,value in [('allow_chance_mechanics',False),('allied',True),('is_buff',True),('unresistable',True)]:
   options=dict(kw);options[flag]=value
   self.assertFalse(resistance.resistance_decision(a,b,rng,**options));self.assertEqual(rng.calls,0)
  resistance.resistance_decision(a,b,rng,**kw);self.assertEqual(rng.calls,1)


if __name__=='__main__':unittest.main()
