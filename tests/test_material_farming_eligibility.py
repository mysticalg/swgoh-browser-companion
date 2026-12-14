"""Exhausted material routes must not cause one zero-SIM plan per cleared node."""
import copy,unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import objective_resources as resources

class Session:
 def __init__(self,energy=0,crystals=1000):
  self._initial={};self._smart_snapshot=SimpleNamespace(end_only=True);self.calls=0
  self.profile=dict(allyCode='fixture',serverTime=100,level=85,currencies=[dict(type=2,quantity=crystals)],energy=[dict(type=1,current=energy)],roster=[])
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,*args):self.calls+=1;raise AssertionError('No game mutation or account RPC is allowed')

def node(index=0,blocked=None):return dict(id=f'node-{index:03d}',name=f'Fixture {index}',energyType=1,cost=10,blocked=blocked,economicPriority=0,dependencyDropCoverage=1,refill=dict(price=50,purchases=0))

class MaterialFarmingEligibilityTests(unittest.TestCase):
 def run_stage(self,session,rows,budget,quote,farm=None):
  frames=[]
  with ExitStack() as stack:
   stack.enter_context(patch.object(resources,'needs',return_value={'fixture-material':10}))
   plans=stack.enter_context(patch.object(resources,'farm_targets',return_value=rows))
   stack.enter_context(patch.object(resources,'energy_plan',return_value=[]))
   quotes=stack.enter_context(patch.object(resources.farming,'refill_quote',return_value=quote))
   runner=stack.enter_context(patch.object(resources.farming,'run',side_effect=farm or AssertionError('No farm request should run')))
   stack.enter_context(patch.object(resources,'emit'))
   _,result=resources.farm(session,'fixture-goal',budget,frames.append)
  return result,frames,plans,quotes,runner

 def test_hundreds_of_empty_routes_with_stale_quotes_stop_after_one_plan(self):
  session=Session();rows=[node(i) for i in range(250)]
  result,frames,plans,quotes,runner=self.run_stage(session,rows,500,None)
  self.assertEqual(plans.call_count,1);self.assertEqual(quotes.call_count,1);runner.assert_not_called()
  self.assertEqual(session.calls,0);self.assertEqual(result['sims'],0);self.assertEqual(result['crystalsSpent'],0)
  self.assertIsNone(result['error']);self.assertIn('affordable allowed refill',result['reason'])
  self.assertTrue(any(row['status']=='blocked' for row in result['results']))
  self.assertEqual(frames[-1]['sims'],0);self.assertEqual(frames[-1]['crystalsSpent'],0)

 def test_refill_must_fit_both_remaining_allowance_and_balance(self):
  for budget,balance in ((49,1000),(500,49)):
   with self.subTest(budget=budget,balance=balance):
    session=Session(crystals=balance)
    result,_,plans,_,runner=self.run_stage(session,[node()],budget,dict(price=50,purchases=0))
    runner.assert_not_called();self.assertEqual(plans.call_count,1);self.assertEqual(result['sims'],0)

 def test_affordable_refill_is_eligible_and_progress_accumulates_actual_sims(self):
  session=Session(crystals=50)
  def farm(session,payload,progress,enrich_result=False):
   session.profile['currencies'][0]['quantity']=0
   progress(dict(sims=3,spent=50,results=[]))
   return session.account(),dict(sims=3,spent=50,results=[],error=None)
  result,frames,plans,_,runner=self.run_stage(session,[node()],50,dict(price=50,purchases=0),farm)
  self.assertEqual(runner.call_count,1);self.assertEqual(result['sims'],3);self.assertEqual(result['crystalsSpent'],50)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,0)
  self.assertEqual(frames[-1]['sims'],3);self.assertEqual(frames[-1]['crystalsSpent'],50)

 def test_current_energy_is_eligible_without_refill_and_counts_do_not_reset_per_node(self):
  session=Session(energy=20,crystals=0);calls=[]
  def farm(session,payload,progress,enrich_result=False):
   calls.append(payload['nodeId']);session.profile['energy'][0]['current']-=10
   progress(dict(sims=1,spent=0,results=[]))
   return session.account(),dict(sims=1,spent=0,results=[],error=None)
  result,frames,_,quotes,runner=self.run_stage(session,[node(0),node(1)],0,None,farm)
  self.assertEqual(runner.call_count,2);quotes.assert_not_called()
  self.assertEqual(result['sims'],2);self.assertEqual(result['crystalsSpent'],0)
  reported=[frame['sims'] for frame in frames if 'sims' in frame]
  self.assertEqual(reported,sorted(reported));self.assertEqual(reported[-1],2)

 def test_blocked_route_is_not_attempted_despite_sufficient_energy(self):
  session=Session(energy=100)
  result,_,_,_,runner=self.run_stage(session,[node(blocked='Native daily cap reached')],500,dict(price=50))
  runner.assert_not_called();self.assertEqual(result['sims'],0);self.assertIsNone(result['error'])

if __name__=='__main__':unittest.main()
