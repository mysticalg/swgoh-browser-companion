"""Smart's automatic refills keep the single complete local receipt projection."""
import unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
import actions,account_updates,smart_snapshot as local,energy_refills,farming
from protocol import field,decode,first,account_snapshot

CAP=farming.REFILL_CAPS[1]
CAP_UPDATE=field(1,CAP)+field(3,1)+field(4,NOW+1000)+field(5,1)

class PushRefill(NativeFixture):
 def initial(self):
  initial=super().initial()
  if self.counts.get(1):initial[33]=[CAP_UPDATE]
  return initial
 def rpc(self,service,method,payload=b''):
  response=super().rpc(service,method,payload)
  if method=='RefreshEnergy':
   self.quest=2
   challenge=field(1,'fixture-quest')+field(2,2)+field(3,10)
   self._last_rpc_updates=[field(2,'CHALLENGEUPDATE')+field(3,field(1,challenge)),field(2,'DAILYACTIONCAPSTATUSUPDATE')+field(3,field(1,CAP_UPDATE))]
  return response

class SmartRefillLocalStateTests(unittest.TestCase):
 def test_refill_keeps_challenge_and_cap_pushes_without_double_resources(self):
  session=PushRefill()
  @local.tracked(end_only=True)
  def run(session):
   profile=account_snapshot(session);quote=farming.refill_quote(session._initial,1,profile['serverTime'])
   fresh,source=energy_refills.confirmed_purchase(session,profile,1,quote)
   self.assertEqual(source,'response')
   self.assertIs(session._initial,session._smart_snapshot.initial)
   self.assertEqual(first(decode(session._initial[21][0]),2),2)
   self.assertEqual(session._initial[33],[CAP_UPDATE])
   self.assertEqual((farming.balance(fresh,2),farming.energy(fresh,1)),(1950,220))
   self.assertEqual(farming.refill_quote(session._initial,1,fresh['serverTime'])['purchases'],1)
   session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'))
   self.assertEqual(first(decode(session._initial[21][0]),2),2)
   return account_snapshot(session),dict(error=None)
  # Smart must never enter the standalone second resource-only publisher.
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='smart-refill-push'),patch.object(energy_refills._manual_receipt,'project',side_effect=AssertionError('Second projection')),patch.object(energy_refills._manual_receipt,'publish',side_effect=AssertionError('Second publish')):
   _,result=run(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','RefreshEnergy','ClaimChallenge','GetInitialData'])
  self.assertEqual(result['crystalsSpent'],50)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_invalid_local_refill_stops_without_second_projection_or_extra_read(self):
  session=NativeFixture();session.options['unknown']=True
  @local.tracked(end_only=True)
  def run(session):
   profile=account_snapshot(session);quote=farming.refill_quote(session._initial,1,profile['serverTime'])
   with self.assertRaises(local.LocalStateUnavailable):energy_refills.confirmed_purchase(session,profile,1,quote)
   return profile,dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='smart-refill-invalid'),patch.object(energy_refills._manual_receipt,'project',side_effect=AssertionError('Second projection')):
   _,result=run(session)
  self.assertIsNotNone(result['error'])
  self.assertEqual(session.calls,['GetInitialData','RefreshEnergy','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)

if __name__=='__main__':unittest.main()
