"""Smart fills six owned slots in one native request before raising the tier."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from protocol import field,decode,first,account_snapshot
import actions,account_updates,smart_snapshot as local,upgrades

class GearSession(NativeFixture):
 def __init__(self):
  super().__init__();self.gear_tier=1;self.pieces=6;self.slots=[];self.slot_requests=[]
 def unit(self):
  return field(1,'unit')+field(2,'OLDBENKENOBI:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,self.gear_tier)+b''.join(field(18,field(1,'gear')+field(2,slot)) for slot in self.slots)
 def initial(self):
  initial=super().initial();initial[5]=[field(1,self.unit())+field(10,field(1,'gear')+field(2,self.pieces))+field(9,field(1,2)+field(2,self.wallet))];return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('SlotEquipment','TierUpUnit'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];request=decode(payload)
  if method=='SlotEquipment':
   slots=[first(decode(raw),2) for raw in request[2]];self.slot_requests.append(slots)
   if self.options.get('partial'):self.slots+=slots[:-1]
   else:self.slots+=slots
   self.pieces-=len(slots)
   debit=field(2,field(13,field(1,'gear')+field(2,len(slots))))
  else:
   if len(set(self.slots))!=6:raise AssertionError('Tier raised before all six slots were filled')
   self.gear_tier=first(request,2);self.slots=[];debit=b''
  return {1:[field(1,field(2,self.unit()))+debit]}

class SmartGearSlotTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(account_updates,'publish'))
  self.stack.enter_context(patch.object(account_updates,'operation_scope',return_value='gear-slots-fixture'))
  self.stack.enter_context(patch.dict(upgrades.DATA['units'],{'OLDBENKENOBI':{'1':['gear']*6}}))
  self.stack.enter_context(patch.dict(upgrades.DATA['equipment'],{'gear':{'level':1,'rarity':0}}))
 def run_upgrade(self,session):
  @local.tracked(end_only=True)
  def run(session):
   return upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=0),lambda _:None,requirements=[dict(base='OLDBENKENOBI',name='Old Ben',kind='gear',target=2)],max_actions=2)
  return run(session)
 def test_six_slots_use_one_request_then_one_tier_up_and_two_snapshots(self):
  session=GearSession();profile,result=self.run_upgrade(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.slot_requests,[[0,1,2,3,4,5]])
  self.assertEqual(session.calls,['GetInitialData','SlotEquipment','TierUpUnit','GetInitialData'])
  self.assertEqual(session.pieces,0);self.assertEqual(profile['roster'][0]['gear'],2)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['results'][0]['slotsEquipped'],6)
 def test_partial_slot_receipt_stops_before_raising_tier(self):
  session=GearSession();session.options['partial']=True
  _,result=self.run_upgrade(session)
  self.assertIsNotNone(result['error'])
  self.assertEqual(session.slot_requests,[[0,1,2,3,4,5]])
  self.assertNotIn('TierUpUnit',session.calls)
  self.assertEqual(session.calls.count('GetInitialData'),2)

if __name__=='__main__':unittest.main()
