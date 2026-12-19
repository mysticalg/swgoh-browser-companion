"""Native read-only lookups preserve Smart state and still consume pushes."""
import unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
import account_updates,smart_snapshot as local
from protocol import field,account_snapshot,first,decode

QUERIES=(('ConquestRpc','GetConquestDynamicPreview'),('SagaRpc','EraArenaMatchmaking'))

class QuerySession(NativeFixture):
 def rpc(self,service,method,payload=b''):
  if (service,method) not in QUERIES:return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if self.options.get('push'):
   self.quest+=1
   update=field(1,field(1,'fixture-quest')+field(2,self.quest)+field(3,10))
   self._last_rpc_updates=[field(2,7)+field(3,update)]
  return {1:[field(1,field(1,'fixture-opponent'))]} if method=='EraArenaMatchmaking' else {}

class SmartReadOnlyQueryTests(unittest.TestCase):
 def test_postfinal_native_push_preserves_confirmed_state_without_third_snapshot(self):
  class Account(QuerySession):
   def initial(self):
    result=super().initial();result[22]=[NOW+86400];return result
  session=Account();session.options['push']=True
  @local.tracked(end_only=True)
  def run(session):return account_snapshot(session),dict(error=None)
  def final_lookup(session,profile):session.rpc('SagaRpc','EraArenaMatchmaking',field(1,0))
  with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='postfinal-native-query'),patch('coliseum.reconcile',side_effect=final_lookup):
   profile,result=run(session)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(profile['snapshotSource'],'final-account-and-native-updates')
  self.assertFalse(profile['pendingReconciliation'])
  self.assertEqual(first(decode(session._initial[21][0]),2),1)
 def test_identical_postfinal_native_echo_does_not_downgrade_snapshot(self):
  class Account(QuerySession):
   def initial(self):
    result=super().initial();result[22]=[NOW+86400];return result
   def rpc(self,service,method,payload=b''):
    response=super().rpc(service,method,payload)
    if method=='EraArenaMatchmaking':self._last_rpc_updates=[field(2,7)+field(3,field(1,self._initial[21][0]))]
    return response
  session=Account()
  @local.tracked(end_only=True)
  def run(session):return account_snapshot(session),dict(error=None)
  with patch.object(account_updates,'publish',side_effect=lambda session,profile:profile.update(snapshotSource='account-snapshot',pendingReconciliation=False)),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='postfinal-native-echo'),patch('coliseum.reconcile',side_effect=lambda session,profile:session.rpc('SagaRpc','EraArenaMatchmaking',field(1,0))):
   profile,result=run(session)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['localUpdates'],0)
  self.assertEqual(profile['snapshotSource'],'account-snapshot')
  self.assertFalse(profile['pendingReconciliation'])
 def test_queries_keep_the_local_snapshot_and_apply_envelope_updates(self):
  session=QuerySession();session.options['push']=True
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   for index,pair in enumerate(QUERIES,1):
    session.rpc(*pair)
    self.assertTrue(session._smart_snapshot.valid)
    self.assertFalse(session._smart_snapshot.write_attempted)
    self.assertEqual(first(decode(session._initial[21][0]),2),index)
    account_snapshot(session)
   return account_snapshot(session),dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='read-only-query-fixture'):
   _,result=run(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  for _,method in QUERIES:self.assertEqual(session.calls.count(method),1)

 def test_donation_request_list_is_not_exempted_from_inventory_projection(self):
  # Its ExchangeDonationStatus.field5 can itself carry an InventoryDelta.
  self.assertNotIn(('GuildRpc','GetExchangeDonationRequests'),account_updates.READ_ONLY_RPC)

 def test_status_energy_observation_is_not_ignored_as_a_pure_read(self):
  self.assertNotIn(('ConquestRpc','GetConquestStatus'),account_updates.READ_ONLY_RPC)

 def test_only_normal_era_opponent_lookups_are_read_only(self):
  pair=('SagaRpc','EraArenaMatchmaking')
  for payload in (b'',field(1,0)):
   self.assertTrue(account_updates.read_only_rpc(pair,payload))
  for payload in (field(1,1),field(1,0)+field(1,0),field(2,0),field(1,b''),b'\x08'):
   self.assertFalse(account_updates.read_only_rpc(pair,payload))

 def test_era_reroll_keeps_mutation_handling_and_stops_without_a_receipt_adapter(self):
  session=QuerySession()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('SagaRpc','EraArenaMatchmaking',field(1,1))
   return account_snapshot(session),dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='era-reroll-fixture'):
   _,result=run(session)
  self.assertIsNotNone(result['error'])
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],1)

if __name__=='__main__':unittest.main()
