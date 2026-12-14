"""A server-derived monotonic clock closes enrollment races before dispatch."""
import unittest
from unittest.mock import patch

from test_gac_auto_setup import Session as SetupSession, events
from test_gac_setup_preview import PreviewSession
import gac_auto_setup as setup
import gac_enrollment_admission as admission


class TimedSession(SetupSession):
    def __init__(self):
        super().__init__(joined=False)
        self.server_time = 1469  # Native event starts1500, no-join duration30.


class GacEnrollmentClockTests(unittest.TestCase):
    def assert_no_mutations(self, session):
        self.assertFalse(session.saved)
        self.assertNotIn('JoinTerritoryEvent', [method for _, method, _ in session.calls])

    def test_status_response_crossing_cutoff_blocks_run_before_journal_or_join(self):
        session = TimedSession()
        original = session.rpc
        def rpc(service, method, request=b''):
            result = original(service, method, request)
            if method == 'GetTerritoryMapStatuses':
                session.server_time = 1470
            return result
        session.rpc = rpc
        with patch.object(setup, '_journal_for', side_effect=AssertionError('No journal after closed window')):
            _, result = setup.run(session)
        self.assertIn('opt-in window has closed', result['admission']['reason'])
        self.assert_no_mutations(session)

    def test_preview_uses_server_time_from_status_response_and_sends_only_two_queries(self):
        session = PreviewSession()
        session.server_time = 1469
        original = session.rpc
        def rpc(service, method, request=b''):
            result = original(service, method, request)
            if method == 'GetTerritoryMapStatuses':
                session.server_time = 1470
            return result
        session.rpc = rpc
        _, result = setup.preview(session)
        self.assertGreaterEqual(result['serverTime'], 1470)
        self.assertFalse(result['candidates'][0]['admission']['eligible'])
        self.assertIn('opt-in window has closed', result['candidates'][0]['admission']['reason'])
        self.assertEqual(session.calls, ['GetEvents', 'GetTerritoryMapStatuses'])

    def test_event_query_clock_refresh_can_reveal_a_newly_visible_signup(self):
        session = TimedSession()
        session.server_time = 1199
        original = session.rpc
        def rpc(service, method, request=b''):
            if method == 'GetEvents':
                session.calls.append((service, method, request))
                session.server_time = 1200
                value = events(False)
                from protocol import decode, field, first
                event = decode(first(value, 1))
                instance = decode(first(event, 10))
                instance[4] = [1200]
                event[10] = [b''.join(field(k, v) for k, values in instance.items() for v in values)]
                return {1: [b''.join(field(k, v) for k, values in event.items() for v in values)]}
            return original(service, method, request)
        session.rpc = rpc
        with patch.object(setup, '_journal_for', side_effect=setup.SetupBlocked('Visible signup reached journal gate')):
            _, result = setup.run(session)
        self.assertIn('Visible signup', result['results'][0]['reason'])
        self.assertIn('GetTerritoryMapStatuses', [method for _, method, _ in session.calls])
        self.assert_no_mutations(session)

    def test_monotonic_elapsed_during_criteria_blocks_join_without_a_new_rpc(self):
        session = TimedSession()
        monotonic = [100.0]
        original = admission._criteria_decision
        def criteria(*args):
            result = original(*args)
            monotonic[0] = 102.0
            return result
        with patch.object(setup.time, 'monotonic', side_effect=lambda: monotonic[0]), \
             patch.object(admission, '_criteria_decision', side_effect=criteria), \
             patch.object(setup, '_journal_for', side_effect=AssertionError('No journal after criteria cutoff')):
            _, result = setup.run(session)
        self.assertIn('opt-in window has closed', result['admission']['reason'])
        self.assert_no_mutations(session)

    def test_journal_checks_crossing_cutoff_are_reassessed_before_starting_entry(self):
        session = TimedSession()
        monotonic = [100.0]
        class Journal(setup.SetupJournal):
            def state(self, key):
                result = super().state(key)
                monotonic[0] = 102.0
                return result
        journal = session._gac_auto_setup_journal = Journal()
        with patch.object(setup.time, 'monotonic', side_effect=lambda: monotonic[0]):
            _, result = setup.run(session)
        self.assertIn('opt-in window has closed', result['admission']['reason'])
        self.assertEqual(journal.read(), {})
        self.assert_no_mutations(session)

    def test_durable_start_write_crossing_cutoff_is_marked_known_unsent_before_dispatch(self):
        session = TimedSession()
        monotonic = [100.0]
        class Journal(setup.SetupJournal):
            def mark(self, key, state, **facts):
                super().mark(key, state, **facts)
                if state == 'starting':
                    monotonic[0] = 102.0
        journal = session._gac_auto_setup_journal = Journal()
        journal.mark('unrelated-rejection', 'rejected', nativeCode=9)
        with patch.object(setup.time, 'monotonic', side_effect=lambda: monotonic[0]):
            _, result = setup.run(session)
        self.assertIn('opt-in window has closed', result['admission']['reason'])
        rows = list(journal.read().values())
        self.assertEqual(len(rows), 2)
        self.assertEqual(journal.read()['unrelated-rejection']['state'], 'rejected')
        unsent = next(row for row in rows if row['state'] == 'not-sent')
        self.assertFalse(unsent['nativeRequestSent'])
        self.assert_no_mutations(session)


if __name__ == '__main__':
    unittest.main()
