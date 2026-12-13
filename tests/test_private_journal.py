import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from private_journal import PrivateJournal, JournalConflictError, JournalCorruptionError
from telemetry_history import TelemetryHistory


class PrivateJournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name) / 'private-history'
        self.journal = PrivateJournal(self.directory, clock=lambda: 1800000100)

    def tearDown(self):
        self.temp.cleanup()

    def grant(self, event='grant:one', receipt='receipt-one', account='111222333', quantity=5):
        return dict(eventId=event, allyCode=account, occurredAt=1800000000.25,
                    kind='item-grant', source='verified-receipt', receiptId=receipt,
                    verifiedRevision='r1', items=[dict(id='GEAR_001', category='Gear', name='Verified gear', quantity=quantity)])

    def snapshot(self, account='111222333', revision='r1', baseline=True):
        return dict(eventId='snapshot:' + revision, allyCode=account, occurredAt=1800000000,
                    kind='snapshot', source='confirmed-snapshot', revision=revision,
                    baseline=baseline, incomplete=True, profile=dict(allyCode=account,
                    snapshotRevision=revision, syncedAt=1800000000, level=39,
                    currencies=[dict(type=1, quantity=22000000)], energy=[dict(type=1, current=120, maximum=130)],
                    inventoryItems=[dict(id='1', category='UnitShards', quantity=10)],
                    objectives=[dict(id='quest_1', claimed=False, ready=False, tasks=[dict(id='task_1', current=2, target=5)])]),
                    deltas=[], questProgress=[], claims=[])

    def battle(self, account='111222333'):
        return dict(eventId='battle:one', allyCode=account, occurredAt=1800000000,
                    kind='battle', source='confirmed-battle-result', confirmed=True,
                    metrics=dict(kills=3, battlesCompleted=1, damageDealt=120.5))

    def file(self, account='111222333'):
        return self.directory / f'{account}.jsonl'

    def test_append_adds_utc_and_provenance_without_source_cursor_or_payload_envelope(self):
        event = self.grant(); event['sequence'] = 42
        self.assertFalse(self.directory.exists())
        self.assertTrue(self.journal.append(event))
        row = self.journal.read_events('111222333')['events'][0]
        self.assertEqual(row['schema'], 1)
        self.assertEqual(row['occurredAtUtc'], '2027-01-15T08:00:00.250000Z')
        self.assertEqual(row['recordedAtUtc'], '2027-01-15T08:01:40.000000Z')
        self.assertEqual(row['provenance'], dict(source='verified-receipt', receiptId='receipt-one', verifiedRevision='r1'))
        self.assertNotIn('sequence', row); self.assertNotIn('payload', row)
        self.assertEqual(self.file().read_bytes().count(b'\n'), 1)

    def test_reopen_deduplicates_stable_ids_and_receipt_identity_with_first_timestamp_retained(self):
        self.journal.append(self.grant())
        before = self.file().read_bytes()
        reopened = PrivateJournal(self.directory)
        replay = self.grant(); replay['occurredAt'] += 100
        self.assertFalse(reopened.append(replay))
        replay['eventId'] = 'grant:changed-import-cursor'
        self.assertFalse(reopened.append(replay))
        self.assertEqual(self.file().read_bytes(), before)
        self.assertEqual(reopened.read_events('111222333')['events'][0]['occurredAt'], 1800000000.25)

    def test_snapshot_revision_deduplicates_derived_baseline_context_without_inventing_gains(self):
        self.journal.append(self.snapshot())
        replay = self.snapshot(baseline=False); replay['eventId'] = 'snapshot:imported'
        replay['deltas'] = [dict(key='currency:1', before=21999999, after=22000000, gained=1, spent=0, source='confirmed-snapshot-delta')]
        self.assertFalse(PrivateJournal(self.directory).append(replay))
        rows = self.journal.read_events('111222333')['events']
        self.assertEqual(len(rows), 1); self.assertTrue(rows[0]['baseline']); self.assertEqual(rows[0]['deltas'], [])
        detailed = self.snapshot(); detailed['eventId'] = 'snapshot:compact'; detailed['profile'].pop('inventoryItems'); detailed['profile'].pop('objectives')
        self.assertTrue(self.journal.append(detailed))

    def test_import_existing_sanitized_history_then_reimport_and_paginate(self):
        history = TelemetryHistory(Path(self.temp.name) / 'source.sqlite3')
        try:
            profile = self.snapshot()['profile']; profile['name'] = 'Account'
            self.assertTrue(history.snapshot(profile))
            profile = copy.deepcopy(profile); profile['snapshotRevision'] = 'r2'; profile['syncedAt'] += 1
            profile['currencies'][0]['quantity'] += 50; profile['inventoryItems'][0]['quantity'] -= 2
            profile['objectives'][0]['tasks'][0]['current'] = 5; profile['objectives'][0]['claimed'] = True
            self.assertTrue(history.snapshot(profile))
            history.grants('111222333', 'actual-receipt', self.grant()['items'], at=1800000002, revision='r2')
            history.battle(dict(eventId='native-result', allyCode='111222333', source='confirmed-battle-result', confirmed=True, occurredAt=1800000003, metrics=dict(kills=3)))
            events = history.history()['events']
        finally:
            history.close()
        self.assertEqual(self.journal.import_events(events), dict(appended=4, duplicates=0))
        self.assertEqual(PrivateJournal(self.directory).import_events(events), dict(appended=0, duplicates=4))
        page = self.journal.read_events('111222333', limit=2)
        self.assertTrue(page['hasMore']); self.assertEqual(page['cursor'], 2)
        second = self.journal.read_events('111222333', after=page['cursor'], limit=2)
        self.assertFalse(second['hasMore']); self.assertEqual(second['cursor'], 4)
        self.assertEqual(page['events'][1]['claims'], ['quest_1'])
        self.assertEqual(page['events'][1]['questProgress'][0]['gained'], 3)
        self.assertTrue(any(delta['spent'] == 2 for delta in page['events'][1]['deltas']))
        self.assertEqual(second['events'][1]['metrics'], dict(kills=3))
        self.assertNotIn('healing', second['events'][1]['metrics'])

    def test_all_account_histories_and_replay_identities_are_separate(self):
        self.journal.append(self.grant())
        self.journal.append(self.grant(account='444555666', quantity=7))
        self.assertEqual([row['allyCode'] for row in self.journal.read_events('111-222-333')['events']], ['111222333'])
        self.assertEqual(self.journal.read_events('444555666')['events'][0]['items'][0]['quantity'], 7)
        self.assertEqual(len(list(self.directory.glob('*.jsonl'))), 2)
        self.assertNotEqual(self.file().read_bytes(), self.file('444555666').read_bytes())

    def test_conflicting_event_or_receipt_data_is_not_silently_deduplicated(self):
        self.journal.append(self.grant())
        before = self.file().read_bytes()
        for event in [self.grant(quantity=6), self.grant(event='grant:other', quantity=6)]:
            with self.assertRaises(JournalConflictError): self.journal.append(event)
        self.assertEqual(self.file().read_bytes(), before)

    def test_unknown_and_secret_envelope_fields_rejected_at_every_supported_depth(self):
        cases = []
        for field in ('session', 'auth', 'password', 'nonce', 'headers', 'payload', 'initial', 'accessToken', 'request'):
            event = self.grant(); event[field] = 'private-secret-must-not-persist'; cases.append(event)
        event = self.snapshot(); event['profile']['session'] = 'private-secret-must-not-persist'; cases.append(event)
        event = self.grant(); event['items'][0]['payload'] = {'nonce': 'private-secret-must-not-persist'}; cases.append(event)
        event = self.battle(); event['metrics']['auth'] = 1; cases.append(event)
        event = self.snapshot(); event['profile']['objectives'][0]['tasks'][0]['session'] = 'private-secret-must-not-persist'; cases.append(event)
        for event in cases:
            with self.subTest(case=event.get('kind')):
                with self.assertRaises(ValueError) as error: self.journal.append(event)
                self.assertNotIn('private-secret', str(error.exception))
        self.assertFalse(self.directory.exists())

    def test_numeric_identity_provenance_and_cross_account_validation(self):
        cases = []
        for quantity in (-1, float('nan'), float('inf'), True, '5', 2**53, 10**500):
            event = self.grant(); event['items'][0]['quantity'] = quantity; cases.append(event)
        for identity in ('', '../escape', 'a\nb', 'a' * 301, 1, True):
            event = self.grant(); event['eventId'] = identity; cases.append(event)
        for account in ('../escape', '11122233', 111222333, '1234567890'):
            event = self.grant(); event['allyCode'] = account; cases.append(event)
        for timestamp in (-1, float('nan'), 'now', 2**53 - 1):
            event = self.grant(); event['occurredAt'] = timestamp; cases.append(event)
        event = self.battle(); event['metrics']['kills'] = 1.5; cases.append(event)
        event = self.battle(); event['confirmed'] = False; cases.append(event)
        event = self.battle(); event['source'] = 'optimistic-log'; cases.append(event)
        event = self.grant(); event['provenance'] = {'source': 'session'}; cases.append(event)
        event = self.snapshot(); event['profile']['allyCode'] = '444555666'; cases.append(event)
        event = self.grant(); event['kind'] = []; cases.append(event)
        event = self.snapshot(); event['profile']['snapshotRevision'] = 'other'; cases.append(event)
        for event in cases:
            with self.subTest(event=event.get('eventId')):
                with self.assertRaises(ValueError): self.journal.append(event)
        self.assertFalse(self.directory.exists())

    def test_invalid_batch_is_validated_before_any_file_write(self):
        bad = self.grant(event='bad', receipt='bad'); bad['items'][0]['session'] = 'secret'
        with self.assertRaises(ValueError): self.journal.import_events([self.grant(), bad])
        self.assertFalse(self.directory.exists())

    def test_interrupted_final_json_recovers_only_tail_and_preserves_every_valid_byte(self):
        self.journal.append(self.grant())
        valid = self.file().read_bytes()
        tail = b'{"eventId":"interrupted", "items":['
        with self.file().open('ab') as stream: stream.write(tail)
        reopened = PrivateJournal(self.directory)
        self.assertEqual(reopened.recover('111222333'), dict(records=1, truncatedBytes=len(tail), repairedNewline=False))
        self.assertEqual(self.file().read_bytes(), valid)
        self.assertFalse(reopened.append(self.grant()))
        self.assertTrue(reopened.append(self.battle()))
        self.assertTrue(self.file().read_bytes().startswith(valid))
        self.assertEqual(len(reopened.read_events('111222333')['events']), 2)

    def test_interrupted_utf8_tail_is_recoverable(self):
        self.journal.append(self.grant())
        valid = self.file().read_bytes()
        with self.file().open('ab') as stream: stream.write(b'{"name":"\xe2\x82')
        result = PrivateJournal(self.directory).recover('111222333')
        self.assertEqual(result['truncatedBytes'], 11)
        self.assertEqual(self.file().read_bytes(), valid)

    def test_valid_final_record_missing_newline_is_retained_not_discarded(self):
        self.journal.append(self.grant())
        valid = self.file().read_bytes()
        self.file().write_bytes(valid[:-1])
        reopened = PrivateJournal(self.directory)
        self.assertEqual(reopened.recover('111222333'), dict(records=1, truncatedBytes=0, repairedNewline=True))
        self.assertEqual(self.file().read_bytes(), valid)
        self.assertFalse(reopened.append(self.grant()))

    def test_complete_corruption_and_invalid_schema_tail_are_preserved_and_reported(self):
        self.journal.append(self.grant())
        valid = self.file().read_bytes()
        for suffix in (b'not json\n', b'not json\n{"partial":', b'{"session":"secret"}', b'\n'):
            self.file().write_bytes(valid + suffix)
            before = self.file().read_bytes()
            with self.assertRaises(JournalCorruptionError): PrivateJournal(self.directory).recover('111222333')
            self.assertEqual(self.file().read_bytes(), before)

    def test_account_mismatch_on_disk_is_never_returned_or_repaired(self):
        self.journal.append(self.grant())
        row = json.loads(self.file().read_text('utf-8')); row['allyCode'] = '444555666'
        self.file().write_text(json.dumps(row) + '\n', 'utf-8')
        before = self.file().read_bytes()
        with self.assertRaises(JournalCorruptionError): self.journal.read_events('111222333')
        self.assertEqual(self.file().read_bytes(), before)

    def test_threaded_instances_serialize_replays_and_invalidate_each_others_cache(self):
        journals = [self.journal, PrivateJournal(self.directory)]
        def append(index):
            identity = index % 32
            return journals[index % 2].append(self.grant(event=f'grant:{identity}', receipt=f'receipt:{identity}'))
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(append, range(128)))
        self.assertEqual(sum(results), 32)
        self.assertEqual(len(PrivateJournal(self.directory).read_events('111222333')['events']), 32)
        self.assertEqual(self.file().read_bytes().count(b'\n'), 32)

    def test_fsync_is_default_and_permissions_are_private_where_supported(self):
        real_fsync = os.fsync
        with patch('private_journal.os.fsync', wraps=real_fsync) as sync:
            self.journal.append(self.grant())
            self.assertGreaterEqual(sync.call_count, 1)
        if os.name != 'nt':
            self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(self.file().stat().st_mode), 0o600)
        self.assertEqual(len(list(self.directory.glob('*.jsonl'))), 1)

    def test_sync_failure_leaves_a_recoverable_record_and_retry_does_not_duplicate_it(self):
        self.journal.append(self.grant())
        with patch('private_journal.os.fsync', side_effect=OSError('temporary disk sync failure')):
            with self.assertRaises(OSError): self.journal.append(self.battle())
        # A failed fsync is not reported as a durable success. If the complete
        # line did reach disk, recovery retains it and a retry stays idempotent.
        reopened = PrivateJournal(self.directory)
        self.assertEqual(reopened.recover('111222333')['records'], 2)
        self.assertFalse(reopened.append(self.battle()))
        self.assertEqual(self.file().read_bytes().count(b'\n'), 2)

    def test_optional_sync_off_does_not_claim_per_event_durability(self):
        unsynced = PrivateJournal(self.directory, fsync=False)
        with patch('private_journal.os.fsync') as sync:
            unsynced.append(self.grant())
            sync.assert_not_called()

    def test_malformed_deltas_baseline_and_excessive_lists_are_rejected(self):
        cases = []
        event = self.snapshot(baseline=False); event['deltas'] = [dict(key='currency:1', before=1, after=5, gained=99, spent=0, source='confirmed-snapshot-delta')]; cases.append(event)
        event = self.snapshot(); event['claims'] = ['quest_1']; cases.append(event)
        event = self.snapshot(baseline=False); event['questProgress'] = [dict(id='task', before=3, after=2, gained=1)]; cases.append(event)
        event = self.grant(); event['items'] *= 6001; cases.append(event)
        for event in cases:
            with self.assertRaises(ValueError): self.journal.append(event)
        self.assertFalse(self.directory.exists())

    def test_project_served_and_relative_paths_are_rejected_without_creation(self):
        project = Path(__file__).resolve().parents[1]
        for directory, options in [(project / 'private', {}), (self.directory, dict(web_roots=[Path(self.temp.name)])), (Path('relative-data'), {})]:
            with self.subTest(directory=directory):
                with self.assertRaises(ValueError): PrivateJournal(directory, **options)
        self.assertFalse(self.directory.exists())

    def test_import_of_journal_rows_keeps_metadata_and_deduplication_across_archives(self):
        self.journal.import_events([self.snapshot(), self.grant(), self.battle()])
        rows = self.journal.read_events('111222333')['events']
        imported = PrivateJournal(Path(self.temp.name) / 'second-private')
        self.assertEqual(imported.import_events(rows), dict(appended=3, duplicates=0))
        self.assertEqual(imported.import_events(rows), dict(appended=0, duplicates=3))
        self.assertEqual(imported.read_events('111222333')['events'], rows)

    def test_original_url_safe_instance_id_may_begin_with_minus_or_underscore(self):
        for index, identity in enumerate(('-'+'A'*20+'_','_'+'B'*21)):
            event=self.grant();event['eventId']='url-instance-'+str(index);event['receiptId']='url-receipt-'+str(index)
            event['items'][0]['id']=identity
            self.assertTrue(self.journal.append(event))
        ids=[row['items'][0]['id'] for row in self.journal.read_events('111222333')['events']]
        self.assertEqual(ids,['-'+'A'*20+'_','_'+'B'*21])


if __name__ == '__main__':
    unittest.main()
