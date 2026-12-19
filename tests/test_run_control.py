import sys,unittest,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from run_control import Control,Cancelled
from protocol import Session,RpcError
from unittest.mock import patch

class ControlTests(unittest.TestCase):
 def test_local_modules_have_correct_mime_despite_windows_associations(self):
  import server
  handler=server.Handler.__new__(server.Handler)
  self.assertEqual(handler.guess_type('assets/app.js'),'text/javascript')
  self.assertEqual(handler.guess_type('assets/style.css'),'text/css')
 def test_cancel_waits_for_inflight_and_blocks_next_nested_mutation(self):
  c=Control('quests.complete');entered=threading.Event();release=threading.Event();done=threading.Event();calls=[]
  def transport(service,method,payload):
   calls.append(method);entered.set();release.wait(2);return {}
  def nested():
   try:
    c.rpc(transport,'BattleRpc','BattleStart',b'')
    c.rpc(transport,'PlayerRpc','GetInitialData',b'') # allow verification
    c.rpc(transport,'BattleRpc','BattleFinish',b'')
   except Exception:self.fail('Cancellation must bypass broad nested Exception handlers')
  def worker():
   try:nested()
   except Cancelled:done.set()
  t=threading.Thread(target=worker);t.start();self.assertTrue(entered.wait(2));c.request_cancel();self.assertFalse(done.is_set());release.set();t.join(2)
  self.assertTrue(done.is_set());self.assertEqual(calls,['BattleStart','GetInitialData']);self.assertEqual(c.completed,1)
 def test_transport_uncertainty_prevents_followup_requests(self):
  c=Control('smart.run')
  with self.assertRaises(TimeoutError):c.rpc(lambda *a:(_ for _ in ()).throw(TimeoutError()),'StoreRpc','BuyItem',b'')
  self.assertTrue(c.uncertain)
  with self.assertRaises(Cancelled):c.rpc(lambda *a:self.fail('must not send'), 'StoreRpc','BuyItem',b'')
 def test_server_rejection_is_not_transport_uncertainty(self):
  c=Control('smart.run')
  with self.assertRaises(RpcError):c.rpc(lambda *a:(_ for _ in ()).throw(RpcError(5)),'StoreRpc','BuyItem',b'')
  self.assertFalse(c.uncertain)
 def test_session_wrapper_applies_to_all_nested_callers(self):
  s=Session(dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test',token='test'));s._run_control=Control('smart.run');s._run_control.request_cancel()
  with patch.object(s,'_rpc') as transport:
   with self.assertRaises(Cancelled):s.rpc('StoreRpc','BuyItem')
   transport.assert_not_called()
 def test_worker_cancellation_keeps_busy_until_account_refresh(self):
  import server,actions
  c=Control('smart.run');entered=threading.Event();release=threading.Event()
  class Fake:
   def account(self):entered.set();release.wait(2);return {'allyCode':'123'}
  s=Fake();old=server.state.copy()
  server.state.update(session=s,runControl=c,busy=True,actionResults={'smart.run':{'running':True,'results':[]}})
  try:
   def execute(*a):c.request_cancel();raise Cancelled()
   with patch.object(actions,'execute',side_effect=execute):
    t=threading.Thread(target=server.action_worker,args=('smart.run',{}));t.start();self.assertTrue(entered.wait(2));self.assertTrue(server.state['busy']);release.set();t.join(2)
   self.assertFalse(server.state['busy']);self.assertEqual(c.status,'stopped');self.assertTrue(server.state['actionResults']['smart.run']['cancelled']);self.assertIsNone(s._run_control)
  finally:server.state.clear();server.state.update(old)
if __name__=='__main__':unittest.main()
