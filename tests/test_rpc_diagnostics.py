import sys,unittest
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

if __name__=='__main__':unittest.main()
