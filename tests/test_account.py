import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,energy_snapshot,Session
from unittest.mock import patch
class AccountTest(unittest.TestCase):
 def test_conquest_preview_dynamic_message_is_captured_without_unrelated_payloads(self):
  node=field(1,'CONQUEST:test:I_DIFF:S0:N1A')+field(4,field(1,'disk'))
  envelope=field(5,1)+field(9,field(2,'ConquestDynamicPreview')+field(3,field(1,node)))+field(9,field(2,'PlayerUpdate')+field(3,b'unrelated'))
  class Response:
   def read(self,*args):return envelope
  class Opener:
   def open(self,*args,**kwargs):return Response()
  session=Session(dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='test',token='test'))
  with patch('urllib.request.build_opener',return_value=Opener()):session.rpc('BattleRpc','GetEvents')
  self.assertEqual(len(session._conquest_previews),1);self.assertEqual(len(session._conquest_previews['CONQUEST:test:I_DIFF:S0:N1A'][4]),1)
 def test_energy_full_overflow_and_regeneration(self):
  def raw(full,overflow=0):return field(1,1)+field(2,full)+field(3,144)+field(4,360)+field(6,overflow)
  self.assertEqual(energy_snapshot(raw(1000,50),2000)['current'],194)
  self.assertEqual(energy_snapshot(raw(2360),2000)['current'],143)
  self.assertEqual(energy_snapshot(raw(2361),2000)['current'],142)
  self.assertEqual(energy_snapshot(raw(10000000),2000)['current'],0)
 def test_session_rejects_unapproved_hosts_before_any_request(self):
  for endpoint in ['http://sw-live.cgswprod.com/rpc','https://evil.example/rpc','https://user@sw-live.cgswprod.com/rpc','https://sw-live.cgswprod.com:444/rpc']:
   with self.assertRaises(ValueError):Session({'endpoint':endpoint,'authid':'test','token':'test'})
if __name__=='__main__':unittest.main()
