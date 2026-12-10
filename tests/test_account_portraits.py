import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import Session,field
from account_balances import summary
import account_balances

class AccountPortraitTests(unittest.TestCase):
 def test_old_active_session_reuses_cached_native_portrait_without_extra_reads(self):
  class Active:
   _initial={58:[field(1,'PLAYERPORTRAIT_VISAS')]}
   calls=0
   def account(self,compact=True):self.calls+=1;return dict(allyCode='123456789',name='Test account')
  active=Active()
  result=account_balances.fetch([dict(allyCode='123456789')],dict(allyCode='123456789'),active_session=active,force=True)
  self.assertEqual(active.calls,1)
  self.assertEqual(result['accounts'][0]['portraitId'],'PLAYERPORTRAIT_VISAS')

 def test_native_selected_portrait_uses_existing_initial_data_response(self):
  session=Session(dict(endpoint='https://sw-live.cgswprod.com',authid='test',token='test'))
  initial={2:[field(7,'Mayor')+field(19,123456789)],58:[field(1,'PLAYERPORTRAIT_VISAS')]}
  with patch.object(session,'rpc',return_value=initial) as rpc:
   profile=session.account(compact=True)
  self.assertEqual(profile['portraitId'],'PLAYERPORTRAIT_VISAS')
  rpc.assert_called_once_with('PlayerRpc','GetInitialData')
  self.assertEqual(summary(profile)['portraitId'],'PLAYERPORTRAIT_VISAS')

 def test_missing_portrait_stays_empty_instead_of_guessing_a_unit(self):
  session=Session(dict(endpoint='https://sw-live.cgswprod.com',authid='test',token='test'))
  with patch.object(session,'rpc',return_value={}):profile=session.account(compact=True)
  self.assertEqual(profile['portraitId'],'')

if __name__=='__main__':unittest.main()
