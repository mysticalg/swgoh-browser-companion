import sys,unittest,threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import maintenance_gate as gate

class MaintenanceGateTests(unittest.TestCase):
 def make(self):
  class Handler:
   def allowed(self):return True
   def reply(self,value,code=200):return code,value
   def do_GET(self):return self.reply({'busy':True})
   def do_POST(self):return 'original'
  server=SimpleNamespace(PORT=5185,Handler=Handler,NONCE='test',lock=threading.Lock(),state={'busy':False},server=SimpleNamespace(shutdown=lambda:None))
  self.server=server
  gate.install(server);value=Handler();value.path='/api/accounts/run';value.headers={'Origin':'http://127.0.0.1:5185','X-Companion-Nonce':'test'};return value
 def test_pending_handoff_blocks_new_commands_without_cancelling_worker_or_reload(self):
  with patch.object(gate,'public',return_value={'requested':True}):
   value=self.make();self.assertEqual(value.do_POST()[0],423)
   for path in ['/api/live-controls','/api/accounts/action','/api/connect']:
    value.path=path;self.assertEqual(value.do_POST()[0],423)
   for path in ['/api/cancel','/api/helper/reload']:
    value.path=path;self.assertEqual(value.do_POST(),'original')
   value.path='/api/status';self.assertTrue(value.do_GET()[1]['busy']);self.assertTrue(value.do_GET()[1]['maintenance']['requested'])
 def test_no_flag_preserves_original_and_untrusted_mutation_cannot_use_gate(self):
  value=self.make()
  with patch.object(gate,'public',return_value={'requested':False}):self.assertEqual(value.do_POST(),'original')
  with patch.object(gate,'public',return_value={'requested':True}):
   value.headers['X-Companion-Nonce']='wrong';self.assertEqual(value.do_POST()[0],403)
 def test_only_idle_local_handoff_can_stop_and_never_cancels_jobs(self):
  value=self.make();value.path='/api/helper/handoff-stop'
  with patch.object(gate,'public',return_value={'requested':True}),patch('runtime_config.server_mode',return_value=False),patch.object(gate.threading,'Thread') as start:
   self.server.state['busy']=True;self.assertEqual(value.do_POST()[0],409);start.assert_not_called()
   self.server.state['busy']=False
   with patch('live_controls.public',return_value={'commands':[{'status':'queued'}]}):self.assertEqual(value.do_POST()[0],409);start.assert_not_called()
   with patch('live_controls.public',return_value={'commands':[]}):self.assertEqual(value.do_POST()[0],202);start.return_value.start.assert_called_once()
   self.assertTrue(self.server.state['_handoffStopping'])
 def test_private_host_never_exposes_the_local_stop_endpoint(self):
  value=self.make();value.path='/api/helper/handoff-stop'
  with patch.object(gate,'public',return_value={'requested':True}),patch('runtime_config.server_mode',return_value=True):self.assertEqual(value.do_POST()[0],403)
if __name__=='__main__':unittest.main()
