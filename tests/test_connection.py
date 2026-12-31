import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from connection import auth_recovery_message,connect_account
from protocol import RpcError
RECORD=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test-id',token='test-token')
class Store:
 def __init__(self,record):self.record=record;self.saved=None;self.forgot=False
 def load(self):return self.record
 def save(self,record):self.saved=record
 def forget(self):self.forgot=True
class Session:
 def __init__(self,record):self.record=record
 def active(self):return True
 def account(self):return {'name':'Test'}
def no_native():raise AssertionError('Native reader must not be called')
class ConnectionTest(unittest.TestCase):
 def setUp(self):
  import daily_reset_sync
  folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
  isolated=patch.object(daily_reset_sync,'STATE_PATH',Path(folder.name)/'reset.json');isolated.start();self.addCleanup(isolated.stop)
 def test_selects_requested_alt_without_falling_back_to_another_saved_session(self):
  class MultiStore:
   def __init__(self):self.selected=None
   def list_accounts(self):return [dict(allyCode='111111111',name='Alt One'),dict(allyCode='222222222',name='Alt Two')]
   def load(self,ally_code=None):self.selected=ally_code;return RECORD
   def save(self,record,*args):pass
   def forget(self,*args):pass
  store=MultiStore();session,profile=connect_account(account_id='222222222',saved_only=True,store=store,session_factory=Session,reader_factory=no_native)
  self.assertEqual(store.selected,'222222222');self.assertEqual(profile['name'],'Test')
 def test_auth_rejection_explains_refresh_and_relink(self):
  error=RpcError(5)
  self.assertEqual(error.code,5)
  self.assertIn('rejected session authentication (code 5)',auth_recovery_message(error))
  self.assertIn('Link running game',auth_recovery_message(error))
  self.assertIsNone(auth_recovery_message(RpcError(9)))
 def test_saved_session_connects_without_native_access(self):
  store=Store(RECORD);session,profile=connect_account(store=store,session_factory=Session,reader_factory=no_native)
  self.assertEqual(profile['connection'],'saved-game-session');self.assertFalse(profile['requiresExe']);self.assertIsNone(store.saved)
 def test_saved_only_rejects_missing_session_without_native_access(self):
  with self.assertRaises(RuntimeError):connect_account(saved_only=True,store=Store(None),session_factory=Session,reader_factory=no_native)
 def test_expired_session_keeps_the_saved_slot_and_requires_relink(self):
  class Expired(Session):
   def active(self):return False
  store=Store(RECORD)
  with self.assertRaises(RuntimeError):connect_account(saved_only=True,store=store,session_factory=Expired,reader_factory=no_native)
  self.assertFalse(store.forgot);self.assertIs(store.record,RECORD)
 def test_auth_rejections_keep_the_named_saved_slot(self):
  class NamedStore:
   def __init__(self):self.rows={'227215368':RECORD};self.deleted=[]
   def load(self,code):return self.rows.get(code)
   def forget(self,code):self.deleted.append(code);self.rows.pop(code,None)
  for code in (4,5):
   class Rejected(Session):
    def active(self):raise RpcError(code)
   store=NamedStore()
   with self.subTest(code=code),self.assertRaisesRegex(RuntimeError,'Link this account again'):
    connect_account(account_id='227215368',saved_only=True,store=store,session_factory=Rejected,reader_factory=no_native)
   self.assertEqual(store.rows,{'227215368':RECORD});self.assertEqual(store.deleted,[])
 def test_profile_auth_expiry_keeps_slot_and_successful_legacy_migration_still_forgets_legacy(self):
  class NamedStore:
   def __init__(self):self.rows={'legacy':RECORD};self.deleted=[]
   def load(self,code):return self.rows.get(code)
   def save(self,record,code,name):self.rows[code]=record
   def forget(self,code):self.deleted.append(code);self.rows.pop(code,None)
  class ExpiredProfile(Session):
   def account(self):raise RpcError(4)
  store=NamedStore()
  with self.assertRaises(RuntimeError):connect_account(account_id='legacy',saved_only=True,store=store,session_factory=ExpiredProfile,reader_factory=no_native)
  self.assertEqual(store.deleted,[]);self.assertEqual(store.rows,{'legacy':RECORD})
  class Legacy(Session):
   def account(self):return dict(name='Shahnit',allyCode='227215368')
  _,profile=connect_account(account_id='legacy',saved_only=True,store=store,session_factory=Legacy,reader_factory=no_native)
  self.assertEqual(store.deleted,['legacy']);self.assertEqual(store.rows,{'227215368':RECORD});self.assertTrue(profile['sessionSaved'])
 def test_network_failure_preserves_cache_and_does_not_reveal_secrets(self):
  class Offline(Session):
   def active(self):raise OSError('private-token-in-error')
  store=Store(RECORD)
  with self.assertRaises(RuntimeError) as raised:connect_account(store=store,session_factory=Offline,reader_factory=no_native)
  self.assertNotIn('private-token',str(raised.exception));self.assertFalse(store.forgot)
 def test_native_link_is_saved_after_account_validation(self):
  class Reader:
   def sessions(self):return [RECORD],0
   def close(self):pass
  store=Store(None);_,profile=connect_account(store=store,session_factory=Session,reader_factory=Reader)
  self.assertEqual(store.saved,RECORD);self.assertTrue(profile['sessionSaved'])
if __name__=='__main__':unittest.main()
