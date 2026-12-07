import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_evasion as evasion
from journey_rng import JavaRandom


class Unit:
 def __init__(self,level=85,**stats):self.level=level;self.stats=stats
 def stat(self,id):return self.stats.get(str(id),0)


class NativeEvasionTests(unittest.TestCase):
 def test_native_scalar_has_no_final_probability_clamp(self):
  kw=evasion.BUILD_0411['physical']
  self.assertAlmostEqual(evasion.evasion_chance(120,0,.1,.05,85,1,**kw),.17,places=6)
  self.assertLess(evasion.evasion_chance(0,1200,0,0,85,85,**kw),0)
  self.assertGreater(evasion.evasion_chance(2400,0,0,0,85,85,**kw),1)
 def test_protocol_stat_families(self):
  a=Unit(**{'37':12,'38':24,'33':.05,'34':.1});b=Unit(**{'12':120,'13':240,'19':.1,'20':.2})
  self.assertAlmostEqual(evasion.unit_evasion_chance(a,b,2,evasion.BUILD_0411),.16,places=6)
  self.assertAlmostEqual(evasion.unit_evasion_chance(a,b,3,evasion.BUILD_0411),.3,places=6)
  self.assertIsNone(evasion.unit_evasion_chance(a,b,1,{}))
 def test_bypasses_consume_no_random_draw(self):
  rng=JavaRandom(0);kw=dict(allied=False,bypass_category=False,alive=True,stunned=False,fled=False,constants=evasion.BUILD_0411)
  for kind,changes in [(1,{}),(2,dict(allied=True)),(2,dict(bypass_category=True)),(2,dict(alive=False)),(2,dict(stunned=True)),(3,dict(fled=True))]:
   self.assertFalse(evasion.evasion_decision(Unit(),Unit(),kind,rng,**dict(kw,**changes)));self.assertEqual(rng.calls,0)
  evasion.evasion_decision(Unit(),Unit(),2,rng,**kw);self.assertEqual(rng.calls,1)
 def test_prepass_target_order_all_types_and_cached_post_event(self):
  result=evasion.TargetingResult();result.add(['b','a'],2);result.add(['a','c'],3);result.add(['b'],2)
  events=[];checks=[]
  def check(target,kind):checks.append((target,kind));return kind!=1
  cache=evasion.evasion_prepass('owner',result,[2,3,2],check=check,allow_chance_mechanics=True,emit=lambda *args:events.append(args),ability_tags=('tag',))
  self.assertEqual(checks,[(target,kind) for target in ('b','a','c') for kind in (1,2,3)])
  self.assertEqual(cache.passed,dict(b=1,a=1,c=1));self.assertEqual(cache.evading,{1:[],2:['b','a'],3:['a','c']})
  self.assertEqual([e[1] for e in events if e[0]==61],['b','a','c'])
  self.assertEqual(events[0],(42,'owner',None,()));self.assertEqual(events[-1],(44,'owner',None,('tag',)))
 def test_disabled_chance_mechanics_skips_checker_but_preserves_callbacks(self):
  result=evasion.TargetingResult();result.add(['x'],2);events=[]
  def check(*args):raise AssertionError('Native mode bypass must not draw')
  cache=evasion.evasion_prepass('owner',result,[2],check=check,allow_chance_mechanics=False,emit=lambda *a:events.append(a))
  self.assertEqual(cache.passed,{'x':7});self.assertEqual(cache.evading,{1:[],2:[],3:[]});self.assertEqual([e[0] for e in events],[42,43,45,44])
 def test_callbacks_run_between_targets_before_their_stat_queries(self):
  result=evasion.TargetingResult();result.add(['a','b'],2);rows=[]
  evasion.evasion_prepass('owner',result,[2],check=lambda t,k:rows.append(('check',t,k)) or False,allow_chance_mechanics=True,emit=lambda *a:rows.append(('event',a[0],a[1])))
  self.assertLess(rows.index(('event',45,'a')),rows.index(('event',43,'b')))
  self.assertLess(rows.index(('event',43,'b')),rows.index(('check','b',1)))
 def test_selection_prepass_draws_for_every_module_even_duplicate_ids(self):
  rng=JavaRandom(0);reference=JavaRandom(0)
  self.assertEqual(evasion.module_selection_rolls(['x','x','y'],rng),[(id,reference.next(32)) for id in ('x','x','y')]);self.assertEqual(rng.calls,3)
 def test_special_prepass_consumes_two_evasion_draws_per_enemy_even_one_used_type(self):
  result=evasion.TargetingResult();result.add(['owner'],1);result.add(['b','a'],2)
  rng=JavaRandom(901);reference=JavaRandom(901);units={id:Unit() for id in result.affected}
  evasion.module_selection_rolls(range(6),rng)
  for _ in range(6):reference.next(32)
  def check(target,kind):
   return evasion.evasion_decision(units['owner'],units[target],kind,rng,allied=target=='owner',bypass_category=False,alive=True,stunned=False,fled=False,constants=evasion.BUILD_0411)
  evasion.evasion_prepass('owner',result,[1,1,1,1,2,1],check=check,allow_chance_mechanics=True,emit=lambda *args:None)
  for _ in range(4):reference.next_int(100)
  self.assertEqual(rng.seed,reference.seed);self.assertEqual(rng.calls,10)


if __name__=='__main__':unittest.main()
