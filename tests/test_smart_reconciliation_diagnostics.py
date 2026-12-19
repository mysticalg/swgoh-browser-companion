"""Final reconciliation reports the failed domain without changing acceptance."""
import copy,json,unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
from protocol import field,profile_from_initial
import smart_snapshot as local,farming

def unit(stars=7,level=85,gear=13,relic=3,slot='gear-a',skill=3):
 return field(1,'private-instance-marker')+field(2,'VADER:SEVEN_STAR')+field(8,stars)+field(9,level)+field(19,gear)+field(22,field(1,relic))+field(18,field(1,slot)+field(2,0))+field(16,field(1,'basic-vader')+field(2,skill))

class ReconciliationDiagnosticTests(unittest.TestCase):
 def snapshot(self,expected_initial=None,actual_initial=None):
  session=NativeFixture();expected=copy.deepcopy(expected_initial or session.initial());actual=copy.deepcopy(actual_initial or expected)
  tracker=local.LocalSnapshot(session,end_only=True);tracker.initial=expected;tracker.profile=profile_from_initial(session,expected)
  session._initial=actual;fresh=profile_from_initial(session,actual)
  return tracker,fresh

 def test_reports_currency_energy_and_inventory_values_in_one_final_failure(self):
  expected=NativeFixture().initial();expected[5][0]+=field(5,field(1,'material')+field(2,10))
  actual=copy.deepcopy(expected);actual[5]=[field(9,field(1,2)+field(2,2000))+field(5,field(1,'material')+field(2,6))]
  tracker,fresh=self.snapshot(expected,actual)
  fresh['currencies'][0].update(quantity=1999,bonus=1);fresh['serverTime']=NOW+720
  fresh['energy'][0]['current']=80
  with self.assertRaisesRegex(RuntimeError,'currency.quantity: expected 2000, actual 1999'):tracker.check(fresh)
  issues=tracker.reconciliation_issues
  self.assertIn(dict(domain='currency',field='quantity',expected=2000,actual=1999,currencyType=2),issues)
  self.assertIn(dict(domain='currency',field='bonus',expected=0,actual=1,currencyType=2),issues)
  energy=next(row for row in issues if row['domain']=='energy')
  self.assertEqual((energy['expected'],energy['actual'],energy['allowedRegeneration']),(100,80,3))
  self.assertEqual((energy['expectedMaximum'],energy['actualMaximum'],energy['expectedOverflow'],energy['actualOverflow']),(100,100,0,0))
  self.assertEqual((energy['expectedFullAt'],energy['actualFullAt']),(NOW,NOW))
  self.assertIn(dict(domain='inventory',field='quantity',expected=10,actual=6,inventoryField=5,itemId='material'),issues)

 def test_reports_unit_progress_slots_skills_and_challenge_flags(self):
  expected=NativeFixture().initial();expected[5][0]+=field(1,unit())
  expected[21]=[field(1,'quest')+field(2,5)+field(3,10)+field(4,1)]
  actual=copy.deepcopy(expected);actual[5]=[field(9,field(1,2)+field(2,2000))+field(1,unit(stars=6,level=84,gear=12,relic=2,slot='gear-b',skill=2))]
  actual[21]=[field(1,'quest')+field(2,4)+field(3,10)+field(4,0)]
  tracker,fresh=self.snapshot(expected,actual)
  with self.assertRaises(RuntimeError):tracker.check(fresh)
  fields={(row['domain'],row['field']) for row in tracker.reconciliation_issues}
  self.assertTrue({('unit','stars'),('unit','level'),('unit','gearTier'),('unit','relicProtocolTier'),('unit','gearSlot'),('unit','skillLevel'),('challenge','progress'),('challenge','claimed')}<=fields)
  self.assertNotIn('private-instance-marker',json.dumps(tracker.reconciliation_issues))

 def test_reports_refill_and_aggregate_territory_conquest_failures(self):
  expected=NativeFixture().initial();expected[33]=[field(1,farming.REFILL_CAPS[1])+field(3,1)+field(5,0)]
  actual=copy.deepcopy(expected);actual[33]=[]
  tracker,fresh=self.snapshot(expected,actual)
  with patch.object(local.territory_updates,'verify',return_value=False),patch.object(local.conquest_updates,'matches',return_value=False):
   with self.assertRaises(RuntimeError):tracker.check(fresh)
  self.assertIn(dict(domain='refill',field='purchaseCount',expected=1,actual=0,energyType=1,expectedExpireAt=0,actualExpireAt=0,expectedExpires=False,actualExpires=True,period={}),tracker.reconciliation_issues)
  self.assertIn(dict(domain='territory',field='defenseLayoutMatches',expected=True,actual=False),tracker.reconciliation_issues)
  self.assertIn(dict(domain='conquest',field='stateMatches',expected=True,actual=False),tracker.reconciliation_issues)

 def test_identity_diagnostics_do_not_expose_account_ids_or_session_values(self):
  tracker,fresh=self.snapshot();tracker.profile['allyCode']='expected-private-account';fresh['allyCode']='actual-private-account'
  tracker.session._authid='authid-secret-marker';tracker.session._token='token-secret-marker'
  with self.assertRaises(RuntimeError) as error:tracker.check(fresh)
  value=str(error.exception)+json.dumps(tracker.reconciliation_issues)
  self.assertIn('identity.account',value)
  for secret in ('expected-private-account','actual-private-account','authid-secret-marker','token-secret-marker'):self.assertNotIn(secret,value)

 def test_allowed_regeneration_and_missing_challenge_keep_existing_acceptance(self):
  tracker,fresh=self.snapshot();fresh['serverTime']=NOW+720;fresh['energy'][0]['current']=103
  tracker.session._initial[21]=[]
  tracker.check(fresh);self.assertEqual(tracker.reconciliation_issues,[])

 def test_inventory_without_energy_kinds_keeps_existing_acceptance(self):
  expected=NativeFixture().initial();expected[5][0]+=field(5,field(1,'material')+field(2,10))
  actual=copy.deepcopy(expected);actual[5]=[field(9,field(1,2)+field(2,2000))]
  tracker,fresh=self.snapshot(expected,actual);tracker.profile['energy']=[];fresh['energy']=[]
  tracker.check(fresh);self.assertEqual(tracker.reconciliation_issues,[])

 def test_detail_list_is_capped_and_reset_after_a_successful_check(self):
  tracker,fresh=self.snapshot();tracker.profile['currencies']=[dict(type=kind,quantity=1) for kind in range(1,51)];fresh['currencies']=[]
  with self.assertRaises(RuntimeError):tracker.check(fresh)
  self.assertEqual(len(tracker.reconciliation_issues),30)
  fresh['currencies']=copy.deepcopy(tracker.profile['currencies']);tracker.check(fresh)
  self.assertEqual(tracker.reconciliation_issues,[])

if __name__=='__main__':unittest.main()
