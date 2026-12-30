import io,json,sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_removal as removal

class RemovalTests(unittest.TestCase):
 def setUp(self):
  self.state=dict(busy=False,connected=True,profile=dict(allyCode='111222333',name='Working account'),session=object(),actionResults={'kept':True})
  self.server=SimpleNamespace(NONCE='fixture',lock=threading.RLock(),state=self.state,saved_accounts=lambda:[dict(allyCode='111222333',name='Working account'),dict(allyCode='legacy',name='Broken')])
 def request(self,body,nonce='fixture'):
  raw=json.dumps(body).encode()
  return SimpleNamespace(headers={'Content-Length':str(len(raw)),'Origin':'http://127.0.0.1:5185','X-Companion-Nonce':nonce},rfile=io.BytesIO(raw),allowed=lambda:True,reply=lambda value,code=200:(code,value))
 def test_removing_inactive_legacy_slot_preserves_connected_account(self):
  connected=self.state['session']
  with patch.object(removal.session_store,'forget') as forget:
   result=removal.handle(self.request({'allyCode':'legacy'}),self.server)
  forget.assert_called_once_with('legacy');self.assertEqual(result,(200,dict(forgotten=True,allyCode='legacy')))
  self.assertTrue(self.state['connected']);self.assertIs(self.state['session'],connected);self.assertEqual(self.state['profile']['allyCode'],'111222333');self.assertEqual(self.state['actionResults'],{'kept':True})
 def test_removing_current_slot_clears_only_its_connection(self):
  with patch.object(removal.session_store,'forget') as forget:
   self.assertEqual(removal.handle(self.request({'allyCode':'111222333'}),self.server)[0],200)
  forget.assert_called_once_with('111222333');self.assertFalse(self.state['connected']);self.assertIsNone(self.state['session'])
 def test_busy_or_linking_helper_never_removes_a_slot(self):
  for state in (dict(busy=True),dict(linkStatus={'running':True})):
   self.state.update(busy=False,linkStatus={});self.state.update(state)
   with patch.object(removal.session_store,'forget') as forget:
    self.assertEqual(removal.handle(self.request({'allyCode':'legacy'}),self.server)[0],409)
   forget.assert_not_called()
 def test_invalid_unknown_and_unauthorized_targets_are_rejected(self):
  for payload,nonce,expected in [({'allyCode':'unknown'},'fixture',400),({'allyCode':'999999999'},'fixture',404),({'allyCode':'legacy','extra':True},'fixture',400),({'allyCode':'legacy'},'wrong',403)]:
   with patch.object(removal.session_store,'forget') as forget:
    self.assertEqual(removal.handle(self.request(payload,nonce),self.server)[0],expected)
   forget.assert_not_called()
 def test_older_empty_request_still_targets_current_account(self):
  with patch.object(removal.session_store,'forget') as forget:
   self.assertEqual(removal.handle(self.request({}),self.server)[0],200)
  forget.assert_called_once_with('111222333')

if __name__=='__main__':unittest.main()
