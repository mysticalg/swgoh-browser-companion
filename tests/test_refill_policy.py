import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import refill_policy as rp,farming
from protocol import field
NOW=1700000000
class Fake:
 def __init__(self,count=0,kind=1):self.count=count;self.kind=kind;self.calls=0;self.failure=False;self.price=50;self.profile=dict(allyCode='123',serverTime=NOW,currencies=[dict(type=2,quantity=500)],energy=[dict(type=kind,current=0)]);self._initial={};self.account()
 def account(self):self._initial={33:[field(1,farming.REFILL_CAPS[self.kind])+field(3,self.count)+field(4,(NOW+1000)*1000)]};return self.profile
 def rpc(self,*args):
  self.calls+=1
  if self.failure:raise TimeoutError('uncertain transport')
  self.count+=1;self.profile['currencies'][0]['quantity']-=self.price;self.profile['energy'][0]['current']+=120;return {}
class RefillTests(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=patch.object(rp,'SETTINGS',Path(t.name)/'policy.json');p.start();self.addCleanup(p.stop)
 def test_server_counts_share_cap_across_tasks_restart_and_external_purchases(self):
  s=Fake(count=2);rp.purchase(s,1);self.assertEqual(s.calls,1);self.assertEqual(s.count,3)
  other=Fake(count=3)
  with self.assertRaises(RuntimeError):rp.purchase(other,1)
  self.assertEqual(other.calls,0);self.assertFalse(rp.load()['uncertain'])
 def test_100_crystal_cantina_refill_and_price_increases_are_never_sent(self):
  for s in (Fake(kind=5),Fake(count=3)):
   with self.assertRaises(RuntimeError):rp.purchase(s,s.kind)
   self.assertEqual(s.calls,0)
 def test_each_energy_has_independent_verified_server_count(self):
  regular=Fake(3,1);fleet=Fake(0,3)
  self.assertFalse(rp.quote(regular._initial,regular.profile,1)['allowed']);self.assertTrue(rp.quote(fleet._initial,fleet.profile,3)['allowed'])
 def test_ambiguous_request_stays_locked_after_module_or_helper_restart(self):
  s=Fake();s.failure=True
  with self.assertRaises(TimeoutError):rp.purchase(s,1)
  self.assertTrue(rp.load()['uncertain'])
  another=Fake()
  with self.assertRaises(RuntimeError):rp.purchase(another,1)
  self.assertEqual(another.calls,0)
 def test_unexpected_cost_is_not_verified_and_is_not_retried(self):
  s=Fake();s.price=100
  with self.assertRaises(RuntimeError):rp.purchase(s,1)
  self.assertEqual(s.calls,1);self.assertTrue(rp.load()['uncertain'])
 def test_missing_reset_or_count_record_and_low_balance_stop_before_purchase(self):
  s=Fake();self.assertFalse(rp.quote({},s.profile,1)['allowed']);s.profile['currencies'][0]['quantity']=49
  with self.assertRaises(RuntimeError):rp.purchase(s,1)
  self.assertEqual(s.calls,0)
 def test_server_expiry_not_local_midnight_resets_counts(self):
  s=Fake(3);s._initial={33:[field(1,farming.REFILL_CAPS[1])+field(3,3)+field(4,(NOW-1)*1000)]}
  q=rp.quote(s._initial,s.profile,1);self.assertEqual(q['purchases'],0);self.assertEqual(q['price'],50)
 def test_custom_zero_caps_and_disabled_preferences_are_honored(self):
  self.assertFalse(rp.within(0,0,50));self.assertFalse(rp.within(49,0,50));self.assertTrue(rp.within('daily50',100,50));self.assertFalse(rp.within('daily50',0,100))
  p=rp.load();p['enabled']=False;rp.save(p);s=Fake()
  with self.assertRaises(RuntimeError):rp.purchase(s,1)
  self.assertEqual(s.calls,0)
 def test_corrupt_preferences_fail_closed(self):
  rp.SETTINGS.write_text('broken',encoding='utf-8');self.assertFalse(rp.load()['enabled'])
if __name__=='__main__':unittest.main()
