"""Offline Era squad budgeting and receipt checks. No linked account access."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

_store = types.ModuleType('session_store')
_store.StoreError = type('StoreError', (RuntimeError,), {})
_store.normalize_ally_code = lambda value: str(value).replace('-', '')


def prohibited(*args, **kwargs):
    raise AssertionError('No saved account access in Coliseum tests')


for _name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(_store, _name, prohibited)


@contextmanager
def _override(mapping, key, value):
    # Restore just the replaced key. Modules imported inside the guard must
    # keep their original identities for later fixtures and idle reloads.
    missing = object()
    previous = mapping.get(key, missing)
    mapping[key] = value
    try:
        yield
    finally:
        if previous is missing:
            mapping.pop(key, None)
        else:
            mapping[key] = previous


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
with _override(sys.modules, 'session_store', _store):
    import telemetry_history
    from snapshot_native_fixture import NativeFixture
    import coliseum_upgrades as upgrades
    import job_control
    import questera
    import smart_snapshot
    from protocol import RpcError, account_snapshot, decode, field, first, text


def setUpModule():
    """Install fresh storage per test module, never during test discovery."""
    root = unittest.enterModuleContext(tempfile.TemporaryDirectory())
    unittest.enterModuleContext(_override(os.environ, 'LOCALAPPDATA', root))
    unittest.enterModuleContext(_override(os.environ, 'SWGOH_SERVER_MODE', '0'))
    unittest.enterModuleContext(_override(sys.modules, 'session_store', _store))
    history = telemetry_history.TelemetryHistory(Path(root) / 'test.sqlite3')
    unittest.enterModuleContext(patch.object(telemetry_history, '_history', history))
    unittest.addModuleCleanup(history.close)


ERA = 'ERA11_ROGUEONE'
SQUAD = ['MOROFF', 'EDRIOTWOTUBES']
MAT = 'era_upgrade_basic_1'


class Squad(NativeFixture):
    def __init__(self, funds=600, materials=30, bases=SQUAD):
        super().__init__()
        self.funds, self.materials = funds, materials
        self.levels = dict.fromkeys(bases, 0)
        self.stars = 3
        self.requests = []
        self.bad = None

    def initial(self):
        initial = super().initial()
        initial.pop(21)
        initial[84] = [field(1, ERA) + field(5, 12) + b''.join(
            field(3, field(1, base) + field(2, level)) for base, level in self.levels.items() if level)]
        initial[5] = [initial[5][0] + field(9, field(1, 50) + field(2, self.funds))
                      + field(5, field(1, MAT) + field(2, self.materials)) + b''.join(
                          field(1, field(1, 'owned-' + base) + field(2, base + ':THREE_STAR')
                                + field(8, self.stars)) for base in self.levels)]
        return initial

    def rpc(self, service, method, payload=b''):
        if (service, method) != ('SagaRpc', 'LevelUpEraUnit'):
            return super().rpc(service, method, payload)
        self.calls.append(method)
        self._last_rpc_updates = []
        base, target = text(decode(payload), 1), first(decode(payload), 2)
        self.requests.append((base, target))
        if self.bad == 'decline':
            raise RpcError(9)
        if self.bad == 'lost':
            raise TimeoutError('untrusted')
        if self.bad == 'cancel':
            raise job_control.JobCancelled()
        row = questera.quote(self._initial, self._smart_snapshot.profile, dict(base=base, level=target))
        cost = row['costs'][50] + int(self.bad == 'currency')
        count = row['materials'][MAT] + int(self.bad == 'material')
        self.funds -= cost
        self.materials -= count
        self.levels[base] = target + int(self.bad == 'level')
        delta = field(1, field(1, 50) + field(2, cost)) + field(4, field(1, MAT) + field(2, count))
        if self.bad == 'crystals':
            self.wallet -= 1
            delta += field(1, field(1, 2) + field(2, 1))
        if self.bad == 'identity':
            base = SQUAD[1]
        status = field(1, ERA) + field(3, field(1, base) + field(2, self.levels[base]))
        extra = field(1, field(1, field(1, 50) + field(3, 1))) if self.bad == 'bonus' else b''
        return {1: [field(2, delta) + extra], 2: [status]}


@smart_snapshot.tracked(end_only=True)
def perform(session, bases=SQUAD):
    return upgrades.run(session, account_snapshot(session), bases, lambda _: None)


class ColiseumUpgrades(unittest.TestCase):
    def test_group_reuses_each_identity_checked_initial_read_for_coliseum(self):
        import coliseum
        import multi_account
        accounts = [dict(allyCode=str(111222330 + i)) for i in range(8)]
        sessions = {}

        class GroupFixture(NativeFixture):
            def __init__(self, record):
                super().__init__()
                self.code = record['allyCode']
                sessions[self.code] = self

            def active(self):
                return True

            def player(self):
                return field(19, int(self.code)) + field(3, self.level)

            def initial(self):
                # An already-entered account still gets an independent final
                # check. Neither the seed nor an account may be borrowed.
                return {1: [('fixture-' + self.code).encode()], 2: [self.player()], 5: [b''],
                        84: [field(1, ERA)], 86: [1]}

        registry = types.SimpleNamespace(
            ACTIONS={'coliseum.run': {}},
            execute=lambda action, session, payload, progress: coliseum.run(session, payload, progress))
        with (_override(sys.modules, 'actions', registry),
              patch.object(multi_account, 'Session', GroupFixture),
              patch.object(multi_account.session_store, 'load', side_effect=lambda key: dict(allyCode=key))):
            # This fixture exercises legacy seed ownership, without real combat
            # packets or a server-anchored battle clock.
            report = multi_account.run('/api/action/coliseum.run', {'properCombat': False}, accounts, lambda *_: None)
        self.assertIsNone(report['error'], report)
        self.assertEqual(len(report['accounts']), 8)
        for row in report['accounts']:
            self.assertEqual(sessions[row['allyCode']].calls, ['GetInitialData', 'GetLeaderboard', 'GetInitialData'])
            self.assertEqual(row['result']['snapshotStats']['remoteSnapshots'], 2)
            self.assertEqual(row['result']['accountCalls']['fullAccountReads'], 2)

    def test_balances_shared_currency_with_one_request_per_owned_unit_and_two_reads(self):
        session = Squad()
        _, report = perform(session, ['SAWGERRERA:LOANED', *SQUAD, *SQUAD])
        self.assertIsNone(report['error'], report)
        self.assertEqual(session.requests, [('MOROFF', 2), ('EDRIOTWOTUBES', 2)])
        self.assertEqual((report['spent'], report['upgraded'], report['crystalsSpent']), ({50: 600}, 2, 0))
        self.assertEqual(session.calls, ['GetInitialData', 'LevelUpEraUnit', 'LevelUpEraUnit', 'GetInitialData'])
        self.assertEqual(report['snapshotStats']['fallbacks'], 0)

    def test_scarce_materials_and_lower_level_take_priority(self):
        session = Squad(1000, 15)
        session.levels['MOROFF'] = 3
        _, report = perform(session)
        self.assertIsNone(report['error'])
        self.assertEqual(session.requests, [('EDRIOTWOTUBES', 2)])

    def test_named_selected_quest_takes_priority(self):
        session = Squad(300, 15)
        with patch.object(questera, 'plans', return_value=[dict(base=SQUAD[1], level=2)]):
            _, report = perform(session)
        self.assertIsNone(report['error'])
        self.assertEqual(session.requests, [('EDRIOTWOTUBES', 2)])

    def test_only_selected_owned_released_affordable_eligible_units(self):
        for selected in ([], ['SAWGERRERA:LOANED'], ['BAILORGANA'], ['JYNERSOUNDERCOVER'], ['GENERALMERRICK']):
            session = Squad(bases=[*SQUAD, 'BAILORGANA', 'JYNERSOUNDERCOVER'])
            _, report = perform(session, selected)
            self.assertIsNone(report['error'])
            self.assertFalse(session.requests)
        for attr, val in [('stars', 2), ('funds', 99), ('materials', 4), ('server_time', 1)]:
            session = Squad()
            setattr(session, attr, val)
            perform(session)
            self.assertFalse(session.requests)

    def test_five_writes_maximum(self):
        bases = questera.DATA['eras'][ERA]['eraUnitId']
        session = Squad(500, 25, bases)
        session.server_time = int(questera.activities.ERAS[ERA]['end']) // 1000 - 1
        _, report = perform(session, bases)
        self.assertIsNone(report['error'], report)
        self.assertEqual(session.requests, [(base, 1) for base in bases[:5]])

    def test_stale_projected_wallet_and_ambiguous_status_block_before_spending(self):
        for mismatch in ('wallet', 'level', 'account'):
            with self.subTest(mismatch=mismatch):
                session = Squad()
                profile = account_snapshot(session)
                if mismatch == 'wallet':
                    next(c for c in profile['currencies'] if c['type'] == 50)['quantity'] += 1
                elif mismatch == 'account':
                    profile['allyCode'] = '222222222'
                else:
                    status = field(1, SQUAD[0]) + field(2, 1) + field(2, 2)
                    session._initial[84][0] += field(3, status)
                _, report = upgrades.run(session, profile, SQUAD, lambda _: None)
                self.assertTrue(report['error'])
                self.assertFalse(session.requests)

    def test_uncertain_or_declined_write_stops_without_second_target(self):
        for mode in ('lost', 'decline', 'currency', 'material', 'crystals', 'level', 'identity'):
            with self.subTest(mode=mode):
                session = Squad()
                session.bad = mode
                _, report = perform(session)
                self.assertTrue(report['error'])
                self.assertEqual(report['upgraded'], 0)
                self.assertEqual(len(session.requests), 1)
                self.assertEqual(session.calls.count('GetInitialData'), 2)
                self.assertNotIn('untrusted', str(report))

    def test_bonus_annotation_does_not_invent_an_additional_currency_credit(self):
        session=Squad();session.bad='bonus'
        _,report=perform(session)
        self.assertIsNone(report['error'],report)
        self.assertGreater(report['upgraded'],0)
        self.assertEqual(report['snapshotStats']['remoteSnapshots'],2)

    def test_cancellation_propagates(self):
        session = Squad()
        session.bad = 'cancel'
        with self.assertRaises(job_control.JobCancelled):
            perform(session)
        self.assertEqual(len(session.requests), 1)


if __name__ == '__main__':
    unittest.main()
