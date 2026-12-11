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

 def test_war_registration_identity_and_rpc_gate_survive_reload(self):
  root=Path(__file__).resolve().parents[1]
  code=r"""
import sys,importlib
sys.path.insert(0,'helper')
import protocol,war
registered=protocol.ALLOWED_METHODS
error_type=protocol.RpcError
assert {('BattleRpc','ResetWar'),('BattleRpc','ClaimWarChest')}<=registered
importlib.reload(protocol)
assert protocol.ALLOWED_METHODS is registered
assert war.ALLOWED_METHODS is registered
assert protocol.RpcError is error_type
assert {('BattleRpc','ResetWar'),('BattleRpc','ClaimWarChest')}<=protocol.ALLOWED_METHODS
class NoNetwork(Exception):pass
class Opener:
 def open(self,*args,**kwargs):raise NoNetwork()
protocol.urllib.request.build_opener=lambda *args:Opener()
session=protocol.Session(dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test-only',token='test-only'))
for method in ('ResetWar','ClaimWarChest'):
 try:session.rpc('BattleRpc',method)
 except NoNetwork:pass
 else:raise AssertionError('No network stub was reached')
try:session.rpc('UnknownRpc','UnknownMethod')
except ValueError as e:assert 'UnknownRpc.UnknownMethod' in str(e)
else:raise AssertionError('Unregistered method became allowed')
"""
  result=subprocess.run([sys.executable,'-c',code],cwd=root,capture_output=True,text=True,timeout=30)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':unittest.main()
