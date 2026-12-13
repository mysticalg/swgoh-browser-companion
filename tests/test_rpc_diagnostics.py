import sys,unittest,socket,ssl,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from rpc_diagnostics import failure_context

class DiagnosticsTests(unittest.TestCase):
 def test_rejection_retains_exact_code_and_endpoint_only(self):
  error=RuntimeError('private payload');error.code=40;error.rpc_service='BattleRpc';error.rpc_method='RedeemGrindTicketsMulti';error.token='secret'
  self.assertEqual(failure_context(error),dict(request='BattleRpc.RedeemGrindTicketsMulti',responseCode=40))
 def test_unknown_and_malformed_context_is_not_invented(self):
  error=RuntimeError();self.assertEqual(failure_context(error),{})
  error.code=True;error.rpc_service='https://private';error.rpc_method='token=secret'
  self.assertEqual(failure_context(error),{})
 def test_url_errors_retain_classification_and_phase_without_private_reason(self):
  for reason,kind in ((socket.gaierror(11001,'private-token-url'),'dns-lookup'),(TimeoutError('secret body'),'timeout'),(ssl.SSLCertVerificationError('secret certificate'),'tls-certificate'),('https://private/?token=secret','url-open-error')):
   error=urllib.error.URLError(reason);error.rpc_service='BattleRpc';error.rpc_method='BattleFinish';error.rpc_transport_phase='connect-or-send'
   value=failure_context(error);self.assertEqual(value['transportKind'],kind);self.assertEqual(value['request'],'BattleRpc.BattleFinish');self.assertEqual(value['transportPhase'],'connect-or-send');self.assertNotIn('secret',str(value));self.assertNotIn('private',str(value))
 def test_http_status_is_not_a_game_response_code(self):
  error=urllib.error.HTTPError('https://private/?token=secret',503,'secret',{},None)
  value=failure_context(error);self.assertEqual(value['httpStatus'],503);self.assertNotIn('responseCode',value);self.assertNotIn('secret',str(value))
  error.close()

if __name__=='__main__':unittest.main()
