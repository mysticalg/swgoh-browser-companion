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
 def test_unknown_requirements_and_crystal_costs_are_not_offered(self):
  a=unit('A');a['craftRequirement']={'unknown':1};b=unit('B');b['ingredients'][1]['id']='PREMIUM'
  with patch.object(unlocks,'UNITS',[a,b]):self.assertEqual(unlocks.unlock_quote(state(),dict(level=85,currencies=[dict(type=2,quantity=10000)]))['count'],0)
 def test_not_enough_shards_is_not_offered(self):
  with patch.object(unlocks,'UNITS',[unit('A')]):self.assertEqual(unlocks.unlock_quote(state(()),dict(level=85,currencies=[dict(type=1,quantity=10000)]))['count'],0)
class BoundedActivationTests(unittest.TestCase):
 def session(self,debit=100):
  from protocol import decode,text
  class Session:
   def __init__(self):
    self.shards={'A','B'};self.owned=set();self.calls=[]
    self.profile=dict(level=85,currencies=[dict(type=1,quantity=1000)],roster=[]);self._initial=state()
   def account(self):return self.profile
   def rpc(self,service,method,request):
    base=text(decode(request),1).removeprefix('create_');self.calls.append(base)
    self.profile['currencies'][0]['quantity']-=debit;self.shards.remove(base);self.owned.add(base)
    self.profile['roster'].append(dict(definition=base));self._initial=state(self.shards,self.owned)
  return Session()
 def test_targeted_activation_leaves_other_ready_units_and_shards_untouched(self):
  session=self.session()
  with patch.object(unlocks,'UNITS',[unit('A'),unit('B')]):
   _,result=unlocks.unlock_available(session,bases={'B'},credit_limit=100,ship_limit=0)
  self.assertEqual(session.calls,['B']);self.assertEqual(session.shards,{'A'})
  self.assertEqual(result['spent'],{1:100});self.assertEqual(result['creditsSpent'],100);self.assertEqual(result['unlocked'],1);self.assertIsNone(result['error'])
 def test_numeric_cap_is_shared_and_zero_prevents_activation(self):
  for limit,count in ((0,0),(100,1)):
   session=self.session()
   with patch.object(unlocks,'UNITS',[unit('A'),unit('B')]):
    _,result=unlocks.unlock_available(session,bases={'A','B'},credit_limit=limit)
   self.assertEqual(len(session.calls),count);self.assertLessEqual(result['spent'].get(1,0),limit)
 def test_unexpected_debit_is_reported_and_stops_without_second_activation(self):
  session=self.session(debit=101)
  with patch.object(unlocks,'UNITS',[unit('A'),unit('B')]):
   _,result=unlocks.unlock_available(session,bases={'A','B'},credit_limit=1000)
  self.assertEqual(len(session.calls),1);self.assertEqual(result['spent'],{1:101});self.assertTrue(result['error'])
if __name__=='__main__':unittest.main()
