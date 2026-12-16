"""Attention skips a task; accepted state and the two-snapshot budget survive."""
from contextlib import ExitStack
import unittest
from unittest.mock import patch
from test_coliseum_upgrades import setUpModule
from snapshot_native_fixture import NativeFixture
import account_updates,smart,protocol
from protocol import account_snapshot,field

class Account(NativeFixture):
 def rpc(self,service,method,payload=b''):
  if method!='BuyItem':return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if self.options.get('lost'):raise TimeoutError('fixture reply lost')
  failure=protocol.RpcError(9);failure.rpc_service=service;failure.rpc_method=method;raise failure

class SkipAttention(unittest.TestCase):
 def context(self):
  stack=ExitStack()
  stack.enter_context(patch.object(account_updates,'publish'))
  stack.enter_context(patch.object(account_updates,'publish_projection'))
  stack.enter_context(patch.object(account_updates,'operation_scope',return_value='skip-attention-native'))
  return stack
 def bad(self,session,*args,**kwargs):
  session.rpc('StoreRpc','BuyItem',field(1,'declined-item'))
  raise AssertionError('The declined RPC cannot return success')
 def good(self,session,*args,**kwargs):
  session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'))
  return account_snapshot(session),dict(results=[],error=None)
 def run_smart(self,session,steps):
  return smart.run(session,dict(steps=steps,crystalLimit=0,autoResources=False,autoUpgrades=False,autoFarming=False),lambda _:None)
 def test_declined_request_is_not_replayed_and_later_mutation_executes(self):
  session=Account()
  with self.context(),patch.object(smart.events,'run_events',side_effect=self.bad),patch.object(smart.era_arena,'run',side_effect=self.bad),patch.object(smart.arena,'run',side_effect=self.good):
   profile,result=self.run_smart(session,['events','eraArena','arena'])
  self.assertEqual(session.calls,['GetInitialData','BuyItem','ClaimChallenge','GetInitialData'])
  self.assertTrue(session.claimed);self.assertTrue(result['finishedScan'])
  self.assertEqual(result['taskFailurePolicy'],'skip-task-and-continue')
  self.assertEqual(len(result['stageFailures']),2)
  self.assertTrue(all(row['responseCode']==9 for row in result['stageFailures']))
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['crystalsSpent'],0)
 def test_lost_reply_skips_remaining_mutations_but_finishes_scan_and_final_snapshot(self):
  session=Account();session.options['lost']=True
  with self.context(),patch.object(smart.events,'run_events',side_effect=self.bad),patch.object(smart.era_arena,'run',side_effect=self.good) as later:
   _,result=self.run_smart(session,['events','eraArena'])
  later.assert_not_called()
  self.assertEqual(session.calls,['GetInitialData','BuyItem','GetInitialData'])
  self.assertTrue(result['finishedScan']);self.assertTrue(result['skippedTasks'])
  self.assertTrue(any(row['status']=='skipped' for row in result['results']))
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
 def test_daily_attention_does_not_skip_other_daily_or_optional_tasks(self):
  session=Account();order=[]
  def failed(*args):order.append('attention');raise ValueError('fixture daily unavailable')
  def daily(name):
   def callback(session,*args):order.append(name);return account_snapshot(session),[]
   return callback
  def optional(session,*args):order.append('optional');return account_snapshot(session),dict(results=[],error=None)
  with self.context(),patch.object(smart.free_rewards,'claim_all_free',side_effect=failed),patch.object(smart.activities,'run_resource_dailies',side_effect=daily('resources')),patch.object(smart.activities,'run_challenge_dailies',side_effect=daily('challenges')),patch.object(smart.activities,'run_arena_daily',side_effect=daily('fleet')),patch.object(smart.era_arena,'run',side_effect=optional):
   _,result=self.run_smart(session,['dailies','eraArena'])
  self.assertTrue(all(name in order for name in ('resources','challenges','fleet','optional')),order)
  self.assertTrue(result['finishedScan']);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
