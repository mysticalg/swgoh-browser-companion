"""Native shield-controller boundary cases, independent of account actions."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_shields import ShieldPool

class ShieldControllerTests(unittest.TestCase):
 def test_damage_consumes_earliest_bonus_pools_before_permanent(self):
  first=object();second=object();pool=ShieldPool(500)
  pool.add(first,100);pool.add(second,200);removed=[]
  pool.update(-150,1000,on_depleted=removed.append)
  self.assertEqual(pool.permanent,500);self.assertEqual(pool.bonus,150)
  self.assertEqual(pool.maximum_bonus,200);self.assertEqual(removed,[first])
  pool.update(-200,1000,on_depleted=removed.append)
  self.assertEqual(pool.permanent,450);self.assertEqual(pool.bonus,0)
  self.assertEqual(removed,[first,second])

 def test_recovery_fills_permanent_before_partially_depleted_bonus_pools(self):
  pool=ShieldPool(300);first=object();second=object()
  pool.add(first,100);pool.add(second,200)
  pool.update(-50,500)
  pool.update(225,500)
  self.assertEqual(pool.permanent,500)
  self.assertEqual([s.amount for s in pool.shields],[75,200])
  pool.update(999,500)
  self.assertEqual(pool.permanent,500);self.assertEqual(pool.bonus,300)

 def test_skip_bonus_on_loss_and_zero_updates_preserve_bonus(self):
  pool=ShieldPool(100);pool.add(object(),300)
  pool.update(-150,100,skip_bonus_on_loss=True)
  self.assertEqual(pool.permanent,0);self.assertEqual(pool.bonus,300)
  pool.permanent=200
  pool.update(0,100)
  self.assertEqual(pool.permanent,200)

 def test_expiry_removes_reference_identical_tracker_without_depleting_others(self):
  one={'effect':'same'};two={'effect':'same'}
  pool=ShieldPool();pool.add(one,100);pool.add(two,200)
  pool.remove(two)
  self.assertEqual(pool.bonus,100);self.assertIs(pool.shields[0].tracker,one)
  pool.remove(two);self.assertEqual(pool.bonus,100)

 def test_depletion_callback_sees_removed_pool_and_new_pool_receives_remainder(self):
  pool=ShieldPool(50);first=object();new=object();pool.add(first,100)
  seen=[]
  def depleted(tracker):
   seen.append((tracker,pool.bonus,pool.permanent))
   pool.add(new,80)
  pool.update(-150,50,on_depleted=depleted)
  self.assertEqual(seen,[(first,0,50)])
  self.assertIs(pool.shields[0].tracker,new)
  self.assertEqual(pool.bonus,30);self.assertEqual(pool.permanent,50)

if __name__=='__main__':unittest.main()
