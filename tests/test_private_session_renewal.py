import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'tools'),str(Path(__file__).resolve().parents[1]/'helper')]
import prepare_private_session_renewal as renewal
class RenewalTests(unittest.TestCase):
 def run_capture(self,candidates,profiles):
  class Reader:
   def sessions(self):return candidates,0
   def close(self):pass
  class Session:
   def __init__(self,r):self.r=r
   def active(self):return profiles[self.r['authid']].get('active',True)
   def account(self,compact=False):return profiles[self.r['authid']]
  with patch.object(renewal,'Reader',Reader),patch.object(renewal,'Session',Session),patch.object(renewal,'require_stopped'),patch.object(renewal,'validate',side_effect=lambda r:r),patch.object(renewal,'seal',side_effect=lambda p,k:p):
   return renewal.prepare({'allyCode':'123456789','name':'Target'},b'public')
 def record(self,id):return dict(endpoint='https://allowed.invalid',authid=id,token='test',nativePointer='must-not-export')
 def test_exact_identity_and_canonical_projection(self):
  p=self.run_capture([self.record('other'),self.record('target')],{'other':{'allyCode':'999999999','name':'Other'},'target':{'allyCode':'123456789','name':'Target'}})
  self.assertEqual(set(p['account']['session']),{'endpoint','authid','token'});self.assertEqual(p['account']['session']['authid'],'target')
 def test_matching_name_different_id_refused(self):
  with self.assertRaises(ValueError):self.run_capture([self.record('other')],{'other':{'allyCode':'999999999','name':'Target'}})
 def test_inactive_target_refused(self):
  with self.assertRaises(ValueError):self.run_capture([self.record('target')],{'target':{'active':False,'allyCode':'123456789','name':'Target'}})
 def test_no_running_session_refused(self):
  with self.assertRaises(ValueError):self.run_capture([],{})
if __name__=='__main__':unittest.main()
