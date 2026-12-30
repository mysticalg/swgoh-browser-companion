"""Credential-free, offline Coliseum attempt admission and recovery."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import coliseum_journal as ledger


CONTEXT = dict(player='fixture-private-player', eraId='ERA11_ROGUEONE', boss='DRYAX',
               tier=1, dayIndex=3, closesAt=1795365300.0, runId='12ab' * 8,
               fingerprint='squad-revision-1')
REQUEST = b'private battle payload'


class JournalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / 'ledger.json'
        self.journal = ledger.Journal(self.path)

    def test_pending_entry_survives_reopen_and_changes_of_tier_run_or_plan(self):
        token = self.journal.begin(CONTEXT, REQUEST)
        for state in ('starting', 'started', 'finishing', 'submitted', 'uncertain'):
            if state != 'starting':
                self.journal.update(token, state)
            other = ledger.Journal(self.path)
            changed = dict(CONTEXT, tier=2, runId='ab34' * 8, fingerprint='other')
            self.assertTrue(other.blocked(changed))
            with self.assertRaises(ValueError):
                other.begin(changed, REQUEST)
            for change in (dict(player='other'), dict(eraId='ERA12'), dict(dayIndex=7), dict(boss='TERENTATEK')):
                self.assertIsNone(other.blocked(dict(CONTEXT, **change)))
        self.journal.update(token, 'verified', bestScore=14, participatedToday=True)
        self.assertIsNone(other.blocked(CONTEXT))
        next_token = other.begin(CONTEXT, REQUEST)
        self.assertNotEqual(token, next_token)
        other.update(next_token, 'finished')
        self.assertIsNone(other.blocked(CONTEXT))

    def test_no_progress_pauses_same_route_only(self):
        token = self.journal.begin(CONTEXT, REQUEST)
        self.journal.update(token, 'submitted', receiptHash='c' * 64)
        self.journal.update(token, 'no-progress')
        self.assertTrue(self.journal.blocked(dict(CONTEXT, runId='b' * 32)))
        self.assertIsNone(self.journal.blocked(dict(CONTEXT, fingerprint='new-squad')))
        self.assertIsNone(self.journal.blocked(dict(CONTEXT, dayIndex=7)))
        with self.assertRaises(ValueError):
            self.journal.update(token, 'verified')

    def test_acknowledged_batch_is_durable_and_only_same_job_receipts_may_precede_an_entry(self):
        first = self.journal.begin(CONTEXT, REQUEST)
        self.journal.update(first, 'acknowledged', receiptHash='a' * 64)
        reopened = ledger.Journal(self.path)
        self.assertTrue(reopened.blocked(CONTEXT))
        for change in (dict(runId='other-run'), dict(closesAt=1795365301)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                reopened.begin(dict(CONTEXT, **change), REQUEST, acknowledged=(first,))
        second = reopened.begin(dict(CONTEXT, tier=2), REQUEST, acknowledged=(first,))
        with self.assertRaises(ValueError):
            reopened.begin(CONTEXT, REQUEST, acknowledged=(first,))
        reopened.update(second, 'acknowledged', receiptHash='b' * 64)
        self.assertEqual(reopened.validate_batch(CONTEXT, (first, second)), {first, second})
        reopened.update(first, 'verified')
        reopened.update(second, 'verified')
        self.assertIsNone(reopened.blocked(CONTEXT))

    def test_proper_account_wide_admission_blocks_stale_other_event_uncertainty(self):
        self.journal.begin(CONTEXT, REQUEST)
        other = dict(CONTEXT, dayIndex=CONTEXT['dayIndex'] + 1, boss='KRAYTDRAGON')
        self.assertIsNone(self.journal.blocked(other))
        self.assertIn('awaits confirmation', self.journal.blocked(other, account_wide=True))
        with self.assertRaises(ValueError):
            self.journal.begin(other, REQUEST, account_wide=True)

    def test_direct_actions_receive_a_run_id_and_invalid_context_never_admits(self):
        for change in (dict(player=''), dict(tier=0), dict(dayIndex=True), dict(closesAt=None)):
            context = dict(CONTEXT, **change)
            self.assertTrue(self.journal.blocked(context))
            with self.assertRaises(ValueError):
                self.journal.begin(context, REQUEST)
        self.assertFalse(self.path.exists())
        token = self.journal.begin(dict(CONTEXT, runId=''), REQUEST)
        row = json.loads(self.path.read_text(encoding='utf-8'))['attempts'][token]
        self.assertRegex(row['runId'], '^[0-9a-f]{32}$')

    def test_context_and_quest_extras_cannot_persist_raw_data(self):
        token = self.journal.begin(dict(CONTEXT, secret='private-context'), REQUEST)
        self.journal.update(token, 'finishing', requestHash='b' * 64)
        self.journal.update(token, 'submitted', receiptHash='c' * 64)
        self.journal.update(token, 'verified', participatedToday=True, bestScore=87,
                            questProgress=[dict(id='daily_coliseum', before=0, current=1, target=1,
                                                message='private-quest')])
        data = self.path.read_text(encoding='utf-8')
        self.assertNotIn('private', data)
        row = json.loads(data)['attempts'][token]
        self.assertEqual(row['questProgress'], [dict(id='daily_coliseum', before=0, current=1, target=1)])
        self.assertEqual(row['bestScore'], 87)

    def test_corruption_and_unknown_schema_are_never_overwritten(self):
        for raw in ('garbage', '[]', '{"schema":2,"attempts":{}}',
                    '{"schema":1,"attempts":{},"attempts":{}}',
                    '{"schema":1,"attempts":{"bad":{}}}'):
            self.path.write_text(raw, encoding='utf-8')
            self.assertTrue(self.journal.blocked(CONTEXT))
            with self.assertRaises(ValueError):
                self.journal.begin(CONTEXT, REQUEST)
            self.assertEqual(self.path.read_text(encoding='utf-8'), raw)

    def test_invalid_facts_or_failed_write_cannot_erase_pending_state(self):
        with patch.object(ledger.os, 'fsync', side_effect=OSError()):
            with self.assertRaises(ValueError):
                self.journal.begin(CONTEXT, REQUEST)
        self.assertEqual(list(self.root.iterdir()), [])
        token = self.journal.begin(CONTEXT, REQUEST)
        before = self.path.read_bytes()
        for facts in (dict(bestScore=True), dict(responseCode=-1), dict(secret='no'), dict(receiptHash='bad')):
            with self.assertRaises(ValueError):
                self.journal.update(token, 'finished', **facts)
        with patch.object(ledger.os, 'replace', side_effect=OSError()):
            with self.assertRaises(ValueError):
                self.journal.update(token, 'finished')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.root.iterdir()), [self.path])
        self.assertTrue(self.journal.blocked(CONTEXT))

    def test_reload_and_concurrent_attempts_share_one_guard(self):
        lock = ledger._lock
        importlib.reload(ledger)
        self.assertIs(lock, ledger._lock)
        def attempt(index):
            journal = self.journal if index % 2 else ledger.Journal(self.path)
            try:
                return journal.begin(CONTEXT, REQUEST)
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(sum(bool(result) for result in pool.map(attempt, range(12))), 1)

    def test_native_storage_is_hashed_and_non_native_storage_is_in_memory(self):
        import protocol
        import runtime_config
        with (patch.object(protocol, 'native_session', side_effect=lambda s: s.native),
              patch.object(runtime_config, 'data_directory', return_value=self.root)):
            session = types.SimpleNamespace(native=False)
            self.assertIsNone(ledger.for_session(session).path)
            ledger.for_session(session).begin(CONTEXT, REQUEST)
            importlib.reload(ledger)
            self.assertTrue(ledger.for_session(session).blocked(CONTEXT))
            self.assertEqual(list(self.root.iterdir()), [])
            session = types.SimpleNamespace(native=True, endpoint='https://fixture.invalid', _initial={1: [CONTEXT['player'].encode()]})
            journal = ledger.for_session(session)
            digest = hashlib.sha256(CONTEXT['player'].encode()).hexdigest()
            self.assertEqual(journal.path, self.root / 'coliseum-attempts' / (digest + '.json'))
            with self.assertRaises(ValueError):
                journal.begin(dict(CONTEXT, player='wrong-account'), REQUEST)
            journal.begin(CONTEXT, REQUEST)
            self.assertTrue(ledger.for_session(session).blocked(CONTEXT))
            self.assertNotIn('private', journal.path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
