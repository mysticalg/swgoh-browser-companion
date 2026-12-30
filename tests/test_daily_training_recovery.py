"""Bounded daily fallback uses native fixture replies and exactly two reads."""
import copy
import sys
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

store = types.ModuleType('session_store')
store.StoreError = type('StoreError', (RuntimeError,), {})
def prohibited(*args, **kwargs):
    raise AssertionError('Recovery fixtures must not access saved sessions')
for name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(store, name, prohibited)
store.normalize_ally_code = lambda value: str(value).replace('-', '') if value is not None else None
sys.modules['session_store'] = store
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
sys.path.insert(0, str(ROOT / 'tests'))

import test_smart_training_rejection as support
from snapshot_native_fixture import NativeFixture
import daily_training_recovery as recovery
from protocol import account_snapshot, decode, field, first, text
import protocol
import smart
import smart_snapshot
import traincraft
import upgrades
import questtraining


BASES = ('BAILORGANA', 'CAPTAINREX', 'CHOPPERS3', 'GEONOSIANSOLDIER')


class RecoveryFixture(NativeFixture):
    def __init__(self, *, bases=BASES[:2], rejects=1, mode='32', hidden=None, empty_energy=False):
        super().__init__()
        self.level = 47;self.credits = 10**8;self.materials = 50;self.daily_current = 0
        self.units = {base: dict(level=1, xp=0) for base in bases}
        self.rejects, self.mode, self.hidden = rejects, mode, hidden
        self.attempted = []
        if empty_energy:self.stored = {}

    def unit_raw(self, base):
        return (field(1, 'private-owned-' + base) + field(2, base + ':SEVEN_STAR')
                + field(8, 7) + field(9, self.units[base]['level']) + field(10, self.units[base]['xp']))

    def initial(self):
        initial = super().initial()
        initial[5] = [field(9, field(1, 2) + field(2, self.wallet))
            + field(9, field(1, 1) + field(2, self.credits))
            + field(5, field(1, support.MATERIAL) + field(2, self.materials))
            + b''.join(field(1, self.unit_raw(base)) for base in self.units)]
        initial[21] = [field(1, support.DAILY) + field(2, self.daily_current) + field(3, 1)]
        return initial

    def rpc(self, service, method, payload=b''):
        if method not in ('TrainUnit', 'PromoteUnit'):
            return super().rpc(service, method, payload)
        self.calls.append(method);self._last_rpc_updates = []
        request = decode(payload);identity = text(request, 1)
        base = next((base for base in self.units if identity == 'private-owned-' + base), None)
        if base is None:raise AssertionError('Request did not use an owned exact identity')
        self.attempted.append(base)
        if len(self.attempted) <= self.rejects:
            if self.hidden == 'credits':self.credits -= 7
            if self.hidden == 'materials':self.materials -= 1
            if self.hidden == 'xp':self.units[base]['xp'] += 1
            if self.mode == 'timeout':raise TimeoutError('Private fixture timeout')
            if self.mode == 'malformed':return {99: [b'Private unknown receipt']}
            failure = protocol.RpcError(int(self.mode) if self.mode in ('40', '41') else 32)
            failure.rpc_service = service
            failure.rpc_method = 'PromoteUnit' if self.mode == 'wrong-metadata' else method
            raise failure
        selected = [(text(decode(row), 1), first(decode(row), 2)) for row in request.get(3, ())]
        if len(selected) != 1 or selected[0][0] != support.MATERIAL:
            raise AssertionError('Unexpected training material request')
        quote = traincraft.training(decode(self.unit_raw(base)), base, 2, {support.MATERIAL: self.materials})
        if quote['materials'] != [dict(id=name, quantity=quantity) for name, quantity in selected]:
            raise AssertionError('Request changed its independent quote')
        self.credits -= quote['credits'];self.materials -= selected[0][1]
        self.units[base].update(level=quote['target'], xp=quote['expectedXp'])
        self.daily_current = 1
        self._last_rpc_updates = [field(2, 7) + field(3, field(1,
            field(1, support.DAILY) + field(2, 1) + field(3, 1)))]
        debit = field(1, field(1, 1) + field(2, quote['credits']))
        debit += field(4, field(1, support.MATERIAL) + field(2, selected[0][1]))
        return {24: [field(2, debit) + field(1, field(2, self.unit_raw(base)))]}


class DailyTrainingRecoveryTests(unittest.TestCase):
    def setUp(self):
        support.SmartTrainingRejectionTests.setUp(self)
        def unchanged(session, *args, **kwargs):
            return account_snapshot(session), dict(results=[], error=None)
        for owner, name in ((smart.free_rewards, 'claim_all_free'), (smart.activities, 'run_resource_dailies'),
            (smart.activities, 'run_challenge_dailies'), (smart.activities, 'run_arena_daily'),
            (smart.activities, 'run_coliseum_daily'), (smart.activities, 'run_galactic_war_daily'),
            (smart.lightspeed, 'run')):
            self.stack.enter_context(patch.object(owner, name, side_effect=unchanged))

    def run_smart(self, session):
        return smart.run(session, dict(steps=['dailies'], autoUpgrades=True, upgradeCreditLimit=10**8,
            crystalLimit=0, autoResources=False, autoFarming=False), lambda _: None)

    def assert_two(self, session, result):
        self.assertEqual(session.calls.count('GetInitialData'), 2)
        self.assertEqual(result['accountCalls']['fullAccountReads'], 2)
        self.assertEqual(result['snapshotStats']['remoteSnapshots'], 2)
        self.assertFalse(hasattr(session, '_daily_training_attempt'))
        self.assertNotIn('private-owned-', str(result))

    def test_reject_first_then_distinct_success_completes_counter_without_extra_read(self):
        session = RecoveryFixture()
        profile, result = self.run_smart(session)
        self.assert_two(session, result)
        self.assertIsNone(result['error'], result)
        self.assertEqual(session.attempted, list(BASES[:2]))
        self.assertEqual(session.calls, ['GetInitialData', 'TrainUnit', 'TrainUnit', 'GetInitialData'])
        self.assertEqual(session.daily_current, 1)
        self.assertEqual(profile['dailies'][0]['current'], 1)
        daily = result['details']['Daily objectives first']
        self.assertEqual(daily['blockedTrainingCandidates'][0]['base'], BASES[0])
        self.assertEqual([row['status'] for row in daily['results']], ['blocked candidate', 'upgraded'])
        self.assertEqual(daily['creditsSpent'], 10**8 - session.credits)
        self.assertGreater(daily['creditsSpent'], 0)
        self.assertFalse(result['stageFailures'])
        self.assertNotIn('reconciliationIssues', result)

    def test_three_distinct_rejections_stop_before_a_fourth_candidate(self):
        session = RecoveryFixture(bases=BASES, rejects=10)
        _, result = self.run_smart(session)
        self.assert_two(session, result)
        self.assertEqual(session.attempted, list(BASES[:3]))
        self.assertIsNone(result['error'])
        self.assertTrue(result['completedWithErrors'])
        self.assertTrue(result['stageFailures'])
        self.assertIn('Three distinct daily training candidates', result['details']['Daily objectives first']['error'])
        self.assertEqual(len(result['details']['Daily objectives first']['blockedTrainingCandidates']), 3)
        self.assertEqual(result['snapshotStats']['localUpdates'], 0)

    def test_no_alternative_stops_and_reject_only_unexpected_changes_are_verified_without_energy(self):
        for hidden, domain, label in ((None, None, None), ('credits', 'currency', 'quantity'),
                                      ('materials', 'inventory', 'quantity'), ('xp', 'unit', 'xp')):
            with self.subTest(hidden=hidden):
                session = RecoveryFixture(bases=BASES[:1], rejects=10, hidden=hidden, empty_energy=True)
                _, result = self.run_smart(session)
                self.assert_two(session, result)
                self.assertEqual(session.attempted, list(BASES[:1]))
                self.assertTrue(result['completedWithErrors'])
                self.assertTrue(result['stageFailures'])
                self.assertIn('No eligible alternative daily training candidate', result['details']['Daily objectives first']['error'])
                if hidden:
                    self.assertIn('did not match the reconciliation snapshot', result['error'])
                    self.assertTrue(result['reconciliationNeeded'])
                else:
                    self.assertIsNone(result['error'])
                self.assertEqual(result['snapshotStats']['localUpdates'], 0)
                if hidden:
                    self.assertTrue(any(row['domain'] == domain and row['field'] == label for row in result['reconciliationIssues']))
                else:self.assertNotIn('reconciliationIssues', result)

    def test_hidden_debit_during_rejection_cannot_be_hidden_by_successful_alternate(self):
        session = RecoveryFixture(hidden='materials', empty_energy=True)
        _, result = self.run_smart(session)
        self.assert_two(session, result)
        self.assertEqual(session.attempted, list(BASES[:2]))
        self.assertIn('did not match the reconciliation snapshot', result['error'])
        self.assertTrue(any(row['domain'] == 'inventory' for row in result['reconciliationIssues']))

    def test_code_40_excludes_the_rejected_unit_and_uses_one_distinct_candidate(self):
        session = RecoveryFixture(mode='40')
        _, result = self.run_smart(session)
        self.assert_two(session, result)
        self.assertEqual(session.attempted, list(BASES[:2]))
        self.assertEqual(session.daily_current, 1)
        self.assertIsNone(result['error'])
        self.assertEqual(result['details']['Daily objectives first']['blockedTrainingCandidates'][0]['serverCode'], 40)
        self.assertFalse(result['stageFailures'])

    def test_malformed_accepted_timeout_wrong_code_and_wrong_metadata_never_fall_back(self):
        for mode in ('malformed', 'timeout', '41', 'wrong-metadata'):
            with self.subTest(mode=mode):
                session = RecoveryFixture(mode=mode)
                _, result = self.run_smart(session)
                self.assert_two(session, result)
                self.assertEqual(session.attempted, list(BASES[:1]))
                self.assertTrue(result['error'])
                self.assertEqual(session.daily_current, 0)

    def test_unscoped_or_wrong_method_rejection_does_not_preserve_local_validity(self):
        for scoped, method in ((False, 'TrainUnit'), (True, 'PromoteUnit')):
            with self.subTest(scoped=scoped, method=method):
                session = RecoveryFixture()
                @smart_snapshot.tracked(end_only=True)
                def action(session):
                    profile = account_snapshot(session)
                    req = dict(base=BASES[0], name=BASES[0], kind='level', target=2)
                    row = upgrades.quotes(session._initial, profile, 'QUESTS', requirements=[req])[0]
                    def submit():
                        try:session.rpc('UnitRpc', method, field(1, row['unitId']))
                        except protocol.RpcError:pass
                        self.assertFalse(session._smart_snapshot.valid)
                    if scoped:
                        with recovery.scoped(session, row, support.DAILY):submit()
                    else:submit()
                    return profile, dict(error='Stopped rejected fixture', results=[])
                _, result = action(session)
                self.assert_two(session, result)
                self.assertEqual(len(session.attempted), 1)

    def test_exclusions_reach_later_upgrade_and_generic_lesson_planning_in_same_run(self):
        session = RecoveryFixture()
        @smart_snapshot.tracked(end_only=True)
        def action(session):
            profile = account_snapshot(session)
            req = dict(base=BASES[0], name=BASES[0], kind='level', target=2)
            row = upgrades.quotes(session._initial, profile, 'QUESTS', requirements=[req])[0]
            with recovery.scoped(session, row, support.DAILY):
                _, rejected = upgrades.run(session, dict(legendGoal='QUESTS', creditLimit=10**8), lambda _: None,
                    requirements=[req], max_actions=1, enrich_result=False, batch_actions=False)
            self.assertEqual(rejected['rejection']['serverCode'], 32)
            self.assertTrue(session._smart_snapshot.valid)
            _, repeated = upgrades.run(session, dict(legendGoal='QUESTS', creditLimit=10**8), lambda _: None,
                requirements=[req], max_actions=1, enrich_result=False, batch_actions=False)
            self.assertEqual(repeated['results'], [])
            with patch.object(questtraining, 'plans', return_value=[]) as plans:
                questtraining.run(session, dict(creditLimit=10**8), lambda _: None)
            self.assertIn(BASES[0], plans.call_args_list[0].args[2])
            return profile, dict(error=None, results=[])
        _, result = action(session)
        self.assert_two(session, result)
        self.assertEqual(session.attempted, [BASES[0]])

    def test_scope_requires_exact_unique_owned_wire_references_and_one_owner_dispatch(self):
        session = RecoveryFixture()
        @smart_snapshot.tracked(end_only=True)
        def action(session):
            profile = account_snapshot(session)
            req = dict(base=BASES[0], name=BASES[0], kind='level', target=2)
            row = upgrades.quotes(session._initial, profile, 'QUESTS', requirements=[req])[0]
            original = copy.deepcopy(session._initial)
            inventory = decode(first(original, 5))
            def packed(record):return b''.join(field(tag, value) for tag, values in record.items() for value in values)
            def invalid(change, quote=None):
                changed = copy.deepcopy(inventory);change(changed)
                session._initial = {**original, 5: [packed(changed)]}
                self.assertIsNone(recovery._prepare(session, quote or row, support.DAILY))
                session._initial = copy.deepcopy(original)
            invalid(lambda data: data[1].append(data[1][0]))
            invalid(lambda data: data[1].__setitem__(0, data[1][0] + field(1, row['unitId'])))
            invalid(lambda data: data[5].append(data[5][0]))
            invalid(lambda data: data[5].__setitem__(0, data[5][0] + field(2, 50)))
            invalid(lambda data: None, dict(row, materials=[dict(id=support.MATERIAL, quantity=51)]))
            invalid(lambda data: None, dict(row, materials=row['materials'] * 2))
            invalid(lambda data: None, dict(row, unitId='unowned-private-id'))
            # Replacement decoding of malformed UTF-8 must not authorize a
            # different serialized parent ID from the owned native bytes.
            invalid(lambda data: data[1].__setitem__(0,
                field(1, b'\xff') + field(2, BASES[0] + ':SEVEN_STAR') + field(9, 1)),
                dict(row, unitId='\ufffd'))
            with recovery.scoped(session, row, support.DAILY) as attempt:
                self.assertIsNotNone(attempt)
                recovery.dispatched(session, ('UnitRpc', 'TrainUnit'), attempt.payload)
                failure = protocol.RpcError(32)
                failure.rpc_service, failure.rpc_method = 'UnitRpc', 'TrainUnit'
                with ThreadPoolExecutor(max_workers=1) as executor:
                    self.assertFalse(executor.submit(recovery.retain_rejected, session,
                        ('UnitRpc', 'TrainUnit'), attempt.payload, failure).result(timeout=10))
                self.assertTrue(recovery.retain_rejected(session, ('UnitRpc', 'TrainUnit'), attempt.payload, failure))
                self.assertFalse(recovery.retain_rejected(session, ('UnitRpc', 'TrainUnit'), attempt.payload, failure))
                with self.assertRaises(smart_snapshot.LocalStateUnavailable):
                    recovery.dispatched(session, ('UnitRpc', 'TrainUnit'), attempt.payload)
            return profile, dict(error='Duplicate attempt blocked before transport', results=[])
        _, result = action(session)
        self.assert_two(session, result)
        self.assertEqual(session.attempted, [])

    def test_final_proof_rejects_duplicate_resources_unit_scalars_and_bonus_changes(self):
        baseline = RecoveryFixture().initial()
        for mutation, domain in (
            (lambda inventory: inventory[5].append(inventory[5][0]), 'inventory'),
            (lambda inventory: inventory[5].__setitem__(0, inventory[5][0] + field(3, 1)), 'inventory'),
            (lambda inventory: inventory[1].__setitem__(0, inventory[1][0] + field(1, 'private-other-id')), 'unit')):
            with self.subTest(domain=domain):
                changed = copy.deepcopy(baseline)
                inventory = decode(first(changed, 5));mutation(inventory)
                changed[5] = [b''.join(field(tag, value) for tag, values in inventory.items() for value in values)]
                issues = []
                def issue(domain, label, expected, actual, **details):
                    issues.append(dict(domain=domain, field=label, **details))
                self.assertFalse(recovery.verify(baseline, changed, issue, smart_snapshot._mod_signature))
                self.assertTrue(any(row['domain'] == domain for row in issues))
                self.assertNotIn('private-other-id', str(issues))

    def test_daily_only_recovery_never_invokes_unrelated_lightspeed_tokens(self):
        session = RecoveryFixture()
        with patch.object(smart.lightspeed, 'run', side_effect=AssertionError('Unrelated high-value token would be consumed')) as tokens:
            _, result = self.run_smart(session)
        tokens.assert_not_called()
        self.assert_two(session, result)
        self.assertIsNone(result['error'], result)
        self.assertEqual(session.attempted, list(BASES[:2]))
        self.assertFalse(any(row['activity'] == 'Owned Lightspeed tokens' for row in result['results']))
        self.assertEqual(smart.planned_stages(['dailies'], True, False, '', None),
                         smart.planned_stages(['dailies'], False, False, '', None))

    def test_explicit_quest_and_legend_upgrade_scopes_keep_the_token_stage(self):
        def reached(session, *args, **kwargs):
            return account_snapshot(session), dict(results=[], error='Fixture stopped without retrying')
        goal = smart.legends.GOALS[0]['id']
        for steps, chosen in ((['quests'], ''), ([], goal)):
            with self.subTest(steps=steps, goal=chosen):
                session = RecoveryFixture()
                with patch.object(smart.lightspeed, 'run', side_effect=reached) as tokens:
                    _, result = smart.run(session, dict(steps=steps, legendGoal=chosen, autoUpgrades=True,
                        upgradeCreditLimit=10**8, crystalLimit=0, autoResources=False, autoFarming=False), lambda _: None)
                tokens.assert_called_once()
                self.assert_two(session, result)
                self.assertEqual(session.attempted, [])
                self.assertTrue(any(row['activity'] == 'Owned Lightspeed tokens' for row in result['results']))


if __name__ == '__main__':
    unittest.main()
