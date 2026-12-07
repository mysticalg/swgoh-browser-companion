import itertools,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_effect_order as order
from journey_effect_order import sort_targets

class NativeEffectOrderTests(unittest.TestCase):
 def test_three_target_network_preserves_native_indirect_tie_reversal(self):
  self.assertEqual(sort_targets(['a','b','c'],dict(a=1,b=1,c=0)),['c','b','a'])
 def test_two_target_equal_priorities_do_not_swap(self):
  self.assertEqual(sort_targets(['a','b'],dict(a=1,b=1)),['a','b'])
 def test_four_to_sixteen_insertion_sort_preserves_equal_priorities(self):
  for count in range(4,17):
   rows=list(range(count));priorities={id:id%3 for id in rows}
   self.assertEqual(sort_targets(rows,priorities),sorted(rows,key=priorities.get))
 def test_all_three_target_distinct_priorities_are_ascending(self):
  for values in itertools.permutations((-2147483648,0,2147483647)):
   rows=['a','b','c'];priorities=dict(zip(rows,values))
   self.assertEqual([priorities[id] for id in sort_targets(rows,priorities)],sorted(values))
 def test_empty_single_target_do_not_query_unknown_priorities(self):
  self.assertEqual(sort_targets([],{}),[]);self.assertEqual(sort_targets(['a'],{}),['a'])
 def test_unknown_priority_oversize_and_duplicates_remain_guarded(self):
  for rows,priorities in [(['a','b'],{'a':0}),(['a','b'],{'a':True,'b':0}),(['a','b'],{'a':1<<31,'b':0}),(['a','a'],{'a':0}),(list(range(17)),dict.fromkeys(range(17),0))]:
   with self.assertRaises(order.UnsupportedEffectOrder):sort_targets(rows,priorities)

if __name__=='__main__':unittest.main()
