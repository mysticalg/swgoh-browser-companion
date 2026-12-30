"""Offline failure/continuation tests. No native sessions, transport or histories."""
import copy,json,socket,sys,unittest,urllib.error
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import smart,questcomplete,multi_account,job_control,smart_task_failures as policy
from protocol import RpcError


def rejection(code=3,service='PlayerRpc',method='GetInitialData'):
 error=RpcError(code);error.rpc_service=service;error.rpc_method=method
 return error


class Session:
 def __init__(self,record=None):
  self.profile=dict(allyCode=(record or {}).get('allyCode','123456789'),serverTime=1,level=85,roster=[],dailies=[],currencies=[dict(type=2,quantity=1000),dict(type=1,quantity=500),dict(type=19,quantity=400)])
  self._initial={};self.calls=[];self.next_failure=None
 def active(self):return True
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method))
  failure=self.next_failure;self.next_failure=None
  if failure:raise failure
  return {}
 def account(self,compact=False):
  self.rpc('PlayerRpc','GetInitialData');return copy.deepcopy(self.profile)


class FailureTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('Offline tests must never use transport')))
  self.stack.enter_context(patch('private_run_log.append'))
  self.log=self.stack.enter_context(patch.object(smart.operation_log,'emit'))
  self.quest_log=self.stack.enter_context(patch.object(questcomplete,'emit'))
  self.s=Session();self.frames=[]
 def good(self,*args,**kwargs):return copy.deepcopy(self.s.profile),dict(results=[])
 def bad_read(self,*args,**kwargs):
  self.s.next_failure=rejection();return self.s.account(),dict(results=[])
 def run_smart(self,**options):
  return smart.run(self.s,dict(autoResources=False,**options),self.frames.append)[1]
 def quests(self):
  for module,name in ((questcomplete.objectives,'run'),(questcomplete.questmissions,'clear_required'),(questcomplete.questmissions,'run'),(questcomplete.questcombat,'run')):
   self.stack.enter_context(patch.object(module,name,side_effect=self.good))
  self.stack.enter_context(patch.object(questcomplete.questdonations,'plans',return_value=[]))
  self.stack.enter_context(patch.object(questcomplete.objectives,'overview',return_value=[]))
  self.stack.enter_context(patch.object(questcomplete.questcombat,'conditions',return_value=[]))
  # Nested quest Smart modes are independent offline constituents as well.
  for module,name in ((smart.events,'run_events'),(smart.arena,'run'),(smart.coliseum,'run'),(smart.era_arena,'run')):
   self.stack.enter_context(patch.object(module,name,side_effect=self.good))
 def run_quests(self,**options):
  return questcomplete.run(self.s,dict(autoResources=False,autoUpgrades=False,**options),self.frames.append)[1]

 def test_read_code3_logs_reports_and_continues_later_independent_step(self):
  with patch.object(smart.events,'run_events',side_effect=self.bad_read) as failed,patch.object(smart.era_arena,'run',side_effect=self.good) as later:
   result=self.run_smart(steps=['events','eraArena'])
  failed.assert_called_once();later.assert_called_once();self.assertIsNone(result['error'])
  self.assertTrue(result['completedWithErrors']);self.assertTrue(result['warnings'])
  row=result['stageFailures'][0]
  self.assertEqual((row['request'],row['responseCode'],row['failurePolicy']),('PlayerRpc.GetInitialData',3,'continue-independent'))
  self.assertFalse(row['spendingUncertain']);self.assertTrue(any('response code 3' in str(call) for call in self.log.call_args_list))
  self.assertEqual(result['results'][0]['status'],'failed');self.assertEqual(result['results'][1]['status'],'finished')
  self.assertTrue(self.frames[-1]['completedWithErrors'])
  self.assertNotIn('_smart_task_failure_run',vars(self.s));self.assertNotIn('rpc',vars(self.s))

 def test_registry_outer_boundary_does_not_read_after_ambiguous_mutation(self):
  @policy.registry_planning
  def action(action_id,session,payload,progress):return smart.run(session,payload,progress)
  def uncertain(session,*args,**kwargs):
   session.rpc('StoreRpc','RefreshEnergy');session.next_failure=rejection();return session.account(),{}
  with patch.object(smart.events,'run_events',side_effect=uncertain),patch('account_planning.finish') as finish:
   _,result=action('smart.run',self.s,dict(steps=['events'],autoResources=False),self.frames.append)
  finish.assert_not_called();self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['error'])
  self.assertFalse(hasattr(self.s,'_smart_task_failure_run'))

 def test_smart_gac_stage_dispatches_current_phase_without_participation_losses(self):
  with patch.object(smart.grand_arena,'automatic',side_effect=self.good) as setup:
   result=self.run_smart(steps=['gac'])
  setup.assert_called_once();self.assertEqual(setup.call_args.args[1],{});self.assertIsNone(result['error'])

 def test_territory_and_gac_are_not_stranded_behind_optional_event_work(self):
  order=[]
  def activity(label):
   def run(*args,**kwargs):order.append(label);return self.good(*args,**kwargs)
   return run
  with patch.object(smart.territory,'auto_deploy_tb',side_effect=activity('tb')),patch.object(smart.grand_arena,'automatic',side_effect=activity('gac')),patch.object(smart.events,'run_events',side_effect=activity('events')):
   result=self.run_smart(steps=['events','gac','tb'])
  self.assertEqual(order,['tb','gac','events']);self.assertIsNone(result['error'])

 def test_rpc_error_class_replaced_by_idle_reload_remains_recoverable(self):
  class ReloadedRpcError(RuntimeError):
   def __init__(self):self.code=3;self.rpc_service='PlayerRpc';self.rpc_method='GetInitialData'
  def failure(*args,**kwargs):self.s.next_failure=ReloadedRpcError();return self.s.account(),{}
  with patch.object(policy.protocol,'RpcError',ReloadedRpcError),patch.object(smart.events,'run_events',side_effect=failure),patch.object(smart.era_arena,'run',side_effect=self.good) as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_called_once();self.assertIsNone(result['error']);self.assertTrue(result['stageFailures'][0]['recoverable'])

 def test_registry_final_read_failure_keeps_confirmed_rewards_and_failure_context(self):
  @policy.registry_planning
  def action(action_id,session,payload,progress):return smart.run(session,payload,progress)
  def final(session,profile):session.next_failure=rejection();return session.account()
  with patch.object(smart.events,'run_events',side_effect=self.good),patch('account_planning.finish',side_effect=final):
   _,result=action('smart.run',self.s,dict(steps=['events'],autoResources=False),self.frames.append)
  self.assertTrue(result['completedWithErrors']);self.assertEqual(result['stageFailures'][-1]['responseCode'],3)
  self.assertFalse(hasattr(self.s,'_smart_task_failure_run'))

 def test_read_transport_is_sanitized_and_continues_without_request_retry(self):
  for phase in ('connect-or-send','response-read'):
   self.s=Session()
   error=urllib.error.URLError(socket.gaierror(-2,'https://SECRET/?token=SECRET'))
   error.rpc_service='PlayerRpc';error.rpc_method='GetInitialData';error.rpc_transport_phase=phase;error.token='SECRET'
   def fail(*_a,**_kw):self.s.next_failure=error;return self.s.account()
   with patch.object(smart.events,'run_events',side_effect=fail) as failed,patch.object(smart.era_arena,'run',side_effect=self.good) as later:
    result=self.run_smart(steps=['events','eraArena'])
   failed.assert_called_once();later.assert_called_once()
   self.assertEqual(result['stageFailures'][0]['transportPhase'],phase)
   self.assertEqual(result['stageFailures'][0]['transportKind'],'dns-lookup')
   self.assertNotIn('SECRET',json.dumps(result));self.assertNotIn('SECRET',str(self.log.call_args_list))

 def test_endpoint_metadata_alone_cannot_make_unknown_callback_safe(self):
  with patch.object(smart.events,'run_events',side_effect=rejection()),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertIsNotNone(result['error']);self.assertFalse(result['stageFailures'][0]['recoverable'])
  self.assertTrue(result['reconciliationNeeded'])

 def test_unknown_and_malformed_metadata_never_echo_private_exception_text(self):
  error=RuntimeError('SECRET payload token https://SECRET');error.rpc_service='https://SECRET';error.rpc_method='SECRET?token';error.code=True
  with patch.object(smart.events,'run_events',side_effect=error),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertNotIn('SECRET',json.dumps(result));self.assertNotIn('request',result['stageFailures'][0]);self.assertNotIn('responseCode',result['stageFailures'][0])

 def test_confirmed_rewards_and_remaining_crystal_limit_survive_read_skip(self):
  rewards=[dict(category='Materials',id='mat',name='Material',quantity=4,bonus=0)]
  def claimed(*args):
   self.s.profile['currencies'][0]['quantity']-=20
   return copy.deepcopy(self.s.profile),dict(results=[],crystalsSpent=20,rewards=rewards,rewardReceipts=1)
  with patch.object(smart.modmanage,'run',side_effect=claimed),patch.object(smart.events,'run_events',side_effect=self.bad_read),patch.object(smart.modfarm,'run',side_effect=self.good) as later:
   result=self.run_smart(steps=['manageMods','events','mods'],crystalLimit=100)
  self.assertEqual(later.call_args.args[1]['crystalLimit'],80)
  self.assertEqual((result['crystalsSpent'],result['rewardReceipts'],result['rewards']),(20,1,rewards))

 def test_write_then_reconciliation_read_failure_is_quarantined_with_partial_receipts(self):
  rewards=[dict(category='Materials',id='mat',name='Material',quantity=2,bonus=0)]
  def write(session,payload,progress):
   session.rpc('StoreRpc','RefreshEnergy')
   progress(dict(crystalsSpent=25,rewards=rewards,rewardReceipts=1))
   session.next_failure=rejection();session.account()
  with patch.object(smart.modfarm,'run',side_effect=write) as once,patch.object(smart.datacrons,'run') as later:
   result=self.run_smart(steps=['mods','datacrons'],crystalLimit=50)
  once.assert_called_once();later.assert_not_called()
  self.assertEqual(self.s.calls.count(('StoreRpc','RefreshEnergy')),1)
  self.assertEqual(self.s.calls.count(('PlayerRpc','GetInitialData')),2)
  self.assertEqual((result['crystalsSpent'],result['rewardReceipts'],result['rewards']),(25,1,rewards))
  self.assertTrue(result['spendingUncertain']);self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['blockedTasks'])
  self.assertEqual(result['stageFailures'][0]['request'],'PlayerRpc.GetInitialData')

 def test_ambiguous_battle_write_is_never_replayed_or_reported_success(self):
  error=urllib.error.URLError(TimeoutError('SECRET'));error.rpc_service='BattleRpc';error.rpc_method='BattleFinish';error.rpc_transport_phase='response-read'
  def write(*args,**kwargs):self.s.next_failure=error;self.s.rpc('BattleRpc','BattleFinish')
  with patch.object(smart.events,'run_events',side_effect=write) as failed,patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  failed.assert_called_once();later.assert_not_called();self.assertTrue(result['spendingUncertain'])
  self.assertEqual(self.s.calls.count(('BattleRpc','BattleFinish')),1)
  self.assertFalse(any(r['status']=='finished' for r in result['results']));self.assertNotIn('SECRET',json.dumps(result))

 def test_pending_receipt_batch_prevents_harmless_read_classification(self):
  self.s._resource_receipt_batch=object()
  with patch.object(smart.events,'run_events',side_effect=self.bad_read),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['spendingUncertain'])

 def test_pending_native_burst_is_also_quarantined_without_replay(self):
  self.s._smart_sim_burst_state=SimpleNamespace(needs_reconciliation=True)
  with patch.object(smart.events,'run_events',side_effect=self.bad_read),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['spendingUncertain'])

 def test_fatal_auth_codes_and_http_auth_stop_account_without_later_calls(self):
  failures=[rejection(4),rejection(5)]
  for code in (401,403):
   error=urllib.error.HTTPError('https://SECRET',code,'SECRET',{},None)
   error.rpc_service='PlayerRpc';error.rpc_method='GetInitialData';failures.append(error);self.addCleanup(error.close)
  for error in failures:
   self.s=Session()
   def fail(*args,**kwargs):self.s.next_failure=error;self.s.account()
   with patch.object(smart.events,'run_events',side_effect=fail),patch.object(smart.era_arena,'run') as later:
    result=self.run_smart(steps=['events','eraArena'])
   later.assert_not_called();self.assertTrue(result['accountUnavailable']);self.assertTrue(result['error']);self.assertNotIn('SECRET',json.dumps(result))

 def test_nontransient_read_code_is_not_silently_skipped(self):
  def fail(*args,**kwargs):self.s.next_failure=rejection(9);self.s.account()
  with patch.object(smart.events,'run_events',side_effect=fail),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertTrue(result['error']);self.assertFalse(result['stageFailures'][0]['recoverable'])

 def test_budget_guard_still_stops_after_a_recoverable_read_failure(self):
  with patch.object(smart.events,'run_events',side_effect=self.bad_read),patch.object(smart.modfarm,'run',return_value=(self.s.profile,dict(results=[],crystalsSpent=51))),patch.object(smart.datacrons,'run') as later:
   result=self.run_smart(steps=['events','mods','datacrons'],crystalLimit=50)
  later.assert_not_called();self.assertEqual(result['crystalsSpent'],51);self.assertIn('exceeded',result['error']);self.assertTrue(result['blockedTasks'])

 def test_cancel_is_cooperative_and_never_converted_to_warning(self):
  def cancel(*args,**kwargs):self.s.next_failure=job_control.JobCancelled();self.s.account()
  with patch.object(smart.events,'run_events',side_effect=cancel),patch.object(smart.era_arena,'run') as later,self.assertRaises(job_control.JobCancelled):
   self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertNotIn('_smart_task_failure_run',vars(self.s));self.assertNotIn('rpc',vars(self.s))

 def test_quest_read_failure_is_retained_and_later_tasks_run_without_pass_retry(self):
  self.quests();sequence=iter(range(20))
  with patch.object(questcomplete,'signature',side_effect=lambda *_:next(sequence)),patch.object(questcomplete.questlevels,'run',side_effect=self.bad_read) as failed,patch.object(questcomplete.questmissions,'clear_required',side_effect=self.good) as later:
   result=self.run_quests(maxPasses=3)
  failed.assert_called_once();self.assertEqual(later.call_count,3)
  detail=result['details']['Pass 1: player-level quest requirements']
  self.assertEqual((detail['request'],detail['responseCode']),('PlayerRpc.GetInitialData',3))
  self.assertEqual(len(result['stageFailures']),1);self.assertTrue(result['completedWithErrors']);self.assertIsNone(result['error'])
  self.assertEqual(len([r for r in result['results'] if r['status']=='blocked']),2)
  self.assertTrue(self.quest_log.called)

 def test_failed_quest_is_not_retried_by_another_completion_in_the_same_smart_run(self):
  self.quests()
  @policy.scoped
  def outer(session):
   first=self.run_quests(maxPasses=1);second=self.run_quests(maxPasses=1);return first,second
  with patch.object(questcomplete.questlevels,'run',side_effect=self.bad_read) as failed:
   first,second=outer(self.s)
  failed.assert_called_once();self.assertTrue(first['completedWithErrors']);self.assertTrue(second['completedWithErrors'])
  # A fresh explicitly started run is a new admission boundary.
  with patch.object(questcomplete.questlevels,'run',side_effect=self.bad_read) as next_run:self.run_quests(maxPasses=1)
  next_run.assert_called_once()

 def test_nested_quest_warning_is_not_presented_as_finished_by_smart(self):
  self.quests()
  with patch.object(questcomplete.questlevels,'run',side_effect=self.bad_read):
   result=self.run_smart(steps=['quests','events'],prioritizeQuests=True)
  row=next(r for r in result['results'] if r['activity']=='Quest-first completion')
  self.assertEqual(row['status'],'needs attention');self.assertTrue(result['completedWithErrors']);self.assertIsNone(result['error'])
  self.assertTrue(any(r['activity']=='Eligible events' and r['status']=='finished' for r in result['results']))

 def test_quest_unknown_write_stops_preserves_credit_and_crystal_receipts(self):
  self.quests()
  def write(session,payload,progress):
   session.rpc('CraftingRpc','Craft');progress(dict(crystalsSpent=10,creditsSpent=30,rewardReceipts=1))
   session.next_failure=rejection();session.account()
  with patch.object(questcomplete.questlevels,'run',side_effect=write),patch.object(questcomplete.questmissions,'clear_required') as later:
   result=self.run_quests(crystalLimit=20,creditLimit=40)
  later.assert_not_called();self.assertEqual((result['crystalsSpent'],result['creditsSpent']),(10,30))
  self.assertTrue(result['spendingUncertain']);self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['error'])

 def test_quest_auth_and_cancel_never_run_next_task(self):
  self.quests()
  for failure in (rejection(4),job_control.JobCancelled()):
   def fail(*a,**kw):self.s.next_failure=failure;self.s.account()
   with patch.object(questcomplete.questlevels,'run',side_effect=fail),patch.object(questcomplete.questmissions,'clear_required') as later:
    if isinstance(failure,job_control.JobCancelled):
     with self.assertRaises(job_control.JobCancelled):self.run_quests()
    else:self.assertTrue(self.run_quests()['accountUnavailable'])
   later.assert_not_called()

 def test_stopped_smart_never_uses_display_finalizer_to_make_more_calls(self):
  with patch.object(smart.events,'run_events',side_effect=RuntimeError('unknown callback')),patch('account_planning.finish',side_effect=AssertionError('Unsafe extra finalizer')) as finish:
   result=self.run_smart(steps=['events'])
  self.assertTrue(result['error']);finish.assert_not_called()

 def test_normal_smart_still_uses_existing_display_finalizer_once(self):
  with patch.object(smart.events,'run_events',side_effect=self.good),patch('account_planning.finish',side_effect=lambda session,profile:profile) as finish:
   result=self.run_smart(steps=['events'])
  finish.assert_called_once();self.assertFalse(result['completedWithErrors'])

 def test_finalizer_read_failure_reports_without_losing_finished_tasks(self):
  def finish(session,profile):session.next_failure=rejection();return session.account()
  with patch.object(smart.events,'run_events',side_effect=self.good),patch('account_planning.finish',side_effect=finish) as once:
   result=self.run_smart(steps=['events'])
  once.assert_called_once();self.assertIsNone(result['error']);self.assertTrue(result['completedWithErrors'])
  self.assertEqual(result['results'][0]['status'],'finished');self.assertEqual(result['stageFailures'][0]['responseCode'],3)

 def test_finalizer_failure_after_write_keeps_confirmed_receipts_and_quarantine(self):
  def write(session,payload,progress):
   session.rpc('StoreRpc','RefreshEnergy');return self.good()[0],dict(results=[],crystalsSpent=20,rewardReceipts=1)
  def finish(session,profile):session.next_failure=rejection();return session.account()
  with patch.object(smart.modfarm,'run',side_effect=write),patch('account_planning.finish',side_effect=finish) as once:
   result=self.run_smart(steps=['mods'],crystalLimit=50)
  once.assert_called_once();self.assertTrue(result['error']);self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['spendingUncertain'])
  self.assertEqual((result['crystalsSpent'],result['rewardReceipts']),(20,1))
  self.assertEqual(self.s.calls.count(('StoreRpc','RefreshEnergy')),1)

 def test_standalone_quest_finalizer_failure_keeps_its_confirmed_result(self):
  self.quests()
  def finish(session,profile):session.next_failure=rejection();return session.account()
  with patch.object(questcomplete.questlevels,'run',side_effect=self.good),patch.object(questcomplete,'finish_snapshot',side_effect=finish) as once:
   result=self.run_quests(maxPasses=1)
  once.assert_called_once();self.assertTrue(result['completedWithErrors']);self.assertEqual(result['stageFailures'][0]['request'],'PlayerRpc.GetInitialData')

 def test_reported_read_failure_keeps_actual_rpc_context_and_continues(self):
  def caught(*args,**kwargs):
   try:self.bad_read()
   except RpcError:return self.good()[0],dict(results=[],error='Request could not be confirmed; stopped without retrying')
  with patch.object(smart.events,'run_events',side_effect=caught) as once,patch.object(smart.era_arena,'run',side_effect=self.good) as later:
   result=self.run_smart(steps=['events','eraArena'])
  once.assert_called_once();later.assert_called_once();self.assertIsNone(result['error']);self.assertEqual(result['stageFailures'][0]['responseCode'],3)

 def test_caught_auth_failure_still_makes_account_unavailable(self):
  def caught(*args,**kwargs):
   self.s.next_failure=rejection(5)
   try:self.s.account()
   except RpcError:return self.good()[0],dict(results=[],error='Could not load account')
  with patch.object(smart.events,'run_events',side_effect=caught),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertTrue(result['accountUnavailable']);self.assertTrue(result['error'])

 def test_returned_mutation_error_is_quarantined_even_without_special_error_words(self):
  def write(*args,**kwargs):
   self.s.rpc('StoreRpc','BuyItem')
   return self.good()[0],dict(results=[],error='Server rejected this task')
  with patch.object(smart.events,'run_events',side_effect=write),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['spendingUncertain']);self.assertTrue(result['error'])

 def test_unknown_cost_is_not_converted_to_a_confirmed_zero_spend_success(self):
  def unknown(*args,**kwargs):
   self.s.rpc('StoreRpc','RefreshEnergy')
   return self.good()[0],dict(results=[],crystalsSpent=None,costUnconfirmed=True,error='Unknown purchase outcome')
  with patch.object(smart.events,'run_events',side_effect=unknown),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'],crystalLimit=100)
  later.assert_not_called();self.assertTrue(result['spendingUncertain']);self.assertTrue(result['reconciliationNeeded']);self.assertTrue(result['error'])

 def test_known_read_lookups_are_not_invented_as_purchases(self):
  def reads(*args,**kwargs):
   self.s.rpc('BattleRpc','GetEvents');return self.bad_read()
  with patch.object(smart.events,'run_events',side_effect=reads),patch.object(smart.era_arena,'run',side_effect=self.good) as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_called_once();self.assertFalse(result['spendingUncertain']);self.assertIsNone(result['error'])

 def test_unknown_get_named_method_is_not_assumed_read_only(self):
  def unknown(*args,**kwargs):
   self.s.rpc('MysteryRpc','GetSomething');return self.bad_read()
  with patch.object(smart.events,'run_events',side_effect=unknown),patch.object(smart.era_arena,'run') as later:
   result=self.run_smart(steps=['events','eraArena'])
  later.assert_not_called();self.assertTrue(result['spendingUncertain'])

 def test_repeated_free_reward_aliases_do_not_retry_a_failed_initial_read(self):
  self.quests()
  with patch.object(questcomplete,'run',side_effect=self.good),patch.object(smart.free_rewards,'claim_all_free',side_effect=self.bad_read) as once:
   result=self.run_smart(steps=['free','quests'],prioritizeQuests=True)
  once.assert_called_once();self.assertTrue(result['completedWithErrors'])
  self.assertEqual(next(r for r in result['results'] if r['activity']=='Final reward pickup')['status'],'blocked')

 def test_quest_caught_reconciliation_failure_retains_code_phase_and_receipts(self):
  self.quests()
  def caught(session,payload,progress):
   session.rpc('StoreRpc','RefreshEnergy')
   session.next_failure=rejection()
   try:session.account()
   except RpcError:return self.good()[0],dict(results=[],crystalsSpent=15,rewardReceipts=2,error='Batch reconciliation failed')
  with patch.object(questcomplete.questlevels,'run',side_effect=caught),patch.object(questcomplete.questmissions,'clear_required') as later:
   result=self.run_quests(crystalLimit=20)
  later.assert_not_called();row=result['stageFailures'][0]
  self.assertEqual((row['request'],row['responseCode'],row['requestPhase']),('PlayerRpc.GetInitialData',3,'post-mutation-read'))
  self.assertEqual((result['crystalsSpent'],result['rewardReceipts']),(15,2));self.assertTrue(result['spendingUncertain'])
  self.assertEqual(result['details']['Pass 1: player-level quest requirements']['responseCode'],3)

 def test_quest_caught_read_only_unverified_failure_does_not_stop_independent_tasks(self):
  self.quests()
  def caught(*args,**kwargs):
   try:self.bad_read()
   except RpcError:return self.good()[0],dict(results=[dict(status='unverified')],error='Read could not be confirmed; stopped without retrying')
  with patch.object(questcomplete.questlevels,'run',side_effect=caught) as once,patch.object(questcomplete.questmissions,'clear_required',side_effect=self.good) as later:
   result=self.run_quests(maxPasses=1)
  once.assert_called_once();later.assert_called_once();self.assertIsNone(result['error']);self.assertTrue(result['completedWithErrors'])

 def test_cancellation_before_stage_never_invokes_next_callback(self):
  with patch.object(smart.job_control,'checkpoint',side_effect=job_control.JobCancelled()),patch.object(smart.events,'run_events') as never,self.assertRaises(job_control.JobCancelled):
   self.run_smart(steps=['events'])
  never.assert_not_called()

 def test_nested_aggregate_progress_never_double_counts_prior_receipts_or_expenses(self):
  self.quests()
  rewards=[dict(category='Materials',id='mat',name='Material',quantity=7,bonus=0)]
  def claim(*args,**kwargs):return self.good()[0],dict(results=[],crystalsSpent=15,creditsSpent=10,rewards=rewards,rewardReceipts=1)
  with patch.object(questcomplete.objectives,'run',side_effect=claim),patch.object(questcomplete.questlevels,'run',side_effect=self.bad_read),patch.object(questcomplete,'signature',return_value=0),patch.object(smart.free_rewards,'claim_all_free',side_effect=self.good):
   result=self.run_smart(steps=['quests'],crystalLimit=100,upgradeCreditLimit=100)
  # Two actual objective stages, one skipped failing read, no repeated pass.
  nested=result['details']['Quests and achievements']
  self.assertEqual((nested['crystalsSpent'],nested['creditsSpent'],nested['rewardReceipts']),(30,20,2))
  self.assertEqual((result['crystalsSpent'],result['rewardReceipts'],result['rewards'][0]['quantity']),(30,2,14))

 def test_eight_account_group_retains_warning_and_other_accounts_finish(self):
  # The first registry import refreshes multi_account. Load it before patching
  # that module's Session so all eight workers retain the offline fixture.
  import actions
  accounts=[dict(allyCode=str(100000000+i),name='Fixture '+str(i)) for i in range(8)];reports=[]
  def events(session,**kwargs):
   if session.profile['allyCode']==accounts[0]['allyCode']:
    session.next_failure=rejection();session.account()
   return copy.deepcopy(session.profile),dict(results=[])
  def later(session,*args,**kwargs):return copy.deepcopy(session.profile),dict(results=[])
  def activity(path,payload,session,progress):return smart.run(session,payload,progress)
  with patch.object(multi_account,'Session',Session),patch.object(multi_account.session_store,'load',side_effect=lambda key:dict(allyCode=key)),patch.object(multi_account,'_run_activity',side_effect=activity),patch.object(smart.events,'run_events',side_effect=events),patch.object(smart.era_arena,'run',side_effect=later):
   result=multi_account.run('/api/action/smart.run',dict(steps=['events','eraArena'],autoResources=False,crystalLimit=50),accounts,lambda code,value:reports.append((code,value)))
  self.assertEqual(len(result['accounts']),8);self.assertTrue(result['completedWithErrors'])
  bad=result['accounts'][0];self.assertFalse(bad['ok']);self.assertTrue(bad['completedWithErrors']);self.assertIn('Completed with errors',bad['current'])
  self.assertEqual(bad['stageFailures'][0]['responseCode'],3);self.assertTrue(all(r['ok'] for r in result['accounts'][1:]))
  self.assertTrue(all(r['crystalLimit']==50 for r in result['accounts']))
  self.assertTrue(any(value.get('progress',{}).get('completedWithErrors') for code,value in reports if code==accounts[0]['allyCode']))


if __name__=='__main__':unittest.main()
