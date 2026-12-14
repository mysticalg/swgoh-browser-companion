"""Zero-value receipt records cannot invent balances during Smart Complete."""
import copy,unittest
from unittest.mock import patch
from test_smart_two_snapshots import MixedFixture
import actions,account_updates,smart,smart_snapshot as local
from protocol import field,decode,first,text

def item(identity,quantity=0,bonus=0):return field(1,identity)+field(2,quantity)+field(3,bonus)
def holdings(initial,tag):return {first(decode(r),1) if tag==9 else text(decode(r),1):decode(r) for r in decode(first(initial,5,b'')).get(tag,[])}

class ZeroResourceReceiptTests(unittest.TestCase):
 def test_absent_zero_currency_material_and_gear_records_are_not_created(self):
  for direction in (1,2):
   with self.subTest(direction=direction):
    initial={5:[field(9,item(2,100))]}
    segment=field(1,item(13))+field(4,item('absent-material'))+field(13,item('absent-gear'))
    local.inventory_delta(initial,field(direction,segment))
    self.assertNotIn(13,holdings(initial,9));self.assertEqual(holdings(initial,5),{});self.assertEqual(holdings(initial,10),{})
    self.assertEqual(first(holdings(initial,9)[2],2),100)

 def test_existing_zero_records_remain_unchanged(self):
  currency=field(1,13)+field(2,0);material=item('owned-zero-material');gear=field(1,'owned-zero-gear')
  original=field(9,currency)+field(5,material)+field(10,gear)
  initial={5:[original]}
  for direction in (1,2):
   segment=field(1,item(13))+field(4,item('owned-zero-material'))+field(13,item('owned-zero-gear'))
   local.inventory_delta(initial,field(direction,segment))
   self.assertEqual(initial[5],[original])

 def test_positive_credit_bonus_and_debit_checks_are_preserved(self):
  initial={5:[field(9,item(2,100))+field(5,item('material',5))+field(10,item('gear',2))]}
  local.inventory_delta(initial,field(1,field(1,item(4,18))+field(4,item('material',2,1))))
  local.inventory_delta(initial,field(2,field(1,item(2,50))+field(13,item('gear',1))))
  self.assertEqual(first(holdings(initial,9)[2],2),50);self.assertEqual(first(holdings(initial,9)[4],2),18)
  self.assertEqual(first(holdings(initial,5)['material'],2),7);self.assertEqual(first(holdings(initial,5)['material'],3),1)
  self.assertEqual(first(holdings(initial,10)['gear'],2),1)
  before=copy.deepcopy(initial)
  with self.assertRaisesRegex(ValueError,'Negative local resource balance'):local.inventory_delta(initial,field(2,field(1,item(13,1))))
  self.assertEqual(initial,before)
  with self.assertRaisesRegex(ValueError,'Invalid resource amount'):local.inventory_delta(initial,field(1,field(1,field(1,13)+field(2,b'invalid'))))

 def test_native_free_bronzium_zero_free_debit_and_gear_grant_use_two_reads(self):
  class Bronzium(MixedFixture):
   bought=False
   def initial(self):
    initial=super().initial()
    offer=field(1,'premium-pack-silver')+field(2,field(1,13)+field(2,0))+field(7,1)+field(15,'BRONZIUM DATA CARD')
    initial[18]=[field(1,offer)]
    initial[19]=[field(1,field(1,'premium-pack-silver')+field(2,int(self.bought)))]
    return initial
   def rpc(self,service,method,payload=b''):
    if method!='BuyItem':return super().rpc(service,method,payload)
    self.calls.append(method);self._last_rpc_updates=[];self.bought=True;self.gear+=1
    delta=field(1,field(13,item('gear',1)))+field(2,field(1,item(13)))
    return {1:[delta]}
  session=Bronzium()
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='zero-free-receipt'),patch.dict(smart.free_rewards.CATALOGUE,{'energy':[]}):
   profile,result=smart.run(session,dict(steps=['free'],crystalLimit=0,autoResources=False,autoUpgrades=False,autoFarming=False,autoEnergyRefills=False),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','BuyItem','GetInitialData'])
  self.assertEqual(session.gear,1);self.assertNotIn(13,[row['type'] for row in profile['currencies']])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['crystalsSpent'],0)
  self.assertEqual(result['details']['Free rewards and inbox']['claimed'],1)

if __name__=='__main__':unittest.main()
