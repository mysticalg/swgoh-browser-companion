import sys, unittest
from dataclasses import dataclass, field, replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_encounter_recovery as recovery


@dataclass
class Unit:
    id: str = 'a'
    health: int = 50
    protection: int = 10
    fled: bool = False
    stats: dict = field(default_factory=lambda: {1: 100.9, 28: 100.9, 30: .05})
    minimum: float | None = None
    maximum: float | None = None
    health_state: int = 0
    blackboard: dict = field(default_factory=dict)


class EncounterRecoveryTests(unittest.TestCase):
    def mode(self, **changes):
        mode = recovery.RecoveryMode(1, 'BattleUnitControllerPvePlayerModule',
                                     'NoOpBattleView', 1, .25, .1, 'native-key')
        return replace(mode, **changes)

    def hooks(self, seen, callback=None):
        def condition(unit, event, **payload):
            seen.append((unit.id, event, payload))
            if callback:
                callback(unit, event)
        def blackboard(unit, key, value):
            seen.append((unit.id, 'blackboard', (key, value)))
            unit.blackboard[key] = value
        return recovery.RecoveryHooks(lambda u, s: u.stats[s],
                                      lambda u, maximum, upper: u.maximum if upper else u.minimum,
                                      condition, blackboard,
                                      lambda u: recovery.UnitAdmission(0, u.health_state, (), (), u.id))

    def test_actual_stage_healing_regeneration_and_remaining_protection(self):
        unit = Unit(); seen = []; trace = []
        result = recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=self.hooks(seen), trace=trace)
        self.assertEqual((unit.health, unit.protection), (80, 20))
        self.assertEqual(result, [dict(unit='a', healthRequested=30, healthActual=30, shieldRequested=10)])
        self.assertEqual([x[1] for x in seen], [27, 14, 'blackboard', 70])
        self.assertEqual(unit.blackboard, {'native-key': 30.0})
        self.assertEqual([x['pointBurst'] for x in trace if x['action'] == 'native health updated'], [1, 0])
        self.assertEqual([x['event'] for x in trace if x['action'] == 'native no-op game event'], [108])

    def test_zero_mode_percent_still_regenerates_and_calls_shield_update(self):
        unit = Unit(); seen = []; trace = []
        result = recovery.process_encounter_recovery([unit], mode=self.mode(health_percent=0, shield_percent=0), hooks=self.hooks(seen), trace=trace)
        self.assertEqual((unit.health, unit.protection), (55, 10))
        self.assertEqual(result[0]['shieldRequested'], 0)
        self.assertEqual(len([x for x in trace if x['action'] == 'native health updated']), 2)

    def test_zero_amount_still_queries_update_limits_and_records_event(self):
        unit = Unit(); unit.stats[30] = 0; seen = []; trace = []; hooks = self.hooks(seen)
        limits = []
        hooks = replace(hooks, limit=lambda u, maximum, upper: limits.append((maximum, upper)))
        recovery.process_encounter_recovery([unit], mode=self.mode(health_percent=0, shield_percent=0), hooks=hooks, trace=trace)
        self.assertEqual(limits, [(100.0, True)])
        self.assertEqual(seen, [])
        self.assertEqual([x['event'] for x in trace if x['action'] == 'native no-op game event'], [108])
        self.assertEqual(len([x for x in trace if x['action'] == 'native health updated']), 2)

    def test_full_health_still_receives_intended_heal_not_actual(self):
        unit = Unit(health=100); seen = []
        recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=self.hooks(seen))
        self.assertEqual([x[1] for x in seen], [14])
        self.assertEqual(unit.blackboard, {})

    def test_depleted_permanent_protection_never_recovers(self):
        unit = Unit(protection=0); seen = []
        result = recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=self.hooks(seen))
        self.assertEqual(unit.protection, 0); self.assertIsNone(result[0]['shieldRequested'])

    def test_reactions_choose_current_protection_and_maximum(self):
        unit = Unit(); seen = []
        def callback(u, event):
            if event == 14:
                u.protection = 0
        result = recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=self.hooks(seen, callback))
        self.assertIsNone(result[0]['shieldRequested'])
        unit = Unit(protection=0); seen.clear()
        def add_protection(u, event):
            if event == 70:
                u.protection = 1; u.stats[28] = 200
        recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=self.hooks(seen, add_protection))
        self.assertEqual(unit.protection, 21)

    def test_actual_heal_predicate_and_blackboard_use_distinct_native_snapshots(self):
        unit = Unit(maximum=60); seen = []
        def callback(u, event):
            if event == 62:
                u.health = 40
            if event == 14:
                u.health = 35
        result = recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=self.hooks(seen, callback))
        self.assertEqual([x[1] for x in seen], [27, 62, 14, 'blackboard', 70])
        # The saved final delta is -10 after cap reactions, despite positive
        # immediate healing and the later intended-heal callback changing HP.
        self.assertEqual(unit.blackboard['native-key'], -10)
        self.assertEqual(result[0]['healthActual'], -10)
        self.assertEqual(unit.health, 35)

    def test_dead_and_fled_entries_skipped_without_query_or_event(self):
        seen = []; units = [Unit('dead', health=0), Unit('fled', fled=True), Unit('okay')]
        result = recovery.process_encounter_recovery(units, mode=self.mode(), hooks=self.hooks(seen))
        self.assertEqual([x['unit'] for x in result], ['okay'])
        self.assertTrue(all(x[0] == 'okay' for x in seen))

    def test_current_player_list_is_reloaded_after_reaction(self):
        units = [Unit('first')]; seen = []
        def callback(unit, event):
            if unit.id == 'first' and event == 14:
                units.append(Unit('new'))
        result = recovery.process_encounter_recovery(units, mode=self.mode(), hooks=self.hooks(seen, callback))
        self.assertEqual([x['unit'] for x in result], ['first', 'new'])

    def test_health_limits_follow_native_strict_boundaries(self):
        seen = []; hooks = self.hooks(seen)
        for old, delta, minimum, maximum, expected in ((50, -40, 30, None, 30),
                (20, -5, 30, None, 20), (50, 40, None, 70, 70),
                (80, 5, None, 70, 80), (50, 0, 80, 20, 50)):
            unit = Unit(health=old, minimum=minimum, maximum=maximum)
            recovery.update_health_no_ui(unit, delta, 0, hooks=hooks)
            self.assertEqual(unit.health, expected)

    def test_native_float32_truncation_and_signed_overflow(self):
        self.assertEqual(recovery.recovery_amount(199.9, .1), 19)
        self.assertEqual(recovery.recovery_amount(-199.9, .1), -19)
        self.assertEqual(recovery.cvttss2si(float('nan')), -(1 << 31))
        self.assertEqual(recovery.cvttss2si(1 << 31), -(1 << 31))
        self.assertEqual(recovery.i32((1 << 31) - 1 + 1), -(1 << 31))

    def test_missing_native_profile_and_unhandled_objects_guard(self):
        unit = Unit(); seen = []; hooks = self.hooks(seen)
        for mode in (self.mode(factory_flags=0), self.mode(factory_flags=17),
                     self.mode(view_type='BattleView'), self.mode(combat_type=2)):
            with self.assertRaises(recovery.UnsupportedEncounterRecovery):
                recovery.process_encounter_recovery([unit], mode=mode, hooks=hooks)
        for admission in (recovery.UnitAdmission(0, 1, (), (), 'a'),
                          recovery.UnitAdmission(0, 0, ('bonus',), (), 'a'),
                          recovery.UnitAdmission(0, 0, (), ('prefab',), 'a'),
                          recovery.UnitAdmission(0, 0, (), (), 'other')):
            guarded = replace(hooks, admit=lambda u, admission=admission: admission)
            with self.assertRaises(recovery.UnsupportedEncounterRecovery):
                recovery.process_encounter_recovery([unit], mode=self.mode(), hooks=guarded)
        self.assertEqual((unit.health, unit.protection, seen), (50, 10, []))


if __name__ == '__main__':
    unittest.main()
