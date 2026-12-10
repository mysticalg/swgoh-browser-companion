import subprocess,sys,unittest
from pathlib import Path

HELPER=Path(__file__).resolve().parents[1]/'helper'

class ProtocolReloadTests(unittest.TestCase):
 def test_native_error_remains_catchable_by_previously_imported_activity_modules(self):
  script='''import importlib,protocol,activities
old=protocol.RpcError
importlib.reload(protocol)
assert protocol.RpcError is old and activities.RpcError is old
try:raise protocol.RpcError(40)
except activities.RpcError as failure:assert failure.code==40
'''
  result=subprocess.run([sys.executable,'-c',script],cwd=HELPER,capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)
 def test_linked_session_keeps_compact_reads_and_final_enrichment_after_reload(self):
  script='''import importlib,protocol
session=object.__new__(protocol.Session)
calls=[]
session.account=lambda **kwargs:calls.append(('account',kwargs)) or {'cached':True}
session.enrich_profile=lambda profile:calls.append(('enrich',profile)) or dict(profile,enriched=True)
importlib.reload(protocol)
assert not isinstance(session,protocol.Session), 'Fixture must retain the pre-update class'
profile=protocol.account_snapshot(session)
assert calls==[('account',{'compact':True})], calls
result=protocol.finish_snapshot(session,profile)
assert result['enriched'] and len(calls)==2 and calls[-1][0]=='enrich', calls
'''
  result=subprocess.run([sys.executable,'-c',script],cwd=HELPER,capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)

 def test_plain_session_adapters_keep_their_existing_contract(self):
  script='''import protocol
class Session:
 def account(self):return {'plain':True}
session=Session()
profile=protocol.account_snapshot(session)
assert profile=={'plain':True}
assert protocol.finish_snapshot(session,profile) is profile
'''
  result=subprocess.run([sys.executable,'-c',script],cwd=HELPER,capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)

if __name__=='__main__':unittest.main()
