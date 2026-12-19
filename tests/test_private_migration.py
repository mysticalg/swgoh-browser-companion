import base64,json,os,sys,tempfile,unittest,uuid
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import private_migration as migration
from private_session_store import PrivateSessionStore,StoreError

class PrivateMigrationTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.key=rsa.generate_private_key(public_exponent=65537,key_size=2048);self.pem=self.root/'transport.pem'
  self.pem.write_bytes(self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));self.pem.chmod(0o600)
  self.master=self.root/'master.key';self.master.write_bytes(b'K'*32);self.master.chmod(0o600)
  self.data=self.root/'state'
  self.env=patch.dict(os.environ,dict(SWGOH_SERVER_MODE='1',SWGOH_PUBLIC_ORIGIN='https://private.invalid',SWGOH_PRIVATE_DATA_DIR=str(self.data),SWGOH_SESSION_KEY_FILE=str(self.master),SWGOH_MIGRATION_KEY_FILE=str(self.pem),SWGOH_AUTOMATION_ENABLED='0'))
  self.env.start();self.addCleanup(self.env.stop)
 def payload(self):
  return dict(schema=1,migrationId=uuid.uuid4().hex,accounts=[dict(allyCode='111222333',name='Synthetic account',session=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='synthetic-id',token='synthetic-token'))],files={'quest-history.json':base64.b64encode(b'[]').decode(),'cached-accounts.json':base64.b64encode(json.dumps(dict(schema=1,accounts=[dict(allyCode='111222333',name='Synthetic account',syncedAt=1800000000)])).encode()).decode()})
 def seal(self,payload):
  key=b'A'*32;nonce=b'N'*12
  wrap=self.key.public_key().encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
  b64=lambda b:base64.b64encode(b).decode()
  return dict(schema=1,wrappedKey=b64(wrap),nonce=b64(nonce),ciphertext=b64(AESGCM(key).encrypt(nonce,json.dumps(payload).encode(),migration.AAD)))
 def test_authenticated_import_and_reload_only(self):
  old_handle=PrivateSessionStore(self.data/'sessions',self.master)
  payload=self.payload();result=migration.import_envelope(self.seal(payload));self.assertTrue(result['restartRequired']);self.assertFalse(result['automationEnabled'])
  with self.assertRaises(StoreError):old_handle.list_accounts()
  store=PrivateSessionStore(self.data/'sessions',self.master);self.assertEqual(store.load('111222333'),payload['accounts'][0]['session'])
  self.assertNotIn(b'synthetic-token',b''.join(p.read_bytes() for p in self.data.rglob('*') if p.is_file()))
  state={};migration.restore_cached_accounts(state);self.assertEqual(state['accountBalances']['accounts'][0]['name'],'Synthetic account');self.assertNotIn('connected',state)
  with self.assertRaises(ValueError):migration.import_envelope(self.seal(payload))
 def test_modified_cipher_and_busy_never_import(self):
  value=self.seal(self.payload());value['ciphertext']=value['ciphertext'][:-8]+'AAAAAAAA'
  with self.assertRaises(ValueError):migration.import_envelope(value)
  with self.assertRaises(ValueError):migration.import_envelope(self.seal(self.payload()),busy=True)
  self.assertFalse((self.data/'migration-complete.json').exists())
 def test_file_allowlist_and_secret_rejection(self):
  for name,contents in [('../escape',b'{}'),('cached-accounts.json',b'{"schema":1,"accounts":[],"token":"secret"}'),('telemetry.sqlite3',b'not sqlite')]:
   value=self.payload();value['files'][name]=base64.b64encode(contents).decode()
   with self.assertRaises(ValueError):migration.import_envelope(self.seal(value))
   self.assertFalse((self.data/'migration-complete.json').exists())
 def test_automation_and_identity_guards(self):
  with patch.dict(os.environ,SWGOH_AUTOMATION_ENABLED='1'):
   with self.assertRaises(ValueError):migration.import_envelope(self.seal(self.payload()))
  value=self.payload();value['accounts']*=2
  with self.assertRaises(ValueError):migration.import_envelope(self.seal(value))
 def test_public_key_contains_no_private_material(self):
  value=migration.public_key();self.assertIn('BEGIN PUBLIC KEY',value['publicKey']);self.assertNotIn('PRIVATE',value['publicKey']);self.assertEqual(len(value['sha256']),64)

if __name__=='__main__':unittest.main()
