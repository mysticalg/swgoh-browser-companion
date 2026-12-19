"""Native offline Smart training rejections retain facts and never retry."""
import copy
import hashlib
import sys
import types
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

# This precedes the fixture, registry and every transitive helper import.
store = types.ModuleType('session_store')
store.StoreError = type('StoreError', (RuntimeError,), {})
def prohibited(*args, **kwargs):
    raise AssertionError('Training rejection fixtures must not access saved sessions')
for name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(store, name, prohibited)
store.normalize_ally_code = lambda value: str(value).replace('-', '') if value is not None else None
sys.modules['session_store'] = store
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
sys.path.insert(0, str(ROOT / 'tests'))

from snapshot_native_fixture import NativeFixture
import actions  # Match the idle loader before installing the offline patches.
import account_updates
import activities
import protocol
import rewards
import smart
import smart_snapshot
import smart_task_failures as policy
import traincraft
import upgrades
from protocol import account_snapshot, decode, field, text


DAILY = 'fixture_train_character'
UNIT_ID = 'private-unit-instance-secret'
MATERIAL = min((identity for identity, row in traincraft.DATA['trainingMaterials'].items()
                if row['type'] == 2 and row['xp'] > 0),
               key=lambda identity: (traincraft.DATA['trainingMaterials'][identity]['xp'], identity))


class RejectedTrainingFixture(NativeFixture):
    def __init__(self, server_code=32):
        super().__init__()
        self.level = 47
        self.credits = 10**8
        self.server_code = server_code

    def initial(self):
        initial = super().initial()
        unit = field(1, UNIT_ID) + field(2, 'WICKET:ONE_STAR') + field(8, 1) + field(9, 1) + field(10, 0)
        inventory = (field(9, field(1, 2) + field(2, self.wallet))
                     + field(9, field(1, 1) + field(2, self.credits))
                     + field(1, unit) + field(5, field(1, MATERIAL) + field(2, 7)))
        initial[5] = [inventory]
        initial[21] = [field(1, DAILY) + field(2, 0) + field(3, 1)]
        return initial

    def rpc(self, service, method, payload=b''):
        if method != 'TrainUnit':
            return super().rpc(service, method, payload)
        self.calls.append(method)
        self._last_rpc_updates = []
        request = decode(payload)
        if text(request, 1) != UNIT_ID:
            raise AssertionError('Training request changed the owned native identity')
        if any(text(decode(row), 1) != MATERIAL for row in request.get(3, [])):
            raise AssertionError('Training request changed its quoted material')
        failure = protocol.RpcError(self.server_code)
        failure.rpc_service, failure.rpc_method = service, method
        raise failure


class SmartTrainingRejectionTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        enter = self.stack.enter_context
        enter(patch.object(account_updates, 'publish'))
        enter(patch.object(account_updates, 'publish_projection'))
        enter(patch.object(account_updates, 'operation_scope', return_value='training-rejection-fixture'))
        enter(patch('private_run_log.append'))
        enter(patch('urllib.request.OpenerDirector.open', side_effect=AssertionError('No transport in offline fixtures')))
        enter(patch.object(smart.operation_log, 'emit'))
        enter(patch.object(upgrades, 'emit'))
        enter(patch.dict(activities.DATA['challenges'], {DAILY: dict(type=1, nameKey='Fixture daily', descKey='Train one character')}))

    def test_rejected_daily_retains_named_facts_and_finishes_with_exactly_two_snapshots(self):
        session = RejectedTrainingFixture()
        baseline = copy.deepcopy(session.initial())
        def free_claims(session):
            return account_snapshot(session), dict(results=[], error=None)
        with patch.object(smart.free_rewards, 'claim_all_free', side_effect=free_claims), \
             patch.object(smart.activities, 'run_resource_dailies', side_effect=lambda session:(account_snapshot(session),[])) as later_daily, \
             patch.object(smart.lightspeed, 'run') as later_upgrade:
            profile, result = smart.run(session, dict(steps=['dailies'], autoUpgrades=True,
                upgradeCreditLimit=10**8, crystalLimit=0, autoResources=False, autoFarming=False), lambda _: None)
        self.assertEqual(session.calls, ['GetInitialData', 'TrainUnit', 'GetInitialData'])
        later_daily.assert_called_once()
        later_upgrade.assert_not_called()
        self.assertEqual(result['snapshotStats']['remoteSnapshots'], 2)
        self.assertEqual(result['accountCalls']['fullAccountReads'], 2)
        self.assertEqual(session._initial, baseline)
        self.assertEqual(next(row['quantity'] for row in profile['currencies'] if row['type'] == 1), 10**8)
        failure = result['stageFailures'][0]
        self.assertEqual((failure['request'], failure['responseCode'], failure['requestPhase']),
                         ('UnitRpc.TrainUnit', 32, 'mutation-submission'))
        self.assertTrue(failure['recoverable'])
        self.assertFalse(failure['reconciliationNeeded'])
        self.assertIsNone(result['error'])
        self.assertTrue(result['finishedScan'])
        self.assertIn('RECORDNOTFOUND', str(result['warnings']))
        self.assertIn('Wicket training to level 2', str(result['warnings']))
        self.assertNotIn('Local account update could not be applied', str(result['warnings']))
        rejection = failure['rejectedAction']
        self.assertEqual((rejection['base'], rejection['name'], rejection['kind'], rejection['target']),
                         ('WICKET', 'Wicket', 'training', 2))
        self.assertEqual(rejection['unitFingerprint'], hashlib.sha256(UNIT_ID.encode()).hexdigest())
        self.assertEqual(rejection['beforeUnit'], dict(level=1, xp=0))
        self.assertEqual(rejection['beforeMaterials'], {MATERIAL: 7})
        self.assertEqual(rejection['materials'], {MATERIAL: 1})
        self.assertGreater(rejection['expectedCredits'], 0)
        self.assertEqual(result['details']['Daily objectives first']['results'][0]['rejectedAction'], rejection)
        self.assertNotIn(UNIT_ID, str(result))

    def test_numeric_local_cause_keeps_original_rejection_despite_later_block_metadata(self):
        session = RejectedTrainingFixture()
        session._smart_snapshot = smart_snapshot.LocalSnapshot(session, end_only=True)
        session._smart_snapshot.stop_reason = 'UnitRpc.TrainUnit: server response code 32'
        failure = smart_snapshot.LocalStateUnavailable('arbitrary-error-secret')
        failure.rpc_service, failure.rpc_method = 'ChallengeRpc', 'ClaimChallenge'
        observer = policy.Run(session)
        with observer.task('daily') as frame:
            frame.update(failure=failure, failure_request=('ChallengeRpc', 'ClaimChallenge'))
            diagnostic = observer.describe('Daily objectives first', failure, frame)
        self.assertEqual((diagnostic['request'], diagnostic['responseCode'], diagnostic['requestPhase']),
                         ('UnitRpc.TrainUnit', 32, 'mutation-submission'))
        self.assertNotIn('arbitrary-error-secret', str(diagnostic))
        self.assertNotIn('ClaimChallenge', str(diagnostic))
        for suffix in ('32 SECRET', '-1', '2147483648', '00032'):
            session._smart_snapshot.stop_reason = 'UnitRpc.TrainUnit: server response code ' + suffix
            report = policy.local_snapshot_failure(session)
            self.assertNotIn('responseCode', report)
            self.assertNotIn('SECRET', str(report))

    def test_server_code_40_is_a_declined_candidate_and_does_not_quarantine(self):
        session = RejectedTrainingFixture(server_code=40)
        def free_claims(session):
            return account_snapshot(session), dict(results=[], error=None)
        with patch.object(smart.free_rewards, 'claim_all_free', side_effect=free_claims), \
             patch.object(smart.activities, 'run_resource_dailies', side_effect=lambda session:(account_snapshot(session),[])) as later_daily:
            profile, result = smart.run(session, dict(steps=['dailies'], autoUpgrades=True,
                upgradeCreditLimit=10**8, crystalLimit=0, autoResources=False, autoFarming=False), lambda _: None)
        later_daily.assert_called_once()
        self.assertIsNone(result['error'], result)
        self.assertEqual(result['snapshotStats']['remoteSnapshots'], 2)
        failure = result['stageFailures'][0]
        self.assertEqual((failure['request'], failure['responseCode']), ('UnitRpc.TrainUnit', 40))
        self.assertTrue(failure['recoverable'])
        self.assertFalse(failure['reconciliationNeeded'])
        self.assertIn('server response code 40', str(result['warnings']))

    def test_training_fact_filter_uses_catalogues_and_never_copies_arbitrary_results(self):
        value = dict(kind='training', base='WICKET', name='SECRET-auth-name', serverCode=32,
                     target=2, expectedCredits=10, materials={MATERIAL: 1}, beforeMaterials={MATERIAL: 7},
                     beforeUnit=dict(level=1, xp=0), beforeCurrencies={'1': 100, '2': 50},
                     unitFingerprint='a' * 64, results=[dict(token='SECRET')], payload=b'SECRET')
        filtered = policy.training_rejection(value)
        self.assertEqual(filtered['name'], rewards.CATALOGUE['units']['WICKET'])
        self.assertNotIn('SECRET', str(filtered))
        self.assertNotIn('results', filtered)
        for changes in (dict(base='SECRET'), dict(kind='gear-slot'), dict(serverCode=True),
                        dict(target=86), dict(expectedCredits=-1)):
            self.assertEqual(policy.training_rejection(dict(value, **changes)), {})
        filtered = policy.training_rejection(dict(value, materials={'SECRET': 1}, beforeMaterials={'SECRET': 7},
            beforeUnit=dict(level=1, xp=0, token='SECRET'), beforeCurrencies={'SECRET': 100}, unitFingerprint='SECRET'))
        for key in ('materials', 'beforeMaterials', 'beforeUnit', 'beforeCurrencies', 'unitFingerprint'):
            self.assertNotIn(key, filtered)
        self.assertNotIn('SECRET', str(filtered))


if __name__ == '__main__':
    unittest.main()
