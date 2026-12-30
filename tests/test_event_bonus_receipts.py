"""Event bonus annotations are not another held balance; quantity stays strict."""
import copy,unittest
from unittest.mock import patch
from test_smart_two_snapshots import MixedFixture,KEY,nodes
from protocol import field,decode,first,account_snapshot
import smart_snapshot as local,account_updates,farming
from rewards import RewardTotals

class BonusServer(MixedFixture):
 def rpc(self,service,method,payload=b''):
  result=super().rpc(service,method,payload)
  if method=='RedeemGrindTicketsMulti':
   delta=decode(result[2][0]);credit=decode(first(delta,1,b''))
   coin=decode(credit[1][0]);coin[3]=[5]
   credit[1]=[local.encode(coin)];delta[1]=[local.encode(credit)];result[2]=[local.encode(delta)]
  return result

class EventBonusReceipts(unittest.TestCase):
 def test_bonus_receipts_reconcile_to_native_quantity_without_a_bonus_wallet(self):
  s=BonusServer()
  @local.tracked(end_only=True)
  def run(session):return farming.run(session,dict(nodeId=KEY,maxSims=1,crystalLimit=0),lambda _:None,enrich_result=False)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='bonus-native-test'),patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])}):
   p,r=run(s)
  self.assertIsNone(r.get('error'),r)
  self.assertFalse(r.get('reconciliationNeeded'));self.assertFalse(r.get('reconciliationIssues'))
  credit=next(c for c in p['currencies'] if c['type']==1)
  self.assertEqual((credit['quantity'],credit['bonus']),(10,0))
  reward=next(c for c in r['rewards'] if c['category']=='Currencies' and str(c['id'])=='1')
  self.assertEqual((reward['quantity'],reward['bonus']),(10,5))
 def test_currency_material_and_gear_annotations_do_not_accumulate_in_inventory(self):
  initial={5:[field(9,field(1,1)+field(2,100))+field(5,field(1,'mat')+field(2,4))+field(10,field(1,'gear')+field(2,2))]}
  credit=field(1,field(1,1)+field(2,10)+field(3,5))+field(4,field(1,'mat')+field(2,2)+field(3,1))+field(13,field(1,'gear')+field(2,4)+field(3,2))
  local.inventory_delta(initial,field(1,credit))
  held=decode(initial[5][0])
  for tag,amount in ((9,110),(5,6),(10,6)):
   row=decode(held[tag][0]);self.assertEqual(first(row,2),amount);self.assertEqual(first(row,3),0)
  totals=RewardTotals();totals.receive({1:[field(1,credit)]})
  self.assertEqual(sorted(r['bonus'] for r in totals.snapshot()['rewards']),[1,2,5])
 def test_actual_quantity_mismatch_is_still_rejected(self):
  class WrongServer(BonusServer):
   def rpc(self,service,method,payload=b''):
    result=super().rpc(service,method,payload)
    if method=='RedeemGrindTicketsMulti':self.credits+=1
    return result
  s=WrongServer()
  @local.tracked(end_only=True)
  def run(session):return farming.run(session,dict(nodeId=KEY,maxSims=1,crystalLimit=0),lambda _:None,enrich_result=False)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='bonus-mismatch-test'),patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])}):_,r=run(s)
  self.assertTrue(r.get('reconciliationNeeded'))
  self.assertTrue(any(x.get('field')=='quantity' for x in r.get('reconciliationIssues',[])))
 def test_bonus_only_annotation_does_not_invent_a_zero_wallet_row(self):
  initial={5:[b'']};local.inventory_delta(initial,field(1,field(1,field(1,11)+field(3,5))))
  self.assertFalse(decode(initial[5][0]).get(9))
 def test_bonus_battle_reward_does_not_break_fresh_quest_counter_verification(self):
  from snapshot_native_fixture import NativeFixture,IDENTIFIER
  import combat_checkpoints
  from battles import win_payload
  class BattleServer(NativeFixture):
   def __init__(self):super().__init__();self.credits=0
   def initial(self):
    initial=super().initial();initial[5][0]+=field(9,field(1,1)+field(2,self.credits));return initial
   def rpc(self,service,method,payload=b''):
    result=super().rpc(service,method,payload)
    if method=='BattleFinish':
     self.credits+=100;result[1]=[field(1,field(1,field(1,1)+field(2,100)+field(3,50)))]
    return result
  s=BattleServer();target=dict(id='fixture-quest',current=0,target=10)
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   response=session.rpc('BattleRpc','BattleStart',field(1,IDENTIFIER)+field(4,b'team')+field(7,1))
   session.rpc('BattleRpc','BattleFinish',win_payload(first(response,1,b'')))
   profile=combat_checkpoints.fresh_quest_counters(session,dict(identifier=IDENTIFIER),[target])
   self.assertEqual(first(decode(session._initial[21][0]),2),1)
   return profile,dict(error=None,results=[])
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='bonus-quest-test'):
   profile,result=run(s)
  self.assertIsNone(result['error'],result);self.assertFalse(result.get('reconciliationNeeded'))
  self.assertEqual(next(c['quantity'] for c in profile['currencies'] if c['type']==1),100)

if __name__=='__main__':unittest.main()
