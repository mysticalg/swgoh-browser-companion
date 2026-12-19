"""Native battle entry/finish receipts inside the two-snapshot Smart scope."""
import unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW,IDENTIFIER
import actions,account_updates,smart_snapshot as local,activities,events
from protocol import field,decode,first,profile_from_initial,account_snapshot

DATA=field(1,123)+field(10,0)
BANNERS=field(7,20)+field(8,10)
CAP_ID='ERA_ARENA_BATTLE_CAP'

def cap(used=1,expiry=NOW+1000):return field(1,CAP_ID)+field(2,used)+field(4,expiry)+field(5,1)
def current(profile,kind):return next(e['current'] for e in profile['energy'] if e['type']==kind)

class BattleReceiptTests(unittest.TestCase):
 def snapshot(self,initial=None):
  session=NativeFixture();session._initial=initial if initial is not None else session.initial();session._last_rpc_updates=[]
  tracker=local.LocalSnapshot(session,end_only=True);tracker.observe(profile_from_initial(session,session._initial))
  return session,tracker

 def test_known_free_battle_types_accept_data_only_entry(self):
  for kind in (2,3,9,11,12):
   with self.subTest(kind=kind):
    session,tracker=self.snapshot()
    request=field(7,kind)+(field(6,'fixture-event:instance')+field(11,'1') if kind==9 else b'')
    tracker.apply('BattleRpc','BattleStart',request,{1:[DATA]})
    self.assertTrue(tracker.valid,tracker.stop_reason)
    self.assertEqual(tracker.stats['fallbacks'],0)

 def test_data_only_entry_rejects_unknown_or_unpriced_energy_modes(self):
  for kind in (1,4,5,10,13,99):
   with self.subTest(kind=kind):
    session,tracker=self.snapshot()
    tracker.apply('BattleRpc','BattleStart',field(7,kind),{1:[DATA]})
    self.assertFalse(tracker.valid)

 def test_pve_empty_inventory_receipt_cannot_hide_unknown_energy(self):
  session,tracker=self.snapshot()
  tracker.apply('BattleRpc','BattleStart',field(7,1),{1:[DATA],2:[field(1,b'')]})
  self.assertFalse(tracker.valid)
  self.assertIn('energy costs',tracker.stop_reason)

 def test_known_pve_mission_cost_is_deducted_without_player_reply(self):
  session,tracker=self.snapshot();key=activities.mission_key(decode(IDENTIFIER))
  mission=dict(cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])
  with patch.dict(activities.MISSIONS,{key:mission}):
   tracker.apply('BattleRpc','BattleStart',field(7,1)+field(1,IDENTIFIER),{1:[DATA]})
  self.assertTrue(tracker.valid,tracker.stop_reason)
  self.assertEqual(current(tracker.profile,1),94)

 def test_returned_energy_handles_unknown_mission_without_guessing_cost(self):
  session,tracker=self.snapshot();player=decode(session.player())
  player[4]=[field(1,1)+field(2,NOW+20*360)+field(3,100)+field(4,360)]
  tracker.apply('BattleRpc','BattleStart',field(7,1),{1:[DATA],5:[local.encode(player)]})
  self.assertTrue(tracker.valid,tracker.stop_reason)
  self.assertEqual(current(tracker.profile,1),80)

 def test_era_attempt_is_counted_once_and_banners_finish_updates_status(self):
  session,tracker=self.snapshot();session._initial[33]=[cap(4)]
  tracker.apply('BattleRpc','BattleStart',field(7,12),{1:[DATA]})
  self.assertTrue(tracker.valid,tracker.stop_reason)
  self.assertEqual(first(decode(session._initial[33][0]),2),5)
  tracker.apply('BattleRpc','BattleFinish',field(7,12)+field(3,1),{27:[BANNERS],16:[field(1,123)]})
  self.assertTrue(tracker.valid,tracker.stop_reason)
  self.assertEqual(first(decode(session._initial[33][0]),2),5)
  arena=decode(first(decode(session._initial[87][0]),4,b''))
  self.assertEqual(first(arena,10),1);self.assertEqual(first(arena,7),123)

 def test_native_cap_push_overrides_prediction_and_expired_counter_restarts(self):
  for old,expiry,expected in ((1,NOW+1000,2),(4,NOW-1,1)):
   with self.subTest(expiry=expiry):
    session,tracker=self.snapshot();session._initial[33]=[cap(old,expiry)]
    if expiry>NOW:session._last_rpc_updates=[field(2,'DAILYACTIONCAPSTATUSUPDATE')+field(3,field(1,cap(expected)))]
    tracker.apply('BattleRpc','BattleStart',field(7,12),{1:[DATA]})
    self.assertTrue(tracker.valid,tracker.stop_reason)
    self.assertEqual(first(decode(session._initial[33][0]),2),expected)
    import era_arena
    self.assertEqual(era_arena.status(session._initial,NOW)['used'],expected)

 def test_era_banners_are_not_accepted_for_another_battle_type(self):
  session,tracker=self.snapshot()
  tracker.apply('BattleRpc','BattleFinish',field(7,1),{27:[BANNERS]})
  self.assertFalse(tracker.valid)

 def test_arena_attempt_record_is_decremented_once_or_replaced_by_native_energy(self):
  squad=field(1,field(1,'owned')+field(2,'fixture:ONE_STAR'))
  for returned in (False,True):
   with self.subTest(returned=returned):
    session,tracker=self.snapshot();player=decode(session.player())
    player.setdefault(4,[]).append(field(1,2)+field(2,NOW)+field(3,5)+field(4,86400))
    session._initial[2]=[local.encode(player)];response={1:[DATA]}
    if returned:
     player[4][-1]=field(1,2)+field(2,NOW+86400)+field(3,5)+field(4,86400)
     response[5]=[local.encode(player)]
    with patch.dict(events.UNITS,{'fixture':dict(type=1)}):
     tracker.apply('BattleRpc','BattleStart',field(7,2)+field(4,squad),response)
    self.assertTrue(tracker.valid,tracker.stop_reason)
    self.assertEqual(current(tracker.profile,2),4)

 def test_real_native_era_start_and_banners_finish_keep_two_downloads(self):
  class EraReceipt(NativeFixture):
   attempts=0
   participated=False
   def initial(self):
    initial=super().initial();initial[33]=[cap(self.attempts)]
    initial[87]=[field(4,field(10,int(self.participated)))]
    return initial
   def rpc(self,service,method,payload=b''):
    if method not in ('BattleStart','BattleFinish'):return super().rpc(service,method,payload)
    self.calls.append(method);self._last_rpc_updates=[]
    if method=='BattleStart':self.attempts+=1;return {1:[DATA]}
    self.participated=True;return {27:[BANNERS]}
  session=EraReceipt()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('BattleRpc','BattleStart',field(7,12))
   session.rpc('BattleRpc','BattleFinish',field(7,12)+field(3,1))
   return account_snapshot(session),dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='era-battle-fixture'):
   _,result=run(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','BattleStart','BattleFinish','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['localUpdates'],2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

if __name__=='__main__':unittest.main()
