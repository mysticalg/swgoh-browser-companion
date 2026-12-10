import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import datacrons
from protocol import field,decode,first

class Session:
 def __init__(self,wrong=None):self.currency=150;self.crystals=30;self.materials=9;self.affixes=[];self.calls=[];self.wrong=wrong;self.update()
 def update(self):
  self._initial={77:[field(1,'owned')+field(2,1)+field(3,'template')+b''.join(field(5,a) for a in self.affixes)],5:[field(5,field(1,'mat')+field(2,self.materials))+field(1,field(1,'unit')+field(2,'A:ONE_STAR')+field(19,1))]}
 def account(self):return dict(serverTime=1,level=85,currencies=[dict(type=40,quantity=self.currency),dict(type=2,quantity=self.crystals)])
 def rpc(self,service,method,payload):
  assert (service,method)==('DatacronRpc','UpgradeDatacron');tier=first(decode(payload),2);assert tier==len(self.affixes)+1;self.calls.append(tier)
  self.currency-=50+int(self.wrong=='currency');self.crystals-=int(self.wrong=='crystals');self.materials-=0 if self.wrong=='materials' else 3
  if self.wrong!='level':self.affixes.append(field(3,1)+field(4,1000))
  self.update();return {}

class DatacronUpgradeTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.data=dict(sets={'1':dict(expirationTimeMs=2000000000000,tier=[dict(id=n,upgradeCostRecipeId='cost') for n in (1,2)])},templates={'template':dict(setId=1,tier=[dict(id=n,requiredUnitTier=1,requiredRelicTier=1) for n in (1,2)])},recipes={'cost':dict(type=11,ingredients=[dict(id='DATACRON_CURRENCY',type=3,minQuantity=50,maxQuantity=50),dict(id='mat',type=7,minQuantity=3,maxQuantity=3)])})
  self.stack.enter_context(patch.object(datacrons,'DATA',self.data));self.stack.enter_context(patch.object(datacrons,'UNITS',{'A':dict(type=1,categories=[])}))
 def test_native_next_tier_and_costs_are_verified_without_crystals(self):
  s=Session();_,r=datacrons.run(s,{},lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,[1,2]);self.assertEqual((r['datacronCurrencySpent'],s.materials,s.crystals),(100,3,30))
 def test_unaffordable_materials_or_currency_do_not_attempt_upgrade(self):
  for kind in ('currency','materials'):
   s=Session();setattr(s,kind,0);s.update();_,r=datacrons.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
 def test_expired_or_unknown_set_is_not_upgraded(self):
  for changes in (dict(expirationTimeMs=1),{}):
   s=Session()
   with patch.dict(self.data['sets'],{'1':changes}):_,r=datacrons.run(s,{},lambda _:None)
   self.assertEqual(s.calls,[])
 def test_pending_reroll_choice_is_preserved(self):
  s=Session();s._initial[77][0]+=field(9,b'pending');_,r=datacrons.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
 def test_no_supported_owned_unit_prevents_unusable_investment(self):
  s=Session()
  with patch.object(datacrons,'UNITS',{}):_,r=datacrons.run(s,{},lambda _:None)
  self.assertEqual(s.calls,[])
 def test_cost_crystal_material_or_level_mismatch_stops_after_one_write(self):
  for wrong in ('currency','crystals','materials','level'):
   s=Session(wrong);_,r=datacrons.run(s,{},lambda _:None);self.assertEqual(s.calls,[1]);self.assertIn('did not match',r['error'])
 def test_uncertain_write_is_not_retried(self):
  s=Session()
  with patch.object(s,'rpc',side_effect=TimeoutError) as rpc:_,r=datacrons.run(s,{},lambda _:None)
  self.assertEqual(rpc.call_count,1);self.assertIn('could not be confirmed',r['error'])
 def test_limits_and_spending_inputs_are_validated(self):
  s=Session();_,r=datacrons.run(s,dict(maxUpgrades=1),lambda _:None);self.assertEqual(s.calls,[1])
  for p in [dict(maxUpgrades=0),dict(maxUpgrades=True),dict(crystalLimit=1)]:
   with self.assertRaises(ValueError):datacrons.run(None,p,lambda _:None)

if __name__=='__main__':unittest.main()
