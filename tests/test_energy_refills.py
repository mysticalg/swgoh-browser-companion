import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import energy_refills as refills,farming,smart,questcomplete,multi_account
from protocol import field,decode,first
from contextlib import ExitStack

class Session:
 def __init__(self,kind=1,purchases=0,wrong=False):
  self.kind=kind;self.calls=[];self.wrong=wrong;self._initial={33:[field(1,farming.REFILL_CAPS[kind])+field(3,purchases)+field(4,1000000)]}
  self.profile=dict(allyCode='123456789',name='Test',level=85,serverTime=100,currencies=[dict(type=2,quantity=1000)],energy=[dict(type=kind,current=0)],dailies=[],roster=[])
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload):
  assert (service,method)==('StoreRpc','RefreshEnergy');assert first(decode(payload),1)==self.kind
  quote=farming.refill_quote(self._initial,self.kind,100);self.calls.append(method)
  self.profile['currencies'][0]['quantity']-=quote['price']+int(self.wrong);self.profile['energy'][0]['current']+=120
  return {}

class EnergyRefillTests(unittest.TestCase):
 def test_explicit_fifty_only_policy_blocks_cantina_hundred_without_purchase(self):
  s=Session(kind=5)
  with refills.policy(dict(autoEnergyRefills=True,energyRefillMax=50,cantinaRefillMax=50)):
   _,r=refills.refill(s,s.account(),5,6,450)
  self.assertFalse(s.calls);self.assertEqual(r['spent'],0)
 def tearDown(self):self.assertIsNone(refills.current())
 def test_native_fifty_and_cantina_hundred_defaults_and_higher_price_ceiling(self):
  for kind,purchases,cap,allowed in ((1,0,50,True),(1,3,50,False),(1,3,100,False),(3,3,50,False),(6,3,50,False),(5,0,100,True),(5,3,100,False),(5,3,150,False),(5,3,200,False)):
   s=Session(kind,purchases);settings=dict(autoEnergyRefills=True,**({'cantinaRefillMax':cap} if kind==5 else {'energyRefillMax':cap}))
   with self.subTest(kind=kind,cap=cap),refills.policy(settings):
    _,r=refills.refill(s,s.account(),kind,6,300)
   self.assertEqual(bool(s.calls),allowed);self.assertIsNone(r['error']);self.assertLessEqual(r['spent'],300)
 def test_total_budget_is_independent_of_per_refill_ceiling(self):
  s=Session(purchases=1)
  with refills.policy(dict(autoEnergyRefills=True,energyRefillMax=200)):
   _,r=refills.refill(s,s.account(),1,6,49)
  self.assertEqual(s.calls,[]);self.assertEqual(r['spent'],0);self.assertIn('total crystal budget',r['reason'])
 def test_three_per_server_day_applies_to_every_energy_type_and_survives_policy_restarts(self):
  for kind in (1,3,5,6,7):
   s=Session(kind,purchases=3)
   for _ in range(2):
    with self.subTest(kind=kind),refills.policy(dict(autoEnergyRefills=True,energyRefillMax=200,cantinaRefillMax=200)):
     self.assertIsNone(farming.refill_quote(s._initial,kind,100));self.assertIn('daily refill limit',refills.reason(kind,''))
   # The native reset timestamp, not local midnight or a new run, resets use.
   with refills.policy(dict(autoEnergyRefills=True)):
    self.assertEqual(farming.refill_quote(s._initial,kind,1000001)['purchases'],0)
   self.assertIsNone(farming.refill_quote(s._initial,kind,100))
 def test_other_account_and_other_energy_type_keep_their_own_daily_allowance(self):
  exhausted=Session(1,purchases=3);fresh=Session(1,purchases=0)
  with refills.policy(dict(autoEnergyRefills=True,energyRefillMax=200)):
   self.assertIsNone(farming.refill_quote(exhausted._initial,1,100))
   self.assertEqual(farming.refill_quote(fresh._initial,1,100)['purchases'],0)
   self.assertEqual(farming.refill_quote(exhausted._initial,5,100)['purchases'],0)
 def test_farming_stops_before_a_hundred_crystal_regular_refill(self):
  from test_commerce import FarmSession,KEY,fake_nodes
  s=FarmSession()
  with refills.policy(dict(autoEnergyRefills=True)),patch.object(farming,'nodes',fake_nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   _,r=farming.run(s,dict(nodeId=KEY,crystalLimit=500,maxSims=100),lambda _:None)
  self.assertEqual((r['refills'],r['spent'],r['sims']),(3,150,60));self.assertIn('per-refill limit is 50',r['reason'])
 def test_cantina_farming_uses_hundred_crystal_refills_then_stops_at_two_hundred(self):
  from test_commerce import KEY,IDENT
  class Farm(Session):
   def __init__(self):
    super().__init__(kind=5);self.n=0;self.profile['currencies'].append(dict(type=15,quantity=1000));self._initial[62]=[field(1,IDENT)+field(2,7)]
   def rpc(self,service,method,payload):
    if method=='RefreshEnergy':
     result=super().rpc(service,method,payload);self.n+=1;self._initial[33]=[field(1,farming.REFILL_CAPS[5])+field(3,self.n)+field(4,1000000)];return result
    assert method=='RedeemGrindTicketsMulti';count=first(decode(first(decode(payload),1)),2)
    self.profile['energy'][0]['current']-=8*count;self.profile['currencies'][1]['quantity']-=count;return {}
  s=Farm()
  def nodes(initial,profile):return [dict(id=KEY,energyType=5,cost=8,blocked=None,refill=farming.refill_quote(initial,5,100))]
  with refills.policy(dict(autoEnergyRefills=True)),patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   _,r=farming.run(s,dict(nodeId=KEY,crystalLimit=1000,maxSims=100),lambda _:None)
  self.assertEqual((r['refills'],r['spent'],r['sims']),(3,300,45));self.assertIn('per-refill limit is 100',r['reason'])
 def test_disabled_refills_and_sufficient_owned_energy_do_not_purchase(self):
  for enough in (False,True):
   s=Session()
   if enough:s.profile['energy'][0]['current']=10
   with refills.policy(dict(autoEnergyRefills=False)):_,r=refills.refill(s,s.account(),1,6,300)
   self.assertEqual(s.calls,[]);self.assertEqual(r['spent'],0)
 def test_cost_mismatch_is_reported_and_never_replayed(self):
  s=Session(wrong=True)
  with refills.policy(dict(autoEnergyRefills=True)):_,r=refills.refill(s,s.account(),1,6,50)
  self.assertEqual(s.calls,['RefreshEnergy']);self.assertEqual(r['spent'],51);self.assertIn('did not match',r['error'])
 def test_nested_settings_inherit_and_restore_without_leaking_to_other_threads(self):
  from concurrent.futures import ThreadPoolExecutor
  with refills.policy(dict(autoEnergyRefills=True,energyRefillMax=150)):
   with refills.policy({}):self.assertEqual(refills.current()['normal'],150)
   with ThreadPoolExecutor(max_workers=1) as pool:self.assertIsNone(pool.submit(refills.current).result())
   with refills.policy(dict(autoEnergyRefills=False)):self.assertFalse(refills.enabled())
   self.assertTrue(refills.enabled());self.assertEqual(refills.current()['normal'],150)
 def test_bad_settings_fail_before_any_account_read(self):
  for payload in (dict(autoEnergyRefills=1),dict(energyRefillMax=True),dict(energyRefillMax=75),dict(cantinaRefillMax=75)):
   with self.subTest(payload=payload),self.assertRaises(ValueError):smart.run(None,payload,lambda _:None)
 def test_alt_budget_and_refill_prices_are_independent_per_account(self):
  payload=dict(crystalLimit=300,autoEnergyRefills=True,energyRefillMax=150,cantinaRefillMax=200)
  rows=[multi_account._per_account_payload('/api/action/smart.run',payload,300,3,i) for i in range(3)]
  self.assertEqual([r['crystalLimit'] for r in rows],[300,300,300])
  self.assertTrue(all(r['energyRefillMax']==150 and r['cantinaRefillMax']==200 for r in rows))
 def test_quests_run_first_then_enabled_farming_uses_remaining_shared_budget(self):
  s=Session();order=[];value=(s.profile,dict(results=[]))
  def quest(*a,**k):
   order.append('quests');self.assertEqual(refills.current()['normal'],50);s.profile['currencies'][0]['quantity']-=100
   return s.profile,dict(results=[],crystalsSpent=100)
  def farm(session,payload,*a,**k):
   order.append('farming');self.assertEqual(payload['crystalLimit'],200);self.assertEqual(refills.current()['cantina'],100)
   s.profile['currencies'][0]['quantity']-=50;return s.profile,dict(results=[],spent=50)
  with ExitStack() as stack:
   stack.enter_context(patch.object(smart.questcombat,'run',return_value=value))
   stack.enter_context(patch.object(questcomplete,'run',side_effect=quest))
   stack.enter_context(patch.object(smart.farming,'run',side_effect=farm))
   stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',return_value=value))
   stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
   _,r=smart.run(s,dict(steps=['quests','farming'],farmNode='target',autoFarming=True,autoResources=False,autoUpgrades=False,prioritizeQuests=False,autoEnergyRefills=True,crystalLimit=300),lambda _:None)
  self.assertEqual(order,['quests','farming']);self.assertEqual(r['crystalsSpent'],150);self.assertIsNone(r['error'])
 def test_farming_with_owned_energy_still_runs_after_quests_when_refills_are_off(self):
  s=Session();order=[];value=(s.profile,dict(results=[]))
  with patch.object(smart.questcombat,'run',return_value=value),patch.object(questcomplete,'run',side_effect=lambda *a,**k:(order.append('quests') or value)),patch.object(smart.farming,'run',side_effect=lambda *a,**k:(order.append('farming') or value)),patch.object(smart.free_rewards,'claim_all_free',return_value=value),patch.object(smart.objectives,'overview',return_value=[]):
   _,r=smart.run(s,dict(steps=['quests','farming'],farmNode='target',autoFarming=True,autoResources=False,prioritizeQuests=True,autoEnergyRefills=False,crystalLimit=0),lambda _:None)
  self.assertEqual(order,['quests','farming']);self.assertIsNone(r['error'])

if __name__=='__main__':unittest.main()
