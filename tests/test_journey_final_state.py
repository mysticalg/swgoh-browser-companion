import sys, unittest
from dataclasses import replace
from pathlib import Path
from decimal import Decimal, localcontext, ROUND_HALF_UP
from random import Random
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_final_state as state
from journey_damage import f32
from protocol import decode, first, text


class FinalBattleStateTests(unittest.TestCase):
    def unit(self, **changes):
        values = dict(unit_id='actual-unit-do-id', health_percent=50.0,
            shield_percent=25.0, turn_percent=33.333332,
            base_max_health=100.2, base_max_shield=80.4,
            battle_context_max_shield=120, has_fled=False, is_commander=False,
            is_deployed=True, is_unscathed=False,
            ability_state=(('actual-basic-ability-id', 0), ('actual-special-ability-id', 3)))
        values.update(changes)
        return state.NativeUnitState(**values)

    def test_hp_uses_decimal_before_single_while_shield_uses_single_before_multiply(self):
        hp = state.health_percent(1, 3, 3)
        shield = state.shield_percent(1, 3, 3)
        self.assertEqual(hp, f32(100 / 3))
        self.assertEqual(shield, f32(f32(1 / 3) * 100))
        self.assertNotEqual(hp, shield)
        self.assertEqual((state.invariant_percent(hp), state.invariant_percent(shield)), ('33.33333', '33.33334'))

    def test_hp_clamp_and_second_native_maximum_query_are_separate(self):
        self.assertEqual(state.health_percent(200, 100, 50), 200)
        self.assertEqual(state.health_percent(-10, 100, 100), 0)
        self.assertEqual(state.health_percent(30, 20.9, 40.9), 50)
        with self.assertRaises(state.UnsupportedResult):
            state.health_percent(1, 100, .9)

    def test_decimal_percent_matches_independent_high_precision_ratio_for_int32_inputs(self):
        random = Random(2067)
        with localcontext() as context:
            context.prec = 80
            for _ in range(1000):
                maximum = random.randrange(1, 1 << 30)
                raw = random.randrange(-100, maximum + 101)
                # Stat inputs first narrow to float32, then int32.
                native_maximum = int(f32(maximum))
                expected = f32(float(Decimal(min(max(raw, 0), native_maximum)) / Decimal(native_maximum) * 100))
                self.assertEqual(state.health_percent(raw, maximum, maximum), expected)

    def test_protection_zero_maximum_skips_second_query_and_overflow_not_clamped_yet(self):
        self.assertEqual(state.shield_percent(20, 0), 0)
        self.assertEqual(state.shield_percent(-1, 10, 10), 0)
        self.assertEqual(state.shield_percent(30, 10, 10), 300)
        with self.assertRaises(state.UnsupportedResult):
            state.shield_percent(1, 10)

    def test_turn_fill_is_single_and_overflow_field_is_not_added_implicitly(self):
        self.assertEqual(state.turn_percent(1000, unit_speed_fill_max=1000), 100)
        self.assertEqual(state.turn_percent(2000, unit_speed_fill_max=1000), 200)
        self.assertEqual(state.invariant_percent(state.turn_percent(-20, unit_speed_fill_max=1000)), '0')
        with self.assertRaises(state.UnsupportedResult):
            state.turn_percent(100, unit_speed_fill_max=0)

    def test_native_g7_format_legacy_half_up_differs_from_python_tie_even(self):
        self.assertEqual(f32(1.0078125), 1.0078125)
        self.assertEqual(format(1.0078125, '.7g'), '1.007812')
        self.assertEqual(state.invariant_percent(1.0078125), '1.007813')
        self.assertEqual(state.invariant_percent(1.9921875), '1.992188')
        self.assertEqual(state.invariant_percent(-1), '0')
        self.assertEqual(state.invariant_percent(101), '100')
        self.assertEqual(state.invariant_percent(0.00001), '1E-05')
        self.assertEqual(state.invariant_percent(0.001), '0.001')
        self.assertEqual(state.invariant_percent(10.0), '10')
        self.assertEqual(state.invariant_percent(100.0), '100')

    def test_g7_matches_independent_decimal_significant_rounding_for_nonnegative_percentages(self):
        random = Random(2068)
        with localcontext() as context:
            context.prec = 100
            for _ in range(300):
                value = f32(random.uniform(0.1, 100))
                exact = Decimal.from_float(value)
                quantized = exact.quantize(Decimal(1).scaleb(exact.adjusted() - 6), rounding=ROUND_HALF_UP)
                self.assertEqual(Decimal(state.invariant_percent(value)), quantized)

    def test_unit_wire_ceil_boundaries_base_maxima_and_explicit_flags(self):
        unit = self.unit(has_fled=True, is_unscathed=True)
        translated = unit.translated()
        self.assertEqual((translated['max_health'], translated['current_health']), (101, 51))
        self.assertEqual((translated['max_shield'], translated['current_shield']), (81, 21))
        raw = decode(unit.proto())
        self.assertEqual((first(raw, 8), first(raw, 11), first(raw, 13), first(raw, 16)), (51, 101, 81, 21))
        self.assertEqual((text(raw, 5), text(raw, 9), text(raw, 10)), ('50', '25', '33.33333'))
        self.assertEqual((first(raw, 12), first(raw, 14), first(raw, 15), first(raw, 19), first(raw, 20)), (1, 0, 1, 120, 1))
        self.assertEqual([text(decode(row), 1) for row in raw[6]], ['actual-basic-ability-id', 'actual-special-ability-id'])
        self.assertEqual([first(decode(row), 2) for row in raw[6]], [0, 3])
        self.assertNotIn(7, raw); self.assertNotIn(17, raw); self.assertNotIn(18, raw)

    def test_numeric_current_amount_uses_unclamped_percent_but_percent_text_is_clamped(self):
        row = self.unit(health_percent=200, shield_percent=200, base_max_health=100, base_max_shield=10)
        result = row.translated()
        self.assertEqual((result['current_health'], result['health_percent']), (200, '100'))
        self.assertEqual((result['current_shield'], result['shield_percent']), (20, '100'))
        self.assertEqual(self.unit(health_percent=-1).translated()['current_health'], 0)

    def test_native_ceil_is_not_round_even_or_truncate(self):
        for value, expected in ((.01, 1), (.5, 1), (1.5, 2), (2.1, 3), (-.5, 0), (-2.1, -2)):
            self.assertEqual(state.ceil_single_int64(value), expected)

    def test_native_encounter_index_and_type_specific_offsets(self):
        self.assertEqual(state.encounter_index(None), 1)
        self.assertEqual(state.encounter_index(''), 1)
        self.assertEqual(state.encounter_index('7'), 7)
        self.assertEqual(state.encounter_index('2:7'), 7)
        for native_type in range(12):
            for won in (False, True):
                offset = int(won) + 1 if native_type == 3 else 1 if native_type in (4, 5) else int(won)
                self.assertEqual(state.encounter_sequence('2:7', native_type, won), 7 - offset)
        self.assertEqual(state.encounter_sequence('2:1', 1, True), 0)
        with self.assertRaises(state.UnsupportedResult):
            state.encounter_index('2:wave2')

    def test_battle_state_preserves_each_native_list_and_reduces_nested_data(self):
        enemy = self.unit(unit_id='enemy', health_percent=0)
        current = self.unit(unit_id='player')
        squad_copy = replace(current, is_deployed=False, health_percent=10)
        snapshot = state.NativeBattleState('2:4', '2:1', -123, (enemy,), (current,), (squad_copy,))
        raw = decode(snapshot.proto(battle_type=1, won=True, pending_operations=()))
        self.assertEqual(first(raw, 3), 3)
        nested = decode(first(raw, 4))
        self.assertEqual(set(nested), {1, 10})
        self.assertEqual(first(nested, 1), (1 << 64) - 123)
        self.assertEqual(first(nested, 10), 1)
        self.assertEqual(text(decode(raw[5][0]), 1), 'enemy')
        self.assertEqual(text(decode(raw[6][0]), 1), 'player')
        self.assertEqual((text(decode(raw[7][0]), 5), first(decode(raw[7][0]), 15)), ('10', 0))

    def test_missing_metadata_duplicate_ability_and_pending_work_are_guarded(self):
        for changes in (dict(unit_id=''), dict(is_unscathed=None), dict(health_percent=float('nan')),
                        dict(ability_state=(('a', 1), ('a', 2))), dict(base_max_health=0)):
            with self.assertRaises(state.UnsupportedResult):
                self.unit(**changes).proto()
        battle = state.NativeBattleState('1', '1', 0, (), (), ())
        for pending in (None, ['unresolved death'], ('unresolved death',)):
            with self.assertRaises(state.UnsupportedResult):
                battle.proto(battle_type=1, won=False, pending_operations=pending)


if __name__ == '__main__':
    unittest.main()
