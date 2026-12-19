from contextlib import closing
import importlib.util,json,sqlite3,sys,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
spec=importlib.util.spec_from_file_location('prepare_private_migration',Path(__file__).resolve().parents[1]/'tools'/'prepare_private_migration.py');prepare=importlib.util.module_from_spec(spec);spec.loader.exec_module(prepare)
class Store:
 def list_accounts(self):return [dict(allyCode='111222333',name='Synthetic',legacy=False)]
 def load(self,code):return dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='synthetic-id',token='synthetic-token')
class PreparationTests(unittest.TestCase):
 def test_windows_os_listener_guard_refuses_open_port_without_network_guessing(self):
  with patch.object(prepare.sys,'platform','win32'),patch.object(prepare,'_windows_tcp_listening',return_value=True):
   with self.assertRaises(ValueError):prepare.require_stopped()
  with patch.object(prepare.sys,'platform','win32'),patch.object(prepare,'_windows_tcp_listening',return_value=False),patch.object(prepare.socket,'create_connection',side_effect=AssertionError('No timeout inference')):prepare.require_stopped()
 def test_busy_refusal_precedes_any_vault_read(self):
  class Forbidden:
   def list_accounts(self):raise AssertionError('No vault read permitted')
  for status in ({'busy':True},{'multiRun':{'running':True}},{'operationProgress':{'running':True}}):
   with self.assertRaises(ValueError):prepare.build_payload(status,Forbidden(),Path('.'))
 def test_backup_and_encrypted_roundtrip_no_user_store(self):
  from cryptography.hazmat.primitives.asymmetric import rsa
  from cryptography.hazmat.primitives import serialization
  from private_migration import open_envelope
  with tempfile.TemporaryDirectory() as temporary:
   root=Path(temporary)
   with closing(sqlite3.connect(root/'telemetry.sqlite3')) as db:db.execute('CREATE TABLE sample(id INTEGER)');db.execute('INSERT INTO sample VALUES(4)');db.commit()
   (root/'quest-history.json').write_text('[]')
   payload=prepare.build_payload({'busy':False,'multiRun':None,'operationProgress':None,'accountBalances':{'accounts':[{'allyCode':'111222333','name':'Synthetic'}]}},Store(),root)
   key=rsa.generate_private_key(public_exponent=65537,key_size=2048);private=root/'key.pem';private.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
   envelope=prepare.seal(payload,key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
   self.assertNotIn('synthetic-token',json.dumps(envelope));self.assertEqual(open_envelope(envelope,private),payload)
   self.assertIn('telemetry.sqlite3',payload['files'])
if __name__=='__main__':unittest.main()
