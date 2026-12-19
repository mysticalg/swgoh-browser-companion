"""Native opt-in timing is separate from the multi-day tournament duration."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from snapshot_native_fixture import NativeFixture
from protocol import decode, field, first
from test_gac_enrollment_admission import event, native_status
import account_updates
import gac_auto_setup as setup
import gac_enrollment_admission as admission
import smart_snapshot as local


class GacEnrollmentWindowTests(unittest.TestCase):
    def candidate(self, **kwargs):
        return admission.event_instances(event(start=2000, display_start=1000, **kwargs))[0]

    def assess(self, candidate, now, response=None):
        return admission.assess(candidate, native_status() if response is None else response,
                                profile=dict(level=85, serverTime=now), now=now)

    def test_visible_before_start_opt_in_requires_canonical_status_and_native_cutoff(self):
        candidate = self.candidate()
        self.assertEqual(len(admission.event_instances(event(start=2000, display_start=1000), now=1969)), 1)
        result = self.assess(candidate, 1969)
        self.assertTrue(result['eligible'])
        self.assertEqual(result['enrollmentWindow']['optInEndAt'], 1970)
        self.assertEqual(result['enrollmentWindow']['noJoinDuration'], 30)
        self.assertTrue(result['enrollmentWindow']['verified'])
        for now in (1970, 1999, 2000, 3000):
            with self.subTest(now=now):
                result = self.assess(candidate, now)
                self.assertFalse(result['eligible'])
                self.assertIn('opt-in window has closed', result['reason'])

    def test_future_listing_without_visible_window_or_canonical_status_never_admits(self):
        candidate = self.candidate()
        for candidate, response, reason in (
            (candidate, {4: []}, 'canonical native tournament status is absent'),
            (dict(candidate, displayStartAt=0), native_status(), 'not started'),
            (dict(candidate, displayStartAt=1980), native_status(), 'not started'),
            (dict(candidate, territoryMapId='unknown-map'), native_status(), 'no-join duration is unavailable'),
        ):
            with self.subTest(reason=reason):
                result = self.assess(candidate, 1969, response)
                self.assertFalse(result['eligible'])
                self.assertIn(reason, result['reason'])
        self.assertEqual(admission.event_instances(event(start=2000, display_start=1980), now=1969), [])

    def test_known_closed_window_is_precise_even_when_the_server_has_no_status(self):
        candidate = dict(self.candidate(), startAt=1796853600, endAt=1797372000,
                         displayStartAt=1796767200, territoryMapId='4zone_5v5_ga2_c3s1_86a')
        result = self.assess(candidate, 1797226549, {4: []})
        self.assertFalse(result['eligible'])
        self.assertIn('opt-in window has closed', result['reason'])
        self.assertEqual(result['enrollmentWindow']['optInEndAt'], 1796853570)

    def test_unknown_or_invalid_duration_is_never_assumed_zero(self):
        candidate = self.candidate()
        for duration in (None, -1, True, '30'):
            with self.subTest(duration=duration), patch.dict(admission._NO_JOIN_DURATIONS,
                                                           {candidate['territoryMapId']: duration}):
                result = self.assess(candidate, 1969)
                self.assertFalse(result['eligible'])
                self.assertIn('no-join duration is unavailable', result['reason'])

    def test_native_opponent_assignment_closes_opt_in_before_calendar_cutoff(self):
        candidate = self.candidate()
        response = native_status()
        status = decode(response[4][0])
        match = first(status, 2) + field(16, field(1, 'not-returned-publicly'))
        response = {4: [field(1, candidate['statusId']) + field(2, match) + field(3, 1)]}
        result = self.assess(candidate, 1969, response)
        self.assertFalse(result['eligible'])
        self.assertIn('assigned an opponent', result['reason'])

    def test_existing_joined_status_does_not_reenter_or_depend_on_opt_in_duration(self):
        candidate = dict(self.candidate(), territoryMapId='unknown-map', displayStartAt=0)
        result = self.assess(candidate, 3000, native_status(joined=True, state=2))
        self.assertTrue(result['eligible'])
        self.assertEqual(result['action'], 'already-joined')
        self.assertNotIn('enrollmentWindow', result)

    def test_closed_window_smart_skip_keeps_rejected_journal_and_exactly_two_snapshots(self):
        class Session(NativeFixture):
            def rpc(self, service, method, payload=b''):
                if method == 'GetEvents':
                    self.calls.append(method)
                    return event(start=1796853600, end=1797372000, display_start=1796767200)
                if method == 'GetTerritoryMapStatuses':
                    self.calls.append(method)
                    return {4: []}
                return super().rpc(service, method, payload)
        session = Session()
        journal = session._gac_auto_setup_journal = setup.SetupJournal()
        journal.mark('previous', 'rejected', nativeCode=9)
        before = dict(journal.read())
        @local.tracked(end_only=True)
        def run(session):
            return setup.run(session)
        with ExitStack() as stack:
            stack.enter_context(patch.object(account_updates, 'publish'))
            stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='closed-gac-fixture'))
            stack.enter_context(patch.object(setup, '_journal_for', side_effect=AssertionError('No journal change')))
            _, result = run(session)
        self.assertIsNone(result['error'], result)
        self.assertIn('opt-in window has closed', result['admission']['reason'])
        self.assertEqual(session.calls, ['GetInitialData', 'GetEvents', 'GetTerritoryMapStatuses', 'GetInitialData'])
        self.assertEqual(result['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(result['snapshotStats']['fallbacks'], 0)
        self.assertEqual(journal.read(), before)


if __name__ == '__main__':
    unittest.main()
