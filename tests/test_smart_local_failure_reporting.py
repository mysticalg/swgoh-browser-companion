"""Accepted but unsupported replies stop before another claim and keep their cause."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from protocol import field,decode,text
import account_updates,free_rewards,smart,smart_snapshot as local,smart_task_failures as policy


CAUSE='PlayerRpc.ClaimDailyReward: Unsupported inventory segment fields [99]'


class UnsupportedCalendarFixture(NativeFixture):
 def __init__(self):super().__init__();self.calendars=set()
 def initial(self):
  result=super().initial()
  result[20]=[field(9,identity)+field(7,b'')+field(8,int(identity in self.calendars)) for identity in ('first','next')]
  return result
 def rpc(self,service,method,payload=b''):
  if method!='ClaimDailyReward':return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  self.calendars.add(text(decode(payload),2));self.wallet+=10
  # The native server has accepted the first calendar. A future segment is
  # deliberately unsupported even after support for today's live field 38.
  return {1:[field(1,field(1,field(1,2)+field(2,10))+field(99,1))]}


class LocalFailureReportingTests(unittest.TestCase):
 def setUp(self):
  stack=ExitStack();self.addCleanup(stack.close)
  stack.enter_context(patch.object(account_updates,'publish'))
  stack.enter_context(patch.object(account_updates,'operation_scope',return_value='local-failure-reporting-fixture'))
  stack.enter_context(patch('private_run_log.append'))
  stack.enter_context(patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('Offline fixtures must not use transport')))
  stack.enter_context(patch.object(smart.operation_log,'emit'))
  stack.enter_context(patch.object(free_rewards,'emit'))

 def test_free_rewards_retains_accepted_receipt_and_stops_before_next_claim(self):
  session=UnsupportedCalendarFixture()
  profile,result=local.tracked(lambda session:free_rewards.claim_all_free(session),end_only=True)(session)
  self.assertEqual(session.calls,['GetInitialData','ClaimDailyReward','GetInitialData'])
  self.assertEqual(session.calendars,{'first'});self.assertEqual(session.wallet,2010)
  self.assertIn(CAUSE,result['error']);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['claimRequests'],1);self.assertEqual(result['verificationRefreshes'],0)
  self.assertEqual(result['rewardReceipts'],1);self.assertEqual(result['rewards'][0]['quantity'],10)
  row=result['results'][0]
  self.assertEqual(row['status'],'unverified');self.assertEqual(row['request'],'PlayerRpc.ClaimDailyReward')
  self.assertEqual(row['requestPhase'],'reply-processing');self.assertEqual(row['reason'],CAUSE)
  self.assertEqual(profile['currencies'][0]['quantity'],2010)

 def test_smart_reports_original_reply_failure_and_keeps_confirmed_receipt_totals(self):
  session=UnsupportedCalendarFixture()
  _,result=smart.run(session,dict(steps=['dailies'],crystalLimit=0,autoUpgrades=False,autoResources=False,autoFarming=False),lambda _:None)
  self.assertEqual(session.calls,['GetInitialData','ClaimDailyReward','GetInitialData'])
  self.assertIn(CAUSE,result['error']);self.assertNotIn('ClaimChallenge',result['error'])
  failure=result['stageFailures'][0]
  self.assertEqual(failure['reason'],CAUSE);self.assertEqual(failure['request'],'PlayerRpc.ClaimDailyReward')
  self.assertEqual(failure['requestPhase'],'reply-processing');self.assertTrue(failure['reconciliationNeeded'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['rewardReceipts'],1);self.assertEqual(result['rewards'][0]['quantity'],10)

 def test_local_diagnostics_do_not_echo_unknown_native_or_exception_text(self):
  session=NativeFixture();session._smart_snapshot=local.LocalSnapshot(session,end_only=True)
  session._smart_snapshot.stop_reason='PlayerRpc.ClaimDailyReward: SECRET token https://SECRET'
  report=policy.local_snapshot_failure(session)
  self.assertEqual(report['request'],'PlayerRpc.ClaimDailyReward');self.assertNotIn('SECRET',str(report))
  session._smart_snapshot.stop_reason='PlayerRpc.ClaimDailyReward: Unsupported inventory segment fields [38]'
  self.assertEqual(policy.local_snapshot_failure(session)['reason'],session._smart_snapshot.stop_reason)

 def test_later_blocked_request_metadata_does_not_replace_originating_reply(self):
  session=NativeFixture();session._smart_snapshot=local.LocalSnapshot(session,end_only=True)
  session._smart_snapshot.stop_reason=CAUSE
  error=local.LocalStateUnavailable(CAUSE);error.rpc_service='ChallengeRpc';error.rpc_method='ClaimChallenge'
  observer=policy.Run(session)
  with observer.task('daily') as frame:
   frame.update(failure=error,failure_request=('ChallengeRpc','ClaimChallenge'))
   diagnostic=observer.describe('Daily objectives first',error,frame)
  self.assertEqual(diagnostic['reason'],CAUSE);self.assertEqual(diagnostic['request'],'PlayerRpc.ClaimDailyReward')
  self.assertEqual(diagnostic['requestPhase'],'reply-processing')


if __name__=='__main__':unittest.main()
