import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import queststores as quests
from test_quest_shipments import Session as ShipmentSession,offer
from protocol import decode,first,text

class Session(ShipmentSession):
 def __init__(self,**kwargs):
  self.tokens=1000
  super().__init__(quest='Protocol_Guild_Store',target=400,offers=[offer('guild',400,'GUILDCURRENCY',7)],**kwargs)
 def account(self):
  p=super().account();p['currencies'].append(dict(type=17,quantity=self.tokens));return p
 def rpc(self,service,method,payload):
  if (service,method)!=('StoreRpc','BuyShipmentItem'):raise AssertionError('Unexpected request')
  request=decode(payload);kind=first(request,1);id=text(request,2)
  selected=next((o for o in self.offers if o[0]==kind and text(decode(o[1]),12)==id),None)
  if selected is None:raise AssertionError('Duplicate/stale offer')
  price=first(decode(first(decode(selected[1]),14)),4)
  self.calls.append(id);self.tokens-=price;self.gear+=1;self.offers.remove(selected)
  if self.advance:self.current+=price
  self.update();return {}

def row(key,price,**kwargs):return dict(key=key,price=price,currency=17,kind='shipment',shipmentType=7,**kwargs)

class GuildStoreQuestTests(unittest.TestCase):
 def test_native_child_counter_and_wallet_are_verified(self):
  s=Session();_,r=quests.run(s,{},lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(s.current,400);self.assertEqual(s.calls,['guild'])
  self.assertEqual(r['spent'],{17:400});self.assertEqual(r['crystalsSpent'],0);self.assertEqual(r['creditsSpent'],0)
  self.assertEqual(r['results'][0]['status'],'progress verified')
 def test_all_three_native_lesson_wordings_are_recognized(self):
  for id in ('Protocol_Guild_Store','Protocol_Guild_Store_2','Protocol_Guild_Store_3'):
   s=Session();s.quest=id;s.task=quests.objectives.DATA[id]['task'][0]['id'];s.update()
   with self.subTest(id=id):self.assertEqual(len(quests.plans(s._initial,s.account())),1)
 def test_minimum_total_spend_precedes_minimum_calls(self):
  offers=[row('a',300),row('b',200),row('c',200),row('d',500)]
  self.assertEqual([o['key'] for o in quests.purchase_plan(offers,400,1000,20)],['b','c'])
  offers.append(row('e',400))
  self.assertEqual([o['key'] for o in quests.purchase_plan(offers,400,1000,20)],['e'])
 def test_purchase_bound_and_partial_progress(self):
  offers=[row('a',200),row('b',200)]
  self.assertEqual(len(quests.purchase_plan(offers,400,1000,1)),1)
  self.assertEqual(quests.purchase_plan(offers,400,199,20),[])
 def test_other_stores_currencies_and_paid_packs_are_excluded(self):
  offers=[dict(row('crystal',1),currency=2),dict(row('other-store',1),shipmentType=2),dict(row('pack',1),kind='store')]
  self.assertEqual(quests.purchase_plan(offers,400,1000,20),[])
 def test_wallet_and_explicit_token_cap_never_allow_extra_spending(self):
  for wallet,cap in ((0,None),(399,None),(1000,399),(1000,0)):
   s=Session();s.tokens=wallet
   _,r=quests.run(s,{} if cap is None else dict(tokenLimit=cap),lambda _:None)
   self.assertEqual(s.calls,[]);self.assertEqual(r['purchases'],0)
 def test_stalled_counter_pauses_same_state_without_rebuying(self):
  s=Session(advance=False);_,r=quests.run(s,{},lambda _:None)
  self.assertIn('saved quest counter',r['error']);s.offers.append(offer('new',400,'GUILDCURRENCY',7));s.update()
  quests.run(s,{},lambda _:None);self.assertEqual(s.calls,['guild'])
 def test_stale_offer_is_not_rebought_on_a_later_pass(self):
  s=Session();stale=offer('stale',200,'GUILDCURRENCY',7);s.offers=[stale];s.update()
  _,r=quests.run(s,dict(maxPurchases=1),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.current,200)
  s.offers.append(stale);s.update()
  quests.run(s,{},lambda _:None);self.assertEqual(s.calls,['stale'])
 def test_uncertain_write_is_not_retried(self):
  s=Session()
  with patch.object(s,'rpc',side_effect=TimeoutError) as call:_,r=quests.run(s,{},lambda _:None)
  self.assertEqual(call.call_count,1);self.assertIn('could not be confirmed',r['error'])
 def test_unexpected_crystal_debit_is_reported_and_stops(self):
  s=Session();native=s.rpc
  def bad(*args):
   result=native(*args);s.crystals-=1;return result
  with patch.object(s,'rpc',side_effect=bad):_,r=quests.run(s,{},lambda _:None)
  self.assertTrue(r['error']);self.assertEqual(r['crystalsSpent'],1);self.assertEqual(s.calls,['guild'])
 def test_ready_locked_and_wrong_navigation_never_buy(self):
  s=Session();native=quests.objectives.overview(s._initial,1)
  parent=next(q for q in native if q['id']==s.quest)
  for changes in (dict(ready=True),dict(passGated=True),dict(claimBlocked='locked'),dict(claimed=True)):
   with patch.object(quests.objectives,'overview',return_value=[dict(parent,**changes)]):self.assertEqual(quests.plans(s._initial,s.account()),[])
  parent['tasks'][0]['link']='STORE_SHIPMENTS_PVE'
  with patch.object(quests.objectives,'overview',return_value=[parent]):self.assertEqual(quests.plans(s._initial,s.account()),[])
 def test_invalid_options_are_rejected(self):
  for payload in (dict(tokenLimit=-1),dict(tokenLimit=True),dict(maxPurchases=0),dict(crystalLimit=1)):
   with self.assertRaises(ValueError):quests.run(None,payload,lambda _:None)
 def test_complete_all_store_work_respects_resource_toggle(self):
  import questcomplete as complete
  for enabled in (False,True):
   s=Session();empty=lambda *a,**k:(s.account(),dict(results=[]))
   with ExitStack() as stack:
    for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run'),(complete.scavenger,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
    stack.enter_context(patch.object(complete.objective_resources,'needs',return_value={}))
    _,r=complete.run(s,dict(maxPasses=1,autoResources=enabled,autoFarming=False,autoUpgrades=False,creditLimit=0,crystalLimit=0),lambda _:None)
   self.assertIsNone(r['error'],r);self.assertEqual(s.calls,['guild'] if enabled else [])
   self.assertEqual(r['creditsSpent'],0);self.assertEqual(r['crystalsSpent'],0)

 def test_smart_complete_runs_store_lessons_only_when_purchases_are_enabled(self):
  import smart,questcomplete
  for enabled in (False,True):
   s=Session();empty=lambda *a,**k:(s.account(),dict(results=[]))
   with ExitStack() as stack:
    for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(questcomplete,'run'),(smart.questshipments,'run'),(smart.questpacks,'run'),(smart.scavenger,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
    stack.enter_context(patch.object(smart.objective_resources,'needs',return_value={}))
    stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
    call=stack.enter_context(patch.object(smart.queststores,'run',side_effect=empty))
    _,r=smart.run(s,dict(steps=['quests'],autoResources=enabled,autoUpgrades=False,autoFarming=False,crystalLimit=0),lambda _:None)
   self.assertIsNone(r['error'],r);self.assertEqual(call.call_count,1 if enabled else 0)

if __name__=='__main__':unittest.main()
