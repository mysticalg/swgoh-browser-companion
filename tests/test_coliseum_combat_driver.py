"""Transport bounds, quarantine and final reconciliation; combat is stubbed.

These checks establish orchestration only. Native battle correctness is
tested separately using executed ability, lifecycle and finish components.
"""
from contextlib import ExitStack
from types import SimpleNamespace
import unittest
import time
import threading
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import test_coliseum_combat_runtime as fixtures
from test_coliseum_combat_plan import NOW
from test_coliseum_runtime_inputs import native_battle
import coliseum_combat_driver as driver
import coliseum_combat_plan as plans
import coliseum_journal as journals
import coliseum
import smart_snapshot
import job_control
import account_updates
import test_coliseum_proper_snapshot_integration as snapshot_fixtures
from protocol import decode, field


class Account:
    def __init__(self, *, lost_finish=False):
        self._initial, _ = fixtures.fixture()
        self.server_time = NOW
        self._server_clock_anchor = (NOW, time.monotonic())
        self.calls = []
        self.used = 0
        self.lost_finish = lost_finish
        self.plan = plans.plan(self._initial, NOW)
        if self.plan is None:
            raise AssertionError(plans.status(self._initial, NOW))

    def rpc(self, service, method, payload):
        self._server_clock_anchor = (NOW, time.monotonic())
        self.calls.append((service, method, payload))
        if (service, method) == ('BattleRpc', 'BattleStart'):
            self.used += 1
            self._initial[33] = [field(1, self.plan['mission']['cap']) + field(2, self.used) + field(5, 0)]
            return {1: [native_battle()]}
        if (service, method) == ('BattleRpc', 'BattleFinish'):
            if self.lost_finish:
                raise OSError('reply lost')
            state = decode(self._initial[84][0])
            state[2] = [field(1, field(1, self.plan['status']['bossStatusId'])
                + field(2, 0) + field(6, 123))]
            self._initial[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
            return {}
        raise AssertionError('Unexpected remote call')


class CombatDriverTests(unittest.TestCase):
    def mocked(self, *, error=None, completed=True):
        stack = ExitStack()
        context = SimpleNamespace(combat=object(), targeting=object(), runtime=SimpleNamespace(source_damage=object()), finish=object(), window=object(),
                                  run_options=lambda: {})
        context.at_time = lambda timestamp: context
        stack.enter_context(patch.object(driver.environment, 'read', side_effect=ValueError(error)
            if error else lambda *args: context))
        stack.enter_context(patch.object(driver.capture, 'providers', return_value={}))
        stack.enter_context(patch.object(driver.environment, 'bind', return_value=context))
        stack.enter_context(patch.object(driver, 'account_snapshot', return_value={'serverTime': NOW}))
        report = dict(runtime=object(), completedEncounter=completed, blockers=[] if completed else ['unsupported callback'],
                      turns=3, actions=8, score=123)
        stack.enter_context(patch.object(driver.runtime, 'run', return_value=report))
        stack.enter_context(patch.object(driver.finish, 'bind_entry', return_value=object()))
        prepared = SimpleNamespace(score=123, native_outcome=1)
        stack.enter_context(patch.object(driver.finish, 'complete', return_value=prepared))
        stack.enter_context(patch.object(driver.finish, 'validate_prepared', return_value=b'played-result'))
        return stack

    def run_account(self, account, maximum=2):
        return driver.run(account, {'serverTime': NOW}, maximum=maximum, upgrade=False, progress=lambda row: None)[1]

    def test_two_accepted_results_use_held_caps_then_share_one_final_reconciliation(self):
        account = Account()
        with self.mocked():
            report = self.run_account(account)
        self.assertEqual([row[1] for row in account.calls], ['BattleStart', 'BattleFinish'] * 2)
        self.assertEqual(report['battles'], 2)
        self.assertEqual(report['earnedScore'], 246)
        self.assertTrue(report['verificationPending'])
        with patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=246, rank=12)):
            driver.reconcile(account, {'serverTime': NOW})
        self.assertTrue(report['scoreEntryVerified'])
        self.assertTrue(report['savedAccountConfirmed'])
        self.assertFalse(report['verificationPending'])
        self.assertIsNone(account._coliseum_proper_pending)

    def test_lost_finish_reply_quarantines_account_and_does_not_repeat(self):
        account = Account(lost_finish=True)
        with self.mocked():
            report = self.run_account(account, maximum=15)
            second = self.run_account(account, maximum=15)
        self.assertEqual([row[1] for row in account.calls], ['BattleStart', 'BattleFinish'])
        self.assertIn('without retrying', report['error'])
        self.assertIn('awaits confirmation', second['error'])
        self.assertEqual(next(iter(journals.for_session(account)._read().values()))['state'], 'uncertain')

    def test_preflight_failure_does_not_consume_a_free_attempt(self):
        account = Account()
        with self.mocked(error='unqualified current game data'):
            report = self.run_account(account)
        self.assertFalse(account.calls)
        self.assertEqual(report['battles'], 0)
        self.assertIn('preflight', report['error'])

    def test_native_free_limit_wins_over_requested_fifteen_attempts(self):
        account = Account()
        account.used = 14
        account._initial[33] = [field(1, account.plan['mission']['cap']) + field(2, 14) + field(5, 0)]
        with self.mocked():
            report = self.run_account(account, maximum=15)
        self.assertEqual([row[1] for row in account.calls], ['BattleStart', 'BattleFinish'])
        self.assertEqual(report['battles'], 1)
        self.assertIsNone(report['error'])
        self.assertEqual(report['availability'], 'exhausted')
        self.assertFalse(report['stoppedEarly'])

    def test_unsupported_initial_tier_is_a_reported_failure_without_entry(self):
        account = Account()
        state = decode(account._initial[84][0])
        state[2] = [field(1, field(1, account.plan['status']['bossStatusId']) + field(2, 11))]
        account._initial[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
        with self.mocked():
            report = self.run_account(account, maximum=15)
        self.assertFalse(account.calls)
        self.assertEqual(report['availability'], 'unsupported')
        self.assertTrue(report['stoppedEarly'])
        self.assertIn('qualification', report['error'])
        self.assertEqual(report['results'][-1]['status'], 'blocked')

    def test_unsupported_next_plan_keeps_accepted_result_but_reports_shortfall(self):
        account = Account()
        actual = plans.plan
        with self.mocked(), patch.object(plans, 'plan',
                side_effect=lambda initial, now: actual(initial, now) if account.used == 0 else None), \
                patch.object(plans, 'status', return_value=dict(reason='Higher tier has no current source qualification')):
            report = self.run_account(account, maximum=15)
        self.assertEqual([row[1] for row in account.calls], ['BattleStart', 'BattleFinish'])
        self.assertEqual(report['battles'], 1)
        self.assertTrue(report['verificationPending'])
        self.assertEqual(report['availability'], 'unsupported')
        self.assertIn('stopped after 1', report['error'])
        with patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=123, rank=12)):
            driver.reconcile(account, {'serverTime': NOW})
        self.assertTrue(report['savedAccountConfirmed'])
        self.assertIn('qualification', report['error'])

    def test_known_closed_era_is_unavailable_but_unknown_era_is_not_success(self):
        account = Account()
        closed = int(driver.roster._seconds(driver.roster.ERAS[account.plan['eraId']]['end'])) + 1
        with self.mocked(), patch.object(driver.live_clocks, 'session_timestamp', return_value=closed):
            report = self.run_account(account)
        self.assertFalse(account.calls)
        self.assertIsNone(report['error'])
        self.assertEqual(report['availability'], 'unavailable')
        self.assertEqual(report['results'][-1]['status'], 'unavailable')
        account._initial[84] = [field(1, 'UNKNOWN_ACTIVE_ERA')]
        with self.mocked():
            report = self.run_account(account)
        self.assertFalse(account.calls)
        self.assertEqual(report['availability'], 'unsupported')
        self.assertIsNotNone(report['error'])

    def test_missing_qualified_party_does_not_claim_the_game_mode_is_locked(self):
        account = Account()
        account._initial[5] = [b'']
        with self.mocked():
            report = self.run_account(account)
        self.assertFalse(account.calls)
        self.assertEqual(report['availability'], 'ineligible')
        self.assertIsNone(report['error'])
        self.assertIn('Moroff', report['results'][-1]['reason'])

    def test_zero_owned_era_level_is_ineligible_without_any_entry_or_upgrade(self):
        account = Account()
        state = decode(account._initial[84][0])
        state[3] = [field(1,'MOROFF')+field(2,0)]
        account._initial[84] = [b''.join(field(key,item) for key,values in state.items() for item in values)]
        with self.mocked():
            report = self.run_account(account)
        self.assertFalse(account.calls)
        self.assertEqual(report['availability'],'ineligible')
        self.assertIsNone(report['error'])
        self.assertIn('Era level',report['results'][-1]['reason'])

    def test_zero_loaned_level_is_a_qualified_pre_entry_fallback_only(self):
        account=Account();state=decode(account._initial[84][0]);state.pop(5,None)
        account._initial[84]=[b''.join(field(key,item) for key,values in state.items() for item in values)]
        with self.mocked():report=self.run_account(account)
        self.assertFalse(account.calls);self.assertIsNone(report['error'])
        self.assertEqual(report['availability'],'ineligible');self.assertTrue(report['nativeEntryFallback'])

    def test_pending_batch_rejects_other_scope_other_job_and_uncertain_receipt(self):
        for change in ('scope', 'job', 'uncertain'):
            account = Account()
            owner = smart_snapshot.LocalSnapshot(account, end_only=True)
            owner.valid = True
            account._smart_snapshot = owner
            with self.mocked():
                self.run_account(account, maximum=1)
                before = list(account.calls)
                if change == 'scope':
                    replacement = smart_snapshot.LocalSnapshot(account, end_only=True)
                    replacement.valid = True
                    account._smart_snapshot = replacement
                elif change == 'uncertain':
                    pending = account._coliseum_proper_pending
                    pending['journal'].update(pending['tokens'][0], 'uncertain')
                if change == 'job':
                    with job_control.attach(dict(id='another-job', event=threading.Event())):
                        report = self.run_account(account, maximum=15)
                else:
                    report = self.run_account(account, maximum=15)
            self.assertEqual(account.calls, before)
            self.assertIsNotNone(report['error'])

    def test_daily_one_then_score_stage_fifteen_share_job_and_only_two_snapshots(self):
        account = snapshot_fixtures.ProperAccount(journals.Journal())
        @smart_snapshot.tracked(end_only=True)
        def whole_job(current):
            profile, daily = coliseum.run(current, dict(properCombat=True, maxBattles=1, autoUpgrades=True), lambda row: None)
            daily_view = dict(daily)
            profile, scores = coliseum.run(current, dict(properCombat=True, maxBattles=15, autoUpgrades=True), lambda row: None)
            self.assertIs(daily, scores)
            report = dict(results=[], details=dict(daily=daily_view, scores=dict(scores)), error=scores['error'])
            current._smart_snapshot.run_report = report
            return profile, report
        with self.mocked(), ExitStack() as stack:
            stack.enter_context(patch.object(account_updates, 'publish'))
            stack.enter_context(patch.object(account_updates, 'publish_projection'))
            stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='proper-continuation-fixture'))
            stack.enter_context(patch.object(journals, 'for_session', return_value=account.journal))
            stack.enter_context(patch.object(driver.finish, 'validate_prepared', return_value=field(3, 2) + field(7, 11)))
            stack.enter_context(patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=1868, rank=3)))
            upgrade = stack.enter_context(patch.object(driver.upgrades, 'run',
                side_effect=lambda session, profile, bases, progress: (profile, dict(results=[], upgraded=0, spent={}, error=None))))
            with job_control.scope(job_control.begin()):
                _, report = whole_job(account)
        self.assertIsNone(report['error'], report)
        self.assertEqual(account.calls, ['GetInitialData'] + ['BattleStart', 'BattleFinish'] * 15 + ['GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(report['snapshotStats']['localUpdates'], 30)
        self.assertEqual(upgrade.call_count, 1)
        self.assertEqual(report['details']['daily']['battles'], 1)
        self.assertEqual(report['details']['scores']['battles'], 15)
        self.assertTrue(all(value['savedAccountConfirmed'] for value in report['details'].values()))
        self.assertTrue(all(row['state'] == 'verified' for row in account.journal._read().values()))
        self.assertEqual([len(states) for states in account.starts], list(range(1, 16)))
        self.assertIsNone(account._coliseum_proper_pending)

    def test_unsupported_local_combat_retreats_once_and_stops(self):
        account = Account()
        with self.mocked(completed=False):
            report = self.run_account(account, maximum=15)
        self.assertEqual([row[1] for row in account.calls], ['BattleStart', 'BattleFinish'])
        self.assertEqual(report['results'][0]['status'], 'retreated')
        self.assertIn('unsupported callback', report['error'])
        self.assertEqual(report['earnedScore'], 0)

    def test_final_state_mismatch_is_reported_without_more_mutations(self):
        account = Account()
        with self.mocked():
            report = self.run_account(account)
        account._initial.pop(33)
        before = list(account.calls)
        with patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=246, rank=12)):
            with self.assertRaisesRegex(RuntimeError, 'did not match'):
                driver.reconcile(account, {'serverTime': NOW})
        self.assertFalse(report['savedAccountConfirmed'])
        self.assertEqual(account.calls, before)
        self.assertTrue(all(row['state'] == 'uncertain' for row in journals.for_session(account)._read().values()))

    def test_missing_boss_records_cannot_be_verified_by_matching_defaults_or_old_leaderboard(self):
        account = Account()
        with self.mocked():
            report = self.run_account(account, maximum=1)
        state = decode(account._initial[84][0]); state.pop(2)
        account._initial[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
        pending = account._coliseum_proper_pending
        pending['expected'] = driver.roster.status(account._initial, NOW)
        with patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=999, rank=1)) as board:
            with self.assertRaisesRegex(RuntimeError, 'did not match'):
                driver.reconcile(account, {'serverTime': NOW})
        board.assert_not_called()
        self.assertFalse(report['savedAccountConfirmed'])
        self.assertFalse(report['scoreEntryVerified'])
        self.assertTrue(all(row['state'] == 'uncertain' for row in journals.for_session(account)._read().values()))

    def test_explicit_zero_best_does_not_verify_positive_partial_result_using_attempts(self):
        account = Account()
        with self.mocked():
            report = self.run_account(account, maximum=1)
        state = decode(account._initial[84][0])
        state[2] = [field(1, field(1, account.plan['status']['bossStatusId']) + field(2, 0))]
        account._initial[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
        account._coliseum_proper_pending['expected'] = driver.roster.status(account._initial, NOW)
        with patch.object(driver.scores, 'lookup') as board:
            with self.assertRaisesRegex(RuntimeError, 'did not match'):
                driver.reconcile(account, {'serverTime': NOW})
        board.assert_not_called()
        self.assertFalse(report['savedAccountConfirmed'])

    def test_accepted_win_requires_advance_while_next_tier_best_can_reset_to_zero(self):
        account = Account()
        with self.mocked():
            report = self.run_account(account, maximum=1)
        pending = account._coliseum_proper_pending
        pending['rows'][0].update(outcome='victory', rawEarnedScore=14000)
        self.assertFalse(driver._saved_progress_matches(pending, pending['expected'], account._initial, NOW))
        state = decode(account._initial[84][0])
        state[2] = [field(1, field(1, account.plan['status']['bossStatusId']) + field(2, 1))]
        account._initial[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
        pending['expected'] = driver.roster.status(account._initial, NOW)
        self.assertTrue(driver._saved_progress_matches(pending, pending['expected'], account._initial, NOW))
        with patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=14000, rank=1)):
            driver.reconcile(account, {'serverTime': NOW})
        self.assertTrue(report['savedAccountConfirmed'])

    def test_missing_boss_progress_after_accepted_finish_stops_before_another_entry(self):
        account = Account(); actual = account.rpc
        def reply(service, method, payload):
            value = actual(service, method, payload)
            if method == 'BattleFinish':
                state = decode(account._initial[84][0]); state.pop(2)
                account._initial[84] = [b''.join(field(key, item) for key, values in state.items() for item in values)]
            return value
        account.rpc = reply
        with self.mocked():
            report = self.run_account(account, maximum=15)
        self.assertEqual([row[1] for row in account.calls], ['BattleStart', 'BattleFinish'])
        self.assertEqual(report['battles'], 1)
        self.assertIn('lacks verifiable boss progress', report['error'])
        self.assertEqual(next(iter(journals.for_session(account)._read().values()))['state'], 'acknowledged')

    def test_promotion_opens_absent_zero_cap_then_next_tier_loss_uses_its_first_attempt(self):
        from test_coliseum_batch_progress import AdvancingAccount, BatchProgress
        account = AdvancingAccount(win=True)
        seen = []
        with BatchProgress().mocked(account):
            context = driver.environment.read.return_value
            def observe(session, plan):
                status = driver.roster.status(session._initial, NOW)
                seen.append((status['tier'], status['used'], status['counterKnown']))
                return context
            driver.environment.read.side_effect = observe
            _, report = coliseum.run(account, dict(properCombat=True, maxBattles=2), lambda row: None)
        self.assertIn((2, 0, False), seen)
        self.assertEqual(account.used_by_index, {0: 1, 1: 1})
        self.assertEqual(driver.roster.status(account._initial, NOW)['used'], 1)
        self.assertTrue(report['savedAccountConfirmed'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual([row['state'] for row in account.journal._read().values()], ['verified', 'verified'])

    def test_lower_partial_score_can_confirm_an_existing_higher_best(self):
        account = Account()
        with self.mocked():
            report = self.run_account(account, maximum=1)
        pending = account._coliseum_proper_pending
        pending['rows'][0]['rawEarnedScore'] = 50
        self.assertEqual(pending['expected']['bestScore'], 123)
        self.assertTrue(driver._saved_progress_matches(pending, pending['expected'], account._initial, NOW))
        with patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=123, rank=1)):
            driver.reconcile(account, {'serverTime': NOW})
        self.assertTrue(report['savedAccountConfirmed'])

    def test_accepted_batch_remains_quarantined_after_in_memory_report_is_lost(self):
        account = Account()
        with self.mocked():
            self.run_account(account)
            account._coliseum_proper_pending = None
            before = list(account.calls)
            report = self.run_account(account)
        self.assertEqual(account.calls, before)
        self.assertIn('awaits confirmation', report['error'])
        self.assertTrue(all(row['state'] == 'acknowledged' for row in journals.for_session(account)._read().values()))

    def test_delayed_preflight_rechecks_real_time_before_battle_start(self):
        account = Account()
        with self.mocked(), patch.object(driver.live_clocks, 'session_timestamp',
                side_effect=[NOW, NOW, account.plan['closesAt']]):
            context = driver.environment.read(account, account.plan)
            def at_time(timestamp):
                if timestamp >= account.plan['closesAt']:
                    raise ValueError('window closed')
                return context
            context.at_time = at_time
            report = self.run_account(account)
        self.assertFalse(account.calls)
        self.assertIn('window changed', report['error'])


if __name__ == '__main__':
    unittest.main()
