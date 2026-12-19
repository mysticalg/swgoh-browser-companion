import base64,importlib.util,io,json,os,sys,tempfile,unittest,zipfile
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from private_session_store import PrivateSessionStore
from session_renewal import SessionRenewal,RenewalError
spec=importlib.util.spec_from_file_location('windows_renewal',Path(__file__).resolve().parents[1]/'windows-session-link/renew.py');client=importlib.util.module_from_spec(spec);spec.loader.exec_module(client)
A='111222333';B='444555666';OLD=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='fixture-old-auth',token='fixture-old-token');NEW={**OLD,'authid':'fixture-new-auth','token':'fixture-new-token'}
class Reader:
 def __init__(self,rows):self.rows=rows;self.closed=False
 def sessions(self):return self.rows,0
 def close(self):self.closed=True
class RenewalTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.now=1000.;self.transport=self.root/'transport.pem';self.transport.write_bytes(rsa.generate_private_key(public_exponent=65537,key_size=2048).private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));self.transport.chmod(0o600);key=self.root/'vault.key';key.write_bytes(b'K'*32);key.chmod(0o600);self.web=self.root/'web';self.web.mkdir();self.store=PrivateSessionStore(self.root/'private'/'sessions',key,web_roots=(self.web,));self.codes=[A,B]+[str(555000000+i) for i in range(6)]
  for code in self.codes:self.store.save(OLD,code,'Requested A' if code==A else 'Other saved account')
  self.history=self.root/'private'/'history.jsonl';self.history.write_bytes(b'unchanged confirmed history');self.queue=[];self.inside=False;self.verifies=0;self.proof={'active':True,'profile':{'allyCode':A,'name':'new native name'}};self.adapter=self.make()
 def exclusive(self,target,operation):
  self.queue.append(target);self.inside=True
  try:return operation()
  finally:self.inside=False
 def verify(self,candidate):self.assertTrue(self.inside);self.assertEqual(candidate,NEW);self.verifies+=1;return self.proof
 def make(self,**options):return SessionRenewal(store=options.pop('store',self.store),key_file=self.transport,exclusive=options.pop('exclusive',self.exclusive),verify=self.verify,now=lambda:self.now,web_roots=(self.web,),**options)
 def challenge(self):return self.adapter.challenge(A,authorized=True)
 def envelope(self,c=None,**patch):
  c=c or self.challenge();p=dict(schema=1,kind='targeted-session-renewal',challengeId=c['challengeId'],targetAllyCode=A,capturedAt=self.now,session=NEW);p.update(patch);return client.seal(p,c,c['publicKeySha256'])
 def snapshots(self):return {p.name:p.read_bytes() for p in self.store.directory.glob('*.session')}
 def assert_unchanged(self,before):self.assertEqual(self.snapshots(),before);self.assertEqual(self.history.read_bytes(),b'unchanged confirmed history')
 def test_exact_one_record_replace_under_exclusive_slot_preserves_eight_names_history_other_records(self):
  before=self.snapshots();names=self.store.list_accounts();e=self.envelope();raw=json.dumps(e);self.assertNotIn(NEW['token'],raw);self.assertNotIn(NEW['authid'],raw);r=self.adapter.renew(e,authorized=True);self.assertTrue(r['renewed']);self.assertFalse(r['jobsStarted']);self.assertEqual(self.store.load(A),NEW);self.assertEqual(self.store.list_accounts(),names);after=self.snapshots();self.assertEqual(sum(before[k]!=after[k] for k in before),1);self.assertEqual(len(after),8);self.assertEqual(self.queue,[A]);self.assertEqual(self.history.read_bytes(),b'unchanged confirmed history')
 def test_inactive_wrong_identity_and_transport_uncertainty_never_replace_or_delete(self):
  for proof in [{'active':False},{'active':True,'profile':{'allyCode':B}},None]:
   self.proof=proof;before=self.snapshots();e=self.envelope()
   with self.assertRaises(RenewalError):self.adapter.renew(e,authorized=True)
   self.assert_unchanged(before)
 def test_verifier_exception_and_expiry_during_validation_are_redacted_and_preserve_record(self):
  before=self.snapshots()
  def broken(record):raise RuntimeError('synthetic-private-auth-secret')
  self.adapter.verify=broken
  with self.assertRaisesRegex(RenewalError,'authoritative-verification-failed') as raised:self.adapter.renew(self.envelope(),authorized=True)
  self.assertNotIn('synthetic-private',str(raised.exception));self.assert_unchanged(before)
  def late(record):self.now+=301;return self.proof
  self.adapter.verify=late
  with self.assertRaisesRegex(RenewalError,'expired'):self.adapter.renew(self.envelope(),authorized=True)
  self.assert_unchanged(before)
 def test_challenges_bounded_and_expired_entries_do_not_survive_restart_or_prune(self):
  for _ in range(32):self.challenge()
  with self.assertRaisesRegex(RenewalError,'capacity'):self.challenge()
  self.now+=301;c=self.challenge();self.assertEqual(len(self.adapter.pending),1)
  fresh=self.make()
  with self.assertRaisesRegex(RenewalError,'expired'):fresh.renew(self.envelope(c),authorized=True)
 def test_replay_is_consumed_once_no_second_verification(self):
  e=self.envelope();self.adapter.renew(e,authorized=True)
  with self.assertRaisesRegex(RenewalError,'already-consumed'):self.adapter.renew(e,authorized=True)
  self.assertEqual(self.verifies,1)
 def test_expiry_stale_capture_and_ciphertext_target_tampering(self):
  c=self.challenge();e=self.envelope(c);before=self.snapshots();self.now+=301
  with self.assertRaisesRegex(RenewalError,'expired'):self.adapter.renew(e,authorized=True)
  self.now=1000
  for mode in ['stale','target','cipher']:
   e=self.envelope(capturedAt=1) if mode=='stale' else self.envelope()
   if mode=='target':e['targetAllyCode']=B
   if mode=='cipher':e['ciphertext']=base64.b64encode(b'bad tag').decode()
   with self.assertRaises(RenewalError):self.adapter.renew(e,authorized=True)
   self.assert_unchanged(before)
  self.assertEqual(self.verifies,0)
 def test_origin_nonce_guard_unknown_target_and_queue_not_invoked_fail_safe(self):
  before=self.snapshots()
  with self.assertRaisesRegex(RenewalError,'origin-nonce'):self.adapter.challenge(A)
  with self.assertRaisesRegex(RenewalError,'unknown-saved'):self.adapter.challenge('999999999',authorized=True)
  with self.assertRaisesRegex(RenewalError,'origin-nonce'):self.adapter.renew(self.envelope())
  bad=self.make(exclusive=lambda target,operation:None);c=bad.challenge(A,authorized=True)
  with self.assertRaisesRegex(RenewalError,'exclusive-hook'):bad.renew(self.envelope(c),authorized=True)
  self.assert_unchanged(before);self.assertEqual(self.verifies,0)
 def test_storage_before_and_after_replace_failure_rolls_back_target_only(self):
  for after in [False,True]:
   real=self.store
   class Fault:
    failed=False
    def __getattr__(self,key):return getattr(real,key)
    def save(self,record,code,name):
     if not self.failed:
      self.failed=True
      if after:real.save(record,code,name)
      raise RuntimeError('raw-secret-must-not-escape')
     real.save(record,code,name)
   adapter=self.make(store=Fault());c=adapter.challenge(A,authorized=True)
   with self.assertRaisesRegex(RenewalError,'old-session-retained') as raised:adapter.renew(self.envelope(c),authorized=True)
   self.assertNotIn('raw-secret',str(raised.exception));self.assertEqual(real.load(A),OLD);self.assertEqual(len(real.list_accounts()),8);self.assertEqual(real.load(B),OLD)
 def test_existing_metadata_can_authorize_known_deleted_expired_slot_but_not_new_account(self):
  known=self.store.list_accounts();self.store.forget(A);adapter=self.make(known_accounts=lambda:known);c=adapter.challenge(A,authorized=True);adapter.renew(self.envelope(c),authorized=True);self.assertEqual(len(self.store.list_accounts()),8);self.assertEqual(self.store.load(A),NEW)
 def test_targeted_launcher_zip_contains_only_public_configuration_and_own_source(self):
  scripts=Path(__file__).resolve().parents[1]/'windows-session-link'
  raw=self.adapter.launcher_zip(A,base_url='https://fixture.invalid/game/',script_directory=scripts,helper_root_hint='C:\\Existing\\helper',authorized=True)
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   self.assertEqual(set(z.namelist()),{'config.json','renew.py','Link-Account.ps1','Link-Account.cmd','Install-SessionLink.ps1','check-dependencies.py'});config=json.loads(z.read('config.json'));self.assertEqual(config['targetAllyCode'],A);self.assertEqual(config['publicKeySha256'],self.adapter.fingerprint)
   for name in z.namelist():
    value=z.read(name);self.assertNotIn(OLD['token'].encode(),value);self.assertNotIn(NEW['token'].encode(),value);self.assertNotIn(b'BEGIN PRIVATE KEY',value)
  self.assertEqual(self.verifies,0);self.assertEqual(self.queue,[])
  with self.assertRaises(RenewalError):self.adapter.launcher_zip(A,base_url='http://fixture.invalid/game/',script_directory=scripts,authorized=True)
 def test_windows_end_to_end_fake_transport_only_sealed_upload_correct_target(self):
  calls=[];reader=Reader([NEW]);config={'baseUrl':'https://fixture.invalid/game/','publicKeySha256':self.adapter.fingerprint}
  def request(method,path,body=None,nonce=None):
   calls.append((method,path,body))
   if path=='/api/status':return {'nonce':'ordinary-fixture-nonce-123'}
   self.assertEqual(nonce,'ordinary-fixture-nonce-123')
   if path.endswith('challenge'):return self.adapter.challenge(body['allyCode'],authorized=True)
   return self.adapter.renew(body,authorized=True)
  result=client.renew(config,A,reader_factory=lambda:reader,verify=lambda r:self.proof,request=request,now=lambda:self.now);self.assertTrue(result['renewed']);self.assertTrue(reader.closed);self.assertEqual(len(calls),3);wire=json.dumps(calls);self.assertNotIn(NEW['token'],wire);self.assertNotIn(NEW['authid'],wire);self.assertEqual(self.store.load(A),NEW)
 def test_wrong_game_account_or_mixed_cached_active_identity_does_not_submit(self):
  c=self.challenge()
  for rows in [[{**NEW,'authid':'wrong'}],[NEW,{**NEW,'authid':'wrong'}]]:
   reader=Reader(rows)
   with self.assertRaisesRegex(client.LinkError,'Open Requested A'):client.capture_target(c,reader_factory=lambda:reader,verify=lambda r:{'active':True,'profile':{'allyCode':B if r['authid']=='wrong' else A}},now=lambda:self.now)
   self.assertTrue(reader.closed);self.assertEqual(self.store.load(A),OLD)
 def test_pin_or_origin_mismatch_rejected_before_reader(self):
  c=self.challenge();calls=[]
  def request(method,path,*args):return {'nonce':'ordinary-fixture-nonce-123'} if path=='/api/status' else c
  with self.assertRaisesRegex(client.LinkError,'pinned'):client.renew({'baseUrl':'https://fixture.invalid/game/','publicKeySha256':'f'*64},A,reader_factory=lambda:calls.append(1),request=request,now=lambda:self.now)
  self.assertEqual(calls,[])
  for u in ['http://fixture.invalid/game/','https://u:p@fixture.invalid/game/','https://fixture.invalid/game/?token=bad','https://fixture.invalid/../game/']:
   with self.assertRaises(client.LinkError):client.base_url(u)
 def test_local_jobs_guard_never_stops_jobs_or_captures(self):
  touched=[]
  with self.assertRaisesRegex(client.LinkError,'local companion jobs'):client.renew({'baseUrl':'https://fixture.invalid/game/','publicKeySha256':self.adapter.fingerprint},A,reader_factory=lambda:touched.append('reader'),request=lambda *a:touched.append('request'),local_idle=lambda:False)
  self.assertEqual(touched,[])
if __name__=='__main__':unittest.main()
