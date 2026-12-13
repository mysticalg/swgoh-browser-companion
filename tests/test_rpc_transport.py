import sys,unittest,urllib.error,socket
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import protocol
from rpc_diagnostics import failure_context

class TransportTests(unittest.TestCase):
 def session(self):return protocol.Session(dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='secret-auth',token='secret-token'))
 def test_open_error_has_endpoint_phase_and_never_retries(self):
  opener=MagicMock();opener.open.side_effect=urllib.error.URLError(socket.gaierror(11001,'secret-host'))
  with patch.object(protocol.urllib.request,'build_opener',return_value=opener),patch.object(protocol,'log_operation') as log:
   with self.assertRaises(urllib.error.URLError) as caught:self.session().rpc('BattleRpc','BattleFinish',b'secret-payload')
  self.assertEqual(opener.open.call_count,1);value=failure_context(caught.exception);self.assertEqual(value['request'],'BattleRpc.BattleFinish');self.assertEqual(value['transportPhase'],'connect-or-send');self.assertEqual(value['transportKind'],'dns-lookup');self.assertNotIn('secret',str(log.call_args_list))
 def test_read_timeout_closes_response_without_retry(self):
  opener=MagicMock();response=opener.open.return_value;response.read.side_effect=TimeoutError('secret-response')
  with patch.object(protocol.urllib.request,'build_opener',return_value=opener),patch.object(protocol,'log_operation'):
   with self.assertRaises(TimeoutError) as caught:self.session().rpc('BattleRpc','BattleFinish')
  self.assertEqual(opener.open.call_count,1);response.close.assert_called_once();self.assertEqual(failure_context(caught.exception)['transportPhase'],'response-read')
if __name__=='__main__':unittest.main()
