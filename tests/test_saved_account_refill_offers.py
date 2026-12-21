import copy,sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_inspection,account_balances
from protocol import field

class SavedAccountRefillOffers(unittest.TestCase):
 def test_saved_public_offer_survives_store_and_is_not_shared_between_accounts(self):
  state={};offer={1:dict(price=100,purchases=3)}
  account_inspection.store(state,SimpleNamespace(_initial={}),dict(allyCode='123456789',energyRefillQuotes=offer))
  account_inspection.store(state,SimpleNamespace(_initial={}),dict(allyCode='987654321'))
  offer[1]['price']=999
  self.assertEqual(state['_accountInspection']['123456789']['profile']['energyRefillQuotes'][1]['price'],100)
  self.assertNotIn('energyRefillQuotes',state['_accountInspection']['987654321']['profile'])

 def test_old_cached_account_rebuilds_manual_offers_from_its_held_caps_without_game_requests(self):
  initial={33:[field(1,'PVE_ENERGY_REFRESH_DAILY_CAP')+field(3,3)+field(4,2000)+field(5,1)]}
  state={};account_inspection.store(state,SimpleNamespace(_initial=initial),dict(allyCode='123456789',serverTime=1000))
  with patch('farming.refill_quote',return_value=dict(price=100,purchases=3)) as quote:
   result=account_inspection.read(state,threading.Lock(),'123456789',enrich=lambda *_:None)
  self.assertEqual(result['energyRefillQuotes'][1]['price'],100)
  self.assertEqual(quote.call_count,5)
  for call in quote.call_args_list:
   self.assertEqual(call.args[0],initial);self.assertEqual(call.kwargs,dict(apply_policy=False))

 def test_balance_summary_preserves_regeneration_and_manual_quotes_but_no_private_fields(self):
  p=dict(allyCode='123456789',energy=[dict(type=1,current=14,maximum=144,regenSeconds=360,fullAt=2000,overflow=0,private='secret')],energyRefillQuotes={1:dict(price=100,purchases=3)})
  result=account_balances.summary(p)
  self.assertEqual(result['energy'][0]['regenSeconds'],360)
  self.assertEqual(result['energyRefillQuotes'][1]['price'],100)
  self.assertNotIn('private',result['energy'][0])
  self.assertEqual(p['energy'][0]['private'],'secret')

 def test_all_account_refresh_keeps_manual_offers_even_above_regeneration_cap(self):
  class Session:
   _initial={33:[field(1,'CONQUEST_ENERGY_REFRESH_DAILY_CAP')]}
   def __init__(self,record):pass
   def account(self,compact=True):return dict(allyCode='123456789',serverTime=1000,energy=[dict(type=7,current=264,maximum=144,regenSeconds=720)])
  with patch.object(account_balances,'Session',Session),patch.object(account_balances.session_store,'load',return_value={'allyCode':'123456789'}),patch('farming.refill_quote',return_value=dict(price=50,purchases=0)) as quote:
   result=account_balances.fetch([dict(allyCode='123456789')],force=True)
  row=result['accounts'][0]
  self.assertEqual(row['energy'][0]['current'],264);self.assertEqual(row['energyRefillQuotes'][7]['price'],50)
  self.assertEqual(quote.call_count,5);self.assertTrue(all(call.kwargs==dict(apply_policy=False) for call in quote.call_args_list))

if __name__=='__main__':unittest.main()
