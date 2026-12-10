import sys,threading,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import job_control as jobs
import operation_progress as progress

class JobControlTests(unittest.TestCase):
 def test_protocol_reload_keeps_cancellation_on_new_and_existing_sessions(self):
  import importlib,protocol
  from unittest.mock import patch
  old_class=protocol.Session
  importlib.reload(protocol)
  classes=(old_class,protocol.Session)
  with patch('urllib.request.build_opener') as opener:
   for session_class in classes:
    token=jobs.begin()
    with jobs.scope(token):
     jobs.cancel(token['id'])
     session=session_class(dict(endpoint='https://sw-live.cgswprod.com',authid='test',token='test'))
     with self.assertRaises(jobs.JobCancelled):session.rpc('PlayerRpc','GetInitialData')
   opener.assert_not_called()

 def test_native_rpc_cancel_during_reply_prevents_success(self):
  import protocol
  from unittest.mock import patch,Mock
  token=jobs.begin()
  def read(*args):
   jobs.cancel(token['id'])
   return protocol.field(5,1)+protocol.field(4,b'')
  reply=Mock();reply.read.side_effect=read
  with jobs.scope(token),patch('urllib.request.build_opener') as opener:
   opener.return_value.open.return_value=reply
   session=protocol.Session(dict(endpoint='https://sw-live.cgswprod.com',authid='test',token='test'))
   with self.assertRaises(jobs.JobCancelled):session.rpc('PlayerRpc','GetInitialData')
   self.assertEqual(opener.return_value.open.call_count,1)

 def test_cancel_waits_for_inflight_request_and_prevents_next_request(self):
  entered=threading.Event();release=threading.Event();calls=[];stopped=[];accepted=[]
  class Session:
   def rpc(self,service,method):
    calls.append(method);entered.set();release.wait(2);return 'confirmed response'
  jobs.install(Session);jobs.install(Session)
  token=jobs.begin()
  def work():
   with jobs.scope(token):
    try:
     session=Session()
     accepted.append(session.rpc('TestRpc','First'))
     session.rpc('TestRpc','Second')
    except jobs.JobCancelled:stopped.append(True)
  thread=threading.Thread(target=work);thread.start()
  try:
   self.assertTrue(entered.wait(2));self.assertTrue(jobs.cancel(token['id']))
   self.assertTrue(thread.is_alive());self.assertTrue(jobs.public()['cancelRequested'])
  finally:release.set();thread.join(2)
  self.assertFalse(thread.is_alive());self.assertEqual(calls,['First']);self.assertEqual(stopped,[True]);self.assertEqual(accepted,[])
  self.assertIsNone(jobs.public()['id'])

 def test_late_cancel_does_not_cancel_new_job(self):
  old=jobs.begin()
  with jobs.scope(old):pass
  new=jobs.begin()
  with jobs.scope(new):
   self.assertFalse(jobs.cancel(old['id']));jobs.checkpoint()
   self.assertTrue(jobs.cancel(new['id']))
   with self.assertRaises(jobs.JobCancelled):jobs.checkpoint()
  next_job=jobs.begin()
  with jobs.scope(next_job):jobs.checkpoint()

 def test_cancellation_unwinds_broad_exception_handlers_and_marks_progress_stopped(self):
  token=jobs.begin();continued=[]
  @progress.tracked('Cancellation test')
  def run():
   try:jobs.checkpoint()
   except Exception:continued.append(True)
  with jobs.scope(token):
   jobs.cancel(token['id'])
   with self.assertRaises(jobs.JobCancelled):run()
  self.assertEqual(continued,[])
  frame=progress.snapshot();self.assertFalse(frame['running']);self.assertIn('Cancelled by user',frame['error'])

 def test_cancel_is_broadcast_to_child_threads_without_thread_local_token(self):
  token=jobs.begin();ready=threading.Event();release=threading.Event();stopped=[]
  def child():
   ready.set();release.wait(2)
   try:jobs.checkpoint()
   except jobs.JobCancelled:stopped.append(True)
  with jobs.scope(token):
   thread=threading.Thread(target=child);thread.start()
   self.assertTrue(ready.wait(2));self.assertTrue(jobs.cancel(token['id']))
   release.set();thread.join(2)
  self.assertFalse(thread.is_alive());self.assertEqual(stopped,[True])

if __name__=='__main__':unittest.main()
