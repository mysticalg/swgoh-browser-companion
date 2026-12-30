import sys,unittest,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import multi_account as multi
import actions # Initialize registry reloads before patching saved-session fixtures.
import job_control

class MultiAccountTests(unittest.TestCase):
 def test_whole_daily_continuation_waits_for_free_reset_or_energy_without_generic_failure(self):
  class Session:
   def __init__(self,record):pass
   def active(self):return True
   def account(self,**kwargs):return dict(allyCode='111111111')
  for phase in ('coliseum','energy'):
   deferred=dict(reason='Automatic daily retry at the native deadline',phase=phase,finishRemainingDailies=True)
   remaining=[dict(id='daily_spend_600_energy_level_85',description='Spend energy')]
   if phase=='coliseum':remaining.append(dict(id='daily_coliseum_battle_85',description='Finish Coliseum'))
   result=dict(error=None,crystalsSpent=0,completedWithErrors=True,dailyIncomplete=True,
    finalDailyProof=dict(verified=True,remaining=remaining),coliseumDeferred=deferred)
   with patch.object(multi.session_store,'load',return_value={'saved':True}),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',return_value=({},result)):
    batch=multi.run('/api/action/smart.run',{},[dict(allyCode='111111111',name='One')],lambda *_:None)
   row=batch['accounts'][0];self.assertTrue(row['waitingForDailyResume']);self.assertFalse(row['ok']);self.assertFalse(row['completedWithErrors'])
   self.assertEqual(row['waitingForFreeAttempts'],phase=='coliseum');self.assertIsNone(batch['error']);self.assertEqual(batch['failedAccounts'],[])
   self.assertEqual(batch['waitingForDailyEnergyAccounts'],['One'] if phase=='energy' else [])
 def test_confirmed_reset_pause_is_separate_from_failed_or_completed_accounts(self):
  class Session:
   def __init__(self,record):pass
   def active(self):return True
   def account(self,**kwargs):return dict(allyCode='111111111')
  for error in (None,'Genuine earlier failure'):
   result=dict(error=error,crystalsSpent=0,pausedForDailyReset=True,stoppedForDailyReset=True,
    dailyReset=dict(crossed=True,nativePeriodAdvanced=True,finalAccountConfirmed=True),dailyIncomplete=True,
    questSummary=dict(verified=False),finalDailyProof=dict(verified=False,remaining=[]))
   with patch.object(multi.session_store,'load',return_value={'saved':True}),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',return_value=({},result)):
    batch=multi.run('/api/action/smart.run',{},[dict(allyCode='111111111',name='One')],lambda *_:None)
   row=batch['accounts'][0];self.assertFalse(row['ok'])
   self.assertEqual(batch['dailyResetAccounts'],[] if error else ['One'])
   self.assertEqual(batch['failedAccounts'],['One'] if error else [])
   self.assertEqual(batch['completedWithErrors'],bool(error));self.assertEqual(bool(row.get('pausedForDailyReset')),not bool(error))
   if not error:self.assertTrue(row['current'].startswith('Paused at daily reset'));self.assertIsNone(batch['error'])
 def test_verified_remaining_dailies_do_not_hide_actual_activity_failures(self):
  class Session:
   def __init__(self,record):pass
   def active(self):return True
   def account(self,**kwargs):return dict(allyCode='111111111')
  for error in (None,'Actual native request failed'):
   result=dict(error=error,crystalsSpent=0,completedWithErrors=True,dailyIncomplete=True,
     finalDailyProof=dict(verified=True,remaining=[dict(id='daily_coliseum',description='Finish Coliseum')]))
   with patch.object(multi.session_store,'load',return_value={ 'saved':True }),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',return_value=({},result)):
    batch=multi.run('/api/action/smart.run',{},[dict(allyCode='111111111',name='One')],lambda *_:None)
   self.assertFalse(batch['accounts'][0]['ok'])
   self.assertEqual(batch['failedAccounts'],['One'] if error else [])
   self.assertEqual(batch['dailyIncompleteAccounts'],[] if error else ['One'])
   self.assertTrue(batch['error'].startswith('Some accounts' if error else 'Daily objectives remain'))
 def test_queued_free_coliseum_is_waiting_without_a_false_completion_or_generic_error(self):
  class Session:
   def __init__(self,record):pass
   def active(self):return True
   def account(self,**kwargs):return dict(allyCode='111111111')
  for other in (False,True):
   remaining=[dict(id='daily_coliseum_battle_28',description='Finish Coliseum')]
   if other:remaining.append(dict(id='daily_spend_500_energy',description='Spend energy'))
   result=dict(error=None,crystalsSpent=0,completedWithErrors=True,dailyIncomplete=True,finalDailyProof=dict(verified=True,remaining=remaining),coliseumDeferred=dict(reason='Waiting for free Coliseum attempts · automatic retry 19:00 UTC'))
   with patch.object(multi.session_store,'load',return_value={'saved':True}),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',return_value=({},result)):
    batch=multi.run('/api/action/smart.run',{},[dict(allyCode='111111111',name='One')],lambda *_:None)
   row=batch['accounts'][0];self.assertFalse(row['ok']);self.assertIn('waitingForFreeAttempts',row,row);self.assertEqual(row['waitingForFreeAttempts'],not other)
   if not other:
    self.assertIsNone(batch['error']);self.assertEqual(row['current'],result['coliseumDeferred']['reason']);self.assertEqual(batch['waitingForFreeAttemptsAccounts'],['One'])
   else:self.assertTrue(batch['error'].startswith('Daily objectives remain'))
 def test_selected_smart_accounts_do_not_load_or_mutate_excluded_accounts(self):
  accounts=[dict(allyCode='111111111'),dict(allyCode='222222222')]
  class Session:
   def __init__(self,record):self.code=record['allyCode']
   def active(self):return True
   def account(self,**kwargs):return dict(allyCode=self.code)
  def activity(path,payload,session,progress):
   self.assertNotIn('selectedAllyCodes',payload)
   return {},dict(crystalsSpent=0)
  with patch.object(multi.session_store,'load',side_effect=lambda code:dict(allyCode=code)) as load,patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',dict(selectedAllyCodes=['222222222']),accounts,lambda *_:None)
  load.assert_called_once_with('222222222')
  self.assertEqual([row['allyCode'] for row in result['accounts']],['222222222'])
  self.assertEqual(result['parallelLimit'],1)
 def test_invalid_smart_selection_fails_before_loading_accounts(self):
  accounts=[dict(allyCode='111111111')]
  with patch.object(multi.session_store,'load') as load:
   for selected in ([],['999999999'],['111111111','111111111'],'111111111'):
    with self.assertRaises(ValueError):multi.run('/api/action/smart.run',dict(selectedAllyCodes=selected),accounts,lambda *_:None)
  load.assert_not_called()
 def test_saved_session_handshake_precedes_snapshot_and_activity(self):
  calls=[]
  class Session:
   def __init__(self,record):self.ready=False
   def active(self):calls.append('handshake');self.ready=True;return True
   def account(self,compact=True):
    if not self.ready:raise AssertionError('Snapshot before session handshake')
    calls.append('snapshot');return dict(allyCode='123456789')
  def activity(*args):calls.append('activity');return {},dict(crystalsSpent=0)
  with patch.object(multi.session_store,'load',return_value={'saved':True}),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/refresh',{},[dict(allyCode='123456789')],lambda *_:None)
  self.assertIsNone(result['error']);self.assertEqual(calls,['handshake','snapshot','activity'])
 def test_inactive_saved_session_never_sends_snapshot_or_activity(self):
  class Session:
   def __init__(self,record):pass
   def active(self):return False
   def account(self,**kwargs):raise AssertionError('Inactive account read')
  with patch.object(multi.session_store,'load',return_value={'saved':True}),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity') as activity:
   result=multi.run('/api/refresh',{},[dict(allyCode='123456789')],lambda *_:None)
  activity.assert_not_called();self.assertIn('inactive',result['accounts'][0]['error'])
 def test_all_budget_inputs_are_copied_per_account_without_pooling_or_increasing_shop_caps(self):
  payload=dict(crystalLimit=750,upgradeCreditLimit=10000000,shipCreditLimit=2000000,shopLimits={'1':40000,'2':100})
  rows=[multi._per_account_payload('/api/action/smart.run',payload,750,6,i) for i in range(6)]
  self.assertTrue(all(r==payload for r in rows))
  rows[0]['shopLimits']['1']=0
  self.assertEqual(rows[1]['shopLimits']['1'],40000);self.assertEqual(payload['shopLimits']['1'],40000)
 def test_an_account_cannot_borrow_another_accounts_unused_crystal_allowance(self):
  accounts=[dict(allyCode='111111111',name='One'),dict(allyCode='222222222',name='Two')]
  class Session:
   def active(self):return True
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
  def activity(path,payload,session,progress):return {},dict(crystalsSpent=751 if session.record['allyCode']=='111111111' else 0)
  with patch.object(multi.session_store,'load',side_effect=lambda code:dict(allyCode=code)),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',dict(crystalLimit=750),accounts,lambda *_:None)
  self.assertLess(result['crystalsSpent'],result['totalCrystalLimit']);self.assertIsNotNone(result['error'])
  self.assertFalse(result['accounts'][0]['ok']);self.assertIn('own crystal limit',result['accounts'][0]['error'])
 def test_every_saved_account_starts_on_its_own_thread_before_any_activity_finishes(self):
  accounts=[dict(allyCode=f'{i:09d}',name=f'Alt {i}') for i in range(1,7)];entered=threading.Barrier(len(accounts));threads=set();phases=[];guard=threading.Lock()
  class Session:
   def active(self):return True
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
  def activity(path,payload,session,progress):
   with guard:threads.add(threading.get_ident())
   entered.wait(3)
   return {},dict(crystalsSpent=payload['crystalLimit'])
  with patch.object(multi.session_store,'load',side_effect=lambda code:dict(allyCode=code)),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',dict(crystalLimit=300),accounts,lambda code,value:phases.append((code,value.get('current'))))
  self.assertIsNone(result['error'],result);self.assertEqual(len(threads),6);self.assertEqual(result['parallelLimit'],6)
  self.assertEqual(result['crystalsSpent'],1800);self.assertTrue(all(row['ok'] for row in result['accounts']))
  for row in accounts:self.assertIn((row['allyCode'],'Loading saved session'),phases);self.assertIn((row['allyCode'],'Loading account snapshot'),phases)
 def test_each_account_gets_the_full_crystal_budget(self):
  accounts=[dict(allyCode=f'{i:09d}',name=f'Alt {i}') for i in range(1,6)];seen=[]
  class Session:
   def active(self):return True
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
  def activity(path,payload,session,progress):
   seen.append(payload['crystalLimit']);return {},dict(crystalsSpent=payload['crystalLimit'])
  def load(ally_code):return {'endpoint':'https://example.invalid','authid':'x','token':'x','allyCode':ally_code}
  with patch.object(multi.session_store,'load',side_effect=load),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',{'crystalLimit':300},accounts,lambda *_:None)
  self.assertEqual(sorted(seen),[300]*5);self.assertEqual(sum(seen),1500)
  self.assertEqual(result['crystalLimit'],300);self.assertEqual(result['totalCrystalLimit'],1500);self.assertEqual(len(result['accounts']),5)

 def test_no_saved_accounts_and_unsupported_routes_are_rejected(self):
  with self.assertRaises(ValueError):multi.run('/api/action/smart.run',{},[],lambda *_:None)
  with self.assertRaises(ValueError):multi.run('/api/accounts/switch',{},[dict(allyCode='123456789')],lambda *_:None)

 def test_nested_limits_remain_per_account_and_other_shop_currencies_are_preserved(self):
  payload={'shopLimits':{'1':500,'2':101,'17':300}}
  one=multi._per_account_payload('/api/action/smart.run',payload,101,2,0)
  two=multi._per_account_payload('/api/action/smart.run',payload,101,2,1)
  self.assertEqual([one['shopLimits']['2'],two['shopLimits']['2']],[101,101])
  self.assertEqual(one['shopLimits']['1'],500);self.assertEqual(two['shopLimits']['17'],300)

 def test_cancel_stops_every_parallel_account_before_its_next_rpc(self):
  entered=threading.Barrier(7);release=threading.Event();calls=[];stopped=threading.Event()
  class Session:
   def active(self):return True
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
   def rpc(self,service,method):
    calls.append((self.record['allyCode'],method))
    if method=='First':entered.wait(3);release.wait(3)
    return {}
  job_control.install(Session)
  accounts=[dict(allyCode=f'{i:09d}',name=f'Alt {i}') for i in range(1,7)]
  def load(code):return dict(endpoint='https://example.invalid',authid='x',token='x',allyCode=code)
  def activity(path,payload,session,progress):
   session.rpc('TestRpc','First');session.rpc('TestRpc','Second')
   return {},dict(results=[])
  token=job_control.begin()
  def run():
   with job_control.scope(token):
    try:multi.run('/api/action/test',{},accounts,lambda *_:None)
    except job_control.JobCancelled:stopped.set()
  with patch.object(multi.session_store,'load',side_effect=load),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   thread=threading.Thread(target=run);thread.start()
   try:
    entered.wait(3);self.assertTrue(job_control.cancel(token['id']))
   finally:release.set()
   thread.join(4)
  self.assertFalse(thread.is_alive());self.assertTrue(stopped.is_set())
  for row in accounts:self.assertEqual(calls.count((row['allyCode'],'First')),1)
  self.assertFalse(any(method=='Second' for _,method in calls))

if __name__=='__main__':unittest.main()
