import sys,unittest,io,json,threading
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import live_controls as controls,job_control

class LiveControlsTests(unittest.TestCase):
 def setUp(self):controls._rows.clear();controls._processing.clear();controls._reconciliation.clear()
 def test_duplicate_refills_and_request_replays_do_not_spend_twice(self):
  payload=dict(energyType=1,expectedPrice=50)
  first=controls.enqueue('123','energy.refill',payload,'request')
  self.assertEqual(controls.enqueue('123','energy.refill',payload,'again')['id'],first['id'])
  session=type('Session',(),{})();profile=dict(allyCode='123',name='Account')
  with patch('energy_refills.manual_refill',create=True,return_value=(profile,dict(crystalsSpent=50))) as refill:
   controls.boundary(session,profile);controls.boundary(session,profile)
  self.assertEqual(refill.call_count,1);self.assertEqual(session._manual_crystals_spent,50)
  self.assertEqual(controls.enqueue('123','energy.refill',payload,'request')['status'],'finished')
 def test_commands_only_execute_for_the_owning_account(self):
  controls.enqueue('123','refresh')
  session=type('Session',(),{'account':lambda self,compact:dict(allyCode='123',level=42)})()
  self.assertEqual(controls.boundary(session,dict(allyCode='999'))['allyCode'],'999')
  self.assertTrue(controls.pending('123'))
  self.assertEqual(controls.boundary(session,dict(allyCode='123'))['level'],42)
  self.assertFalse(controls.pending('123'))
 def test_changed_price_fails_once_without_poisoning_the_main_run(self):
  controls.enqueue('123','energy.refill',dict(energyType=5,expectedPrice=100))
  profile=dict(allyCode='123');session=type('Session',(),{})()
  with patch('energy_refills.manual_refill',create=True,return_value=(profile,dict(error='Price changed',crystalsSpent=0))):
   self.assertEqual(controls.boundary(session,profile),profile)
  self.assertEqual(controls.public()['commands'][0]['status'],'failed')
 def test_pending_resource_receipts_are_reconciled_before_manual_changes(self):
  controls.enqueue('123','refresh');calls=[];profile=dict(allyCode='123')
  class Batch:
   pending=1;error=None
   def finish(self):calls.append('reconcile');return profile
   def take(self,*args):calls.append('baseline')
  class Session:
   _resource_receipt_batch=Batch()
   def account(self,compact):calls.append('refresh');return profile
  controls.boundary(Session(),profile);self.assertEqual(calls,['reconcile','refresh','baseline'])
 def test_cancelling_parent_cancels_unexecuted_commands(self):
  controls.enqueue('123','refresh');token=job_control.begin()
  with job_control.scope(token):
   job_control.cancel(token['id']);controls.finish_pending()
  self.assertEqual(controls.public()['commands'][0]['status'],'cancelled')
 def test_refresh_failure_retains_redacted_native_cause_and_command_identity(self):
  from protocol import RpcError
  command=controls.enqueue('123','refresh');failure=RpcError(3)
  failure.rpc_service='PlayerRpc';failure.rpc_method='GetInitialData'
  session=SimpleNamespace(account=lambda **kwargs:(_ for _ in ()).throw(failure))
  with self.assertRaises(controls.LiveCommandError) as caught:controls.boundary(session,dict(allyCode='123'))
  diagnostic=controls.public()['commands'][0]['diagnostic']
  self.assertEqual(diagnostic['commandId'],command['id']);self.assertEqual(diagnostic['allyCode'],'123')
  self.assertEqual(diagnostic['commandKind'],'refresh');self.assertEqual(diagnostic['requestPhase'],'account-refresh')
  self.assertEqual(diagnostic['request'],'PlayerRpc.GetInitialData');self.assertEqual(diagnostic['responseCode'],3)
  self.assertFalse(diagnostic['mutationMayHaveOccurred']);self.assertEqual(caught.exception.diagnostic,diagnostic)
  self.assertFalse(controls.pending('123'))
 def test_refresh_transport_failure_copies_no_exception_message_or_auth(self):
  secret='https://user:password@example.invalid/?token=secret'
  session=SimpleNamespace(account=lambda **kwargs:(_ for _ in ()).throw(TimeoutError(secret)))
  controls.enqueue('123','refresh')
  with self.assertRaises(controls.LiveCommandError) as caught:controls.boundary(session,dict(allyCode='123'))
  output=json.dumps(controls.public())+str(caught.exception)
  self.assertNotIn(secret,output);self.assertNotIn('password',output)
  self.assertEqual(controls.public()['commands'][0]['diagnostic']['transportKind'],'timeout')
 def test_import_failure_is_before_any_refill_submission(self):
  import energy_refills
  controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50))
  # Simulate a release missing its required owner-supplied refill implementation.
  original=getattr(energy_refills,'manual_refill',None)
  if original is not None:delattr(energy_refills,'manual_refill')
  try:
   with self.assertRaises(controls.LiveCommandError):controls.boundary(SimpleNamespace(),dict(allyCode='123'))
  finally:
   if original is not None:energy_refills.manual_refill=original
  diagnostic=controls.public()['commands'][0]['diagnostic']
  self.assertEqual(diagnostic['requestPhase'],'refill-import');self.assertEqual(diagnostic['exceptionType'],'ImportError')
  self.assertFalse(diagnostic['mutationMayHaveOccurred'])
 def test_ambiguous_refill_preserves_facts_and_requires_explicit_refresh_without_replay(self):
  profile=dict(allyCode='123');session=SimpleNamespace(account=lambda **kwargs:profile)
  command=controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'original')
  result=dict(costUnconfirmed=True,crystalsSpent=None,energyType=1,refillCost=50,error='secret token=hidden',raw='secret')
  with patch('energy_refills.manual_refill',create=True,return_value=(profile,result)) as refill:
   with self.assertRaises(controls.LiveCommandError):controls.boundary(session,profile)
   controls.boundary(session,profile)
  self.assertEqual(refill.call_count,1)
  saved=controls.public()['commands'][0]
  self.assertEqual(saved['id'],command['id']);self.assertEqual(saved['result']['crystalsSpent'],None)
  self.assertTrue(saved['diagnostic']['reconciliationRequired']);self.assertNotIn('secret',json.dumps(saved))
  self.assertEqual(controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'original')['id'],command['id'])
  with self.assertRaises(ValueError):controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'new')
  # Uncertainty is account scoped; an explicit fresh read permits a new user command.
  controls.enqueue('999','energy.refill',dict(energyType=1,expectedPrice=50),'other')
  controls.enqueue('123','refresh');controls.boundary(session,profile)
  self.assertEqual(controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'new')['status'],'queued')
 def test_idle_reload_preserves_command_dedup_and_refill_uncertainty(self):
  import importlib
  command=controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'reload-request')
  controls._reconciliation['123']={'commandId':command['id']}
  importlib.reload(controls)
  self.assertEqual(controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'reload-request')['id'],command['id'])
  with self.assertRaises(ValueError):controls.enqueue('123','energy.refill',dict(energyType=5,expectedPrice=100),'another')
 def test_cancellation_during_refill_requires_reconciliation_and_never_replays(self):
  controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50))
  with patch('energy_refills.manual_refill',create=True,side_effect=job_control.JobCancelled()):
   with self.assertRaises(job_control.JobCancelled):controls.boundary(SimpleNamespace(),dict(allyCode='123'))
  self.assertEqual(controls.public()['commands'][0]['status'],'cancelled')
  self.assertTrue(controls.public()['commands'][0]['reconciliationRequired'])
  with self.assertRaises(ValueError):controls.enqueue('123','energy.refill',dict(energyType=1,expectedPrice=50),'later')
 def test_bad_or_unbounded_purchase_options_are_rejected(self):
  for payload in ({'energyType':1,'expectedPrice':0},{'energyType':True,'expectedPrice':50},{'energyType':1,'expectedPrice':50,'count':10}):
   with self.assertRaises(ValueError):controls.enqueue('123','energy.refill',payload)
 def test_http_queue_requires_nonce_and_never_starts_parallel_work_during_a_run(self):
  class Handler:
   def allowed(self):return True
   def reply(self,data,code=200):return code,data
   def do_GET(self):return self.reply({'busy':True})
   def do_POST(self):return 'original'
  launched=[];server=SimpleNamespace(PORT=5185,Handler=Handler,NONCE='nonce',lock=threading.Lock(),state={'busy':True},saved_accounts=lambda:[{'allyCode':'123'}],launch_worker=lambda target,args=():launched.append(target))
  with patch.dict(sys.modules,{'__main__':server}):controls.install()
  handler=Handler();handler.path='/api/live-controls';raw=json.dumps(dict(allyCodes=['123'],kind='refresh',requestId='click')).encode()
  handler.headers={'Origin':'http://127.0.0.1:5185','X-Companion-Nonce':'wrong','Content-Length':str(len(raw))};handler.rfile=io.BytesIO(raw)
  self.assertEqual(handler.do_POST()[0],403);self.assertFalse(controls._rows)
  handler.headers['X-Companion-Nonce']='nonce';handler.rfile=io.BytesIO(raw)
  self.assertEqual(handler.do_POST()[0],202);self.assertEqual(launched,[]);self.assertTrue(controls.pending('123'))
  handler.path='/api/status';self.assertTrue(handler.do_GET()[1]['liveControls']['supported'])

if __name__=='__main__':unittest.main()
