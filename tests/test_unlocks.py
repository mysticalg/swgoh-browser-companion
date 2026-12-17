import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import unlocks
def unit(base,cost=100):return dict(base=base,name=base,type=1,stars=2,recipe='create_'+base,unlockLevel=0,craftRequirement=None,requiredEraLevel=0,ingredients=[dict(id='unitshard_'+base,type=7,minQuantity=25,maxQuantity=25),dict(id='GRIND',type=3,minQuantity=cost,maxQuantity=cost)])
def state(shards=('A','B'),owned=()):return {5:[b''.join(field(5,field(1,'unitshard_'+id)+field(2,25)) for id in shards)+b''.join(field(1,field(2,id+':TWO_STAR')) for id in owned)]}
class UnlockTest(unittest.TestCase):
 def test_preview_maximizes_affordable_unlocks_and_excludes_owned(self):
  with patch.object(unlocks,'UNITS',[unit('A',200),unit('B',100),unit('C',100)]):
   q=unlocks.unlock_quote(state(('A','B','C')),dict(level=85,currencies=[dict(type=1,quantity=200)]))
   self.assertEqual([u['base'] for u in q['units']],['B','C']);self.assertEqual(q['costs'],[dict(currency=1,quantity=200)])
   self.assertEqual(unlocks.unlock_quote(state(('A',),('A',)),dict(level=85,currencies=[]))['count'],0)
 def test_activation_filter_does_not_activate_unrelated_owned_shards(self):
  class Session:
   _initial=state()
   calls=[]
   def account(self):return dict(level=85,currencies=[dict(type=1,quantity=1000)],roster=[])
   def rpc(self,*args):self.calls.append(args);raise RuntimeError('bounded test stop')
  session=Session()
  with patch.object(unlocks,'UNITS',[unit('A'),unit('B')]):
   _,result=unlocks.unlock_available(session,bases={'B'})
  self.assertEqual(session.calls[0][2],field(1,'create_B'))
  self.assertEqual(len(session.calls),1)
  self.assertTrue(result['error'])

 def test_activation_respects_credit_limit_and_verifies_shard_debits(self):
  from protocol import decode,text
  class Session:
   def __init__(self):self.owned=[];self.credits=500;self.calls=[];self.update()
   def update(self):self._initial=state(tuple(b for b in ('A','B') if b not in self.owned),self.owned)
   def account(self):return dict(level=85,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=25)],roster=[dict(definition=b) for b in self.owned])
   def rpc(self,service,method,payload):
    base=text(decode(payload),1).removeprefix('create_');self.calls.append(base);self.owned.append(base);self.credits-=100;self.update();return {}
  session=Session()
  with patch.object(unlocks,'UNITS',[unit('A'),unit('B')]):
   _,result=unlocks.unlock_available(session,credit_limit=150)
  self.assertEqual(session.calls,['A'])
  self.assertEqual(result['creditsSpent'],100)
  self.assertEqual(result['unlocked'],1)
  self.assertIsNone(result['error'])
 def test_native_activation_chain_enriches_once_instead_of_after_every_unit(self):
  from protocol import decode,text
  class Session:
   def __init__(self):self.owned=[];self.credits=500;self.account_modes=[];self.enrichments=0;self._initial=state()
   def account(self,compact=False):
    self.account_modes.append(compact)
    return dict(level=85,currencies=[dict(type=1,quantity=self.credits)],roster=[dict(definition=base) for base in self.owned])
   def enrich_profile(self,profile):self.enrichments+=1;return dict(profile,enriched=True)
   def rpc(self,service,method,payload):
    self.owned.append(text(decode(payload),1).removeprefix('create_'));self.credits-=100
    self._initial=state(tuple(base for base in ('A','B') if base not in self.owned),self.owned)
  session=Session()
  with patch('protocol.native_session',return_value=True),patch.object(unlocks,'UNITS',[unit('A'),unit('B')]):
   profile,result=unlocks.unlock_available(session,credit_limit=200)
  self.assertEqual(session.account_modes,[True,True,True]);self.assertEqual(session.enrichments,1)
  self.assertEqual(result['unlocked'],2);self.assertIsNone(result['error']);self.assertTrue(profile['enriched'])
 def test_activation_limits_reject_invalid_values_before_account_access(self):
  for value in (-1,True,'100'):
   with self.assertRaises(ValueError):unlocks.unlock_available(None,credit_limit=value)
 def test_zero_ship_allowance_does_not_send_an_activation(self):
  ship=unit('A');ship['ingredients'][1]['id']='SHIPGRIND';ship['type']=2
  class Session:
   _initial=state(('A',));calls=[]
   def account(self):return dict(level=85,currencies=[dict(type=19,quantity=500)],roster=[])
   def rpc(self,*args):self.calls.append(args)
  session=Session()
  with patch.object(unlocks,'UNITS',[ship]):_,result=unlocks.unlock_available(session,ship_credit_limit=0)
  self.assertFalse(session.calls);self.assertEqual(result['shipCreditsSpent'],0)

 def test_unknown_requirements_and_crystal_costs_are_not_offered(self):
  a=unit('A');a['craftRequirement']={'unknown':1};b=unit('B');b['ingredients'][1]['id']='PREMIUM'
  with patch.object(unlocks,'UNITS',[a,b]):self.assertEqual(unlocks.unlock_quote(state(),dict(level=85,currencies=[dict(type=2,quantity=10000)]))['count'],0)
 def test_not_enough_shards_is_not_offered(self):
  with patch.object(unlocks,'UNITS',[unit('A')]):self.assertEqual(unlocks.unlock_quote(state(()),dict(level=85,currencies=[dict(type=1,quantity=10000)]))['count'],0)
if __name__=='__main__':unittest.main()
