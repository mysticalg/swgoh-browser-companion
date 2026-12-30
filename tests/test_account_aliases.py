import io,json,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_aliases as aliases

class AliasTests(unittest.TestCase):
 def setUp(self):
  self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
  self.path=Path(self.folder.name)/'aliases.json';self.codes={'111222333','444555666','legacy'}
 def test_saved_labels_survive_reload_and_blank_restores_original_name(self):
  aliases.update('111222333','  one@example.test  ',self.codes,self.path)
  aliases.update('444555666','Second account',self.codes,self.path)
  self.assertEqual(aliases.read(self.path),{'111222333':'one@example.test','444555666':'Second account'})
  aliases.update('111222333','',self.codes,self.path)
  self.assertEqual(aliases.read(self.path),{'444555666':'Second account'})
 def test_unknown_accounts_controls_and_oversize_labels_cannot_change_storage(self):
  for code,label in [('123','a'),('999999999','a'),('111222333','bad\nlabel'),('111222333','a'*257),('111222333',None)]:
   with self.subTest(code=code,label=label),self.assertRaises(ValueError):aliases.update(code,label,self.codes,self.path)
  self.assertFalse(self.path.exists())
 def test_corrupt_storage_is_preserved(self):
  self.path.write_text('{broken')
  with self.assertRaises(ValueError):aliases.update('111222333','a',self.codes,self.path)
  self.assertEqual(self.path.read_text(),'{broken')
 def test_concurrent_edits_preserve_both_accounts(self):
  threads=[threading.Thread(target=aliases.update,args=(code,code,self.codes,self.path)) for code in self.codes]
  for thread in threads:thread.start()
  for thread in threads:thread.join()
  self.assertEqual(set(aliases.read(self.path)),self.codes)
 def handler(self):
  class Handler:
   def __init__(self,body=None,nonce='fixture',origin='http://127.0.0.1:5185'):
    raw=json.dumps(body or {}).encode();self.path='/api/account-aliases';self.headers={'Content-Length':str(len(raw)),'Origin':origin,'X-Companion-Nonce':nonce};self.rfile=io.BytesIO(raw);self.result=None
   def allowed(self):return True
   def reply(self,value,status=200):self.result=(status,value)
   def do_GET(self):raise AssertionError('Unexpected old GET')
   def do_POST(self):raise AssertionError('An alias must not enter game action handling')
  server=SimpleNamespace(Handler=Handler,NONCE='fixture',state={'busy':True},saved_accounts=lambda:[dict(allyCode='111222333',name='Player')])
  aliases.install(server);aliases.install(server)
  return server,Handler
 def test_authenticated_edit_is_local_and_works_while_a_game_job_is_busy(self):
  with patch.object(aliases,'location',return_value=self.path):
   server,H=self.handler();request=H(dict(allyCode='111222333',alias='one@example.test'));request.do_POST()
   self.assertEqual(request.result,(200,dict(allyCode='111222333',alias='one@example.test')))
   self.assertEqual(server.saved_accounts(),[dict(allyCode='111222333',name='Player',alias='one@example.test')])
   request=H();request.do_GET();self.assertEqual(request.result[1]['aliases'],{'111222333':'one@example.test'})
 def test_untrusted_origin_nonce_and_unknown_account_are_rejected(self):
  with patch.object(aliases,'location',return_value=self.path):
   _,H=self.handler()
   for options,status in [(dict(origin='https://untrusted.invalid'),403),(dict(nonce='wrong'),403),(dict(nonce='é'),403)]:
    request=H(dict(allyCode='111222333',alias='a'),**options);request.do_POST();self.assertEqual(request.result[0],status)
   request=H(dict(allyCode='444555666',alias='a'));request.do_POST();self.assertEqual(request.result[0],400)
  self.assertFalse(self.path.exists())

if __name__=='__main__':unittest.main()
