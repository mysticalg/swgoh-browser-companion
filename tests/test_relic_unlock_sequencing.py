"""Native relic unlock precedes paid R1 and uses the same two Smart snapshots."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from protocol import field,decode,first,account_snapshot,RpcError
import account_updates,smart_snapshot as local,upgrades,farming

REQUIREMENTS=[dict(base='OLDBENKENOBI',name='Old Ben',kind='relic',target=1)]

class RelicSession(NativeFixture):
 def __init__(self):
  super().__init__();self.level=43;self.tier=1;self.credits=10000;self.materials=40;self.targets=[]
 def unit(self):
  return field(1,'unit')+field(2,'OLDBENKENOBI:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)+field(22,field(1,self.tier))
 def initial(self):
  initial=super().initial()
  initial[5]=[field(1,self.unit())+field(5,field(1,'SCV_001')+field(2,self.materials))+field(9,field(1,1)+field(2,self.credits))+field(9,field(1,2)+field(2,self.wallet))]
  return initial
 def rpc(self,service,method,payload=b''):
  if method!='PromoteRelic':return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];target=first(decode(payload),2);self.targets.append(target)
  if target!=self.tier+1:raise RpcError(9)
  if self.options.get('rejectUnlock'):raise RpcError(9)
  self.tier=target
  if target==3:
   self.credits-=10000;self.materials-=40
   debit=field(2,field(1,field(1,1)+field(2,10000))+field(4,field(1,'SCV_001')+field(2,40)))
  else:debit=b''
  # Missing authoritative owned-unit data must never authorize paid R1.
  credit=b'' if self.options.get('missingUnitReceipt') else field(1,field(2,self.unit()))
  return {1:[credit+debit]}

class RelicUnlockSequencingTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(account_updates,'publish'))
  self.stack.enter_context(patch.object(account_updates,'operation_scope',return_value='relic-unlock-fixture'))

 def run_upgrades(self,session,budget=10000):
  @local.tracked(end_only=True)
  def run(session):
   return upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=budget),lambda _:None,requirements=REQUIREMENTS,max_actions=3)
  return run(session)

 def test_locked_relic_is_unlocked_before_a_paid_r1_upgrade_with_two_reads(self):
  session=RelicSession();profile,result=self.run_upgrades(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.targets,[2,3]);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['creditsSpent'],10000);self.assertEqual(session.materials,0)
  self.assertEqual(farming.balance(profile,1),0);self.assertEqual(profile['roster'][0]['relic'],1)

 def test_unlock_does_not_require_paid_tier_materials_or_credit_budget(self):
  session=RelicSession();session.credits=0;session.materials=0
  profile,result=self.run_upgrades(session,budget=0)
  self.assertIsNone(result['error'],result);self.assertEqual(session.targets,[2])
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['creditsSpent'],0);self.assertEqual(session.credits,0);self.assertEqual(session.materials,0)
  self.assertEqual(profile['roster'][0]['relic'],0)

 def test_already_unlocked_relic_starts_at_paid_r1(self):
  session=RelicSession();session.tier=2
  _,result=self.run_upgrades(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.targets,[3])
  self.assertEqual(session.calls.count('GetInitialData'),2)

 def test_missing_unlock_unit_receipt_stops_before_paid_r1(self):
  session=RelicSession();session.options['missingUnitReceipt']=True
  _,result=self.run_upgrades(session)
  self.assertIsNotNone(result['error']);self.assertEqual(session.targets,[2])
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.credits,10000);self.assertEqual(session.materials,40)

 def test_rejected_unlock_is_not_retried_or_followed_by_paid_r1(self):
  session=RelicSession();session.options['rejectUnlock']=True
  _,result=self.run_upgrades(session)
  self.assertIsNotNone(result['error']);self.assertEqual(session.targets,[2])
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.credits,10000);self.assertEqual(session.materials,40)

if __name__=='__main__':unittest.main()
