import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,varint
from rewards import RewardTotals

def response(credit,debit=b''):return {1:[field(1,credit)+field(2,debit)]}
class RewardTest(unittest.TestCase):
 def test_inventory_fallback_counts_only_positive_changes_and_new_units(self):
  def initial(credits,material,gear,units):
   return {5:[field(9,field(1,1)+field(2,credits))+field(5,field(1,'unitshard_GREEDO')+field(2,material))+field(10,field(1,'gear')+field(2,gear))+b''.join(field(1,field(2,u)) for u in units)]}
  r=RewardTotals();r.receive(response(field(36,1)))
  r.receive_inventory_delta(initial(100,2,8,['GREEDO:THREE_STAR']),initial(150,7,3,['GREEDO:FOUR_STAR','K2SO:THREE_STAR']))
  rows=r.snapshot()['rewards']
  self.assertEqual({x['id']:x['quantity'] for x in rows},{'1':50,'unitshard_GREEDO':5,'K2SO':1})
  self.assertEqual(r.snapshot()['unparsedRewardFields'],[36])

 def test_conquest_keycards_are_parsed_from_native_credit_receipt(self):
  r=RewardTotals();r.receive(response(field(22,2)+field(22,b'\x04\x03'),field(22,1)))
  self.assertEqual(r.snapshot()['rewards'][0]['quantity'],9);self.assertEqual(r.snapshot()['rewards'][0]['name'],'Conquest keycards');self.assertEqual(r.snapshot()['unparsedRewardFields'],[])
 def test_loaned_era_levels_are_signed_packed_or_unpacked_credit_totals(self):
  r=RewardTotals();packed=b''.join(varint(value) for value in [4,2**64-1,0,3])
  r.receive(response(field(38,2)+field(38,packed),field(38,100)))
  before=r.snapshot();self.assertEqual(before['rewards'],[dict(category='Era progress',id='loaned_unit_era_level',name='Loaned Era unit levels',quantity=8,bonus=0)]);self.assertEqual(before['unparsedRewardFields'],[])
  # Debit-only, negative and zero net credits add no progress. Summation uses
  # native signed int32 arithmetic, including overflow, before positivity.
  r.receive(response(b'',field(38,5)));r.receive(response(field(38,2**64-9)));r.receive(response(field(38,0)));r.receive(response(field(38,2**31-1)+field(38,1)))
  self.assertEqual(r.snapshot()['rewards'],before['rewards'])
  r.receive(response(field(38,2**64-1)+field(38,2)));self.assertEqual(r.snapshot()['rewards'][0]['quantity'],9);self.assertEqual(before['rewards'][0]['quantity'],8)
  restored=RewardTotals();restored.restore(r.snapshot());self.assertEqual(restored.snapshot(),r.snapshot())
 def test_malformed_loaned_era_receipt_is_not_silently_counted(self):
  r=RewardTotals()
  with self.assertRaisesRegex(ValueError,'Truncated packed int32'):r.receive(response(field(38,b'\x80')))
  self.assertEqual(r.snapshot()['rewards'],[])
 def test_credits_are_aggregated_and_debits_excluded(self):
  r=RewardTotals();credit=field(1,field(1,1)+field(2,500))+field(13,field(1,'gear')+field(2,2))
  r.receive(response(credit,field(1,field(1,4)+field(2,250))));r.receive(response(credit))
  rows=r.snapshot()['rewards'];self.assertEqual({x['name']:x['quantity'] for x in rows},{'Credits':1000,'gear':4})
 def test_duplicate_conversion_is_explanatory_and_not_double_counted(self):
  r=RewardTotals();shards=field(1,'unitshard_GREEDO')+field(2,15)
  source=field(1,'GREEDO:SEVEN_STAR')+field(2,2)+field(4,1)+field(5,1)
  converted=field(1,'unitshard_GREEDO')+field(2,7)+field(4,15)+field(5,15)
  r.receive(response(field(4,shards)+field(11,field(2,source)+field(3,converted))))
  self.assertEqual(r.snapshot()['rewards'][0]['quantity'],15);self.assertEqual(len(r.snapshot()['conversions']),1)
 def test_new_unlock_is_distinguished_from_existing_unit_update(self):
  r=RewardTotals(['GREEDO']);r.receive(response(field(2,field(2,'GREEDO:SEVEN_STAR')+field(8,7))+field(2,field(2,'K2SO:THREE_STAR')+field(8,3))))
  self.assertEqual({x['category'] for x in r.snapshot()['rewards']},{'Characters unlocked','Character updates'})
 def test_progress_snapshot_is_immutable_and_unknown_rewards_disclosed(self):
  r=RewardTotals();r.receive(response(field(1,field(2,20))+field(36,field(1,'unknown'))));before=r.snapshot();r.receive(response(field(1,field(2,30))))
  self.assertEqual(before['rewards'][0]['quantity'],20);self.assertEqual(before['unparsedRewardFields'],[36])
 def test_purchase_rewards_survive_failed_balance_refresh(self):
  from activities import spend_ally_points
  class Session:
   def __init__(self):self.purchased=False;self._initial={18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,250)))]}
   def account(self):
    if self.purchased:raise OSError('refresh failed')
    return dict(currencies=[dict(type=4,quantity=250)],roster=[])
   def rpc(self,*args):self.purchased=True;return response(field(1,field(1,1)+field(2,500)))
  _,result=spend_ally_points(Session());self.assertEqual(result['unverifiedCards'],1);self.assertEqual(result['rewards'][0]['quantity'],500);self.assertEqual(result['cards'],0)
 def test_verified_debit_receipts_reduce_refreshes_and_preserve_previous_gains(self):
  from activities import spend_ally_points
  class Session:
   def __init__(self):self.calls=0;self.refreshes=0;self._initial={18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,250)))]}
   def account(self):self.refreshes+=1;return dict(currencies=[dict(type=4,quantity=6250-self.calls*250)],roster=[])
   def rpc(self,*args):self.calls+=1;return {2:[0],1:[field(1,field(13,field(1,'gear')+field(2,1)))+field(2,field(1,field(1,4)+field(2,250)))]}
  old=RewardTotals();old.receive(response(field(13,field(1,'gear')+field(2,10))));previous=dict(cards=10,spent=2500,budget=8750,**old.snapshot())
  session=Session();_,result=spend_ally_points(session,previous=previous)
  self.assertEqual((session.calls,session.refreshes),(25,3));self.assertEqual((result['cards'],result['spent']),(35,8750));self.assertEqual(result['rewards'][0]['quantity'],35);self.assertIsNone(result['error'])
if __name__=='__main__':unittest.main()
