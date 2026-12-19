import base64,json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import private_held_inputs as held
from protocol import field

class HeldInputTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.directory=Path(self.temp.name)
  self.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
  self.public=self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
 def session(self,initial=None):
  return SimpleNamespace(_quest_battle_packets={'QUEST':dict(mission='C01L:M01:N01:5:Mi01',data=b'original-private-battle-data',initial=initial or {})},rpc=lambda *_:self.fail('No RPC permitted'))
 def open(self):
  paths=list(self.directory.glob('*.encrypted.json'));self.assertEqual(len(paths),1)
  raw=paths[0].read_text();self.assertNotIn('original-private-battle-data',raw);envelope=json.loads(raw)
  decode=lambda value:base64.b64decode(value,validate=True)
  secret=self.key.decrypt(decode(envelope['wrappedKey']),padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
  return json.loads(AESGCM(secret).decrypt(decode(envelope['nonce']),decode(envelope['ciphertext']),held.AAD))
 def test_preserves_only_existing_candidate_bytes_without_attesting_pairing(self):
  identifier=b''.join(field(n,v) for n,v in enumerate(('C01L','M01','N01',5,'Mi01'),1))
  initial={62:[field(1,identifier)]};session=self.session(initial)
  result=held.seal_held(session,self.public,self.directory);self.assertEqual(result['records'],1)
  record=self.open()['records'][0];self.assertEqual(record['capturedIdentifierCandidates'],[base64.b64encode(identifier).decode()])
  self.assertEqual(record['pairing'],'held-cache-source-review-required');self.assertNotIn('pairedFromSameObservation',record)
  self.assertNotIn('initial',record);self.assertNotIn('squad',record)
 def test_text_key_without_original_identifier_stays_explicitly_unpaired(self):
  held.seal_held(self.session(),self.public,self.directory)
  self.assertEqual(self.open()['records'][0]['capturedIdentifierCandidates'],[])
 def test_repeated_handoff_refreshes_one_archive_not_a_corrupt_old_file(self):
  session=self.session();held.seal_held(session,self.public,self.directory)
  next(self.directory.glob('*.encrypted.json')).write_text('interrupted')
  held.seal_held(session,self.public,self.directory);self.assertEqual(len(self.open()['records']),1)
 def test_no_held_inputs_never_creates_an_archive(self):
  target=self.directory/'absent';self.assertFalse(held.seal_held(SimpleNamespace(),b'not-read',target)['retained']);self.assertFalse(target.exists())

if __name__=='__main__':unittest.main()
