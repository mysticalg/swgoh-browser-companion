"""Synthetic native periods; no saved account data or game requests."""
import copy,unittest,sys,types,re
from pathlib import Path
from unittest.mock import patch,Mock

# Install the boundary before importing the feature registry: these synthetic
# sessions must never read, save, enumerate or remove real account credentials.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
_store=types.ModuleType('session_store');_store.StoreError=RuntimeError
_store.normalize_ally_code=lambda value:value.replace('-','') if isinstance(value,str) and re.fullmatch(r'[0-9]{9}',value.replace('-','')) else None
for _name in ('load','save','forget','list_accounts','available'):
 setattr(_store,_name,Mock(side_effect=AssertionError('Credential access is forbidden in synthetic reset tests')))
_store_guard=patch.dict(sys.modules,{'session_store':_store});_store_guard.start();unittest.addModuleCleanup(_store_guard.stop)
from snapshot_native_fixture import NativeFixture,NOW
import actions,account_updates,smart_snapshot as local,farming,smart,activities
from protocol import field,decode,first,text,account_snapshot
from smart_reset_periods import NativeDailyPeriod

RESET=NOW+100
NEXT=RESET+86400
CAP=farming.REFILL_CAPS[1]


def challenge(identity,progress=0,claimed=False,expiry=0):
 return field(1,identity)+field(2,progress)+field(3,10)+field(4,int(claimed))+(field(5,expiry) if expiry else b'')


class ResetFixture(NativeFixture):
 def __init__(self):
  super().__init__();self.rollover=False;self.regress=False;self.renew=True;self.permanent=7;self.lose_wallet=False;self.include_reset=True;self.zero_expiry=False
 def initial(self):
  initial=super().initial();reset=NEXT if self.rollover else RESET
  if self.include_reset:initial[22]=[reset]
  expiry=0 if self.zero_expiry else reset if self.renew else RESET
  initial[21]=[challenge('renewable-native-record',0 if self.rollover or self.regress else self.quest,self.claimed and not self.rollover and not self.regress,expiry),challenge('permanent-record',self.permanent)]
  initial[33]=[field(1,CAP)+field(3,self.counts.get(1,0))+field(4,reset)+field(5,1)]
  return initial
 def rpc(self,service,method,payload=b''):
  if method=='GetInitialData' and self.rollover:
   if self.options.get('finalReadFails'):
    self.calls.append(method);raise RuntimeError('Synthetic final read failure')
   self.server_time=RESET+1;self.counts={};self.quest=0;self.claimed=False
   if self.lose_wallet:self.wallet-=1
  return super().rpc(service,method,payload)


class NativeDailyPeriodTests(unittest.TestCase):
 def test_expiry_free_daily_requires_original_catalogue_identity_and_confirmed_account_reset(self):
  before=decode(challenge('known-daily',6,True));after=decode(challenge('known-daily'))
  start={22:[RESET],21:[challenge('known-daily'),challenge('permanent')]}
  with patch.dict(activities.DATA['challenges'],{'known-daily':dict(type=1),'permanent':dict(type=6),'new-daily':dict(type=1)}):
   period=NativeDailyPeriod(start,NOW)
   self.assertTrue(period.renewed_challenge(before,after,{22:[NEXT]},RESET+1))
   for changed,fresh,end in ((after,{22:[RESET]},RESET+1),(after,{22:[NEXT]},RESET-1),
       (decode(challenge('known-daily',expiry=RESET)),{22:[NEXT]},RESET+1),
       ({**after,3:[20]},{22:[NEXT]},RESET+1),({**after,1:[b'known-daily',b'known-daily']},{22:[NEXT]},RESET+1)):
    self.assertFalse(period.renewed_challenge(before,changed,fresh,end))
   for identity in ('permanent','new-daily','unknown'):
    self.assertFalse(period.renewed_challenge(decode(challenge(identity,6,True)),decode(challenge(identity)),{22:[NEXT]},RESET+1))
   duplicate=NativeDailyPeriod({22:[RESET],21:[challenge('known-daily'),challenge('known-daily')]},NOW)
   self.assertFalse(duplicate.renewed_challenge(before,after,{22:[NEXT]},RESET+1))
 def test_only_exact_record_period_renewal_at_crossed_native_boundaries_is_admitted(self):
  period=NativeDailyPeriod({22:[RESET]},NOW)
  before=decode(challenge('any-identity',6,True,RESET));after=decode(challenge('any-identity',0,False,NEXT));fresh={22:[NEXT]}
  self.assertTrue(period.renewed_challenge(before,after,fresh,RESET+1))
  for start,end,record in (({22:[RESET]},RESET-1,after),({22:[RESET]},RESET+1,before),({22:[RESET]},RESET+1,decode(challenge('any-identity',0,False,NEXT+5))),({},RESET+1,after)):
   self.assertFalse(NativeDailyPeriod(start,NOW).renewed_challenge(before,record,fresh,end))
  self.assertFalse(period.renewed_challenge(decode(challenge('permanent',7)),after,fresh,RESET+1))
  self.assertFalse(period.renewed_challenge(before,after,{22:[RESET]},RESET+1))
  millis=NativeDailyPeriod({22:[RESET*1000]},NOW*1000)
  self.assertTrue(millis.renewed_challenge(decode(challenge('x',1,True,RESET*1000)),decode(challenge('x',0,False,NEXT*1000)),{22:[NEXT*1000]},(RESET+1)*1000))

 def test_refill_renewal_requires_confirmed_expiring_new_period(self):
  period=NativeDailyPeriod({22:[RESET]},NOW);before={3:[3],5:[0]};after={3:[0],4:[NEXT],5:[1]}
  self.assertTrue(period.renewed_refill(before,after,{22:[NEXT]},RESET+1))
  for changed in ({**after,5:[0]},{**after,4:[RESET]},{**after,4:[NEXT+5]}):self.assertFalse(period.renewed_refill(before,changed,{22:[NEXT]},RESET+1))
  self.assertFalse(period.renewed_refill(before,after,{22:[NEXT]},RESET-1))


class ResetReconciliationTests(unittest.TestCase):
 def test_daily_and_quest_reporting_preserves_a_confirmed_pause_without_false_failure(self):
  session=ResetFixture()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   held=session._smart_snapshot;held.daily_completion_requested=True;held.quest_completion_requested=True
   held.run_report=dict(error=None,completedWithErrors=False,stageFailures=[])
   session.rollover=True;session.server_time=RESET+1
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
  _,result=run(session)
  self.assertIsNone(result['error']);self.assertFalse(result['completedWithErrors'])
  self.assertTrue(result['pausedForDailyReset']);self.assertTrue(result['dailyIncomplete'])
  self.assertFalse(result['finalDailyProof']['complete']);self.assertFalse(result['finalDailyProof']['verified'])
  self.assertTrue(result['questSummary']['deferred']);self.assertEqual(session.calls,['GetInitialData','GetInitialData'])
 def setUp(self):
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='reset-fixture'),patch.dict(activities.DATA['challenges'],{'renewable-native-record':dict(type=1,nameKey='Synthetic daily',descKey='Synthetic target {0}')})):
   context.start();self.addCleanup(context.stop)
 def tearDown(self):
  for name in ('load','save','forget','list_accounts','available'):getattr(_store,name).assert_not_called()

 def test_expiry_free_daily_rollover_uses_final_native_state_and_does_not_waive_permanent_quests(self):
  for permanent_regresses in (False,True):
   with self.subTest(permanent_regresses=permanent_regresses):
    session=ResetFixture();session.quest=6;session.zero_expiry=True
    @local.tracked(end_only=True)
    def run(session):
     account_snapshot(session);session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
     session.rollover=True
     if permanent_regresses:session.permanent=0
     return session._smart_snapshot.profile,dict(error=None)
    profile,result=run(session)
    self.assertEqual(session.calls,['GetInitialData','ClaimChallenge','GetInitialData'])
    if permanent_regresses:
     self.assertIn('challenge.progress',result['error'])
     self.assertEqual({r['challengeId'] for r in result['reconciliationIssues']},{'permanent-record'})
    else:
     self.assertIsNone(result['error'],result);self.assertTrue(result['dailyReset']['nativePeriodAdvanced'])
     self.assertEqual(profile['dailies'][0]['current'],0);self.assertFalse(profile['dailies'][0]['claimed'])
     self.assertNotIn('reconciliationIssues',result)

 def test_crossed_period_final_snapshot_shows_new_incomplete_dailies_with_two_reads(self):
  session=ResetFixture();session.quest=6
  @local.tracked(end_only=True)
  def run(session):
   profile=account_snapshot(session);session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
   session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   cap=decode(session._initial[33][0]);self.assertEqual(first(cap,4),RESET);self.assertEqual(first(cap,5,1),1)
   session.rollover=True
   return profile,dict(error=None)
  profile,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertTrue(result['dailyReset']['nativePeriodAdvanced'])
  self.assertEqual(result['crystalsSpent'],50);self.assertNotIn('reconciliationIssues',result)
  native={text(decode(raw),1):decode(raw) for raw in session._initial[21]}
  self.assertEqual(first(native['renewable-native-record'],2),0);self.assertFalse(first(native['renewable-native-record'],4));self.assertEqual(profile['dailyResetAt'],NEXT)
  self.assertEqual([(row['current'],row['claimed']) for row in profile['dailies']],[(0,False)])

 def test_native_reset_stops_before_next_dispatch_and_retains_accepted_receipt(self):
  session=ResetFixture();session.quest=6
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
   session.rollover=True;session.server_time=RESET+1
   session.rpc('StoreRpc','RefreshEnergy',field(1,1));self.fail('No action may follow the native boundary')
  profile,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,['GetInitialData','ClaimChallenge','GetInitialData'])
  self.assertTrue(result['dailyReset']['reachedDuringRun']);self.assertEqual(result['snapshotStats']['localUpdates'],1);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertTrue(result['pausedForDailyReset'])
  self.assertEqual(profile['dailyResetAt'],NEXT);self.assertEqual(session.wallet,2000)

 def test_monotonic_planning_clock_stops_before_a_second_action_without_a_new_reply(self):
  session=ResetFixture()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rollover=True;session._smart_snapshot.started-=101
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'));self.fail('Stale plan was dispatched')
  _,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,['GetInitialData','GetInitialData']);self.assertTrue(result['dailyReset']['reachedDuringRun'])

 def test_real_smart_controlled_finish_keeps_completed_stage_and_partial_receipt_reports(self):
  session=ResetFixture();session.quest=6;published=[]
  def publish(report):
   self.assertIs(session._smart_snapshot.run_report,report);published.append(report)
  def free_claim(session):
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
   return account_snapshot(session),dict(error=None,rewardReceipts=1,results=[dict(activity='Claim',status='claimed')])
  def farm(session,payload,progress):
   session.rpc('StoreRpc','RefreshEnergy',field(1,1));progress(dict(rewardReceipts=1,crystalsSpent=50))
   session.rollover=True;session.server_time=RESET+1
   account_snapshot(session);self.fail('No new-day plan may continue')
  with patch.object(smart.free_rewards,'claim_all_free',side_effect=free_claim),patch.object(smart.modfarm,'run',side_effect=farm):
   profile,result=smart.run(session,dict(steps=['free','mods'],galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,shipmentRoutine=False,crystalLimit=50,autoUpgrades=False,autoResources=False,autoFarming=False),publish)
  self.assertIsNone(result['error'],result);self.assertTrue(result['stoppedForDailyReset'])
  self.assertEqual(result['rewardReceipts'],1);self.assertEqual(result['details']['Free rewards and inbox']['rewardReceipts'],1)
  self.assertEqual(result['results'],[dict(activity='Free rewards and inbox',status='finished',reason=None)])
  self.assertEqual(result['dailyReset']['partialConfirmed']['rewardReceipts'],1);self.assertEqual(result['dailyReset']['partialConfirmed']['crystalsSpent'],50)
  self.assertEqual(result['crystalsSpent'],50);self.assertFalse(result['completedWithErrors']);self.assertEqual(result['stageFailures'],[])
  self.assertEqual(session.calls,['GetInitialData','ClaimChallenge','RefreshEnergy','GetInitialData']);self.assertEqual(profile['dailyResetAt'],NEXT)
  checkpoint=published[-1];self.assertTrue(checkpoint['running']);self.assertNotIn('dailyReset',checkpoint)
  result['details']['Free rewards and inbox']['rewardReceipts']=99;result['results'][0]['status']='changed'
  self.assertEqual(checkpoint['details']['Free rewards and inbox']['rewardReceipts'],1);self.assertEqual(checkpoint['results'][0]['status'],'finished')
  # A reset cannot clear an unrelated failure already present in a checkpoint.
  failed=ResetFixture()
  @local.tracked(end_only=True)
  def earlier_failure(session):
   account_snapshot(session);session._smart_snapshot.run_report=dict(error='Earlier task failed',stageFailures=[dict(activity='Earlier task')])
   session.rollover=True;session.server_time=RESET+1
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
  _,failed_result=earlier_failure(failed)
  self.assertEqual(failed_result['error'],'Earlier task failed');self.assertEqual(failed_result['stageFailures'],[dict(activity='Earlier task')]);self.assertEqual(failed.calls,['GetInitialData','GetInitialData'])

 def test_same_period_or_unrenewed_record_regression_still_fails(self):
  for rollover,renew,include_reset in ((False,True,True),(True,False,True),(True,True,False)):
   with self.subTest(rollover=rollover,renew=renew,include_reset=include_reset):
    session=ResetFixture();session.quest=6;session.include_reset=include_reset
    @local.tracked(end_only=True)
    def run(session):
     account_snapshot(session);session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
     session.regress=True;session.rollover=rollover;session.renew=renew
     return session._smart_snapshot.profile,dict(error=None)
    _,result=run(session)
    self.assertIn('challenge.progress',result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)
    self.assertTrue(any(row['domain']=='challenge' for row in result['reconciliationIssues']))

 def test_controlled_finish_does_not_report_a_failed_final_read_as_confirmed(self):
  session=ResetFixture();session.options['finalReadFails']=True
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rollover=True;session.server_time=RESET+1
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
  _,result=run(session)
  self.assertIn('Synthetic final read failure',result['error']);self.assertFalse(result['dailyReset']['finalAccountConfirmed'])
  self.assertIn('could not be confirmed',result['dailyReset']['notice']);self.assertEqual(session.calls,['GetInitialData','GetInitialData'])

 def test_daily_rollover_does_not_hide_currency_or_nonperiod_challenge_loss(self):
  for domain in ('currency','challenge'):
   with self.subTest(domain=domain):
    session=ResetFixture();session.quest=6
    @local.tracked(end_only=True)
    def run(session):
     account_snapshot(session);session.rpc('ChallengeRpc','ClaimChallenge',field(1,'renewable-native-record'))
     session.rollover=True
     if domain=='currency':session.lose_wallet=True
     else:session.permanent=0
     return session._smart_snapshot.profile,dict(error=None)
    _,result=run(session)
    self.assertIsNotNone(result['error']);self.assertTrue(any(row['domain']==domain for row in result['reconciliationIssues']));self.assertEqual(session.calls.count('GetInitialData'),2)


if __name__=='__main__':unittest.main()
