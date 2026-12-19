import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_evasion import TargetingResult,EvasionCache
from journey_ability_targets import AbilityTargets,character_targets


class NativeAbilityTargetOrderTests(unittest.TestCase):
 def test_zam_style_evasion_enemy_first_execution_ally_first(self):
  modules=[('self',1),('potency',1),('bomb',2),('speed',1)]
  def qualify(id,pool):return [target for target in pool if target in (('b','a') if id=='bomb' else ('owner',))]
  plan=character_targets(modules,['friend','owner'],['b','a'],qualify)
  self.assertEqual(plan.ally.type_order,[1,2]);self.assertEqual(plan.enemy.type_order,[1,2])
  self.assertEqual(plan.evasion_result.affected,['b','a','owner'])
  self.assertEqual(plan.evasion_result.by_type,{1:['owner'],2:['b','a']})
  self.assertEqual(plan.affected_candidates,['owner','b','a'])
 def test_ordinal_keys_preserve_repeated_module_identity_on_both_sides(self):
  seen=[]
  def qualify(index,pool):
   seen.append((index,tuple(pool)))
   return [pool[index%len(pool)]]
  targets=character_targets([(0,1),(1,1),(2,1)],['friend','owner'],['a','b'],qualify)
  self.assertEqual(seen,[(0,('friend','owner')),(1,('friend','owner')),(2,('friend','owner')),(0,('a','b')),(1,('a','b')),(2,('a','b'))])
  self.assertEqual(targets.affected_candidates,['friend','owner','a','b'])

 def test_combine_rebuilds_union_by_type_key_order_not_global_union(self):
  first=TargetingResult();first.add(['a'],2);first.add(['b'],3);first.add(['c'],2)
  second=TargetingResult();second.add(['friend'],1)
  result=TargetingResult.combine(first,second)
  self.assertEqual(first.affected,['a','b','c']);self.assertEqual(result.affected,['a','c','b','friend'])
  self.assertEqual(result.type_order,[2,3,1])
 def test_empty_type_insertion_is_preserved(self):
  first=TargetingResult();first.add([],3);first.add(['b'],2)
  second=TargetingResult();second.add(['a'],3)
  result=TargetingResult.combine(first,second)
  self.assertEqual(result.type_order,[3,2]);self.assertEqual(result.affected,['b','a'])
 def test_execution_uses_union_excludes_cached_evaders_by_current_module_type(self):
  ally=TargetingResult();ally.add(['owner'],1)
  enemy=TargetingResult();enemy.add(['b','a'],2)
  plan=AbilityTargets(ally,enemy);cache=EvasionCache({}, {1:[],2:['b'],3:['a']})
  self.assertEqual(plan.execution_candidates(2,cache),['owner','a'])
  self.assertEqual(plan.execution_candidates(3,cache),['owner','b'])
  self.assertEqual(plan.execution_candidates(1,cache),['owner','b','a'])
 def test_qualifier_must_not_select_self_outside_side_pool(self):
  with self.assertRaises(ValueError):character_targets([('self',1)],['owner'],['enemy'],lambda id,pool:['owner'])
 def test_restricted_qualifier_cannot_change_native_candidate_order(self):
  with self.assertRaises(ValueError):character_targets([('all',1)],['a','b'],[],lambda id,pool:list(reversed(pool)))


if __name__=='__main__':unittest.main()
