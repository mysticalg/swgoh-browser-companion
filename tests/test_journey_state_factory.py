import sys, unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_final_state as state
from protocol import decode, first, text


class NativeStateFactoryTests(unittest.TestCase):
    def entry(self, key, native_id=None, **changes):
        unit = SimpleNamespace(id=key, health=50, protection=20, speed_fill=500,
            speed_overflow=700, fled=False, modified={1: 200, 28: 80})
        values = dict(unit=unit, unit_id=native_id or 'native-' + key,
            combat_type=1, unit_class=0, summoned=False, transformed=False,
            temporary_ownership=False, original_unit_id=None, shield_owner=unit,
            unscathed=state.UnscathedLatch.initialized())
        values.update(changes)
        return state.FactoryEntry(**values)

    def queries(self, reads=None):
        reads = [] if reads is None else reads
        def modified(unit, stat):
            reads.append(('modified', unit.id, stat))
            return unit.modified[stat]
        def base(entry, stat):
            reads.append(('unit-do', entry.unit_id, stat))
            return {1: 100, 28: 40}[stat]
        def abilities(entry, kind):
            reads.append(('ability-contexts', entry.unit_id, kind))
            return (('native-special', 4), ('native-special', 9)) if kind == 'special' else (('native-unique', 0), ('native-special', 2))
        return state.StateQueries(modified, base, abilities, 1000)

    def build(self, **changes):
        args = dict(encounter_id='2:4', battle_data_encounter_id='2:1', battle_seed=17,
            main_players=(), main_opponents=(), player_reinforcements=(),
            opponent_reinforcements=(), prior_opponent_states=(),
            queries=self.queries(), pending_operations=())
        args.update(changes)
        return state.build_character_state(**args)

    def test_ordinary_main_and_reserve_lists_keep_native_order_and_deployed_flags(self):
        players = (self.entry('p2'), self.entry('p1'))
        enemies = (self.entry('e2'), self.entry('e1'))
        reserve_player = self.entry('pr'); reserve_enemy = self.entry('er')
        result = self.build(main_players=players, main_opponents=enemies,
            player_reinforcements=(reserve_player,), opponent_reinforcements=(reserve_enemy,))
        self.assertEqual([r.unit_id for r in result.players], ['native-p2', 'native-p1', 'native-pr'])
        self.assertEqual([r.unit_id for r in result.opponents], ['native-e2', 'native-e1', 'native-er'])
        self.assertEqual([r.unit_id for r in result.player_squad], ['native-p2', 'native-p1'])
        self.assertEqual([r.is_deployed for r in result.players], [True, True, False])
        self.assertEqual([r.is_deployed for r in result.opponents], [True, True, False])
        self.assertIs(result.players[0], result.player_squad[0])
        self.assertIs(result.players[1], result.player_squad[1])

    def test_temporary_ownership_routes_by_actual_native_original_side_not_actor_owner(self):
        p = self.entry('p'); stolen_p = self.entry('stolen-p', temporary_ownership=True)
        e = self.entry('e'); stolen_e = self.entry('stolen-e', temporary_ownership=True)
        result = self.build(main_players=(p, stolen_p), main_opponents=(e, stolen_e))
        self.assertEqual([r.unit_id for r in result.players], ['native-p', 'native-stolen-e'])
        self.assertEqual([r.unit_id for r in result.opponents], ['native-stolen-p', 'native-e'])
        self.assertEqual([r.unit_id for r in result.player_squad], ['native-p'])

    def test_dead_and_fled_are_retained_without_survivor_filter_or_full_health_substitution(self):
        player = self.entry('p'); player.unit.health = 0; player.unit.fled = True
        enemy = self.entry('e'); enemy.unit.health = -10
        player.unscathed.attack_damage_started(); enemy.unscathed.attack_damage_started()
        result = self.build(main_players=(player,), main_opponents=(enemy,))
        self.assertEqual((len(result.players), len(result.opponents), len(result.player_squad)), (1, 1, 1))
        self.assertEqual(result.players[0].translated()['current_health'], 0)
        self.assertEqual(result.opponents[0].translated()['current_health'], 0)
        self.assertTrue(result.players[0].has_fled)
        self.assertFalse(result.players[0].is_unscathed)

    def test_prior_opponent_snapshots_deduplicate_by_exact_unit_do_id_and_preserve_previous_state(self):
        current = self.entry('runtime-key', native_id='real-enemy')
        old_current = state.capture_factory_entry(current, True, queries=self.queries())
        old_current = replace(old_current, health_percent=0, is_unscathed=False)
        previous = replace(old_current, unit_id='past-wave-id', health_percent=0)
        result = self.build(main_opponents=(current,), prior_opponent_states=(old_current, previous, previous))
        self.assertEqual([r.unit_id for r in result.opponents], ['real-enemy', 'past-wave-id'])
        self.assertEqual(result.opponents[0].health_percent, 25)
        self.assertIs(result.opponents[1], previous)

    def test_capture_queries_native_modified_and_base_calculators_separately(self):
        entry = self.entry('runtime-key', native_id='actual-unit-do-id', unit_class=1)
        reads = []
        snapshot = state.capture_factory_entry(entry, True, queries=self.queries(reads))
        self.assertEqual(reads, [('modified', 'runtime-key', 1), ('modified', 'runtime-key', 1),
            ('modified', 'runtime-key', 28), ('modified', 'runtime-key', 28),
            ('modified', 'runtime-key', 28), ('ability-contexts', 'actual-unit-do-id', 'special'),
            ('ability-contexts', 'actual-unit-do-id', 'unique'),
            ('unit-do', 'actual-unit-do-id', 1), ('unit-do', 'actual-unit-do-id', 1),
            ('unit-do', 'actual-unit-do-id', 28), ('unit-do', 'actual-unit-do-id', 28)])
        self.assertEqual((snapshot.health_percent, snapshot.shield_percent, snapshot.turn_percent), (25, 25, 50))
        self.assertEqual((snapshot.base_max_health, snapshot.base_max_shield, snapshot.battle_context_max_shield), (100, 40, 80))
        translated = snapshot.translated()
        self.assertEqual((translated['current_health'], translated['current_shield']), (25, 10))
        self.assertTrue(snapshot.is_commander)
        self.assertEqual(snapshot.ability_state, (('native-special', 4), ('native-unique', 0)))

    def test_protection_owner_queries_actual_shield_owner_and_short_circuits_second_max_read(self):
        entry = self.entry('p'); shield_owner = self.entry('shield-owner').unit
        shield_owner.modified[28] = 0; entry = replace(entry, shield_owner=shield_owner)
        reads = []
        snapshot = state.capture_factory_entry(entry, False, queries=self.queries(reads))
        self.assertEqual(snapshot.shield_percent, 0)
        self.assertEqual([r for r in reads if r[0] == 'modified' and r[2] == 28],
                         [('modified', 'shield-owner', 28), ('modified', 'shield-owner', 28)])
        self.assertFalse(snapshot.is_deployed)

    def test_unscathed_latch_is_initialized_then_cleared_by_attack_not_restored_by_healing(self):
        entry = self.entry('p')
        self.assertTrue(entry.unscathed.value)
        entry.unscathed.attack_damage_started()  # Includes an authentic zero-damage ApplyAttackDamage.
        self.assertFalse(entry.unscathed.value)
        entry.unit.health = 200; entry.unit.protection = 80
        snapshot = state.capture_factory_entry(entry, True, queries=self.queries())
        self.assertEqual((snapshot.health_percent, snapshot.shield_percent), (100, 100))
        self.assertFalse(snapshot.is_unscathed)
        self.assertFalse(state.UnscathedLatch.checkpoint(False).value)
        with self.assertRaises(state.UnsupportedResult):
            state.UnscathedLatch.checkpoint(None)

    def test_unscathed_snapshot_precedes_ability_state_queries(self):
        entry = self.entry('p'); queries = self.queries()
        def ability_snapshot(row, kind):
            row.unscathed.attack_damage_started()
            return ()
        result = state.capture_factory_entry(entry, True, queries=replace(queries, ability_contexts=ability_snapshot))
        self.assertTrue(result.is_unscathed)
        self.assertFalse(entry.unscathed.value)

    def test_changed_unit_do_calculator_or_missing_query_cannot_publish_a_guessed_snapshot(self):
        entry = self.entry('p'); calls = []
        def changed(row, stat):
            calls.append(stat)
            return len(calls) * 10
        with self.assertRaisesRegex(state.UnsupportedResult, 'changed'):
            state.capture_factory_entry(entry, True, queries=replace(self.queries(), unit_do_stat=changed))
        with self.assertRaises(state.UnsupportedResult):
            state.capture_factory_entry(entry, True, queries=replace(self.queries(), unit_do_stat=None))

    def test_late_unsupported_factory_paths_fail_before_any_partial_query(self):
        ordinary = self.entry('p'); reads = []
        for change in (dict(summoned=True), dict(transformed=True), dict(original_unit_id='original'),
                       dict(combat_type=2), dict(temporary_ownership=None), dict(unscathed=None)):
            with self.assertRaises(state.UnsupportedResult):
                self.build(main_players=(ordinary,), main_opponents=(replace(self.entry('bad'), **change),),
                           queries=self.queries(reads))
        self.assertEqual(reads, [])
        with self.assertRaises(state.UnsupportedResult):
            self.build(pending_operations=('pending death',))

    def test_actual_built_state_encodes_all_three_distinct_lists(self):
        player = self.entry('p'); reserve = self.entry('reserve'); enemy = self.entry('e')
        result = self.build(main_players=(player,), player_reinforcements=(reserve,), main_opponents=(enemy,))
        raw = decode(result.proto(battle_type=1, won=True, pending_operations=()))
        self.assertEqual([text(decode(row), 1) for row in raw[5]], ['native-e'])
        self.assertEqual([text(decode(row), 1) for row in raw[6]], ['native-p', 'native-reserve'])
        self.assertEqual([text(decode(row), 1) for row in raw[7]], ['native-p'])
        self.assertEqual([first(decode(row), 15) for row in raw[6]], [1, 0])


if __name__ == '__main__':
    unittest.main()
