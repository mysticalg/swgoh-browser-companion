"""Failed pure lookups preserve Smart's values; uncertain mutations still stop."""
import unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
import actions,protocol,account_updates,smart_snapshot as local,smart_task_failures
from protocol import field,account_snapshot

def failure(kind,service,method):
 error=protocol.RpcError(kind) if type(kind) is int else TimeoutError('Offline lookup timeout')
 error.rpc_service=service;error.rpc_method=method
 return error

class QueryFailureFixture(NativeFixture):
 failing=('BattleRpc','GetEvents')
 response_code=9
 def rpc(self,service,method,payload=b''):
  if (service,method)==self.failing:
   self.calls.append(method);self._last_rpc_updates=[]
   raise failure(self.response_code,service,method)
  return super().rpc(service,method,payload)

class SmartQueryFailureTests(unittest.TestCase):
 def execute(self,session,run):
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='query-failure-fixture'):
   return local.tracked(run,end_only=True)(session)

 def test_failed_pure_lookup_allows_later_supported_action_with_two_snapshots(self):
  for service,method,payload in [('BattleRpc','GetEvents',b''),('SagaRpc','EraArenaMatchmaking',field(1,0))]:
   for response_code in (9,'timeout'):
    with self.subTest(method=method,response_code=response_code):
     session=QueryFailureFixture();session.failing=(service,method);session.response_code=response_code
     def run(session):
      profile=account_snapshot(session);cache=session._account_read_cache
      with self.assertRaises((protocol.RpcError,TimeoutError)):session.rpc(service,method,payload)
      self.assertTrue(session._smart_snapshot.valid)
      self.assertFalse(session._smart_snapshot.write_attempted)
      self.assertIs(session._account_read_cache,cache)
      session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'))
      return account_snapshot(session),dict(error=None)
     _,result=self.execute(session,run)
     self.assertIsNone(result['error'],result)
     self.assertEqual(session.calls,['GetInitialData',method,'ClaimChallenge','GetInitialData'])
     self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
     self.assertEqual(result['snapshotStats']['localUpdates'],1)
     self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_mutation_failure_still_invalidates_and_blocks_next_action(self):
  for service,method,payload in [('StoreRpc','BuyItem',field(1,'fixture-free')+field(2,13)),('SagaRpc','EraArenaMatchmaking',field(1,1))]:
   with self.subTest(method=method):
    session=QueryFailureFixture();session.failing=(service,method)
    def run(session):
     profile=account_snapshot(session)
     with self.assertRaises(protocol.RpcError):session.rpc(service,method,payload)
     self.assertFalse(session._smart_snapshot.valid)
     self.assertTrue(session._smart_snapshot.write_attempted)
     with self.assertRaises(local.LocalStateUnavailable):session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'))
     return profile,dict(error=None)
    _,result=self.execute(session,run)
    self.assertIsNotNone(result['error'])
    self.assertEqual(session.calls,['GetInitialData',method,'GetInitialData'])
    self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)

 def test_query_auth_failure_still_reports_account_unavailable(self):
  session=QueryFailureFixture();session.response_code=4
  def run(session):
   profile=account_snapshot(session);observer=smart_task_failures.Run(session)
   with observer.task('native-events-query') as frame:
    try:observer.rpc(session.rpc,'BattleRpc','GetEvents')
    except protocol.RpcError as error:diagnostic=observer.describe('Events query',error,frame)
   self.assertTrue(session._smart_snapshot.valid)
   self.assertTrue(diagnostic['accountUnavailable'])
   self.assertEqual(diagnostic['failurePolicy'],'account-unavailable')
   self.assertFalse(diagnostic['spendingUncertain'])
   return profile,dict(error=diagnostic['reason'],stageFailures=[diagnostic])
  _,result=self.execute(session,run)
  self.assertIsNotNone(result['error'])
  self.assertEqual(session.calls,['GetInitialData','GetEvents','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)

 def test_successful_query_with_unknown_push_stops_with_exact_snapshot_issue(self):
  class UnsupportedPushQuery(NativeFixture):
   def rpc(self,service,method,payload=b''):
    if method!='GetEvents':return super().rpc(service,method,payload)
    self.calls.append(method);self._last_rpc_updates=[field(2,'FUTUREACCOUNTUPDATE')+field(3,b'')]
    return {}
  session=UnsupportedPushQuery()
  def run(session):
   profile=account_snapshot(session)
   session.rpc('BattleRpc','GetEvents')
   self.assertFalse(session._smart_snapshot.valid)
   with self.assertRaises(local.LocalStateUnavailable):session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'))
   return profile,dict(error=None)
  _,result=self.execute(session,run)
  self.assertEqual(result['snapshotIssue'],'Native lookup update: Unsupported dynamic state update FUTUREACCOUNTUPDATE')
  self.assertIsNotNone(result['error'])
  self.assertEqual(session.calls,['GetInitialData','GetEvents','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['fallbacks'],1)

if __name__=='__main__':unittest.main()
