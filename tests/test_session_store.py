import sys,unittest,ctypes as C,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
# Patch the module that owns the functions' globals. The platform facade's
# re-exported API name is not used by save/load and must never be mocked here.
import session_store_windows as store
class VaultTest(unittest.TestCase):
 def test_unapproved_endpoint_is_not_stored(self):
  with self.assertRaises(store.StoreError):store.validate(dict(endpoint='https://untrusted.invalid/rpc',authid='id',token='secret'))
 def test_credential_write_uses_current_user_vault_and_clears_buffer(self):
  class API:
   def CredWriteW(self,pointer,flags):
    credential=pointer._obj;self.credential=credential;self.target=credential.TargetName;self.persist=credential.Persist;self.blob=credential.CredentialBlob;self.size=credential.CredentialBlobSize;self.saved=json.loads(C.string_at(self.blob,self.size));return True
  api=API();record=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test-id',token='test-secret')
  with patch.object(store,'API',api):store.save(record)
  self.assertEqual(api.target,store.TARGET);self.assertEqual(api.persist,2);self.assertEqual(api.saved['session'],record)
  self.assertEqual(C.string_at(api.blob,api.size),b'\0'*api.size)
 def test_alt_session_uses_its_own_ally_code_target_and_display_name(self):
  class API:
   def CredWriteW(self,pointer,flags):self.credential=pointer._obj;return True
  api=API();record=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test-id',token='test-secret')
  with patch.object(store,'API',api):store.save(record,'123-456-789','Alt One')
  self.assertEqual(api.credential.TargetName,store.ACCOUNT_PREFIX+'123456789')
  self.assertEqual(api.credential.UserName,'Alt One')
 def test_invalid_ally_code_cannot_be_saved_or_deleted(self):
  record=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test-id',token='test-secret')
  with self.assertRaises(store.StoreError):store.save(record,'invalid')
  with self.assertRaises(store.StoreError):store.forget('invalid')
 def test_missing_credential_is_normal_and_forget_does_not_touch_other_targets(self):
  class API:
   def CredReadW(self,*args):C.set_last_error(store.NOT_FOUND);return False
   def CredDeleteW(self,target,*args):self.deleted=target;return True
  api=API()
  with patch.object(store,'API',api):self.assertIsNone(store.load());store.forget()
  self.assertEqual(api.deleted,store.TARGET)
if __name__=='__main__':unittest.main()
