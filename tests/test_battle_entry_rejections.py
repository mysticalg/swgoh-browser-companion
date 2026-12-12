import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import battle_entry_rejections as rejected
import coliseum,activities,battles,operation_progress as op
from protocol import RpcError,field

class EntryRejectionTests(unittest.TestCase):
 def setUp(self):
  self.token={'id':'run-a'};self.control=patch.object(rejected.job_control,'current',side_effect=lambda:self.token);self.control.start();self.addCleanup(self.control.stop)
 def test_request_and_account_run_scope_are_not_global_or_permanent(self):
  s=type('Session',(),{})();other=type('Session',(),{})();rejected.remember(s,'Coliseum',b'a',9)
  self.assertIsNotNone(rejected.reason(s,'Coliseum',b'a'));self.assertIsNone(rejected.reason(s,'Coliseum',b'b'));self.assertIsNone(rejected.reason(other,'Coliseum',b'a'))
  self.token={'id':'run-b'};self.assertIsNone(rejected.reason(s,'Coliseum',b'a'));self.assertIsNone(rejected.remember(s,'Coliseum',b'a',40))
 def test_definite_entry_refusal_is_not_an_unconfirmed_finish_and_daily_does_not_retry(self):
  class Session:
   _initial={}
   def __init__(self):self.calls=[];self.reads=0
   def account(self):self.reads+=1;return dict(serverTime=1)
   def rpc(self,service,method,request):self.calls.append(method);raise RpcError(9)
  session=Session()
  with patch.object(coliseum,'needed',return_value=True),patch.object(coliseum,'coliseum_plan',return_value=b'entry'),patch.object(activities,'coliseum_plan',return_value=b'entry'),patch.object(activities,'remaining',return_value=1):
   _,result=coliseum.run(session,{},lambda value:None);self.assertIsNone(result['error']);self.assertEqual(result['results'][0]['status'],'blocked')
   _,daily=activities.run_coliseum_daily(session);self.assertEqual(daily[0]['status'],'blocked');self.assertEqual(session.calls,['BattleStart']);self.assertEqual(session.reads,2)
 def test_finish_rejection_is_still_unconfirmed(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1)
   def rpc(self,service,method,request):
    if method=='BattleStart':return {1:[field(1,'battle')]}
    raise RpcError(9)
  session=Session()
  with patch.object(coliseum,'needed',return_value=True),patch.object(coliseum,'coliseum_plan',return_value=b'entry'):
   _,result=coliseum.run(session,{},lambda value:None)
  self.assertIsNotNone(result['error']);self.assertIsNone(rejected.reason(session,'Coliseum',b'entry'))
 def test_rpc_capture_wrapper_does_not_hide_the_actual_caller(self):
  wrapped={'__name__':'questcombat','probe':op._caller};exec('def _install_battle_start_capture():\n def capture():return probe()\n return capture',wrapped)
  caller={'__name__':'coliseum','wrapped':wrapped['_install_battle_start_capture']()};exec('def run():return wrapped()',caller)
  self.assertEqual(caller['run'](),'coliseum.run')

if __name__=='__main__':unittest.main()
