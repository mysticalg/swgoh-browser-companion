import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))

from protocol import decode, field, first, text, RpcError
import gac_auto_setup as setup


BASES = [
    'PADMEAMIDALA', 'FIRSTORDERTROOPER', 'CADBANE', 'FIRSTORDEREXECUTIONER',
    'JEDIKNIGHTCONSULAR', 'ZEBS3', 'LUKESKYWALKER', 'SHAAKTI',
]


def locked_roster(bases=BASES):
    return [field(8, 85) + field(9, 13) + field(13, base + ':SEVEN_STAR') + field(14, f'instance-{i}') for i, base in enumerate(bases)]


def player_status(bases=BASES, used=()):
    unit_status = b''.join(field(1, f'instance-{i}') + field(2, 'used-zone') for i in used)
    return field(2, unit_status) + b''.join(field(3, raw) for raw in locked_roster(bases))


def match(map_id='4zone_3v3_ga2_c3s1', state=1):
    return field(1, map_id) + field(5, 1) + field(6, 5000) + field(8, 1) + field(11, state) + field(15, 1000)


def status(joined=True, state=1, bases=BASES):
    return {4: [field(1, 'gac-event:instance') + field(2, match(state=state)) + field(3, 1) + field(5, int(joined)) + field(8, player_status(bases))]}


def events(joined=True):
    instance = field(1, 'instance') + field(2, 1500) + field(3, 5_000) + field(4, 1) + field(14, int(joined))
    return {1: [field(1, 'gac-event') + field(7, 10) + field(12, 2) + field(27, '4zone_3v3_ga2_c3s1') + field(10, instance)]}


def layout(config, allowed=1, squad=None):
    zone = field(1, 0) + field(3, allowed)
    if squad:
        zone += field(2, squad)
    return field(1, config) + field(2, zone)


class Session:
    def __init__(self, joined=True):
        self.initial = {76: [layout('3v3'), layout('5v5')]}
        self.joined = joined
        self.calls = []
        self.saved = []
        self.join_error = None
        self._initial = self.initial

    def account(self):
        self._initial = self.initial
        return dict(serverTime=1000, level=85, allyCode='1', name='Wonky', roster=[])

    def rpc(self, service, method, request=b''):
        self.calls.append((service, method, request))
        if method == 'GetEvents':
            return events(self.joined)
        if method == 'GetTerritoryMapStatuses':
            return status(self.joined)
        if method == 'JoinTerritoryEvent':
            if self.join_error is not None:
                raise self.join_error
            self.joined = True
            return {}
        if method == 'SaveTerritoryDefense':
            defense = decode(first(decode(request), 1, b''))
            config = text(defense, 1)
            self.saved.append(config)
            self.initial[76] = [raw for raw in self.initial.get(76, []) if text(decode(raw), 1) != config]
            self.initial[76].append(first(decode(request), 1))
            self._initial = self.initial
            return {}
        if method == 'GetInitialData':
            return self.initial
        raise AssertionError((service, method))


class GacAutoSetupTests(unittest.TestCase):
    def test_unjoined_event_without_status_does_not_guess_enrollment_or_write(self):
        class BeforeEnrollment(Session):
            def rpc(self, service, method, request=b''):
                if method == 'GetTerritoryMapStatuses' and not self.joined:
                    self.calls.append((service, method, request))
                    return {4: []}
                return super().rpc(service, method, request)
        session = BeforeEnrollment(joined=False)
        _, result = setup.run(session)
        methods = [method for _, method, _ in session.calls]
        self.assertEqual(methods.count('JoinTerritoryEvent'), 0)
        self.assertEqual(session.saved, [])
        self.assertIn('canonical native tournament status is absent', result['results'][0]['reason'])
        self.assertNotIn('BattleStart', methods)
        self.assertNotIn('BattleFinish', methods)

    def test_joined_event_without_compound_status_never_rejoins_or_saves(self):
        session = Session(joined=True)
        original = session.rpc
        session.rpc = lambda service, method, request=b'': {4: []} if method == 'GetTerritoryMapStatuses' else original(service, method, request)
        _, result = setup.run(session)
        self.assertIn('canonical tournament status is absent', result['results'][0]['reason'])
        self.assertFalse(session.saved)
        self.assertNotIn('JoinTerritoryEvent', [method for _, method, _ in session.calls])

    def test_event_gate_requires_setup_state_and_native_status(self):
        event = setup._event_instances(events(joined=False), 1000)[0]
        self.assertIsNone(setup._phase_gate(event, decode(status()[4][0]), 1000))
        self.assertIn('setup state', setup._phase_gate(event, decode(status(joined=False, state=2)[4][0]), 1000))
        self.assertIn('current native tournament match', setup._phase_gate(event, {5: [0]}, 1000))
        self.assertIn('no current native', setup._phase_gate(event, None, 1000).lower())

    def test_locked_roster_rejects_duplicate_native_identity(self):
        duplicate = [field(13, 'PADMEAMIDALA:SEVEN_STAR') + field(14, 'same') for _ in range(2)]
        row, used, reason = setup._locked_roster({8: [b''.join(field(3, raw) for raw in duplicate)]})
        self.assertIsNone(row)
        self.assertIsNone(used)
        self.assertIn('duplicate', reason)

    def test_planner_reserves_offense_and_uses_faction_role_tags(self):
        layouts = setup._saved_layouts({76: [layout('3v3'), layout('5v5')]})
        locked, used, reason = setup._locked_roster({8: [player_status()]})
        self.assertIsNone(reason)
        with patch.dict(setup.UNITS, {
            'PADMEAMIDALA': {'categories': ['role_leader', 'affiliation_republic']},
            'JEDIKNIGHTCONSULAR': {'categories': ['role_healer', 'affiliation_republic']},
            'ZEBS3': {'categories': ['role_tank', 'affiliation_rebels']},
        }, clear=False):
            plan, error = setup._plan_config(layouts['3v3'], locked, used, '3v3')
        self.assertIsNone(error)
        self.assertEqual(len(plan['additions']), 1)
        self.assertEqual(len(plan['additions'][0]['squad']['units']), 3)
        self.assertTrue(plan['reserve'])
        ids = [u['instanceId'] for u in plan['additions'][0]['squad']['units']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn(ids[0], {u['instanceId'] for u in plan['reserve']})

    def test_encode_defense_uses_native_base_id_unit_type_and_cell_index(self):
        layouts = setup._saved_layouts({76: [layout('3v3')]})
        locked, used, _ = setup._locked_roster({8: [player_status()]})
        plan, error = setup._plan_config(layouts['3v3'], locked, used, '3v3')
        self.assertIsNone(error)
        request = decode(setup._encode_config(plan))
        defense = decode(first(request, 1))
        self.assertEqual(text(defense, 1), '3v3')
        zone = decode(first(defense, 2))
        squad = decode(first(zone, 2))
        units = [decode(raw) for raw in squad.get(1, [])]
        self.assertEqual([first(unit, 3) for unit in units], [0, 1, 2])
        self.assertEqual([first(unit, 2) for unit in units], [2, 1, 1])
        self.assertTrue(all(text(unit, 1) for unit in units))

    def test_run_joins_once_then_saves_both_persistent_configs_and_verifies(self):
        session = Session(joined=False)
        profile, result = setup.run(session)
        self.assertEqual(profile['name'], 'Wonky')
        methods = [method for _, method, _ in session.calls]
        self.assertEqual(methods[:4], ['GetEvents', 'GetTerritoryMapStatuses', 'JoinTerritoryEvent', 'GetTerritoryMapStatuses'])
        self.assertEqual(session.saved, ['3v3', '5v5'])
        self.assertEqual([row['status'] for row in result['results'][:3]], ['completed', 'completed', 'completed'])
        self.assertEqual(result['results'][-1]['status'], 'completed')
        saved = setup._saved_layouts(session.initial)
        for config in ('3v3', '5v5'):
            allocated = setup._existing_bases(saved[config])
            self.assertEqual(len(allocated), len(set(allocated)))
        join_request = decode(next(request for _, method, request in session.calls if method == 'JoinTerritoryEvent'))
        self.assertEqual(text(join_request, 1), 'gac-event:instance')
        self.assertEqual(first(join_request, 5), 10)

    def test_existing_full_layout_is_idempotent_and_does_not_write(self):
        squad3 = b''.join(field(1, field(1, base) + field(2, 2 if i == 0 else 1) + field(3, i)) for i, base in enumerate(BASES[:3])) + field(3, 2)
        squad5 = b''.join(field(1, field(1, base) + field(2, 2 if i == 0 else 1) + field(3, i)) for i, base in enumerate(BASES[:5])) + field(3, 2)
        session = Session(joined=True)
        session.initial[76] = [layout('3v3', squad=squad3), layout('5v5', squad=squad5)]
        _, result = setup.run(session)
        self.assertFalse(session.saved)
        self.assertTrue(all(row['status'] == 'complete' for row in result['results']))

    def test_rejected_enrollment_is_journaled_and_not_replayed(self):
        session = Session(joined=False)
        session._gac_auto_setup_journal = setup.SetupJournal()
        session.join_error = RpcError(3)
        _, first_result = setup.run(session)
        self.assertEqual(first_result['results'][0]['status'], 'blocked')
        self.assertEqual([method for _, method, _ in session.calls].count('JoinTerritoryEvent'), 1)
        session.calls.clear()
        _, second_result = setup.run(session)
        self.assertEqual(second_result['results'][0]['status'], 'blocked')
        self.assertIn('reconcil', second_result['results'][0]['reason'].lower())
        self.assertNotIn('JoinTerritoryEvent', [method for _, method, _ in session.calls])

    def test_legacy_unresolved_journal_survives_wire_identity_correction(self):
        import hashlib
        for operation in ('join', '3v3'):
            session = Session(joined=operation != 'join')
            session._gac_auto_setup_journal = setup.SetupJournal()
            old_key = hashlib.sha256(('instance:' + operation).encode()).hexdigest()
            session._gac_auto_setup_journal.mark(old_key, 'uncertain')
            _, result = setup.run(session)
            self.assertNotIn('JoinTerritoryEvent', [method for _, method, _ in session.calls])
            self.assertFalse(session.saved)
            self.assertTrue(any('reconciliation' in row.get('reason','') for row in result['results']))

    def test_new_journal_key_includes_parent_and_child_identity(self):
        import hashlib
        session = Session(joined=False)
        journal = session._gac_auto_setup_journal = setup.SetupJournal()
        setup.run(session)
        self.assertEqual(journal.state(hashlib.sha256(b'gac-event:instance:join').hexdigest())['state'], 'accepted')
        self.assertEqual(journal.state(hashlib.sha256(b'other-event:instance:join').hexdigest()), {})

    def test_persisted_verification_requires_every_zone_squad_cell_and_leader(self):
        def squad(bases, leader='PADMEAMIDALA'):
            return b''.join(
                field(1, field(1, base) + field(2, 2 if base == leader else 1) + field(3, index))
                for index, base in enumerate(bases)
            ) + field(3, 2)

        first_squad = squad(BASES[:3])
        second_squad = squad(BASES[3:6], leader=BASES[3])
        complete_zone = field(1, 0) + field(2, first_squad) + field(2, second_squad) + field(3, 2)
        complete = field(1, '3v3') + field(2, complete_zone)
        layouts = setup._saved_layouts({76: [complete]})
        locked, used, reason = setup._locked_roster({8: [player_status()]})
        self.assertIsNone(reason)
        plan, error = setup._plan_config(layouts['3v3'], locked, used, '3v3')
        self.assertIsNone(error)
        self.assertFalse(plan['additions'])
        self.assertTrue(setup._layout_matches({76: [complete]}, plan))

        missing_squad = field(1, '3v3') + field(2, field(1, 0) + field(2, first_squad) + field(3, 2))
        self.assertFalse(setup._layout_matches({76: [missing_squad]}, plan))

        changed_leader = squad(BASES[3:6], leader=BASES[4])
        changed = field(1, '3v3') + field(2, field(1, 0) + field(2, first_squad) + field(2, changed_leader) + field(3, 2))
        self.assertFalse(setup._layout_matches({76: [changed]}, plan))

    def test_persisted_verification_handles_multiple_new_squads_in_one_zone(self):
        layouts = setup._saved_layouts({76: [layout('3v3', allowed=2)]})
        locked, used, reason = setup._locked_roster({8: [player_status()]})
        self.assertIsNone(reason)
        plan, error = setup._plan_config(layouts['3v3'], locked, used, '3v3')
        self.assertIsNone(error)
        self.assertEqual(len(plan['additions']), 2)
        self.assertTrue(setup._layout_matches({76: [first(decode(setup._encode_config(plan)), 1)]}, plan))


if __name__ == '__main__':
    unittest.main()
