"""Independent native projections across tier advance/rejection/retreat.

Combat itself is stubbed. These tests prove transport/state/report ownership,
not any score or turn calculation.
"""
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import test_coliseum_proper_snapshot_integration as fixtures
from test_coliseum_combat_plan import NOW
from test_coliseum_runtime_inputs import native_battle
import account_updates
import coliseum
import coliseum_combat_driver as driver
import coliseum_journal as journals
import coliseum_roster as roster
import smart
from protocol import RpcError, decode, field, first, text


class AdvancingAccount(fixtures.ProperAccount):
    def __init__(self, *, win=False, reject_next=False):
        super().__init__(journals.Journal())
        self.index, self.win, self.reject_next = 0, win, reject_next
        self.used_by_index = {}
        self.finished = 0
        self.requested = []

    def mission(self, index):
        return roster.MISSIONS['ERA:COLISEUM:DRYAX:4:DIFF%02d' % (index + 1)]

    def initial(self):
        result = super().initial()
        result[84] = [field(1, self.native_plan['eraId']) + field(2, field(1,
            field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, self.index) + field(6, self.best)))
            + field(3, field(1, 'MOROFF') + field(2, 3)) + field(5, 30)]
        result[33] = [field(1, self.mission(index)['cap']) + field(2, count) + field(5, 0)
                      for index, count in self.used_by_index.items()]
        return result

    def rpc(self, service, method, payload=b''):
        self.calls.append(method)
        self._last_rpc_updates = []
        self._server_clock_anchor = (NOW, time.monotonic())
        if method == 'GetInitialData':
            self.reads += 1
            return deepcopy(self.initial())
        if method == 'BattleStart':
            mission = text(decode(first(decode(payload), 1)), 5)
            self.requested.append(mission)
            if mission != 'DIFF%02d' % (self.index + 1) or self.reject_next and self.finished:
                failure = RpcError(9)
                failure.rpc_service, failure.rpc_method = service, method
                raise failure
            self.used_by_index[self.index] = self.used_by_index.get(self.index, 0) + 1
            return {1: [native_battle()]}
        if method == 'BattleFinish':
            self.finished += 1
            outcome = first(decode(payload), 3)
            if outcome == 1:
                self.index += 1
                self.best = 0
            elif outcome != 3:
                self.best = max(self.best, 123)
            return {26: [field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, self.index) + field(6, self.best)]}
        raise AssertionError('Unexpected fixture RPC')


class BatchProgress(unittest.TestCase):
    def mocked(self, account, *, stop_on=None):
        stack = ExitStack()
        stack.enter_context(patch.object(account_updates, 'publish'))
        stack.enter_context(patch.object(account_updates, 'publish_projection'))
        stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='tier-projection-fixture'))
        stack.enter_context(patch.object(journals, 'for_session', return_value=account.journal))
        context = SimpleNamespace(combat=object(), finish=object(), window=object(), run_options=lambda: {})
        context.at_time = lambda timestamp: context
        stack.enter_context(patch.object(driver.environment, 'read', return_value=context))
        stack.enter_context(patch.object(driver.capture, 'providers', return_value={}))
        executions = []
        def execute(*args, **options):
            executions.append(True)
            stopped = len(executions) == stop_on
            return dict(runtime=object(), completedEncounter=not stopped,
                blockers=['source guard requiring supported retreat'] if stopped else [],
                turns=2, actions=3, score=999 if stopped else 123)
        stack.enter_context(patch.object(driver.runtime, 'run', side_effect=execute))
        stack.enter_context(patch.object(driver.finish, 'bind_entry', return_value=object()))
        def complete(*args, **options):
            return SimpleNamespace(score=123, native_outcome=0 if account.win and account.finished == 0 else 1)
        stack.enter_context(patch.object(driver.finish, 'complete', side_effect=complete))
        stack.enter_context(patch.object(driver.finish, 'validate_prepared',
            side_effect=lambda runtime, prepared: field(3, 1 if prepared.native_outcome == 0 else 2) + field(7, 11)))
        stack.enter_context(patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=123, rank=3)))
        return stack

    def test_native_zero_index_advances_from_first_victory_to_second_mission(self):
        account = AdvancingAccount(win=True)
        with self.mocked(account):
            _, report = coliseum.run(account, dict(maxBattles=2, properCombat=True), lambda row: None)
        self.assertIsNone(report['error'], report)
        self.assertEqual(account.requested, ['DIFF01', 'DIFF02'])
        self.assertEqual(report['battles'], 2)
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(first(decode(first(decode(account._initial[84][0]), 2)), 1),
                         field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, 1) + field(6, 123))
        self.assertEqual(roster.status(account._initial, NOW)['tier'], 2)
        self.assertEqual([row['state'] for row in account.journal._read().values()], ['verified', 'verified'])

    def test_supported_retreat_consumes_fourth_cap_without_invalidating_three_accepted_results(self):
        account = AdvancingAccount()
        with self.mocked(account, stop_on=4):
            _, report = coliseum.run(account, dict(maxBattles=15, properCombat=True), lambda row: None)
        self.assertIn('source guard', report['error'])
        self.assertEqual((report['battles'], report['earnedScore']), (4, 369))
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(account.calls.count('BattleStart'), 4)
        self.assertEqual(account.calls.count('BattleFinish'), 4)
        self.assertTrue(report['savedAccountConfirmed'])
        self.assertTrue(report['scoreEntryVerified'])
        self.assertEqual([row['status'] for row in report['results'][:3]], ['played result verified'] * 3)
        self.assertFalse(report['results'][3]['scoreSubmitted'])
        self.assertEqual(report['results'][3]['status'], 'retreat and account update verified')
        states = list(account.journal._read().values())
        self.assertEqual([row['state'] for row in states], ['verified'] * 3 + ['finished'])
        self.assertTrue(all(row['savedAccountConfirmed'] for row in states))

    def test_later_entry_rejection_keeps_smart_accepted_prefix_and_verifies_existing_tokens(self):
        account = AdvancingAccount(win=True, reject_next=True)
        with self.mocked(account):
            _, report = smart.run(account, dict(steps=['coliseum'], autoResources=False,
                autoUpgrades=False, crystalLimit=0), lambda value: None)
        detail = report['details']['Coliseum free battles and Era upgrades']
        self.assertEqual((detail['battles'], detail['earnedScore']), (1, 123))
        self.assertTrue(detail['savedAccountConfirmed'])
        self.assertEqual(detail['results'][0]['status'], 'played result verified')
        self.assertEqual(detail['results'][1]['status'], 'blocked')
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(account.calls.count('BattleStart'), 2)
        self.assertEqual(account.calls.count('BattleFinish'), 1)
        self.assertEqual([row['state'] for row in account.journal._read().values()], ['verified', 'rejected'])

    def test_standard_smart_resumes_proper_daily_through_remaining_free_attempts(self):
        import test_smart_daily_first as daily_fixture
        account=AdvancingAccount();order=[]
        with self.mocked(account), ExitStack() as stack:
            daily_fixture.DailyFirstTests().patches(stack,account,order)
            stack.enter_context(patch.object(smart.activities,'remaining',side_effect=lambda profile,key:int(key=='coliseum_battle' and account.finished==0)))
            stack.enter_context(patch.object(smart.era_overcharge,'has_work',return_value=False))
            _,report=smart.run(account,dict(steps=['dailies'],galacticWarRoutine=False,merrickRoutine=False,autoResources=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
        self.assertIsNone(report['error'],report)
        self.assertGreater(account.finished,1)
        self.assertEqual(roster.status(account._initial,NOW)['remaining'],0)
        self.assertEqual(account.calls.count('BattleStart'),account.finished)
        self.assertEqual(account.calls.count('BattleFinish'),account.finished)
        self.assertEqual(report['snapshotStats']['remoteSnapshots'],2)
        self.assertTrue(report['details']['Coliseum free battles and Era upgrades']['savedAccountConfirmed'])
        self.assertTrue(all(row['state']=='verified' for row in account.journal._read().values()))

    def test_wrapped_entry_error_requires_native_typed_matching_endpoint_evidence(self):
        native = RpcError(9)
        native.rpc_service, native.rpc_method = 'BattleRpc', 'BattleStart'
        wrapped = RuntimeError('wrapper')
        wrapped.__cause__ = native
        self.assertIs(driver._entry_rejection(wrapped, True), native)
        native.rpc_method = 'BattleFinish'
        self.assertIsNone(driver._entry_rejection(wrapped, True))
        self.assertIsNone(driver._entry_rejection(RuntimeError('server response code 9'), True))

    def test_every_entered_battle_archives_filtered_native_inputs_without_an_extra_read(self):
        account = AdvancingAccount()
        with self.mocked(account):
            _, report = coliseum.run(account, dict(maxBattles=1, properCombat=True), lambda row: None)
        row = report['results'][0]
        path = Path(row['captureFile'])
        self.assertEqual(path.stem, sha256(native_battle()).hexdigest())
        self.assertEqual(row['captureFingerprint'], path.stem)
        stored = json.loads(path.read_text())
        self.assertEqual(set(stored['initial']), {'5', '84'})
        self.assertEqual(set(stored), {'schema', 'kind', 'mission', 'serverTime', 'playerLevel',
                                      'initial', 'squad', 'battleData'})
        self.assertEqual(stored['serverTime'], NOW)
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_private_archive_failure_does_not_change_combat_or_request_counts(self):
        account = AdvancingAccount()
        with self.mocked(account), patch.object(driver.input_archive, 'save_inputs', side_effect=OSError('private storage unavailable')):
            _, report = coliseum.run(account, dict(maxBattles=1, properCombat=True), lambda row: None)
        self.assertIsNone(report['error'], report)
        self.assertTrue(report['results'][0]['captureUnavailable'])
        self.assertEqual((account.calls.count('BattleStart'), account.calls.count('BattleFinish')),(1, 1))
        self.assertEqual(account.calls.count('GetInitialData'), 2)


if __name__ == '__main__':
    unittest.main()
