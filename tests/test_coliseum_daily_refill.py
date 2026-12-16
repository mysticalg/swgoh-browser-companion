from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch,Mock
import coliseum_daily_refill as refill
from protocol import field,decode,first
from test_coliseum_upgrades import setUpModule

class DailyRefill(unittest.TestCase):
 def test_era_daily_refill_requires_native_exhaustion_cost_and_balance(self):
  profile=dict(serverTime=1900000000,currencies=[dict(type=2,quantity=500)])
  initial={33:[field(1,'ERA_ARENA_BATTLE_CAP')+field(2,5)+field(5,0)]}
  self.assertEqual(refill.quote_era_arena(initial,profile,250)['price'],250)
  self.assertIsNone(refill.quote_era_arena(initial,profile,249))
  self.assertIsNone(refill.quote_era_arena({},profile,500))
  self.assertIsNone(refill.quote_era_arena({33:initial[33]*2},profile,500))
  initial[31]=[field(1,'ERA_ARENA')+field(2,2000000000)]
  self.assertIsNone(refill.quote_era_arena(initial,profile,500))
 def fixture(self,purchases=0):
  initial={33:[field(1,'PVE:ERA:COLISEUM:NORMAL_DIFF:TERENTATEK:DIFF01')+field(2,15)+field(3,purchases)+field(4,2000000000)]}
  profile=dict(serverTime=1900000000,currencies=[dict(type=2,quantity=500)])
  return initial,profile
 def context(self):return (None,None,None,None,dict(cap='TEST'),None,dict(remaining=0,reason='All free Coliseum attempts are used',boss='TERENTATEK',tier=1))
 def mocks(self):
  from contextlib import ExitStack
  stack=ExitStack()
  stack.enter_context(patch.object(refill.roster,'_context',return_value=self.context()))
  stack.enter_context(patch.object(refill.roster,'attempts',return_value=dict(scope='PVE:ERA:COLISEUM:NORMAL_DIFF:TERENTATEK:DIFF01',capId='TEST')))
  stack.enter_context(patch.dict(refill.roster.CAPS,TEST=dict(purchaseCost=[dict(id='PREMIUM',type=3,minQuantity=250,maxQuantity=250)])))
  return stack
 def test_exact_native_quote_and_budget_do_not_mutate_held_state(self):
  initial,profile=self.fixture();before=deepcopy(initial)
  with self.mocks():
   self.assertIsNone(refill.quote(initial,profile,249))
   self.assertEqual(refill.quote(initial,profile,250)['price'],250)
   self.assertIsNone(refill.quote(self.fixture(1)[0],profile,500))
   self.assertIsNone(refill.quote({33:initial[33]*2},profile,500))
  self.assertEqual(initial,before)
 def test_verified_purchase_requires_actual_counter_and_exact_crystal_debit(self):
  initial,profile=self.fixture();session=SimpleNamespace(_initial=initial)
  fresh=deepcopy(profile);fresh['currencies'][0]['quantity']=250
  def rpc(service,method,payload):
   self.assertEqual((service,method),('StoreRpc','ResetDailyActionCap'))
   self.assertEqual(first(decode(payload),1).decode(),'PVE:ERA:COLISEUM:NORMAL_DIFF:TERENTATEK:DIFF01')
   session._initial={33:[field(1,'PVE:ERA:COLISEUM:NORMAL_DIFF:TERENTATEK:DIFF01')+field(3,1)]}
  session.rpc=Mock(side_effect=rpc);session.account=Mock(return_value=fresh)
  with self.mocks(),patch.object(refill.roster,'status',return_value=dict(remaining=15)):
   _,result=refill.purchase(session,profile,250)
  self.assertEqual(result['crystalsSpent'],250);session.rpc.assert_called_once();session.account.assert_called_once()
 def test_missing_counter_update_stops_without_retry(self):
  initial,profile=self.fixture();session=SimpleNamespace(_initial=initial,rpc=Mock(),account=Mock(return_value=profile))
  with self.mocks(),self.assertRaises(RuntimeError):refill.purchase(session,profile,250)
  session.rpc.assert_called_once()
 def test_native_delta_and_cap_push_share_two_snapshot_owner(self):
  import smart_snapshot,account_updates
  from protocol import account_snapshot
  from snapshot_native_fixture import NativeFixture
  identity='PVE:ERA:COLISEUM:NORMAL_DIFF:TERENTATEK:DIFF01'
  class Account(NativeFixture):
   used=15;purchases=0
   def cap(self):return field(1,identity)+field(2,self.used)+field(3,self.purchases)+field(5,0)
   def initial(self):
    initial=super().initial();initial[33]=[self.cap()];return initial
   def rpc(self,service,method,payload=b''):
    if method!='ResetDailyActionCap':return super().rpc(service,method,payload)
    self.calls.append(method);self.wallet-=250;self.used=0;self.purchases+=1
    self._last_rpc_updates=[field(2,9)+field(3,field(1,self.cap()))]
    return {2:[field(2,field(1,field(1,2)+field(2,250)))]}
  @smart_snapshot.tracked(end_only=True)
  def exercise(session):
   profile=account_snapshot(session)
   profile,row=refill.purchase(session,profile,250)
   return profile,dict(results=[row],crystalsSpent=row['crystalsSpent'],error=None)
  account=Account()
  with self.mocks(),patch.object(refill.roster,'status',return_value=dict(remaining=15)),patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'):
   _,result=exercise(account)
  self.assertEqual(account.calls,['GetInitialData','ResetDailyActionCap','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['crystalsSpent'],250)
