import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import objective_resources,scavenger,relic_deals,shipment_watcher
import objectives
import smart,shop
class ResourcePolicyTests(unittest.TestCase):
 def test_activity_only_nested_run_does_not_repeat_unrelated_free_store_claims(self):
  class Session:
   _initial={}
   def account(self):return dict(currencies=[],dailies=[])
  with patch.object(smart.free_rewards,'claim_all_free') as claim:
   _,result=smart.run(Session(),dict(steps=[],crystalLimit=0),lambda _:None)
  claim.assert_not_called();self.assertIsNone(result['error'])
 def test_character_shard_gate_reserves_absolute_held_shards(self):
  initial={5:[field(5,field(1,'unitshard_MOROFF')+field(2,25))]}
  q=dict(claimed=False,target=1,type=8,shardRequirements=[dict(base='MOROFF',quantity=115)])
  with patch.object(objective_resources,'requirements',return_value=[]),patch.object(objectives,'overview',return_value=[q]),patch('quest_requirements.collected',return_value=50):
   self.assertEqual(objective_resources.needs(initial,dict(serverTime=1),None)['unitshard_MOROFF'],90)
   self.assertEqual(objective_resources.needs(initial,dict(serverTime=1),'selected'),{})
 def inventory(self,gear=20,surplus=21):
  return {5:[field(10,field(1,'001')+field(2,gear))+field(5,field(1,'SCV_001_SURPLUS')+field(2,surplus))]}
 def test_non_crystal_limits_use_balance_but_crystals_use_remaining_cap(self):
  p=dict(currencies=[dict(type=1,quantity=1000),dict(type=17,quantity=250),dict(type=2,quantity=300),dict(type=3,quantity=9)])
  self.assertEqual(objective_resources.limits(p,25),{'1':1000,'17':250,'2':25})
  self.assertEqual(objective_resources.limits(p,0)['2'],0)
 def test_scavenger_locks_and_objective_reservations_are_preserved(self):
  initial=self.inventory();initial[64]=[b'001']
  self.assertIsNone(scavenger.quote(initial,{'SCV_001':1}))
  self.assertIsNone(scavenger.quote(self.inventory(surplus=0),{'SCV_001':1,'001':20}))
 def test_scavenger_returns_exact_surplus_change(self):
  row=scavenger.quote(self.inventory(),{'SCV_001':1})
  self.assertEqual(row['quantity'],1);self.assertEqual(row['change'],1)
  self.assertEqual(sum(i['pointValue']*i['quantity'] for i in row['inputs']),36)
 def test_no_unranked_first_available_scrap(self):
  with patch.dict(scavenger.ECONOMICS,{'preferred':{}}):
   self.assertIsNone(scavenger.quote(self.inventory(surplus=0),{'SCV_001':1}))
 def test_deal_compares_same_currency_and_rejects_crystals(self):
  item=next(iter(scavenger.ECONOMICS['preferred']['SCV_003']))
  # Live yield determines value; older fan point values are not used.
  rows=[dict(key='gear',iconId=item,quantity=10,currency=20,price=1),dict(key='direct',iconId='SCV_003',quantity=1,currency=20,price=100),dict(key='crystals',iconId=item,quantity=10,currency=2,price=1)]
  with patch.object(relic_deals.shop,'offers',return_value=rows):deals=relic_deals.deals({},dict(serverTime=1))
  self.assertEqual([r['key'] for r in deals],['gear'])
  rows[1]['currency']=21
  with patch.object(relic_deals.shop,'offers',return_value=rows):self.assertEqual(relic_deals.deals({},dict(serverTime=1)),[])
 def test_watcher_reports_no_crystal_authorization(self):
  self.assertFalse(shipment_watcher.public()['crystalsEnabled'])
 def test_journey_guide_and_galactic_legends_are_distinct(self):
  initial={21:[field(1,'Event_Unlock_Starkiller_001')+field(3,4),field(1,'GLEvent_Unlock_JMK_001')+field(3,5)]}
  rows=objectives.overview(initial,1)
  self.assertEqual([r['category'] for r in rows],['journey-guide','galactic-legends'])
 def test_daily_category_is_included_only_when_requested(self):
  key=next(k for k,v in objectives.DATA.items() if v['type']==1)
  initial={21:[field(1,key)+field(3,1)]}
  self.assertEqual(objectives.overview(initial,1),[])
  self.assertEqual(objectives.overview(initial,1,include_daily=True)[0]['category'],'daily')
 def test_native_journey_name_key_is_not_confused_with_generic_type(self):
  row=objectives.overview({21:[field(1,'Main_Mods')+field(3,1)]},1)[0]
  self.assertEqual(row['category'],'journey')
 def test_stale_price_is_not_purchased_and_receipt_is_verified_once(self):
  class Session:
   _initial={5:[b'']};calls=0
   def account(self):return dict(serverTime=1,currencies=[dict(type=17,quantity=100-self.calls*8)])
   def rpc(self,*args):
    self.calls+=1;self._initial={5:[field(5,field(1,'mat')+field(2,2))]};return {}
  row=dict(key='offer',kind='shipment',id='offer',shipmentType=2,name='material',iconType=7,iconId='mat',quantity=2,currency=17,price=20)
  s=Session()
  with patch.object(shop,'offers',return_value=[row]):
   shop.buy(s,dict(limits={'17':100}),lambda _:None,price_ceilings={'offer':10});self.assertEqual(s.calls,0)
   row['price']=8;_,result=shop.buy(s,dict(limits={'17':100}),lambda _:None,price_ceilings={'offer':10})
  self.assertEqual(s.calls,1);self.assertIsNone(result['error'])
 def test_default_resource_policy_still_shares_the_crystal_limit(self):
  class Session:
   _initial={}
   profile=dict(currencies=[dict(type=2,quantity=1000),dict(type=1,quantity=900)],dailies=[])
   def account(self):return self.profile
  s=Session();observed=[]
  def conquest(session,payload,*args):session.profile['currencies'][0]['quantity']-=100;return s.profile,dict(results=[],crystalsSpent=100)
  def farm(session,payload,*args):session.profile['currencies'][0]['quantity']-=150;return s.profile,dict(results=[],spent=150)
  def buy(session,payload,*args,**kwargs):
   observed.append(payload['limits']);session.profile['currencies'][0]['quantity']-=50;return s.profile,dict(results=[],spent={2:50})
  with patch.object(smart.conquest,'smart_availability',return_value=dict(available=True)),patch.object(smart.conquest,'execute',side_effect=conquest),patch.object(smart.farming,'run',side_effect=farm),patch.object(smart.shop,'buy',side_effect=buy),patch.object(smart.objective_resources,'needs',return_value={'mat':1}),patch.object(smart.free_rewards,'claim_all_free',return_value=(s.profile,dict(results=[]))):
   _,r=smart.run(s,dict(steps=['conquest','farming','shop'],farmNode='node',autoFarming=True,crystalLimit=300),lambda _:None)
  self.assertEqual(observed[0]['1'],900);self.assertEqual(observed[0]['2'],50);self.assertEqual(r['crystalsSpent'],300);self.assertIsNone(r['error'])
if __name__=='__main__':unittest.main()
