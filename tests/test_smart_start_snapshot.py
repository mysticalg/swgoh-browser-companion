"""Slow read-only prechecks renew an initial read without bypassing guards."""
import copy,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import smart_snapshot as snapshots
from protocol import field
from snapshot_policy import expected_final_snapshots

class SmartStartSnapshotTests(unittest.TestCase):
 def session(self):
  initial={1:[b'player'],2:[field(19,123456789)]};profile={'allyCode':'123456789'}
  return SimpleNamespace(_initial=initial,_smart_start_snapshot=(profile,copy.deepcopy(initial),1,{'fullAccountReads':0}),
   _account_read_cache='old',_account_enriched_cache='old')

 def renew(self,session,*,now=40,error=None,profile=None):
  with patch.object(snapshots,'native_session',return_value=True),patch.object(snapshots.time,'monotonic',return_value=now),patch.object(snapshots,'account_snapshot',return_value=profile or {'allyCode':'123456789'},side_effect=error) as read:
   value=snapshots.renew_start_snapshot(session)
  return value,read

 def test_aged_unchanged_handoff_uses_one_new_read_and_records_it(self):
  session=self.session();value,read=self.renew(session)
  self.assertTrue(value);read.assert_called_once_with(session)
  self.assertIsNone(session._account_read_cache);self.assertIsNone(session._account_enriched_cache)
  self.assertEqual(session._smart_start_snapshot[2],40);self.assertEqual(session._smart_initial_renewals,1)
  self.assertEqual(expected_final_snapshots({'initialRenewalSnapshots':1}),3)

 def test_fresh_handoff_keeps_the_normal_two_snapshots(self):
  session=self.session();value,read=self.renew(session,now=20)
  self.assertFalse(value);read.assert_not_called();self.assertEqual(session._account_read_cache,'old')

 def test_changed_initial_state_is_never_rebased(self):
  session=self.session();session._initial[5]=[b'changed']
  value,read=self.renew(session);self.assertFalse(value);read.assert_not_called()

 def test_active_mutation_owner_is_never_rebased(self):
  session=self.session();session._smart_snapshot=object()
  value,read=self.renew(session);self.assertFalse(value);read.assert_not_called()

 def test_failed_read_is_not_retried_or_given_a_fresh_seed(self):
  session=self.session()
  with self.assertRaises(TimeoutError):self.renew(session,error=TimeoutError())
  self.assertIsNone(session._smart_start_snapshot)

 def test_changed_account_identity_stops_before_smart(self):
  session=self.session()
  with self.assertRaisesRegex(RuntimeError,'Account identity changed'):
   self.renew(session,profile={'allyCode':'987654321'})
  self.assertIsNone(session._smart_start_snapshot)

if __name__=='__main__':unittest.main()
