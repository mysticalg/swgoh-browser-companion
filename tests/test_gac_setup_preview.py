"""Enrollment inspection cannot enter a mutation or native account-read path."""
import copy
import unittest
from unittest.mock import patch

from snapshot_native_fixture import NativeFixture
from protocol import field
from test_gac_auto_setup import events, status
import gac_auto_setup as setup
import grand_arena


class PreviewSession(NativeFixture):
    def __init__(self, joined=False):
        super().__init__()
        self.server_time = 1000
        self._initial = self.initial()
        self.joined = joined

    def account(self, *args, **kwargs):
        raise AssertionError('Preview must use the held snapshot')

    def rpc(self, service, method, request=b''):
        self.calls.append(method)
        if (service, method) == ('BattleRpc', 'GetEvents'):
            return events(self.joined)
        if (service, method) == ('TerritoryRpc', 'GetTerritoryMapStatuses'):
            return status(self.joined)
        raise AssertionError('Unexpected preview RPC: ' + method)


class GacSetupPreviewTests(unittest.TestCase):
    def test_route_reads_only_events_and_statuses_without_final_snapshot_or_journal(self):
        session = PreviewSession()
        before = copy.deepcopy(session._initial)
        with patch.object(setup, '_journal_for', side_effect=AssertionError('No journal in preview')), \
             patch.object(setup, 'run', side_effect=AssertionError('No execution in preview')), \
             patch.object(grand_arena, 'finish_snapshot', side_effect=AssertionError('No final account read')):
            profile, result = grand_arena.auto_setup(session, {'inspectOnly': True}, lambda _: None)
        self.assertTrue(result['readOnly'])
        self.assertEqual(session.calls, ['GetEvents', 'GetTerritoryMapStatuses'])
        self.assertEqual(session._initial, before)
        self.assertEqual(profile['level'], 85)
        self.assertTrue(result['candidates'][0]['admission']['eligible'])
        self.assertEqual(result['statuses'][0]['matches'][0]['currentRoundEndAt'], 5000)
        self.assertNotIn('opponentId', str(result))
        self.assertNotIn('instance-0', str(result))

    def test_preview_retains_expired_event_facts_and_rejection_without_retrying(self):
        session = PreviewSession()
        session.server_time = 6000
        _, result = setup.preview(session)
        self.assertEqual(len(result['candidates']), 1)
        self.assertFalse(result['candidates'][0]['admission']['eligible'])
        self.assertIn('ended', result['candidates'][0]['admission']['reason'])
        self.assertEqual(session.calls, ['GetEvents', 'GetTerritoryMapStatuses'])

    def test_mutation_options_are_rejected_before_any_reads(self):
        for payload in ({'inspectOnly': 1}, {'inspectOnly': False}, {'inspectOnly': True, 'autoSetup': True},
                        {'inspectOnly': True, 'maxLosses': 1}, {'inspectOnly': True, 'crystalLimit': 0}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                grand_arena.auto_setup(PreviewSession(), payload, lambda _: None)

    def test_missing_held_snapshot_never_fetches_an_account(self):
        session = PreviewSession()
        session._initial = {}
        with self.assertRaises(setup.SetupBlocked):
            setup.preview(session)
        self.assertEqual(session.calls, [])


if __name__ == '__main__':
    unittest.main()
