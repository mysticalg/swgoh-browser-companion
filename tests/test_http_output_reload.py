"""Only a synthetic HTTP owner is upgraded; no real helper, session or RPC."""
import io,json,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'helper'))
import helper_reload


class HttpOutputReloadTests(unittest.TestCase):
 def owner(self):
  class Handler:
   def __init__(self):self.wfile=io.BytesIO();self.headers=[];self.close_connection=False
   def send_response(self,code):self.status=code
   def send_header(self,name,value):self.headers.append((name,value))
   def end_headers(self):pass
   def reply(self,*args):raise AssertionError('The old output must be upgraded')
  session=object();job={'running':True,'id':'synthetic-account-job'};control=object()
  owner=SimpleNamespace(__file__=str(ROOT/'helper/server.py'),PORT=5185,Handler=Handler,
    reload_features=lambda:None,state={'busy':True,'session':session,'multiRun':job,'runControl':control},
    server=SimpleNamespace(server_address=('127.0.0.1',5185),socket=SimpleNamespace(listen=Mock())))
  return owner,session,job,control

 def test_normal_feature_install_upgrades_only_output_and_preserves_jobs(self):
  owner,session,job,control=self.owner()
  with patch.dict(sys.modules,{'__main__':owner}),patch('runtime_config.port',return_value=5185):
   helper_reload.install();reply=owner.Handler.reply;headers=owner.Handler.end_headers
   helper_reload.install()
  self.assertIs(owner.Handler.reply,reply);self.assertIs(owner.Handler.end_headers,headers)
  self.assertTrue(owner.state['busy']);self.assertIs(owner.state['session'],session)
  self.assertIs(owner.state['multiRun'],job);self.assertTrue(job['running']);self.assertIs(owner.state['runControl'],control)
  owner.server.socket.listen.assert_called_once_with(128)
  handler=owner.Handler();handler.reply({'ok':True})
  self.assertEqual(handler.status,200);self.assertEqual(json.loads(handler.wfile.getvalue()),{'ok':True})

 def test_unrelated_python_entry_point_is_not_reconfigured(self):
  owner,*_=self.owner();owner.__file__=str(ROOT/'tests/fixture.py');previous=owner.Handler.reply
  with patch.dict(sys.modules,{'__main__':owner}):helper_reload.install()
  self.assertIs(owner.Handler.reply,previous);owner.server.socket.listen.assert_not_called()


if __name__=='__main__':unittest.main()
