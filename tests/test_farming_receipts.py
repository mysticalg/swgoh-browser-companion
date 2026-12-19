import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import farming,receipt_state
from test_commerce import FarmSession,KEY,fake_nodes

class Session(FarmSession):
 def __init__(self,**options):
  super().__init__();self.profile['energy'][0]['current']=600;self.profile['currencies'].append(dict(type=1,quantity=0));self.profile['level']=85
  self.reads=0;self.options=options;self.gear=0;self._initial[5]=[b'']
 def account(self):
  self.reads+=1;self._initial[5]=[field(10,field(1,'001')+field(2,self.gear))];return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload):
  if method=='RefreshEnergy':return super().rpc(service,method,payload)
  count=first(decode(first(decode(payload),1)),2);super().rpc(service,method,payload)
  if not self.options.get('missingDrop'):self.gear+=count
  self.profile['currencies'][2]['quantity']+=count*10
  self.profile['currencies'][0]['quantity']-=self.options.get('extraCrystal',0)
  if self.options.get('missingReceipt'):return {}
  credit=field(1,field(1,1)+field(2,count*10))+field(13,field(1,'001')+field(2,count))
  debit=field(1,field(1,15)+field(2,count))
  defaults=b''.join(field(k,0) for k in (25,27,28,29))
  return {2:[field(1,credit+defaults)+field(2,debit+defaults)+field(4,'mission')+field(6,2)]}

class FarmingReceiptTests(unittest.TestCase):
 def run_farm(self,s,budget=0,maximum=60):
  with patch.object(farming,'nodes',fake_nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   return farming.run(s,dict(nodeId=KEY,crystalLimit=budget,maxSims=maximum),lambda _:None)
 def test_three_sim_requests_have_one_final_verification(self):
  s=Session();p,r=self.run_farm(s)
  self.assertEqual((r['sims'],s.reads,len(s.calls)),(60,2,3));self.assertIsNone(r['error'])
  self.assertEqual((farming.energy(p,1),farming.balance(p,1),farming.balance(p,15)),(240,600,40))
 def test_small_live_probe_can_bound_energy_without_disabling_final_verification(self):
  s=Session()
  with patch.object(farming,'nodes',fake_nodes),patch.dict(farming.MISSIONS,{KEY:dict(cap='',cooldown='')}):
   _,r=farming.run(s,dict(nodeId=KEY,crystalLimit=0,maxSims=2,batchSize=1),lambda _:None)
  self.assertEqual((r['sims'],len(s.calls),s.reads),(2,2,2));self.assertIsNone(r['error'])
  for invalid in (0,21,True):
   with self.assertRaises(ValueError):farming.run(None,dict(batchSize=invalid),lambda _:None)
 def test_unknown_receipts_keep_the_per_request_fallback(self):
  s=Session(missingReceipt=True);_,r=self.run_farm(s)
  self.assertEqual((r['sims'],s.reads),(60,4));self.assertIsNone(r['error'])
 def test_refill_is_not_bought_until_pending_energy_is_reconciled(self):
  s=Session();s.profile['energy'][0]['current']=120
  _,r=self.run_farm(s,budget=50,maximum=30)
  self.assertEqual((r['sims'],r['refills'],r['spent']),(30,1,50));self.assertIsNone(r['error'])
  self.assertEqual(s.calls,['RedeemGrindTicketsMulti','RefreshEnergy','RedeemGrindTicketsMulti'])
 def test_missing_drop_or_unexpected_crystals_fail_final_verification(self):
  for options in (dict(missingDrop=True),dict(extraCrystal=1)):
   s=Session(**options);_,r=self.run_farm(s)
   self.assertIn('did not match',r['error'])
   if options.get('extraCrystal'):self.assertEqual(r['spent'],3)
 def test_no_ticket_or_crystal_debit_is_assumed_when_receipt_omits_it(self):
  s=Session();p=s.account()
  for response in ({}, {2:[field(1,b'')]}, {2:[field(2,field(1,field(1,2)+field(2,50)))]}):
   self.assertIsNone(receipt_state.sim_resources(p,response,1,6,1))
 def test_native_level_change_forces_fresh_unlock_and_reward_data(self):
  s=Session();p=s.account();response={2:[field(2,field(1,field(1,15)+field(2,1)))],3:[field(3,86)]}
  self.assertIsNone(receipt_state.sim_resources(p,response,1,6,1))
 def test_active_pass_or_other_unknown_mutations_are_not_ignored_as_defaults(self):
  s=Session();p=s.account();response={2:[field(1,field(25,1))+field(2,field(1,field(1,15)+field(2,1)))]}
  self.assertIsNone(receipt_state.sim_resources(p,response,1,6,1))
 def test_objective_batches_share_receipts_and_project_drops_for_next_plan(self):
  from shop import inventory_counts
  s=Session();observed=[]
  @receipt_state.defer_resource_verification
  def resource_loop(session):
   for _ in range(3):
    p,r=self.run_farm(session,maximum=20)
    observed.append(inventory_counts(session._initial)[(10,'001')])
    self.assertTrue(r['pendingVerification'])
   return p,dict(crystalsSpent=0,error=None)
  p,r=resource_loop(s)
  self.assertEqual((s.reads,len(s.calls),observed),(2,3,[20,40,60]));self.assertIsNone(r['error'])
  self.assertIsNone(s._resource_receipt_batch);self.assertEqual(farming.energy(p,1),240)
 def test_cancelled_resource_scope_discards_private_projection_without_a_request(self):
  from job_control import JobCancelled
  s=Session()
  @receipt_state.defer_resource_verification
  def resource_loop(session):
   self.run_farm(session,maximum=20)
   raise JobCancelled('stop')
  with self.assertRaises(JobCancelled):resource_loop(s)
  self.assertEqual((s.reads,len(s.calls)),(1,1));self.assertIsNone(s._resource_receipt_batch)
  from shop import inventory_counts
  self.assertEqual(inventory_counts(s._initial).get((10,'001'),0),0)

if __name__=='__main__':unittest.main()
