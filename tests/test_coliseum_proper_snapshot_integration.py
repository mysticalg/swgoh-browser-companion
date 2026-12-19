"""Proper-route transport/snapshot integration; no actual combat validation.

The independent fake server and real local receipt adapters establish account
read counts, attempt usage, acknowledged batching and final reconciliation.
Native combat execution/finish correctness belongs to its separate tests.
"""
from contextlib import ExitStack
from copy import deepcopy
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from snapshot_native_fixture import NativeFixture
from test_coliseum_combat_plan import held, NOW
from test_coliseum_runtime_inputs import native_battle
import account_updates
import coliseum
import coliseum_combat_driver as driver
import coliseum_combat_plan as plans
import coliseum_journal as journals
from protocol import decode, field, first


class ProperAccount(NativeFixture):
    def __init__(self, journal, *, lose_finish=False, final_mismatch=False):
        super().__init__()
        self.server_time = NOW
        self._server_clock_anchor = (NOW, time.monotonic())
        self.held = held()
        self.used, self.best = 0, 23
        self.journal = journal
        self.starts = []
        self.reads = 0
        self.lose_finish, self.final_mismatch = lose_finish, final_mismatch
        self.native_plan = plans.plan(self.held, NOW)

    def initial(self):
        initial = super().initial()
        initial.update(deepcopy(self.held))
        initial[5] = [b''.join(initial[5]) + field(9, field(1, 2) + field(2, self.wallet))]
        initial.pop(21, None)
        initial[84] = [field(1, self.native_plan['eraId'])
            + field(2, field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, 0) + field(6, self.best)))
            + field(3, field(1, 'MOROFF') + field(2, 3)) + field(5, 30)]
        used = 0 if self.final_mismatch and self.reads > 1 else self.used
        initial[33] = [field(1, self.native_plan['mission']['cap']) + field(2, used) + field(5, 0)]
        return initial

    def rpc(self, service, method, payload=b''):
        self.calls.append(method)
        self._last_rpc_updates = []
        self._server_clock_anchor = (NOW, time.monotonic())
        if (service, method) == ('PlayerRpc', 'GetInitialData'):
            self.reads += 1
            return deepcopy(self.initial())
        if (service, method) == ('BattleRpc', 'BattleStart'):
            self.starts.append([row['state'] for row in self.journal._read().values()])
            self.used += 1
            return {1: [native_battle()]}
        if (service, method) == ('BattleRpc', 'BattleFinish'):
            self.best += 123
            if self.lose_finish:
                raise OSError('Independent fixture lost finish reply')
            return {26: [field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, 0) + field(6, self.best)]}
        raise AssertionError('Unexpected fixture RPC: ' + service + '.' + method)


class ProperSnapshotIntegration(unittest.TestCase):
    def execute(self, account, *, maximum=2):
        context = SimpleNamespace(combat=object(), finish=object(), window=object(),
                                  run_options=lambda: {})
        context.at_time = lambda timestamp: context
        result = dict(runtime=object(), completedEncounter=True, blockers=[], turns=2, actions=3, score=123)
        with ExitStack() as stack:
            stack.enter_context(patch.object(account_updates, 'publish'))
            stack.enter_context(patch.object(account_updates, 'publish_projection'))
            stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='proper-snapshot-fixture'))
            stack.enter_context(patch.object(journals, 'for_session', return_value=account.journal))
            stack.enter_context(patch.object(driver.environment, 'read', return_value=context))
            stack.enter_context(patch.object(driver.capture, 'providers', return_value={}))
            stack.enter_context(patch.object(driver.runtime, 'run', return_value=result))
            stack.enter_context(patch.object(driver.finish, 'bind_entry', return_value=object()))
            stack.enter_context(patch.object(driver.finish, 'complete',
                return_value=SimpleNamespace(score=123, native_outcome=1)))
            # A small well-formed fake loss request exercises the real type11
            # receipt adapter; it makes no claim to be an executable result.
            stack.enter_context(patch.object(driver.finish, 'validate_prepared', return_value=field(3, 2) + field(7, 11)))
            stack.enter_context(patch.object(driver.scores, 'lookup',
                return_value=dict(verified=True, score=269, rank=3)))
            return coliseum.run(account, dict(properCombat=True, maxBattles=maximum), lambda row: None)

    def test_multi_attempt_proper_route_uses_only_two_full_snapshots(self):
        account = ProperAccount(journals.Journal())
        _, report = self.execute(account)
        self.assertIsNone(report['error'], report)
        self.assertEqual(account.calls, ['GetInitialData', 'BattleStart', 'BattleFinish',
                                         'BattleStart', 'BattleFinish', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(report['snapshotStats']['fallbacks'], 0)
        self.assertEqual(report['snapshotStats']['localUpdates'], 4)
        self.assertEqual(account.starts, [['starting'], ['acknowledged', 'starting']])
        self.assertEqual([row['state'] for row in account.journal._read().values()], ['verified', 'verified'])
        self.assertTrue(report['savedAccountConfirmed'])
        self.assertTrue(report['scoreEntryVerified'])
        self.assertFalse(report['verificationPending'])
        self.assertIsNone(account._coliseum_proper_pending)
        self.assertEqual(account.used, 2)

    def test_final_mismatch_keeps_durable_quarantine_after_two_snapshots(self):
        account = ProperAccount(journals.Journal(), final_mismatch=True)
        _, report = self.execute(account, maximum=1)
        self.assertEqual(account.calls, ['GetInitialData', 'BattleStart', 'BattleFinish', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertIn('did not match', report['error'])
        self.assertFalse(report['savedAccountConfirmed'])
        self.assertEqual([row['state'] for row in account.journal._read().values()], ['uncertain'])

    def test_lost_finish_stops_and_uses_only_existing_final_snapshot(self):
        account = ProperAccount(journals.Journal(), lose_finish=True)
        _, report = self.execute(account, maximum=15)
        self.assertEqual(account.calls, ['GetInitialData', 'BattleStart', 'BattleFinish', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertIn('without retrying', report['error'])
        self.assertEqual(account.used, 1)
        self.assertEqual([row['state'] for row in account.journal._read().values()], ['uncertain'])


if __name__ == '__main__':
    unittest.main()
