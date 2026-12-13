import copy
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from protocol import field
from daily_reset import daily_reset_metadata, attach, reconcile_cached

NOW = int(datetime(2027, 1, 15, tzinfo=timezone.utc).timestamp())
CATALOGUE = {'challenges': {'daily-a': {'type': 1}, 'daily-b': {'type': 1},
                         'episode': {'type': 9}, 'event': {'type': 2},
                         'not-int-type': {'type': True}}}


def quest(identity, expiry, claimed=False):
    return field(1, identity) + field(2, 5) + field(3, 5) + field(4, int(claimed)) + field(5, expiry)


def initial(code='111222333', records=None):
    return {2: [field(19, int(code))], 21: records or []}


class DailyResetTests(unittest.TestCase):
    def test_explicit_native_reset_survives_empty_claimed_daily_records(self):
        state = initial(); state[22] = [(NOW + 19 * 3600 + 22 * 60) * 1000]
        result = daily_reset_metadata(state, NOW)
        self.assertEqual(result['dailyResetAt'] - NOW, 19 * 3600 + 22 * 60)
        self.assertEqual(result['dailyResetSource'], 'native-challenge-reset-time')
        self.assertEqual(result['dailyResetQuestIds'], [])
        state[21] = [quest('daily-a', NOW + 10)]
        self.assertEqual(daily_reset_metadata(state, NOW, CATALOGUE), result)

    def test_accounts_keep_different_six_and_twenty_three_utc_boundaries(self):
        morning = dict(allyCode='111222333', serverTime=NOW)
        evening = dict(allyCode='444555666', serverTime=NOW)
        attach(initial(records=[quest('daily-a', NOW + 6 * 3600)]), morning, CATALOGUE)
        attach(initial('444555666', [quest('daily-a', NOW + 23 * 3600)]), evening, CATALOGUE)
        self.assertEqual(morning['dailyResetAt'], NOW + 6 * 3600)
        self.assertEqual(evening['dailyResetAt'], NOW + 23 * 3600)
        self.assertTrue(morning['dailyResetVerified']); self.assertTrue(evening['dailyResetVerified'])
        self.assertEqual(morning['dailyResetSource'], 'native-daily-challenge-expiry')

    def test_nearby_episode_and_unknown_records_never_shorten_daily_countdown(self):
        expiry = NOW + 19 * 3600 + 22 * 60
        state = initial(records=[quest('episode', NOW + 300), quest('event', NOW + 600),
                                 quest('not-in-catalogue', NOW + 60), quest('daily-a', expiry)])
        result = daily_reset_metadata(state, NOW, CATALOGUE)
        self.assertEqual(result['dailyResetAt'] - NOW, 19 * 3600 + 22 * 60)
        self.assertEqual(result['dailyResetQuestIds'], ['daily-a'])

    def test_claimed_daily_remains_boundary_evidence_and_ids_are_sorted_deduplicated(self):
        state = initial(records=[quest('daily-b', NOW + 500, True), quest('daily-a', NOW + 500),
                                 quest('daily-a', NOW + 500), quest('daily-a', NOW + 800)])
        result = daily_reset_metadata(state, NOW, CATALOGUE)
        self.assertEqual(result['dailyResetAt'], NOW + 500)
        self.assertEqual(result['dailyResetQuestIds'], ['daily-a', 'daily-b'])

    def test_seconds_and_milliseconds_normalize_without_a_timezone_guess(self):
        seconds = daily_reset_metadata(initial(records=[quest('daily-a', NOW + 12345)]), NOW, CATALOGUE)
        millis = daily_reset_metadata(initial(records=[quest('daily-a', (NOW + 12345) * 1000)]), NOW * 1000, CATALOGUE)
        self.assertEqual(millis, seconds)
        fraction = daily_reset_metadata(initial(records=[quest('daily-a', (NOW + 12345) * 1000 + 500)]), NOW, CATALOGUE)
        self.assertEqual(fraction['dailyResetAt'], NOW + 12345.5)

    def test_expired_out_of_range_or_missing_daily_is_explicitly_unknown(self):
        for expiry in (0, NOW - 1, NOW, NOW + 48 * 3600 + 1, NOW + 60 * 24 * 3600):
            with self.subTest(expiry=expiry):
                result = daily_reset_metadata(initial(records=[quest('daily-a', expiry)]), NOW, CATALOGUE)
                self.assertIsNone(result['dailyResetAt']); self.assertFalse(result['dailyResetVerified'])
                self.assertEqual(result['dailyResetSource'], 'unknown')
        result = daily_reset_metadata(initial(records=[quest('episode', NOW + 10)]), NOW, CATALOGUE)
        self.assertIsNone(result['dailyResetAt'])
        self.assertEqual(result['dailyResetQuestIds'], [])
        self.assertEqual(daily_reset_metadata(initial(records=[quest('daily-a', NOW + 48 * 3600)]), NOW, CATALOGUE)['dailyResetAt'], NOW + 48 * 3600)

    def test_malformed_records_types_numbers_and_clock_do_not_become_authority(self):
        malformed = [{1: [b'daily-a'], 5: [value]} for value in (True, -1, float('nan'), float('inf'), '1800000000', 10**500)]
        state = initial(records=[b'\xff', None, {}, *malformed, quest('not-int-type', NOW + 10)])
        self.assertFalse(daily_reset_metadata(state, NOW, CATALOGUE)['dailyResetVerified'])
        for clock in (None, True, 'now', float('nan'), 0, -1, 10**500):
            with self.subTest(clock=clock):
                self.assertEqual(daily_reset_metadata(initial(), clock, CATALOGUE)['dailyResetReason'], 'missing-server-time')

    def test_old_guessed_timestamp_and_claimed_verified_flag_are_cleared_without_native_evidence(self):
        profile = dict(allyCode='111222333', serverTime=NOW, dailyResetAt=NOW + 6 * 3600,
                       dailyResetVerified=True, dailyResetSource='guessed-six-utc', dailyResetQuestIds=['old'])
        self.assertIs(attach(initial(), profile, CATALOGUE), profile)
        self.assertIsNone(profile['dailyResetAt']); self.assertFalse(profile['dailyResetVerified'])
        self.assertEqual(profile['dailyResetSource'], 'unknown'); self.assertEqual(profile['dailyResetQuestIds'], [])

    def test_attach_requires_native_player19_to_match_profile_account(self):
        for state, code, reason in [(initial('444555666', [quest('daily-a', NOW + 10)]), '111222333', 'account-identity-mismatch'),
                                    ({21: [quest('daily-a', NOW + 10)]}, '111222333', 'account-identity-unavailable'),
                                    (initial(records=[quest('daily-a', NOW + 10)]), 'invalid', 'account-identity-unavailable')]:
            profile = dict(allyCode=code, serverTime=NOW, dailyResetAt=NOW + 1)
            attach(state, profile, CATALOGUE)
            self.assertFalse(profile['dailyResetVerified']); self.assertIsNone(profile['dailyResetAt'])
            self.assertEqual(profile['dailyResetReason'], reason)
        profile = dict(allyCode='111-222-333', serverTime=NOW)
        attach(initial(records=[quest('daily-a', NOW + 10)]), profile, CATALOGUE)
        self.assertTrue(profile['dailyResetVerified'])

    def test_attach_needs_matching_snapshot_server_clock_instead_of_local_time(self):
        profile = dict(allyCode='111222333', syncedAt=NOW)
        attach(initial(records=[quest('daily-a', NOW + 10)]), profile, CATALOGUE)
        self.assertEqual(profile['dailyResetReason'], 'missing-server-time')
        self.assertIsNone(profile['dailyResetAt'])

    def test_catalogue_can_be_full_or_challenges_map_and_unknown_types_are_not_daily(self):
        state = initial(records=[quest('daily-a', NOW + 10)])
        self.assertEqual(daily_reset_metadata(state, NOW, CATALOGUE), daily_reset_metadata(state, NOW, CATALOGUE['challenges']))
        self.assertEqual(daily_reset_metadata(state, NOW, {'challenges': None})['dailyResetReason'], 'daily-catalogue-unavailable')
        self.assertFalse(daily_reset_metadata(state, NOW, {})['dailyResetVerified'])
        with patch.dict(sys.modules, {'activities': SimpleNamespace(DATA=CATALOGUE)}):
            self.assertEqual(daily_reset_metadata(state, NOW), daily_reset_metadata(state, NOW, CATALOGUE))

    def test_bounded_or_malformed_native_list_is_not_partially_interpreted(self):
        for records in ({'daily-a': 1}, [quest('daily-a', NOW + 10)] * 8193):
            result = daily_reset_metadata({21: records}, NOW, CATALOGUE)
            self.assertFalse(result['dailyResetVerified']); self.assertIsNone(result['dailyResetAt'])

    def test_inputs_are_unchanged_except_requested_profile_reset_metadata(self):
        state = initial(records=[quest('daily-a', NOW + 10)]); before = copy.deepcopy(state); catalogue = copy.deepcopy(CATALOGUE)
        profile = dict(allyCode='111222333', serverTime=NOW, name='Account', currencies=[{'type': 1, 'quantity': 200}], snapshotRevision='r1')
        old_profile = copy.deepcopy(profile)
        attach(state, profile, CATALOGUE)
        self.assertEqual(state, before); self.assertEqual(CATALOGUE, catalogue)
        self.assertEqual({key: profile[key] for key in old_profile}, old_profile)

    def test_cached_reconcile_is_account_scoped_and_never_changes_native_or_runner_state(self):
        profile_a = dict(allyCode='111222333', serverTime=NOW, snapshotRevision='a', dailyResetAt=NOW + 1)
        profile_b = dict(allyCode='444555666', serverTime=NOW, snapshotRevision='b', dailyResetAt=NOW + 1)
        state = dict(busy=True, profile=copy.deepcopy(profile_b), multiRun={'running': True, 'current': 'existing task'},
                     _accountInspection={'111222333': dict(profile=profile_a, rendered=copy.deepcopy(profile_a), initial=initial(records=[quest('daily-a', NOW + 6 * 3600)])),
                                         '444555666': dict(profile=profile_b, rendered=copy.deepcopy(profile_b), initial=initial('444555666', [quest('daily-a', NOW + 23 * 3600)]))})
        native = {code: copy.deepcopy(record['initial']) for code, record in state['_accountInspection'].items()}
        runner = copy.deepcopy(state['multiRun'])
        result = reconcile_cached(state, CATALOGUE)
        self.assertEqual(result, dict(profiles=5, verified=5, unknown=0))
        self.assertEqual(profile_a['dailyResetAt'], NOW + 6 * 3600); self.assertEqual(profile_b['dailyResetAt'], NOW + 23 * 3600)
        self.assertEqual(state['profile']['dailyResetAt'], NOW + 23 * 3600)
        self.assertEqual(state['multiRun'], runner); self.assertTrue(state['busy'])
        for code, record in state['_accountInspection'].items(): self.assertEqual(record['initial'], native[code])
        self.assertIsNot(profile_a['dailyResetQuestIds'], state['_accountInspection']['111222333']['rendered']['dailyResetQuestIds'])

    def test_cached_revision_or_account_mismatch_cannot_relabel_another_snapshot(self):
        profile = dict(allyCode='111222333', serverTime=NOW, snapshotRevision='new')
        rendered = dict(profile, snapshotRevision='old', dailyResetAt=NOW + 1, dailyResetVerified=True)
        state = dict(profile=dict(profile, allyCode='444555666', dailyResetAt=NOW + 1),
                     _accountInspection={'111222333': dict(profile=profile, rendered=rendered, initial=initial(records=[quest('daily-a', NOW + 10)]))})
        result = reconcile_cached(state, CATALOGUE)
        self.assertEqual(result, dict(profiles=3, verified=1, unknown=2))
        self.assertFalse(rendered['dailyResetVerified']); self.assertIsNone(rendered['dailyResetAt'])
        self.assertFalse(state['profile']['dailyResetVerified'])
        wrong = dict(_accountInspection={'444555666': dict(profile=profile, initial=initial(records=[quest('daily-a', NOW + 10)]))})
        reconcile_cached(wrong, CATALOGUE)
        self.assertEqual(profile['dailyResetReason'], 'cached-account-identity-mismatch')

    def test_reconciliation_with_shared_profile_updates_once_and_does_not_create_accounts(self):
        profile = dict(allyCode='111222333', serverTime=NOW)
        state = dict(profile=profile, _accountInspection={'111222333': dict(profile=profile, rendered=profile, initial=initial(records=[quest('daily-a', NOW + 10)]))})
        self.assertEqual(reconcile_cached(state, CATALOGUE), dict(profiles=1, verified=1, unknown=0))
        self.assertEqual(reconcile_cached({}, CATALOGUE), dict(profiles=0, verified=0, unknown=0))

    def test_cached_initial_cannot_rearm_expired_boundary_with_a_newer_current_server_clock(self):
        profile = dict(allyCode='111222333', serverTime=NOW, snapshotRevision='r1')
        state = dict(profile=dict(profile, serverTime=NOW + 20),
                     _accountInspection={'111222333': dict(profile=profile, rendered=dict(profile, serverTime=NOW + 20),
                         initial=initial(records=[quest('daily-a', NOW + 10)]))})
        result = reconcile_cached(state, CATALOGUE)
        self.assertEqual(result, dict(profiles=3, verified=1, unknown=2))
        self.assertFalse(state['profile']['dailyResetVerified']); self.assertIsNone(state['profile']['dailyResetAt'])
        self.assertFalse(state['_accountInspection']['111222333']['rendered']['dailyResetVerified'])


if __name__ == '__main__':
    unittest.main()
