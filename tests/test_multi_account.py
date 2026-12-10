import sys,unittest,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import multi_account as multi
import job_control

class MultiAccountTests(unittest.TestCase):
 def test_every_saved_account_starts_on_its_own_thread_before_any_activity_finishes(self):
  accounts=[dict(allyCode=f'{i:09d}',name=f'Alt {i}') for i in range(1,7)];entered=threading.Barrier(len(accounts));threads=set();phases=[];guard=threading.Lock()
  class Session:
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
  def activity(path,payload,session,progress):
   with guard:threads.add(threading.get_ident())
   entered.wait(3)
   return {},dict(crystalsSpent=payload['crystalLimit'])
  with patch.object(multi.session_store,'load',side_effect=lambda code:dict(allyCode=code)),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',dict(crystalLimit=300),accounts,lambda code,value:phases.append((code,value.get('current'))))
  self.assertIsNone(result['error'],result);self.assertEqual(len(threads),6);self.assertEqual(result['parallelLimit'],6)
  self.assertEqual(result['crystalsSpent'],300);self.assertTrue(all(row['ok'] for row in result['accounts']))
  for row in accounts:self.assertIn((row['allyCode'],'Loading saved session'),phases);self.assertIn((row['allyCode'],'Loading account snapshot'),phases)
 def test_crystal_budget_is_split_across_all_accounts(self):
  accounts=[dict(allyCode=f'{i:09d}',name=f'Alt {i}') for i in range(1,6)];seen=[]
  class Session:
   def __init__(self,record):self.record=record
   def account(self,compact=True):return dict(allyCode=self.record['allyCode'])
  def activity(path,payload,session,progress):
   seen.append(payload['crystalLimit']);return {},dict(crystalsSpent=payload['crystalLimit'])
  def load(ally_code):return {'endpoint':'https://example.invalid','authid':'x','token':'x','allyCode':ally_code}
  with patch.object(multi.session_store,'load',side_effect=load),patch.object(multi,'Session',Session),patch.object(multi,'_run_activity',side_effect=activity):
   result=multi.run('/api/action/smart.run',{'crystalLimit':300},accounts,lambda *_:None)
  self.assertEqual(sorted(seen),[60]*5);self.assertEqual(sum(seen),300)
  self.assertEqual(result['crystalLimit'],300);self.assertEqual(len(result['accounts']),5)

 def test_no_saved_accounts_and_unsupported_routes_are_rejected(self):
  with self.assertRaises(ValueError):multi.run('/api/action/smart.run',{},[],lambda *_:None)
  with self.assertRaises(ValueError):multi.run('/api/accounts/switch',{},[dict(allyCode='123456789')],lambda *_:None)

 def test_nested_crystal_limits_are_divided_but_other_shop_currencies_are_preserved(self):
  payload={'shopLimits':{'1':500,'2':101,'17':300}}
  one=multi._per_account_payload('/api/action/smart.run',payload,101,2,0)
  two=multi._per_account_payload('/api/action/smart.run',payload,101,2,1)
  self.assertEqual([one['shopLimits']['2'],two['shopLimits']['2']],[51,50])
  self.assertEqual(one['shopLimits']['1'],500);self.assertEqual(two['shopLimits']['17'],300)

 def test_cancel_stops_every_parallel_account_before_its_next_rpc(self):
  entered=threading.Barrier(7);release=threading.Event();calls=[];stopped=threading.Event()
  class Session:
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
