"""A no-action combat scan is reusable only while every held input is unchanged."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
import actions,questcomplete as quests,account_updates,smart_snapshot as local,smart_task_failures
from protocol import field,account_snapshot

class Session:
 def __init__(self):
  self._initial={5:[b''],21:[]};self.calls=[]
  self.profile=dict(allyCode='fixture',level=85,serverTime=100,roster=[],currencies=[dict(type=1,quantity=1000)])
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload=b''):self.calls.append((service,method));return {}

class CombatScanReuseTests(unittest.TestCase):
 def invoke(self,session=None,change=None,attempted=False,auto=False,resources=False,native=False,first_result=None,skip_ready=False):
  session=session or Session();scans=[]
  def empty(*a,**k):return account_snapshot(session),dict(results=[],error=None)
  def combat(*a,**k):
   scans.append(quests.combat_signature(session,account_snapshot(session)))
   # Replacing containers with equal values must not defeat value-based reuse.
   session._initial=copy.deepcopy(session._initial)
   result=dict(results=[dict(battleAttempted=attempted)],error=None)
   if len(scans)==1 and first_result:result.update(first_result)
   return account_snapshot(session),result
  def changed(*a,**k):
   if change:change(session)
   return empty()
  with ExitStack() as stack:
   if skip_ready:
    observer=smart_task_failures.Run(session)
    observer.failed['quests:ready combat conditions']=dict(activity='Earlier ready scan',status='failed',reason='Offline prior read failure',failurePolicy='continue-independent',recoverable=True)
    session._smart_task_failure_run=observer
   stack.enter_context(patch.object(quests.objectives,'overview',return_value=[]))
   stack.enter_context(patch.object(quests.objectives,'run',side_effect=empty))
   stack.enter_context(patch.object(quests.questdonations,'plans',return_value=[]))
   stack.enter_context(patch.object(quests.questcombat,'conditions',return_value=[]))
   stack.enter_context(patch.object(quests.questcombat,'run',side_effect=combat))
   stack.enter_context(patch.object(quests.objective_resources,'needs',return_value={}))
   stack.enter_context(patch.object(quests.objectives,'unlock_targets',return_value=set()))
   stack.enter_context(patch.object(quests.unlocks,'unlock_quote',return_value=dict(units=[])))
   stack.enter_context(patch.object(quests.questgear,'ready_investment',return_value=False))
   stack.enter_context(patch.object(quests.queststores,'plans',return_value=[]))
   stack.enter_context(patch.object(quests.modquests,'credit_reserve',return_value=0))
   for module,name in ((quests.questlevels,'run'),(quests.questmissions,'clear_required'),(quests.questmissions,'run'),(quests.smart,'run'),(quests.lightspeed,'run'),(quests.questera,'run'),(quests.questtraining,'run'),(quests.questpromotions,'run'),(quests.questshipments,'run'),(quests.scavenger,'run'),(quests.shop,'buy'),(quests.questskills,'run'),(quests.questgear,'run'),(quests.questmodlevels,'run'),(quests.modquests,'run'),(quests.fleet,'quest_upgrades'),(quests.questcollection,'run')):
    stack.enter_context(patch.object(module,name,side_effect=empty))
   stack.enter_context(patch.object(quests.questpacks,'run',side_effect=changed if resources else empty))
   stack.enter_context(patch.object(quests.upgrades,'run',side_effect=changed if auto else empty))
   stack.enter_context(patch.object(account_updates,'publish'))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='scan-reuse-fixture'))
   def run(owned):return quests.run(owned,dict(maxPasses=1,autoUpgrades=auto,autoResources=resources,autoFarming=False,creditLimit=1000),lambda _:None)
   profile,result=local.tracked(run,end_only=True)(session) if native else run(session)
  return session,result,scans

 def test_no_attempt_and_unchanged_values_use_only_one_scan(self):
  _,result,scans=self.invoke()
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),1)
  self.assertTrue(result['details']['Pass 1: special combat conditions']['skipped'])

 def test_attempted_battle_always_keeps_second_scan(self):
  _,result,scans=self.invoke(attempted=True)
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),2)

 def test_gac_attempt_evidence_keeps_second_scan_without_campaign_attempt_flag(self):
  _,result,scans=self.invoke(first_result=dict(results=[dict(attemptId='fixture-gac-attempt')]))
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),2)

 def test_absent_ready_result_from_prior_failure_is_never_reused(self):
  _,result,scans=self.invoke(skip_ready=True)
  self.assertNotIn('Pass 1: ready combat conditions',result['details'])
  self.assertFalse(result['details']['Pass 1: special combat conditions'].get('skipped'))
  self.assertEqual(len(scans),1)

 def test_first_scan_with_stage_failure_is_not_reused(self):
  diagnostic=dict(activity='Combat input check',status='failed',reason='Offline reported failure',recoverable=True)
  _,result,scans=self.invoke(first_result=dict(stageFailures=[diagnostic]))
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),2)

 def test_any_reward_mutation_invalidates_reuse_even_if_held_values_are_equal(self):
  def reward(session):session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture'))
  session,result,scans=self.invoke(change=reward,resources=True)
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),2)
  self.assertIn(('ChallengeRpc','ClaimChallenge'),session.calls)

 def test_in_place_native_state_change_invalidates_reuse(self):
  def update(session):session._initial[21].append(field(1,'unlocked-quest')+field(2,1))
  _,result,scans=self.invoke(change=update,resources=True)
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),2)

 def test_upgraded_roster_and_new_encounter_evidence_each_invalidate_reuse(self):
  changes=[lambda s:s.profile['roster'].append(dict(definition='new-unit',level=2)),lambda s:setattr(s,'_campaign_enemy_catalogue',{'new-route':{'enemy':['fixture']}})]
  for change in changes:
   with self.subTest(change=change):
    _,result,scans=self.invoke(change=change,auto=True)
    self.assertIsNone(result['error'],result);self.assertEqual(len(scans),2)

 def test_native_no_action_scan_reuse_keeps_two_snapshot_contract(self):
  session,result,scans=self.invoke(session=NativeFixture(),native=True)
  self.assertIsNone(result['error'],result);self.assertEqual(len(scans),1)
  self.assertEqual(session.calls,['GetInitialData','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)

if __name__=='__main__':unittest.main()
