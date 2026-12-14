"""Grand Arena's account feature unlock is independent of visible events."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from test_gac_enrollment_admission import event,native_status
from test_gac_auto_setup import Session as GacSession
from protocol import field
import account_updates,gac_enrollment_admission as admission,gac_auto_setup as setup,smart_snapshot as local

class GacFeatureUnlockTests(unittest.TestCase):
 def test_visible_unjoined_event_cannot_admit_accounts_below_native_level_85(self):
  candidate=admission.event_instances(event(),now=1000)[0]
  for level in (43,44,46,47,81,84):
   with self.subTest(level=level):
    result=admission.assess(candidate,{4:[]},profile=dict(serverTime=1000,level=level))
    self.assertFalse(result['eligible']);self.assertIn('player level 85',result['reason'])
    self.assertEqual(result['featureUnlock']['requirementId'],'feature-unlock-territorytournament-table')
  self.assertTrue(admission.assess(candidate,native_status(),profile=dict(serverTime=1000,level=85))['eligible'])

 def test_level_can_come_from_the_held_native_player_record_but_cannot_be_guessed(self):
  self.assertTrue(admission.feature_admission({2:[field(3,85)]},{})['eligible'])
  self.assertFalse(admission.feature_admission({2:[field(3,44)]},{})['eligible'])
  for profile in ({},{'level':True},{'level':'85'}):
   self.assertFalse(admission.feature_admission({},profile)['eligible'])

 def test_low_level_setup_never_queries_events_joins_or_touches_a_rejected_journal(self):
  session=GacSession(joined=False);base_account=session.account
  def account():return dict(base_account(),level=44)
  session.account=account
  journal=session._gac_auto_setup_journal=setup.SetupJournal();journal.mark('existing-rejection','rejected',nativeCode=9)
  before=dict(journal.read())
  _,result=setup.run(session)
  self.assertIsNone(result['error']);self.assertFalse(result['admission']['eligible'])
  self.assertEqual(session.calls,[]);self.assertEqual(journal.read(),before)

 def test_smart_low_level_gac_skip_still_uses_exactly_two_snapshots(self):
  session=NativeFixture();session.level=47
  @local.tracked(end_only=True)
  def run(session):return setup.run(session)
  with ExitStack() as stack:
   stack.enter_context(patch.object(account_updates,'publish'))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='gac-feature-gate-fixture'))
   stack.enter_context(patch.object(setup,'_journal_for',side_effect=AssertionError('Feature-locked account must not touch enrollment journal')))
   _,result=run(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

if __name__=='__main__':unittest.main()
