import sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questshipments as quests
from protocol import field,decode,first,text

def offer(id,price=100,currency='GRIND',shipment_type=2):
 item=field(12,id)+field(13,field(1,'001')+field(2,11)+field(4,1)+field(5,1))+field(14,field(1,currency)+field(2,3)+field(4,price)+field(5,price))
 return shipment_type,item

class Session:
 def __init__(self,quest='Main_Shipments',target=4,advance=True,offers=None):
  self.quest=quest;self.task=(quests.objectives.DATA[quest].get('task') or [dict(id=quest)])[0]['id'];self.target=target;self.current=0;self.advance=advance;self.calls=[];self.credits=1000;self.crystals=300;self.gear=0
  self.offers=[offer('second',200),offer('first',100),offer('third',300),offer('last',400)] if offers is None else offers
  self._initial={};self.update()
 def update(self):
  self._initial[21]=[field(1,self.quest)+field(2,self.current if self.task==self.quest else int(self.current>=self.target))+field(3,self.target if self.task==self.quest else 1)]
  if self.task!=self.quest:self._initial[21].append(field(1,self.task)+field(2,self.current)+field(3,self.target))
  stores={}
  for kind,item in self.offers:stores.setdefault(kind,[]).append(field(2,item))
  self._initial[18]=[b''.join(field(10,field(1,kind)+b''.join(items)) for kind,items in stores.items())]
  self._initial[5]=[field(10,field(1,'001')+field(2,self.gear))]
 def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=self.crystals)])
 def rpc(self,service,method,payload):
  self.assertion=(service,method)
  if self.assertion!=('StoreRpc','BuyShipmentItem'):raise AssertionError('Unexpected request')
  request=decode(payload);kind=first(request,1);id=text(request,2)
  selected=next((entry for entry in self.offers if entry[0]==kind and text(decode(entry[1]),12)==id),None)
  if selected is None:raise AssertionError('Stale or wrong store purchase')
  price=first(decode(first(decode(selected[1]),14)),4)
  self.calls.append(id);self.credits-=price;self.gear+=1;self.offers.remove(selected)
  if self.advance:self.current+=1
  self.update();return {}

class ShipmentQuestTests(unittest.TestCase):
 def test_low_level_daily_store_shipment_quest_stops_at_three_verified_purchases(self):
  s=Session(quest='daily_purchase_shipments_under_level_85',target=3)
  _,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(s.calls,['first','second','third']);self.assertEqual((r['purchases'],r['creditsSpent'],r['crystalsSpent']),(3,600,0));self.assertIsNone(r['error'])
  self.assertEqual(r['results'][-1]['current'],3)
 def test_ready_daily_does_not_buy_an_extra_shipment(self):
  s=Session(quest='daily_purchase_shipments_under_level_85',target=3);s.current=3;s.update()
  _,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['purchases'],0)
 def test_native_parent_and_child_shipment_quests_finish_with_cheapest_credit_offers(self):
  for quest in ('Main_Shipments','purchase-pve-shipments'):
   s=Session(quest=quest);_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
   with self.subTest(quest=quest):
    self.assertIsNone(r['error']);self.assertEqual((s.current,r['purchases'],r['creditsSpent'],r['crystalsSpent']),(4,4,1000,0));self.assertEqual(s.calls,['first','second','third','last']);self.assertTrue(all(row['status']=='progress verified' for row in r['results']))
 def test_premium_other_store_and_expensive_offers_are_not_substituted(self):
  s=Session(offers=[offer('crystal',1,'PREMIUM'),offer('other-store',1,shipment_type=3),offer('expensive',10001)])
  _,r=quests.run(s,dict(creditLimit=100000),lambda _:None);self.assertEqual(s.calls,[]);self.assertEqual(r['purchases'],0)
 def test_explicit_credit_limit_and_purchase_count_bound_the_run(self):
  for options,expected in [(dict(creditLimit=0),[]),(dict(creditLimit=250),['first']),(dict(creditLimit=1000,maxPurchases=2),['first','second'])]:
   s=Session();_,r=quests.run(s,options,lambda _:None);self.assertEqual(s.calls,expected);self.assertLessEqual(r['creditsSpent'],options['creditLimit'])
 def test_non_advancing_counter_pauses_future_attempts_for_the_same_quest_state(self):
  s=Session(advance=False)
  for _ in range(2):quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(s.calls,['first']);self.assertEqual(s.current,0)
 def test_uncertain_purchase_is_not_retried_or_followed_by_another_purchase(self):
  s=Session()
  with patch.object(s,'rpc',side_effect=TimeoutError) as rpc:_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(rpc.call_count,1);self.assertIn('could not be confirmed',r['error'])
 def test_wrong_native_navigation_and_pass_entitlement_never_buy(self):
  s=Session();row=dict(id='test',claimed=False,ready=False,description='Buy 4 Shipments',current=0,target=4,link='STORE_SHIPMENTS_PVE')
  for changes in [dict(passGated=True),dict(claimBlocked='locked'),dict(shardRequirements=[{}]),dict(link='STORE_SHIPMENTS_PVP')]:
   parent={**row,**changes};meta={'test':dict(actionLinkDef={'link':parent['link']})}
   with patch.object(quests.objectives,'overview',return_value=[parent]),patch.dict(quests.objectives.DATA,meta):
    _,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
   self.assertEqual(s.calls,[])
 def test_each_purchase_reuses_its_start_snapshot_and_defers_expensive_enrichment(self):
  s=Session()
  with patch.object(quests.shop,'buy',wraps=quests.shop.buy) as buy:quests.run(s,dict(creditLimit=100),lambda _:None)
  self.assertEqual(buy.call_count,1);self.assertFalse(buy.call_args.kwargs['enrich_result']);self.assertIsNotNone(buy.call_args.kwargs['initial_profile'])
 def test_invalid_limits_and_unknown_options_are_rejected(self):
  for payload in [dict(creditLimit=-1),dict(creditLimit=True),dict(maxPurchases=0),dict(crystalLimit=1)]:
   with self.subTest(payload=payload),self.assertRaises(ValueError):quests.run(None,payload,lambda _:None)
 def test_complete_all_respects_material_purchase_toggle_and_its_shared_credit_limit(self):
  import questcomplete as complete
  for enabled in (False,True):
   s=Session();empty=lambda *a,**k:(s.account(),dict(results=[]))
   with self.subTest(resources=enabled),ExitStack() as stack:
    for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run'),(complete.scavenger,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
    stack.enter_context(patch.object(complete.objective_resources,'needs',return_value={}))
    _,result=complete.run(s,dict(maxPasses=1,autoResources=enabled,autoFarming=False,autoUpgrades=False,creditLimit=350,crystalLimit=0),lambda _:None)
   self.assertIsNone(result['error'],result);self.assertEqual(s.calls,['first','second'] if enabled else [])
   self.assertEqual(result['creditsSpent'],300 if enabled else 0);self.assertEqual(result['crystalsSpent'],0)

if __name__=='__main__':unittest.main()
