"""Proper default/daily entrypoint ownership and pure planning eligibility."""
from contextlib import ExitStack
from copy import deepcopy
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from snapshot_native_fixture import NativeFixture
import test_coliseum_combat_plan as plan_fixture
import account_updates
import coliseum
import coliseum_combat_driver as driver
import coliseum_combat_plan as plans
import smart_snapshot
from protocol import field


QUEST = 'daily_coliseum_battle_85'


class DailyAccount(NativeFixture):
    def __init__(self, *, current=0, claimed=False, present=True):
        super().__init__()
        self.current, self.daily_claimed, self.present = current, claimed, present

    def initial(self):
        result = super().initial()
        result[21] = ([field(1, QUEST) + field(2, self.current) + field(3, 1)
                       + field(4, int(self.daily_claimed))] if self.present else [])
        return result


class ColiseumDaily(unittest.TestCase):
    def test_daily_refill_cost_does_not_mutate_the_resumable_driver_report(self):
        account=DailyAccount();retained=dict(results=[],crystalsSpent=0,battles=1,error=None)
        with self.mocks(),patch.object(coliseum.coliseum_daily_refill,'purchase',side_effect=lambda session,profile,limit:(profile,dict(activity='refill',crystalsSpent=250))),patch.object(coliseum,'run',return_value=({},retained)):
            _,report=coliseum.daily(account,crystal_limit=250)
        self.assertEqual(retained['crystalsSpent'],0)
        self.assertEqual(retained['results'],[])
        self.assertEqual(report['crystalsSpent'],250)
    def mocks(self):
        stack = ExitStack()
        stack.enter_context(patch.object(account_updates, 'publish'))
        stack.enter_context(patch.object(account_updates, 'publish_projection'))
        stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='coliseum-daily-fixture'))
        return stack

    def test_ordinary_activity_defaults_to_proper_driver(self):
        account = DailyAccount()
        def execute(session, profile, **options):
            self.assertEqual(options['maximum'], 15)
            self.assertFalse(options['upgrade'])
            return profile, dict(results=[], running=False, error=None, battles=0, properCombat=True)
        with self.mocks(), patch.object(driver, 'run', side_effect=execute) as run:
            _, result = coliseum.run(account, {}, lambda value: None)
        run.assert_called_once()
        self.assertTrue(result.get('properCombat'), result)
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])

    def test_manual_daily_bridge_uses_participation_with_two_snapshots(self):
        import activities
        account = DailyAccount()
        def execute(session, options, progress):
            self.assertEqual(options,dict(properCombat=False,maxBattles=1,autoUpgrades=False))
            return session.account(), dict(results=[dict(activity='Coliseum battle', status='blocked')],
                running=False, error='Supported battle could not proceed', battles=0)
        with self.mocks(), patch.object(coliseum, 'run', side_effect=execute) as run:
            _, rows = activities.run_coliseum_daily(account)
        run.assert_called_once()
        self.assertEqual(rows[-1]['status'], 'unverified')
        self.assertIn('could not proceed', rows[-1]['reason'])
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])

    def test_pending_daily_delegates_one_participation_attempt_with_same_snapshot_owner(self):
        account = DailyAccount()
        owners = []
        seen = []
        def execute(session, options, progress):
            profile=session.account()
            owners.append(session._smart_snapshot)
            self.assertIsInstance(owners[-1], smart_snapshot.LocalSnapshot)
            self.assertTrue(owners[-1].end_only)
            self.assertEqual(profile['dailies'][0]['id'], QUEST)
            self.assertEqual(options,dict(properCombat=False,maxBattles=1,autoUpgrades=True))
            progress(dict(stage='actual driver callback'))
            return profile, dict(error=None, results=[], running=False, battles=1)
        with self.mocks(), patch.object(coliseum, 'run', side_effect=execute) as run:
            profile, report = coliseum.daily(account, auto_upgrades=True, progress=seen.append)
        run.assert_called_once()
        self.assertEqual(seen, [dict(stage='actual driver callback')])
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertTrue(report['dailyObjective'])
        self.assertEqual(report['battles'], 1)
        self.assertIsNone(account._smart_snapshot)

    def test_completed_claimed_or_absent_daily_skips_the_driver(self):
        for options in (dict(current=1), dict(claimed=True), dict(present=False)):
            with self.subTest(options=options):
                account = DailyAccount(**options)
                with self.mocks(), patch.object(coliseum, 'run', side_effect=AssertionError('No daily attempt needed')):
                    _, report = coliseum.daily(account)
                self.assertEqual(report['battles'], 0)
                self.assertEqual(report['results'][0]['status'], 'skipped')
                self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])
                self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)

    def test_nested_daily_and_run_share_the_existing_smart_owner(self):
        account = DailyAccount()
        owners = []
        @smart_snapshot.tracked(end_only=True)
        def smart_owner(session):
            owners.append(session._smart_snapshot)
            return coliseum.daily(session)
        def execute(session, options, progress):
            self.assertIs(session._smart_snapshot, owners[0])
            self.assertEqual(options['maxBattles'], 1)
            self.assertFalse(options['autoUpgrades']);self.assertFalse(options['properCombat'])
            progress({})  # Optional progress uses a callable no-op.
            return session.account(), dict(results=[], running=False, error=None, battles=1)
        with self.mocks(), patch.object(coliseum, 'run', side_effect=execute):
            _, report = smart_owner(account)
        self.assertEqual(account.calls, ['GetInitialData', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertIsNone(report['error'])

    def test_invalid_daily_options_do_not_download_an_account(self):
        for options in (dict(auto_upgrades=1), dict(progress='not callable')):
            account = DailyAccount()
            with self.mocks(), self.assertRaises(ValueError):coliseum.daily(account, **options)
            self.assertEqual(account.calls, [])

    def test_status_adds_eligibility_and_reason_without_changing_held_state(self):
        for tier, eligible in ((1, True), (5, True), (8, True), (11, True), (12, False)):
            initial = plan_fixture.held(tier=tier)
            before = deepcopy(initial)
            result = coliseum.status(initial, plan_fixture.NOW)
            self.assertIs(result['properCombatEligible'], eligible)
            self.assertFalse(result['properCombatReady'])
            self.assertEqual(result['properCombatReason'], plans.status(initial, plan_fixture.NOW)['reason'])
            self.assertEqual(initial, before)
            if not eligible:self.assertTrue(result['properCombatReason'])


if __name__ == '__main__':
    unittest.main()
