import json,os,stat,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import private_session_store as private

RECORD=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='synthetic-auth-identity',token='synthetic-private-token')
A='111222333';B='444555666'


class PrivateSessionStoreTests(unittest.TestCase):
 def setUp(self):
  self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
  self.root=Path(self.temporary.name);self.key=self.root/'master.key';self.key.write_bytes(b'K'*32);self.key.chmod(0o600)
  self.directory=self.root/'private'/'sessions';self.web=self.root/'web';self.web.mkdir()
  self.store=private.PrivateSessionStore(self.directory,self.key,web_roots=(self.web,))
 def records(self):return list(self.directory.glob('*.session'))
 def link(self,source,target,directory=False):
  try:target.symlink_to(source,target_is_directory=directory)
  except (OSError,NotImplementedError):self.skipTest('Local account cannot create symlinks')
 def assert_generic(self,operation):
  with self.assertRaises(private.StoreError) as raised:operation()
  for secret in (RECORD['token'],RECORD['authid'],'exception-has-a-private-secret'):self.assertNotIn(secret,str(raised.exception))
  self.assertTrue(raised.exception.__suppress_context__ or raised.exception.__context__ is None)
 def test_synthetic_roundtrip_reopen_and_no_plaintext_metadata_or_credentials(self):
  self.store.save(RECORD,A,'Synthetic Named Account')
  reopened=private.PrivateSessionStore(self.directory,self.key,web_roots=(self.web,))
  self.assertEqual(reopened.load(A),RECORD);self.assertEqual(reopened.list_accounts(),[dict(allyCode=A,name='Synthetic Named Account',legacy=False)])
  record=self.records()[0];data=record.read_bytes()
  self.assertRegex(record.name,r'^[0-9a-f]{64}\.session$')
  for value in (RECORD['endpoint'],RECORD['authid'],RECORD['token'],A,'Synthetic Named Account'):self.assertNotIn(value.encode(),data);self.assertNotIn(value,record.name)
 def test_both_approved_endpoint_hosts_use_constructor_without_rpc(self):
  from protocol import Session
  with patch.object(Session,'rpc',side_effect=AssertionError('No RPC is permitted')) as rpc:
   for host in ('sw-live.cgswprod.com','swgoh-api.akamaized.net'):
    value={**RECORD,'endpoint':'https://'+host+'/rpc'};self.store.save(value,A);self.assertEqual(self.store.load(A),value)
  rpc.assert_not_called()
 def test_validation_is_strict_and_endpoint_failures_never_save_a_record(self):
  invalid=[None,{},[],{**RECORD,'extra':'not-allowed'},{**RECORD,'token':''},{**RECORD,'authid':'   '},{**RECORD,'token':3},{**RECORD,'token':'bad\nvalue'},{**RECORD,'endpoint':'http://sw-live.cgswprod.com/rpc'},{**RECORD,'endpoint':'https://untrusted.invalid/rpc'},{**RECORD,'endpoint':'https://user:password@sw-live.cgswprod.com/rpc'},{**RECORD,'endpoint':'https://sw-live.cgswprod.com:444/rpc'}]
  for value in invalid:
   with self.subTest(valueType=type(value).__name__):self.assert_generic(lambda:self.store.save(value,A))
  self.assertEqual(self.records(),[])
 def test_validation_uses_existing_session_constructor_and_redacts_its_exception(self):
  with patch.object(private,'Session',side_effect=ValueError('exception-has-a-private-secret')) as constructor:self.assert_generic(lambda:self.store.save(RECORD,A))
  constructor.assert_called_once_with(RECORD)
 def test_per_account_separation_listing_order_and_independent_forget(self):
  other={**RECORD,'token':'synthetic-other-token'};self.store.save(RECORD,A,'Zulu');self.store.save(other,B,'Alpha')
  self.assertEqual(self.store.load(A),RECORD);self.assertEqual(self.store.load(B),other)
  self.assertEqual([r['allyCode'] for r in self.store.list_accounts()],[B,A]);self.assertTrue(self.store.available())
  self.store.forget(A);self.assertIsNone(self.store.load(A));self.assertEqual(self.store.load(B),other);self.store.forget(A)
  self.store.forget(B);self.assertFalse(self.store.available())
 def test_parallel_synthetic_account_saves_remain_separate_after_reopen(self):
  from concurrent.futures import ThreadPoolExecutor
  codes=['111222330','111222331','111222332','111222333']
  with ThreadPoolExecutor(max_workers=4) as pool:
   list(pool.map(lambda code:self.store.save({**RECORD,'token':'synthetic-'+code},code,'Synthetic '+code),codes))
  reopened=private.PrivateSessionStore(self.directory,self.key)
  self.assertEqual(len(reopened.list_accounts()),4)
  for code in codes:self.assertEqual(reopened.load(code)['token'],'synthetic-'+code)
 def test_unicode_metadata_is_preserved_without_plaintext_storage(self):
  name='  Synthetic Ω <R2-D2>  ';self.store.save(RECORD,A,name)
  self.assertEqual(self.store.list_accounts()[0]['name'],name);self.assertNotIn(name.encode('utf8'),self.records()[0].read_bytes())
 def test_legacy_is_explicit_not_an_arbitrary_account_fallback(self):
  self.store.save(RECORD,A,'Account A');self.assertIsNone(self.store.load());self.assertIsNone(self.store.load('legacy'))
  legacy={**RECORD,'token':'synthetic-legacy-token'};self.store.save(legacy,None,'Legacy Account')
  self.assertEqual(self.store.load(),legacy);self.assertEqual(self.store.load('legacy'),legacy);self.assertTrue(self.store.list_accounts()[-1]['legacy'])
  self.store.forget();self.assertIsNone(self.store.load());self.assertEqual(self.store.load(A),RECORD)
 def test_ally_code_display_format_is_supported_but_traversal_and_nonidentity_text_rejected(self):
  self.assertEqual(private.normalize_ally_code('111-222-333'),A)
  self.store.save(RECORD,'111-222-333');self.assertEqual(self.store.load(A),RECORD)
  for value in ('../111222333','111222333/../../key','prefix111222333','１１１２２２３３３',111222333,''):
   self.assertIsNone(private.normalize_ally_code(value));self.assert_generic(lambda:self.store.load(value));self.assert_generic(lambda:self.store.save(RECORD,value));self.assert_generic(lambda:self.store.forget(value))
 def test_wrong_key_cannot_read_or_list_existing_ciphertext(self):
  self.store.save(RECORD,A);wrong=self.root/'wrong.key';wrong.write_bytes(b'W'*32);wrong.chmod(0o600)
  self.assert_generic(lambda:private.PrivateSessionStore(self.directory,wrong))
  self.assertEqual(len(self.records()),1);self.assertEqual(self.store.load(A),RECORD)
 def test_ciphertext_tampering_fails_closed_with_generic_errors(self):
  self.store.save(RECORD,A);p=self.records()[0];original=p.read_bytes();changed=bytearray(original);changed[-1]^=1;p.write_bytes(changed)
  self.assert_generic(lambda:self.store.load(A));self.assert_generic(self.store.list_accounts);self.assertFalse(self.store.available())
 def test_account_file_swapping_is_rejected_by_aad(self):
  self.store.save(RECORD,A);a=self.records()[0];self.store.save({**RECORD,'token':'synthetic-b'},B);b=next(p for p in self.records() if p!=a)
  b.write_bytes(a.read_bytes());self.assert_generic(lambda:self.store.load(B));self.assertEqual(self.store.load(A),RECORD)
 def test_encrypted_account_identity_is_verified_after_authenticated_decryption(self):
  self.store.save(RECORD,A);p=self.records()[0]
  document=dict(version=1,account=B,name='Wrong Account',session=RECORD);nonce=b'N'*12
  p.write_bytes(private.MAGIC+nonce+self.store._cipher.encrypt(nonce,json.dumps(document).encode(),self.store._aad(p.name)))
  self.assert_generic(lambda:self.store.load(A))
 def test_new_nonce_changes_ciphertext_for_identical_saves(self):
  self.store.save(RECORD,A);p=self.records()[0];first=p.read_bytes();self.store.save(RECORD,A);second=p.read_bytes()
  self.assertNotEqual(first,second);self.assertNotEqual(first[len(private.MAGIC):len(private.MAGIC)+12],second[len(private.MAGIC):len(private.MAGIC)+12]);self.assertEqual(self.store.load(A),RECORD)
 def test_atomic_replace_failure_preserves_old_record_and_cleans_encrypted_temp(self):
  self.store.save(RECORD,A);p=self.records()[0];before=p.read_bytes()
  with patch.object(private.os,'replace',side_effect=OSError('exception-has-a-private-secret')):self.assert_generic(lambda:self.store.save({**RECORD,'token':'synthetic-new'},A))
  self.assertEqual(p.read_bytes(),before);self.assertEqual(self.store.load(A),RECORD);self.assertEqual(list(self.directory.glob('.pending-*')),[])
 def test_no_plaintext_file_is_passed_to_atomic_replace(self):
  original=private.os.replace;observed=[]
  def replace(source,target):
   data=Path(source).read_bytes();observed.append(data);self.assertTrue(data.startswith(private.MAGIC));self.assertNotIn(RECORD['token'].encode(),data);return original(source,target)
  with patch.object(private.os,'replace',side_effect=replace):self.store.save(RECORD,A)
  self.assertEqual(len(observed),1)
 def test_caller_key_is_required_exactly32_raw_bytes_and_never_created(self):
  missing=self.root/'missing.key';self.assert_generic(lambda:private.PrivateSessionStore(self.root/'unused',missing));self.assertFalse(missing.exists());self.assertFalse((self.root/'unused').exists())
  for length in (0,16,31,33,64):
   p=self.root/f'bad-{length}.key';p.write_bytes(b'X'*length);p.chmod(0o600);self.assert_generic(lambda:private.PrivateSessionStore(self.root/f'bad-{length}',p))
 def test_changed_key_requires_explicit_reopen(self):
  self.store.save(RECORD,A);self.key.write_bytes(b'Z'*32)
  self.assert_generic(lambda:self.store.load(A));self.assert_generic(lambda:self.store.save(RECORD,B));self.assertFalse(self.store.available())
 def test_missing_crypto_dependency_fails_closed_without_creating_data(self):
  with patch.object(private,'AESGCM',None):
   with self.assertRaisesRegex(private.StoreError,'cryptography'):private.PrivateSessionStore(self.root/'not-created',self.key)
  self.assertFalse((self.root/'not-created').exists())
 def test_data_key_and_enclosing_data_directory_cannot_overlap_web_roots(self):
  for directory,key,roots in ((self.web/'sessions',self.key,(self.web,)),(self.root/'new',self.key,(self.root,)),(self.root/'new',self.key,(self.key.parent,)),(self.root,self.key,(self.web,))):
   self.assert_generic(lambda:private.PrivateSessionStore(directory,key,web_roots=roots))
 def test_relative_and_parent_traversal_paths_are_rejected(self):
  for directory,key in ((Path('relative'),self.key),(self.root/'nested'/'..'/'out',self.key),(self.root/'new',Path('relative.key')),(self.root/'new',self.root/'keys'/'..'/'master.key')):
   self.assert_generic(lambda:private.PrivateSessionStore(directory,key))
 def test_key_symlink_and_directory_symlink_are_rejected(self):
  key_link=self.root/'key-link';self.link(self.key,key_link);self.assert_generic(lambda:private.PrivateSessionStore(self.root/'new',key_link))
  target=self.root/'target';target.mkdir(mode=0o700);directory_link=self.root/'directory-link';self.link(target,directory_link,True);self.assert_generic(lambda:private.PrivateSessionStore(directory_link,self.key))
 def test_symlink_in_private_path_ancestor_is_rejected(self):
  target=self.root/'target';target.mkdir(mode=0o700);link=self.root/'ancestor-link';self.link(target,link,True);self.assert_generic(lambda:private.PrivateSessionStore(link/'child',self.key))
 def test_account_record_symlink_cannot_read_replace_or_delete_its_target(self):
  self.store.save(RECORD,A);p=self.records()[0];original=p.read_bytes();outside=self.root/'outside';outside.write_bytes(original);outside.chmod(0o600);p.unlink();self.link(outside,p)
  self.assert_generic(lambda:self.store.load(A));self.assert_generic(lambda:self.store.save(RECORD,A));self.assert_generic(lambda:self.store.forget(A));self.assert_generic(self.store.list_accounts);self.assertEqual(outside.read_bytes(),original)
 def test_symlinked_web_root_alias_to_private_data_is_rejected(self):
  alias=self.root/'public-alias';self.link(self.directory,alias,True);self.assert_generic(lambda:private.PrivateSessionStore(self.directory,self.key,web_roots=(alias,)))
 def test_hardlinked_master_key_is_rejected(self):
  alias=self.root/'linked.key'
  try:os.link(self.key,alias)
  except OSError:self.skipTest('Hardlinks unavailable')
  self.assert_generic(lambda:private.PrivateSessionStore(self.root/'new',alias))
 def test_invalid_record_header_and_oversized_record_are_rejected(self):
  self.store.save(RECORD,A);p=self.records()[0]
  for raw in (b'plaintext must not be read',private.MAGIC,b'X'*(private.MAX_FILE+1)):
   p.write_bytes(raw);self.assert_generic(lambda:self.store.load(A))
 @unittest.skipUnless(os.name=='posix','POSIX permissions require a POSIX runtime')
 def test_posix_files600_directory700_and_caller_key_permissions_are_strict(self):
  self.store.save(RECORD,A);p=self.records()[0]
  self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode),0o700);self.assertEqual(stat.S_IMODE(p.stat().st_mode),0o600)
  self.key.chmod(0o644);self.assert_generic(lambda:private.PrivateSessionStore(self.root/'new',self.key));self.assert_generic(lambda:self.store.load(A))
 @unittest.skipUnless(os.name=='posix','POSIX permissions require a POSIX runtime')
 def test_existing_public_directory_or_record_mode_is_not_silently_repaired(self):
  unsafe=self.root/'unsafe';unsafe.mkdir(mode=0o755);unsafe.chmod(0o755);self.assert_generic(lambda:private.PrivateSessionStore(unsafe,self.key));self.assertEqual(stat.S_IMODE(unsafe.stat().st_mode),0o755)
  self.store.save(RECORD,A);self.records()[0].chmod(0o644);self.assert_generic(lambda:self.store.load(A));self.assert_generic(lambda:self.store.save(RECORD,A))
 @unittest.skipUnless(os.name=='posix','POSIX permissions require a POSIX runtime')
 def test_readonly_private_key400_is_accepted_without_changing_its_mode(self):
  self.key.chmod(0o400);store=private.PrivateSessionStore(self.root/'readonly-key-store',self.key);store.save(RECORD,A);self.assertEqual(store.load(A),RECORD);self.assertEqual(stat.S_IMODE(self.key.stat().st_mode),0o400)


if __name__=='__main__':unittest.main()
