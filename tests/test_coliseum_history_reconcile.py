"""Source-owned history plus two fresh snapshots; no battle or saved accounts."""
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from snapshot_native_fixture import NativeFixture
import test_coliseum_combat_plan as fixture
import account_updates
import coliseum
import coliseum_combat_driver as driver
import coliseum_history_reconcile as history
import coliseum_journal as journals
import coliseum_roster as roster
from protocol import decode, field


def initial(index=0, best=0, used=0, previous_used=None):
    result = fixture.held()
    result[1] = [b'history-player']
    state = decode(result[84][0])
    state[2] = [field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, index) + field(6, best))]
    result[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
    result[33] = [field(1, roster.MISSIONS['ERA:COLISEUM:DRYAX:4:DIFF%02d' % (index + 1)]['cap'])
                  + field(2, used) + field(5, 0)]
    if previous_used is not None:
        result[33].append(field(1, roster.MISSIONS['ERA:COLISEUM:DRYAX:4:DIFF01']['cap'])
                          + field(2, previous_used) + field(5, 0))
    return result


def journal_batch(*, prefix=False, code=9, accepted_count=3):
    source = initial()
    planned = fixture.plans.plan(source, fixture.NOW)
    context = driver._context(SimpleNamespace(_initial=source), planned, 'historical-same-run')
    journal, tokens = journals.Journal(), []
    for index in range(accepted_count + 1 if prefix else 2):
        token = journal.begin(context, planned['request'], acknowledged=tuple(tokens), account_wide=True)
        if prefix and index == accepted_count:
            journal.update(token, 'started', receiptHash=sha256(b'fixture-retreated-entry').hexdigest())
            journal.update(token, 'finished')
            break
        if not prefix and index == 1:
            journal.update(token, 'uncertain', responseCode=code)
            break
        journal.update(token, 'started', receiptHash=sha256(('fixture-entry-' + str(index)).encode()).hexdigest())
        journal.update(token, 'acknowledged')
        tokens.append(token)
    for token in tokens:
        journal.update(token, 'uncertain')  # The old final-cap comparison lost the accepted-prefix state.
    return journal


def source_entry(accepted_count=3, remaining=13):
    scores = ((200, 250, 210) + tuple(180 + index for index in range(11)))[:accepted_count]
    rows = [dict(activity='Coliseum battle', properCombat=True, boss='DRYAX', tier=1,
        attemptsMaximum=15, attemptsRemaining=remaining - index, status='unverified', outcome='defeat',
        rawEarnedScore=score, turns=2, actions=4) for index, score in enumerate(scores)]
    rows.append(dict(activity='Coliseum battle', properCombat=True, boss='DRYAX', tier=1,
        attemptsMaximum=15, attemptsRemaining=remaining - accepted_count, status='retreated', rawEarnedScore=220,
        reason='Native queued combat state is not implemented: 36'))
    return dict(allyCode='111222333', result=dict(snapshotStats=dict(remoteSnapshots=2, fallbacks=0),
        details={history._STAGE:dict(properCombat=True, battles=len(rows), earnedScore=sum(scores), results=rows)}))


class HistoryAccount(NativeFixture):
    def __init__(self, source, *, changed=False):
        super().__init__()
        self.server_time = fixture.NOW
        self.source, self.changed, self.reads = source, changed, 0

    def initial(self):
        result = super().initial()
        result.update(deepcopy(self.source))
        if self.changed and self.reads == 2:
            result.update(initial(2, 0, 0, 1))
        return result

    def rpc(self, service, method, payload=b''):
        if method != 'GetInitialData':raise AssertionError('History reconciliation sent an account mutation')
        self.reads += 1
        return super().rpc(service, method, payload)


class HistoryReconcile(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(history._SOURCE_HISTORY, {}, clear=True))
        self.stack.enter_context(patch.object(account_updates, 'publish'))
        self.stack.enter_context(patch.object(account_updates, 'publish_projection'))
        self.stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='native-history-two-read'))

    def run_history(self, account, journal):
        with patch.object(journals, 'for_session', return_value=journal):
            return coliseum.run(account, dict(reconcileHistory=True), lambda value: None)[1]

    def test_native_tier_advance_and_single_entry_settle_stale_repeat_code9(self):
        journal = journal_batch()
        account = HistoryAccount(initial(1, 0, 0, 1))
        report = self.run_history(account, journal)
        self.assertIsNone(report['error'], report)
        self.assertTrue(report['savedAccountConfirmed'])
        self.assertEqual(report['acceptedResultsRecovered'], 1)
        self.assertEqual(report['entryRejectionsConfirmed'], 1)
        self.assertEqual([row['state'] for row in journal._read().values()], ['verified', 'rejected'])
        self.assertTrue(all(row['savedAccountConfirmed'] for row in journal._read().values()))
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)

    def test_changed_second_snapshot_and_wrong_code_leave_history_untouched(self):
        for code, changed in ((8, False), (9, True)):
            with self.subTest(code=code, changed=changed):
                journal = journal_batch(code=code)
                before = journal._read()
                account = HistoryAccount(initial(1, 0, 0, 1), changed=changed)
                report = self.run_history(account, journal)
                self.assertIsNotNone(report['error'])
                self.assertEqual(journal._read(), before)
                self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])

    def test_three_accepted_and_retreat_require_retained_source_server_report(self):
        journal = journal_batch(prefix=True)
        account = HistoryAccount(initial(0, 250, 6))
        before = journal._read()
        blocked = self.run_history(account, journal)
        self.assertIsNotNone(blocked['error'])
        self.assertEqual(journal._read(), before)
        server = SimpleNamespace(__file__=str(Path(history.__file__).with_name('server.py')),
            lock=threading.Lock(), state=dict(multiRun=dict(accounts=[source_entry()])))
        self.assertEqual(history.capture_server_reports(server), 1)
        # Changing/replacing the visible group report cannot mutate captured evidence.
        server.state['multiRun'] = None
        account = HistoryAccount(initial(0, 250, 6))
        report = self.run_history(account, journal)
        self.assertIsNone(report['error'], report)
        self.assertEqual((report['acceptedResultsRecovered'], report['retreatsConfirmed']), (3, 1))
        self.assertEqual([row['state'] for row in journal._read().values()], ['verified'] * 3 + ['finished'])
        self.assertTrue(all(row['savedAccountConfirmed'] for row in journal._read().values()))
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])

    def test_absent_current_boss_record_cannot_reconcile_zero_from_default(self):
        journal = journal_batch()
        source = initial(1, 0, 0, 1)
        state = decode(source[84][0])
        state[2] = [field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON') + field(6, 3027))]
        source[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
        before = journal._read()
        report = self.run_history(HistoryAccount(source), journal)
        self.assertIn('explicit current', report['error'])
        self.assertFalse(report['nativeState']['bossStatusKnown'])
        self.assertEqual(report['nativeState']['bossStatusId'], 'ERA:COLISEUM:NORMAL_DIFF:DRYAX')
        self.assertEqual(journal._read(), before)

    def test_untrusted_report_payload_and_other_server_path_are_not_admitted(self):
        server = SimpleNamespace(__file__='not-the-helper.py', lock=threading.Lock(),
                                 state=dict(multiRun=dict(accounts=[source_entry()])))
        self.assertEqual(history.capture_server_reports(server), 0)
        account = HistoryAccount(initial(0, 250, 6))
        with self.assertRaises(ValueError):
            coliseum.run(account, dict(reconcileHistory=source_entry()), lambda value: None)
        self.assertEqual(account.calls, [])

    def test_source_prefix_bounds_include_nine_accepted_and_exhausted_final_attempt(self):
        for count in (1, 9, 14):
            with self.subTest(accepted=count):
                journal = journal_batch(prefix=True, accepted_count=count)
                entry = source_entry(count, remaining=15)
                server = SimpleNamespace(__file__=str(Path(history.__file__).with_name('server.py')),
                    lock=threading.Lock(), state=dict(multiRun=dict(accounts=[entry])))
                self.assertEqual(history.capture_server_reports(server), 1)
                expected_best = max(row['rawEarnedScore'] for row in
                    entry['result']['details'][history._STAGE]['results'][:-1])
                account = HistoryAccount(initial(0, expected_best, count + 1))
                report = self.run_history(account, journal)
                self.assertIsNone(report['error'], report)
                self.assertEqual(report['acceptedResultsRecovered'], count)
                self.assertEqual(report['retreatsConfirmed'], 1)
                self.assertEqual([row['state'] for row in journal._read().values()],
                                 ['verified'] * count + ['finished'])
                self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])

    def test_other_retreat_reason_and_unknown_extra_entry_remain_quarantined(self):
        entry = source_entry()
        entry['result']['details'][history._STAGE]['results'][-1]['reason'] = 'An unknown source stop'
        server = SimpleNamespace(__file__=str(Path(history.__file__).with_name('server.py')),
            lock=threading.Lock(), state=dict(multiRun=dict(accounts=[entry])))
        self.assertEqual(history.capture_server_reports(server), 0)
        journal = journal_batch(prefix=True)
        before = journal._read()
        report = self.run_history(HistoryAccount(initial(0, 250, 6)), journal)
        self.assertIsNotNone(report['error'])
        self.assertEqual(journal._read(), before)
        server.state['multiRun'] = dict(accounts=[source_entry()])
        self.assertEqual(history.capture_server_reports(server), 1)
        first_row = next(iter(journal._read().values()))
        context = {key: first_row[key] for key in ('eraId', 'boss', 'tier', 'dayIndex', 'closesAt', 'runId')}
        context.update(player='history-player', boss='UNRELATED', runId='another-unsettled-run')
        journal.begin(context, b'unrelated-request')
        before = journal._read()
        report = self.run_history(HistoryAccount(initial(0, 250, 6)), journal)
        self.assertIn('outside', report['error'])
        self.assertEqual(journal._read(), before)


if __name__ == '__main__':
    unittest.main()
