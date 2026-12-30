"""Real local receipts for owned upgrades between stubbed proper battles."""
from contextlib import ExitStack
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from test_coliseum_combat_plan import NOW
from test_coliseum_proper_snapshot_integration import ProperAccount
import account_updates
import coliseum
import coliseum_combat_driver as driver
import coliseum_journal as journals
import coliseum_upgrades as upgrades
import questera
import smart_snapshot
import era_overcharge
from protocol import RpcError, decode, field, first, text

ERA = 'ERA11_ROGUEONE'
MAT = 'era_upgrade_basic_1'
ADVANCED = 'era_upgrade_advanced_1'


def encode(row):
    return b''.join(field(tag, value) for tag, values in row.items() for value in values)


def ingredients(level):
    definition = next(row for row in questera.DATA['eras'][ERA]['eraLevel'] if row['level'] == level)
    recipe = questera.DATA['recipes'][definition['upgradeRecipeId']]['ingredients']
    return (sum(row['minQuantity'] for row in recipe if row['type'] == 3),
            sum(row['minQuantity'] for row in recipe if row['type'] == 7 and row['id'] == MAT),
            sum(row['minQuantity'] for row in recipe if row['type'] == 7 and row['id'] == ADVANCED))


class EarnedAccount(ProperAccount):
    def __init__(self, *, initial_level=3, initial_resources=None, rewards=(), bad_upgrade=False,
                 wrong_final_level=False):
        super().__init__(journals.Journal())
        self.era_level = initial_level
        resources = tuple(initial_resources or ())
        self.funds, self.materials, self.advanced = resources + (0,) * (3 - len(resources))
        self.rewards, self.finishes = rewards, 0
        self.upgrade_requests, self.entry_levels = [], []
        self.bad_upgrade, self.wrong_final_level = bad_upgrade, wrong_final_level

    def initial(self):
        initial = super().initial()
        inventory = decode(b''.join(initial[5]))
        for index, raw in enumerate(inventory.get(1, [])):
            unit = decode(raw)
            if text(unit, 2).startswith('MOROFF:'):
                unit.update({2: [b'MOROFF:SEVEN_STAR'], 8: [7]})
                inventory[1][index] = encode(unit)
        inventory[9] = [raw for raw in inventory.get(9, []) if first(decode(raw), 1) != 50]
        inventory[9].append(field(1, 50) + field(2, self.funds))
        inventory[5] = [field(1, MAT) + field(2, self.materials), field(1, ADVANCED) + field(2, self.advanced)]
        initial[5] = [encode(inventory)]
        status = decode(initial[84][0])
        level = self.era_level - int(self.wrong_final_level and self.reads > 1)
        status[3] = [field(1, 'MOROFF') + field(2, level)]
        initial[84] = [encode(status)]
        return initial

    def rpc(self, service, method, payload=b''):
        if method == 'BattleStart':
            self.entry_levels.append(questera.levels(self._initial)[1]['MOROFF'])
        if method == 'LevelUpEraUnit':
            self.calls.append(method)
            self._last_rpc_updates = []
            base, target = text(decode(payload), 1), first(decode(payload), 2)
            self.upgrade_requests.append((base, target))
            if self.bad_upgrade:
                raise RpcError(9)
            quote = questera.quote(self._initial, self._smart_snapshot.profile, dict(base=base, level=target))
            self.funds -= quote['costs'][50]
            self.materials -= quote['materials'][MAT]
            self.advanced -= quote['materials'].get(ADVANCED, 0)
            self.era_level = target
            debit = field(1, field(1, 50) + field(2, quote['costs'][50]))
            debit += field(4, field(1, MAT) + field(2, quote['materials'][MAT]))
            if quote['materials'].get(ADVANCED):
                debit += field(4, field(1, ADVANCED) + field(2, quote['materials'][ADVANCED]))
            return {1: [field(2, debit)], 2: [field(1, ERA) + field(3, field(1, base) + field(2, target))]}
        reply = super().rpc(service, method, payload)
        if method == 'BattleFinish':
            reward = tuple(self.rewards[self.finishes]) if self.finishes < len(self.rewards) else ()
            currency, material, advanced = reward + (0,) * (3 - len(reward))
            self.finishes += 1
            self.funds += currency
            self.materials += material
            self.advanced += advanced
            if currency or material or advanced:
                gain = field(1, field(1, 50) + field(2, currency)) + field(4, field(1, MAT) + field(2, material))
                if advanced:
                    gain += field(4, field(1, ADVANCED) + field(2, advanced))
                reply[1] = [field(1, gain)]
        return reply


class EarnedUpgradeTests(unittest.TestCase):
    def transport(self, account, *, stopped=False):
        stack = ExitStack()
        # This fixture isolates earned Era level receipts. Overcharge point
        # rewards and stat-group requests have their own native fixture suite.
        stack.enter_context(patch.object(era_overcharge,'run',side_effect=lambda session,payload,progress:(session._smart_snapshot.profile,dict(results=[],error=None,crystalsSpent=0))))
        for name in ('publish', 'publish_projection'):
            stack.enter_context(patch.object(account_updates, name))
        stack.enter_context(patch.object(account_updates, 'operation_scope', return_value='earned-upgrades-fixture'))
        stack.enter_context(patch.object(journals, 'for_session', return_value=account.journal))
        def environment(session, plan):
            self.seen_levels.append(plan['roster'][0]['eraLevel'])
            context = SimpleNamespace(combat=object(), finish=object(), window=object(), run_options=lambda: {})
            context.at_time = lambda timestamp: context
            return context
        self.seen_levels = []
        stack.enter_context(patch.object(driver.environment, 'read', side_effect=environment))
        stack.enter_context(patch.object(driver.capture, 'providers', return_value={}))
        stack.enter_context(patch.object(driver.runtime, 'run', return_value=dict(runtime=object(),
            completedEncounter=not stopped, blockers=['unsupported callback'] if stopped else [],
            turns=2, actions=3, score=123)))
        stack.enter_context(patch.object(driver.finish, 'bind_entry', return_value=object()))
        stack.enter_context(patch.object(driver.finish, 'complete', return_value=SimpleNamespace(score=123, native_outcome=1)))
        stack.enter_context(patch.object(driver.finish, 'validate_prepared', return_value=field(3, 2) + field(7, 11)))
        stack.enter_context(patch.object(driver.scores, 'lookup', return_value=dict(verified=True, score=999, rank=3)))
        return stack

    def execute(self, account, maximum=2, **options):
        with self.transport(account, **options):
            return coliseum.run(account, dict(properCombat=True, autoUpgrades=True, maxBattles=maximum), lambda row: None)[1]

    def test_earned_receipt_requotes_full_chain_before_second_battle_with_two_snapshots(self):
        next_two = tuple(sum(values) for values in zip(ingredients(5), ingredients(6)))
        account = EarnedAccount(initial_resources=ingredients(4), rewards=[next_two])
        report = self.execute(account)
        self.assertIsNone(report['error'], report)
        self.assertEqual(account.upgrade_requests, [('MOROFF', 4), ('MOROFF', 6)])
        self.assertEqual(account.entry_levels, [4, 6])
        self.assertEqual(account.calls, ['GetInitialData', 'LevelUpEraUnit', 'BattleStart', 'BattleFinish',
            'LevelUpEraUnit', 'BattleStart', 'BattleFinish', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(report['snapshotStats']['fallbacks'], 0)
        self.assertEqual(report['upgraded'], 2)
        self.assertEqual(report['spent'], {50: ingredients(4)[0] + next_two[0]})
        self.assertEqual(questera.levels(account._initial)[1]['MOROFF'], 6)
        self.assertIn(6, self.seen_levels)

    def test_unchanged_resources_are_assessed_once_and_insufficient_resources_send_no_upgrade(self):
        account = EarnedAccount(initial_resources=(1, 1))
        with patch.object(upgrades, 'run', wraps=upgrades.run) as apply:
            report = self.execute(account, maximum=3)
        self.assertIsNone(report['error'], report)
        self.assertEqual(apply.call_count, 1)
        self.assertFalse(account.upgrade_requests)
        self.assertEqual(account.entry_levels, [3, 3, 3])
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_daily_then_optional_uses_new_resources_without_double_counting_spending(self):
        account = EarnedAccount(rewards=[ingredients(4), ingredients(5)])
        @smart_snapshot.tracked(end_only=True)
        def whole_job(session):
            profile, daily = coliseum.run(session, dict(autoUpgrades=True, maxBattles=1), lambda row: None)
            before = dict(daily, spent=dict(daily['spent']), results=list(daily['results']))
            profile, optional = coliseum.run(session, dict(autoUpgrades=True, maxBattles=2), lambda row: None)
            report = dict(results=[], details=dict(daily=before, optional=dict(optional)), error=optional['error'])
            session._smart_snapshot.run_report = report
            return profile, report
        with self.transport(account):
            _, report = whole_job(account)
        self.assertIsNone(report['error'], report)
        self.assertEqual(account.upgrade_requests, [('MOROFF', 4), ('MOROFF', 5)])
        self.assertEqual(report['details']['daily']['spent'], {50: ingredients(4)[0]})
        self.assertEqual(report['details']['optional']['spent'], {50: ingredients(5)[0]})
        self.assertEqual(report['details']['daily']['upgraded'], 1)
        self.assertEqual(report['details']['optional']['upgraded'], 1)
        self.assertEqual(account.calls.count('GetInitialData'), 2)
        self.assertEqual(account.entry_levels, [3, 4])

    def test_upgrade_error_stops_before_next_entry(self):
        account = EarnedAccount(rewards=[ingredients(4)], bad_upgrade=True)
        report = self.execute(account, maximum=15)
        self.assertIn('server code 9', report['error'])
        self.assertEqual(account.entry_levels, [3])
        self.assertEqual(account.upgrade_requests, [('MOROFF', 4)])
        self.assertEqual(account.calls.count('GetInitialData'), 2)

    def test_unsupported_retreat_does_not_spend_rewards(self):
        account = EarnedAccount(rewards=[ingredients(4)])
        report = self.execute(account, maximum=15, stopped=True)
        self.assertIn('unsupported callback', report['error'])
        self.assertFalse(account.upgrade_requests)
        self.assertEqual(account.entry_levels, [3])

    def test_final_native_level_mismatch_is_not_confirmed(self):
        account = EarnedAccount(initial_resources=ingredients(4), wrong_final_level=True)
        report = self.execute(account, maximum=1)
        self.assertIsNotNone(report['error'])
        self.assertTrue(any(row['domain'] == 'era' and row['field'] == 'ownedLevelsMatch'
                            for row in report['reconciliationIssues']))
        self.assertEqual(account.calls.count('GetInitialData'), 2)
        self.assertEqual(account.upgrade_requests, [('MOROFF', 4)])

    def test_unknown_local_snapshot_cannot_authorize_upgrades_or_battle_entry(self):
        account = EarnedAccount(initial_resources=ingredients(4))
        account._initial = account.initial()
        with self.transport(account), patch.object(upgrades, 'run') as apply:
            _, report = driver.run(account, dict(serverTime=NOW), maximum=2, upgrade=True, progress=lambda row: None)
        self.assertIn('valid local account snapshot', report['error'])
        apply.assert_not_called()
        self.assertFalse(account.calls)

    def test_fingerprint_includes_bonuses_and_ignores_order_and_unrelated_rewards(self):
        currency = field(1, 50) + field(2, 20) + field(3, 2)
        material = field(1, MAT) + field(2, 10) + field(3, 3)
        initial = {5: [field(9, currency) + field(5, material)]}
        fingerprint = upgrades.resource_fingerprint(initial)
        initial[5] = [field(5, field(1, 'unrelated') + field(2, 900)) + field(5, material) + field(9, currency)]
        self.assertEqual(upgrades.resource_fingerprint(initial), fingerprint)
        initial[5] = [field(5, material) + field(9, field(1, 50) + field(2, 20) + field(3, 3))]
        self.assertNotEqual(upgrades.resource_fingerprint(initial), fingerprint)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            upgrades.resource_fingerprint({5: [field(5, material) + field(5, material)]})
        initial[5] = [field(5, field(1, MAT) + field(2, 10) + field(3, 4)) + field(9, currency)]
        self.assertNotEqual(upgrades.resource_fingerprint(initial), fingerprint)


if __name__ == '__main__':
    unittest.main()
