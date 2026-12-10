import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import verified_quest_battles as battles
import questcomplete
import energy_refills

class VerifiedQuestBattleTests(unittest.TestCase):
 def run_case(self,counter=98,crystals=200,step=2,debit=0,limit=0,fail=False,nested=False,reward=0,receipt=True):
  class Session:
   _initial={}
   claimed=False
   calls=0
   def account(self):return dict(allyCode='123',serverTime=1,currencies=[dict(type=2,quantity=self.crystals)])
  session=Session();session.counter=counter;session.crystals=crystals
  allowances=[]
  class Executor:
   def play_battle(self,quest_id,crystal_limit):
    allowances.append(crystal_limit);session.calls+=1
    session.counter+=step;session.crystals+=reward-debit
    if fail:raise RuntimeError('Desktop connection lost')
    return dict(crystalsSpent=debit) if receipt else None
  def overview(*args,**kwargs):
   q=dict(id=battles.QUESTS[0],current=session.counter,target=100,claimed=session.claimed,description='Thermal Detonators',claimBlocked=None)
   if nested:
    task=dict(q,claimed=session.counter>=100)
    return [dict(q,id='ANNIVERSARY_QUEST_5B',current=int(session.counter>=100),target=1,tasks=[task])]
   return [q]
  def claim(*args,**kwargs):session.claimed=True;return session.account(),dict(results=[])
  with patch.object(battles,'overview',side_effect=overview),patch.object(battles,'claim_objectives',side_effect=claim):
   profile,result=battles.run(session,Executor(),limit,100,lambda _:None,quest_id=battles.QUESTS[0])
  return session,result,allowances

 def test_saved_progress_repeats_then_claims_once(self):
  session,result,allowances=self.run_case(counter=94)
  self.assertTrue(session.claimed);self.assertEqual(session.calls,3)
  self.assertEqual(allowances,[0,0,0]);self.assertIsNone(result['error'])
  self.assertEqual(result['results'][-1]['status'],'claimed')

 def test_unchanged_saved_counter_stops_before_another_battle(self):
  session,result,_=self.run_case(step=0)
  self.assertEqual(session.calls,1);self.assertFalse(session.claimed)
  self.assertIn('no saved quest progress',result['error'])

 def test_native_nested_task_counter_repeats_to_100_and_claims_parent_reward(self):
  session,result,_=self.run_case(counter=94,nested=True)
  self.assertEqual(session.calls,3);self.assertTrue(session.claimed)
  self.assertEqual(result['results'][-1]['status'],'claimed');self.assertIsNone(result['error'])

 def test_completed_task_does_not_skip_the_unclaimed_parent_reward(self):
  session,result,_=self.run_case(counter=100,nested=True)
  self.assertEqual(session.calls,0);self.assertTrue(session.claimed)
  self.assertEqual(result['results'][-1]['status'],'claimed')

 def test_crystal_rewards_cannot_hide_gross_spending_from_next_battle_limit(self):
  session,result,allowances=self.run_case(counter=96,debit=50,reward=60,limit=50)
  self.assertEqual(allowances,[50,0]);self.assertEqual(result['crystalsSpent'],100)
  self.assertIn('remaining crystal limit',result['error']);self.assertFalse(session.claimed)

 def test_missing_gross_receipt_stops_after_reconciliation_without_retry(self):
  session,result,_=self.run_case(counter=94,receipt=False)
  self.assertEqual(session.calls,1);self.assertFalse(result['spendingVerified'])
  self.assertIn('gross-spending receipt',result['error']);self.assertFalse(session.claimed)

 def test_reconciles_failed_action_spending_without_retry(self):
  session,result,_=self.run_case(counter=96,debit=50,limit=50,fail=True)
  self.assertEqual(session.calls,1);self.assertEqual(result['crystalsSpent'],50)
  self.assertEqual(result['error'],'Desktop connection lost');self.assertFalse(session.claimed)

 def test_each_battle_receives_only_the_remaining_allowance(self):
  session,result,allowances=self.run_case(counter=96,debit=50,limit=50)
  self.assertEqual(allowances,[50,0]);self.assertFalse(session.claimed)
  self.assertEqual(result['crystalsSpent'],100)
  self.assertIn('remaining crystal limit',result['error'])

 def test_smart_quest_pass_forwards_remaining_cap_and_stops_on_executor_error(self):
  class Session:
   _initial={}
   official_battle_executor=object()
   crystals=100
   def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=self.crystals)])
  session=Session()
  def pickup(*args,**kwargs):
   session.crystals-=30
   return session.account(),dict(results=[])
  stopped=(dict(serverTime=1,roster=[],currencies=[dict(type=2,quantity=70)]),dict(results=[],crystalsSpent=0,error='No saved progress'))
  with patch.object(questcomplete.objectives,'overview',return_value=[]),patch.object(questcomplete.objectives,'run',side_effect=pickup),patch.object(questcomplete.verified_quest_battles,'run',return_value=stopped) as execute,patch.object(questcomplete.questcombat,'run') as generic:
   _,result=questcomplete.run(session,dict(crystalLimit=50,autoResources=False),lambda _:None)
  self.assertEqual(execute.call_args.args[2],20)
  generic.assert_not_called();self.assertEqual(result['error'],'No saved progress')
 def test_capped_policy_gives_external_executor_no_independent_crystal_allowance(self):
  def preflight(session,profile,*args):return profile,dict(spent=0,error=None,reason=None)
  with energy_refills.policy(dict(autoEnergyRefills=True)),patch.object(energy_refills,'quest_energy',side_effect=preflight):
   session,result,allowances=self.run_case(counter=98,limit=200)
  self.assertEqual(allowances,[0]);self.assertTrue(session.claimed);self.assertEqual(result['crystalsSpent'],0)
 def test_capped_native_refill_spend_counts_before_the_external_battle(self):
  def preflight(session,profile,*args):session.crystals-=50;return session.account(),dict(spent=50,error=None,reason=None)
  with energy_refills.policy(dict(autoEnergyRefills=True)),patch.object(energy_refills,'quest_energy',side_effect=preflight):
   session,result,allowances=self.run_case(counter=98,limit=50)
  self.assertEqual(allowances,[0]);self.assertTrue(session.claimed);self.assertEqual(result['crystalsSpent'],50)

if __name__=='__main__':unittest.main()
