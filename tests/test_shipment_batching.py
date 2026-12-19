"""Native receipt batches: fewer snapshots without bypassing spend verification."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,field,first,text
import shop
from job_control import JobCancelled

class Session:
 def __init__(self,count=10,receipt=True,extra_debit=0,missing_items=False):
  self.wallet={1:10000,2:300};self.gear=0;self.reads=0;self.calls=[];self.receipt=receipt;self.extra_debit=extra_debit;self.missing_items=missing_items
  self.rows=[dict(key=f'offer:{i}',name=f'Gear {i:02}',currency=1,price=100,quantity=2,id=str(i),kind='shipment',shipmentType=2,iconType=11,iconId='001') for i in range(count)]
  self._initial={};self.update()
 def update(self):self._initial[5]=[field(10,field(1,'001')+field(2,self.gear))]
 def account(self):
  self.reads+=1;self.update()
  return dict(serverTime=100,roster=[],currencies=[dict(type=k,quantity=v) for k,v in self.wallet.items()])
 def rpc(self,service,method,payload):
  assert (service,method)==('StoreRpc','BuyShipmentItem')
  self.calls.append(text(decode(payload),2));self.wallet[1]-=100;self.wallet[2]-=self.extra_debit
  if not self.missing_items:self.gear+=2
  if not self.receipt:return {}
  credit=field(13,field(1,'001')+field(2,2));debit=field(1,field(1,1)+field(2,100))
  defaults=b''.join(field(k,0) for k in (25,27,28,29))
  return {1:[field(1,credit+defaults)+field(2,debit+defaults)+field(4,'shipment')+field(6,2)]}

class ShipmentBatchTests(unittest.TestCase):
 def run_shop(self,s,**kwargs):
  with patch.object(shop,'offers',side_effect=lambda *a:copy.deepcopy(s.rows)):
   return shop.buy(s,dict(limits=kwargs.pop('limits',{'1':10000})),lambda _:None,**kwargs)
 def test_ten_exact_receipts_need_one_final_refresh_instead_of_ten(self):
  s=Session();profile,r=self.run_shop(s)
  self.assertEqual((len(s.calls),s.reads,r['verificationRefreshes']),(10,2,1))
  self.assertEqual((r['spent'],s.gear),({1:1000},20));self.assertIsNone(r['error'])
  self.assertTrue(all(row['status']=='purchased' for row in r['results']))
  self.assertEqual(shop.balance(profile,1),9000)
 def test_batches_are_bounded_and_final_partial_batch_is_checked(self):
  s=Session(25);_,r=self.run_shop(s)
  self.assertEqual((len(s.calls),s.reads,r['verificationRefreshes']),(25,4,3))
 def test_missing_receipts_refresh_after_each_request(self):
  s=Session(3,receipt=False);_,r=self.run_shop(s)
  self.assertEqual((len(s.calls),s.reads),(3,4));self.assertIsNone(r['error'])
 def test_spend_limit_and_needs_use_pending_receipts_without_extra_purchases(self):
  for kwargs,expected in ((dict(limits={'1':250}),2),(dict(needs={'001':5}),3)):
   s=Session();_,r=self.run_shop(s,**kwargs)
   self.assertEqual(len(s.calls),expected);self.assertEqual(r['spent'],{1:expected*100})
 def test_mismatch_stops_next_batch_and_reports_actual_crystal_debit(self):
  s=Session(25,extra_debit=1);_,r=self.run_shop(s)
  self.assertEqual(len(s.calls),10);self.assertEqual(r['spent'],{1:1000,2:10});self.assertIn('did not match',r['error'])
  self.assertTrue(all(row['status']=='unverified' for row in r['results']))
 def test_missing_inventory_delivery_stops_without_replaying(self):
  s=Session(25,missing_items=True);_,r=self.run_shop(s)
  self.assertEqual(len(s.calls),10);self.assertIn('did not match',r['error'])
 def test_complex_or_wrong_receipts_do_not_enable_batching(self):
  row=Session().rows[0]
  cases=[{}, {1:[field(2,field(1,field(1,1)+field(2,99)))]},
   {1:[field(1,field(2,b''))+field(2,field(1,field(1,1)+field(2,100)))]}]
  for receipt in cases:self.assertFalse(shop.receipt_matches_shipment(receipt,row))
 def test_cancel_does_not_start_another_request_or_final_refresh(self):
  s=Session()
  original=s.rpc
  def rpc(*args):
   if len(s.calls)==2:raise JobCancelled('cancel')
   return original(*args)
  s.rpc=rpc
  with self.assertRaises(JobCancelled):self.run_shop(s)
  self.assertEqual((len(s.calls),s.reads),(2,1))

if __name__=='__main__':unittest.main()
