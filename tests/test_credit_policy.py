import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import credit_policy as cp,smart,shop,fleet,upgrades,questcomplete,activities,dailies
def profile(credits=100,ships=80):return dict(serverTime=1,currencies=[dict(type=1,quantity=credits),dict(type=19,quantity=ships),dict(type=2,quantity=20)],roster=[],dailies=[])
class Fake:
 _initial={}
 def __init__(self):self.profile=profile()
 def account(self):return self.profile
class CreditPolicyTests(unittest.TestCase):
 def test_full_balance_tracks_refreshed_wallet_without_subtracting_spend_twice(self):
  self.assertEqual(cp.remaining('balance',profile(100),1,0),100)
  self.assertEqual(cp.remaining('balance',profile(30),1,70),30)
  self.assertEqual(cp.remaining('balance',profile(60),1,70),60)
  self.assertEqual(cp.remaining(100,profile(60),1,70),30)
  self.assertEqual(cp.remaining(0,profile(),1),0)
 def test_full_mode_is_rejected_for_all_other_currencies(self):
  for id in (2,3,4,13,17,41):
   with self.assertRaises(ValueError):cp.validate('balance',id)
  for value in (-1,True,1.5,None,10**13):
   with self.assertRaises(ValueError):cp.validate(value,1)
 def test_shop_defaults_preserve_every_explicit_limit_including_zero(self):
  self.assertEqual(cp.shop_limits({'1':0,'2':5},shop.CURRENCIES.values()),{'1':0,'19':'balance','2':5})
 def test_smart_shares_actual_balance_across_upgrade_fleet_shop_and_quest_stages(self):
  s=Fake();seen=[]
  def upgrade(session,payload,progress):
   seen.append(('upgrade',payload['creditLimit'],session.profile['currencies'][0]['quantity']));session.profile['currencies'][0]['quantity']-=40;return session.profile,dict(results=[],creditsSpent=40)
  def ship(session,payload,progress):
   seen.append(('ship',payload['shipCreditLimit'],session.profile['currencies'][0]['quantity']));session.profile['currencies'][0]['quantity']-=20;session.profile['currencies'][1]['quantity']-=30;return session.profile,dict(results=[],spent={1:20,19:30})
  def buy(session,payload,progress):
   seen.append(('shop',payload['limits']['1'],cp.remaining(payload['limits']['19'],session.profile,19)));session.profile['currencies'][0]['quantity']-=10;return session.profile,dict(results=[],spent={1:10})
  def quests(session,payload,progress):
   seen.append(('quests',payload['creditLimit'],cp.remaining(payload['creditLimit'],session.profile,1)));return session.profile,dict(results=[])
  with patch.object(smart.upgrades,'run',side_effect=upgrade),patch.object(smart.fleet,'run',side_effect=ship),patch.object(smart.shop,'buy',side_effect=buy),patch.object(smart.free_rewards,'claim_all_free',return_value=(s.profile,dict(results=[]))),patch.object(questcomplete,'run',side_effect=quests),patch.object(smart.legends,'priorities',return_value=(dict(requirements=[],name='goal',unlocked=False,met=0,total=1),[])),patch.object(smart.objectives,'overview',return_value=[]):
   smart.run(s,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['ships','shop','quests'],autoUpgrades=True,legendGoal=smart.legends.GOALS[0]['id']),lambda _:None)
  self.assertEqual(seen,[('upgrade','balance',100),('ship','balance',60),('shop','balance',50),('quests','balance',30)])
 def test_shop_rechecks_balance_for_each_offer_without_live_spending(self):
  s=Fake();s.calls=[]
  offers=[dict(key=str(i),id=str(i),currency=1,price=40,kind='shipment',shipmentType=2,name='test') for i in range(3)]
  def rpc(*args):s.calls.append(args);s.profile['currencies'][0]['quantity']-=40;return {}
  s.rpc=rpc
  with patch.object(shop,'offers',return_value=offers):_,r=shop.buy(s,{},lambda _:None)
  self.assertEqual(len(s.calls),2);self.assertEqual(r['spent'],{1:80});self.assertEqual(s.profile['currencies'][0]['quantity'],20)
 def test_daily_custom_zero_flows_to_resource_stage_and_uncertainty_stops(self):
  s=Fake();seen=[]
  def resource(session,progress,credit_limit):seen.append(credit_limit);progress([dict(status='unverified')]);return s.profile,[dict(status='unverified')]
  with patch.object(activities,'run_resource_dailies',side_effect=resource),patch.object(activities,'run_challenge_dailies') as later:
   _,r=dailies.run(s,dict(creditLimit=0),lambda r:self.assertIsInstance(r,dict))
  self.assertEqual(seen,[0]);later.assert_not_called();self.assertTrue(r['error'])
 def test_daily_full_balance_and_cost_mismatch_are_checked_before_next_purchase(self):
  for limit,debit,expected in (('balance',40,1),(0,40,0),('balance',45,1)):
   s=Fake();s.profile=profile(50);s.profile['need']=2;s.calls=[]
   def rpc(*args):s.calls.append(args);s.profile['currencies'][0]['quantity']-=debit;s.profile['need']-=1;return {}
   s.rpc=rpc
   with patch.object(activities,'remaining',side_effect=lambda p,k:p['need'] if k=='purchase_shipments' else 0),patch.object(activities,'credit_shipments',return_value=[dict(id='credit',price=40)]):
    _,r=activities.run_resource_dailies(s,credit_limit=limit)
   self.assertEqual(len(s.calls),expected)
   if debit==45:self.assertEqual(r[0]['status'],'unverified')
if __name__=='__main__':unittest.main()
