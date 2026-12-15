import sys, unittest
from dataclasses import dataclass, field
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_encounter_recovery as heal


@dataclass
class Unit:
    id: str
    health: int = 50
    protection: int = 10
    owner: int = 0
    fled: bool = False
    maximum: int | None = None
    minimum: int | None = None
    stats: dict = field(default_factory=lambda: {1: 100, 28: 100})
    blackboard: dict = field(default_factory=dict)
    blackboard_sources: dict = field(default_factory=dict)
    healing: float = 0


class NativeHealTests(unittest.TestCase):
    def mode(self):
        return heal.HealMode(1, 'BattleUnitControllerPvePlayerModule',
            'BattleUnitControllerPveOpponentModule', 'NoOpBattleView', 1, 'native-key')

    def hooks(self, seen, reaction=None):
        def condition(unit, event, **payload):
            seen.append((unit.id, event, payload))
            if reaction:
                reaction(unit, event)
        def blackboard(unit, key, amount, source):
            seen.append((unit.id, 'blackboard', amount))
            unit.blackboard[key] = amount; unit.blackboard_sources[key] = source
        def statistics(healer, health, shield):
            seen.append((healer.id, 'statistics', (health, shield)))
            healer.healing += max(0, health) + max(0, shield)
        return heal.HealHooks(lambda u, key: u.stats[key],
            lambda u, maximum, upper: u.maximum if upper else u.minimum,
            condition, blackboard, lambda u: heal.UnitAdmission(u.owner, 0, (), (), u.id), statistics)

    def apply(self, target, owner, amount, shield=0, **kw):
        seen = kw.pop('seen', []); source = kw.pop('source', heal.HealSource('recover', ('HEAL',)))
        hooks = kw.pop('hooks', self.hooks(seen)); mode = kw.pop('mode', self.mode())
        return heal.apply_heal_no_ui(target, owner, amount, shield, source=source,
            mode=mode, hooks=hooks, track_healing_stat=kw.pop('track', True),
            resolve_heal_triggers=kw.pop('resolve', True), **kw)

    def test_normal_combined_heal_tracks_final_actual_gain_before_directed_conditions(self):
        target = Unit('target'); owner = Unit('healer'); seen = []; source = heal.HealSource('actual-effect', ('HEAL', 'BUFF'))
        result = self.apply(target, owner, 20, 15, source=source, seen=seen)
        self.assertEqual((target.health, target.protection, owner.healing), (70, 25, 35))
        self.assertEqual([x[1] for x in seen], [27, 'statistics', 64, 'blackboard', 67, 14, 'blackboard', 70])
        self.assertEqual(result.actual_health, 20); self.assertEqual(result.actual_shield, 15)
        for unit, event, payload in seen:
            if event in (64, 67, 14, 70):
                self.assertEqual(payload, dict(associated='healer', event_tags=('HEAL', 'BUFF')))
        self.assertIs(target.blackboard_sources['native-key'], source)
        self.assertEqual(target.blackboard['native-key'], 20)

    def test_health_steal_and_stage_flags_do_not_record_healing_statistics(self):
        target = Unit('target'); seen = []
        result = self.apply(target, target, 20, track=False, source=None, seen=seen)
        self.assertEqual([x[1] for x in seen], [27, 14, 'blackboard', 70])
        self.assertEqual(target.healing, 0); self.assertFalse(result.statistics_recorded)
        self.assertIsNone(target.blackboard_sources['native-key'])

    def test_opponent_healer_not_counted_and_opponent_target_game_event_correct(self):
        target = Unit('target', owner=1); owner = Unit('healer', owner=1); seen = []; trace = []
        result = self.apply(target, owner, 20, seen=seen, trace=trace)
        self.assertFalse(result.statistics_recorded); self.assertEqual(owner.healing, 0)
        self.assertEqual([x['event'] for x in trace if x['action'] == 'native no-op game event'], [107])
        target = Unit('target', owner=1); owner = Unit('healer', owner=0); seen = []
        result = self.apply(target, owner, 20, seen=seen)
        self.assertFalse(result.statistics_recorded); self.assertEqual(owner.healing, 0)

    def test_resolve_flag_gates_health_but_not_protection_conditions(self):
        target = Unit('target'); owner = Unit('healer'); seen = []
        self.apply(target, owner, 20, 15, resolve=False, seen=seen)
        self.assertEqual([x[1] for x in seen], [27, 'statistics', 64, 'blackboard', 67])
        self.assertEqual(target.blackboard['native-key'], 15)

    def test_no_healer_still_updates_health_and_dispatches_protection_conditions(self):
        target = Unit('target'); seen = []
        self.apply(target, None, 20, 15, source=None, seen=seen)
        self.assertEqual([x[1] for x in seen], [27, 64, 'blackboard', 67])
        self.assertIsNone(seen[1][2]['associated'])

    def test_zero_or_full_heal_records_no_statistics_but_positive_intended_conditions_remain(self):
        owner = Unit('healer'); target = Unit('target', health=100, protection=100); seen = []
        result = self.apply(target, owner, 10, 10, seen=seen)
        self.assertEqual([x[1] for x in seen], [64, 14]); self.assertFalse(result.statistics_recorded)
        self.assertEqual((target.health, target.protection), (100, 100))

    def test_saved_snapshot_after_cap_reaction_controls_stats_and_later_conditions(self):
        target = Unit('target', maximum=60); owner = Unit('healer'); seen = []
        def reaction(unit, event):
            if event == 62:
                unit.health = 40; unit.protection = 5
            if event == 64:
                unit.health = 35; unit.protection = 0
        self.apply(target, owner, 20, 15, seen=seen, hooks=self.hooks(seen, reaction))
        self.assertEqual([x[1] for x in seen], [27, 62, 64, 'blackboard', 67, 14, 'blackboard', 70])
        self.assertEqual(owner.healing, 0)
        self.assertEqual([x[2] for x in seen if x[1] == 'blackboard'], [-5, -10])
        self.assertEqual((target.health, target.protection), (35, 0))

    def test_healing_stats_uses_current_healer_owner_after_reaction(self):
        target = Unit('target'); owner = Unit('healer', owner=1); seen = []
        def reaction(unit, event):
            if event == 27:
                owner.owner = 0
        self.apply(target, owner, 20, seen=seen, hooks=self.hooks(seen, reaction))
        self.assertEqual(owner.healing, 20)

    def test_nonpositive_target_hp_returns_without_heal_callbacks_or_resurrection(self):
        target = Unit('target', health=0); owner = Unit('healer'); seen = []; trace = []
        result = self.apply(target, owner, 100, seen=seen, trace=trace)
        self.assertEqual((target.health, seen, trace), (0, [], [])); self.assertFalse(result.statistics_recorded)

    def test_native_dead_latch_nonpositive_hp_snapshots_then_returns_without_admission(self):
        target = Unit('dead', health=0, protection=-3); owner = Unit('healer')
        target.health_state = 1; target.death_started = True
        seen = []; reads = []; hooks = self.hooks(seen)
        def admission(unit):
            reads.append(('admission', unit.id))
            return heal.UnitAdmission(unit.owner, unit.health_state, (), (), unit.id)
        hooks = replace(hooks, stat=lambda u, key: (reads.append(('stat', u.id, key)) or u.stats[key]),
                        admit=admission, record_healing=None)
        result = self.apply(target, owner, 100, 100, hooks=hooks, seen=seen)
        self.assertEqual(reads, [('stat', 'dead', 1)])
        self.assertEqual((result.before_health, result.before_shield), (0, 0))
        self.assertEqual((result.actual_health, result.actual_shield), (0, 0))
        self.assertEqual((target.health, target.protection), (0, -3))
        self.assertEqual((target.health_state, target.death_started), (1, True))
        self.assertEqual((seen, target.blackboard, target.blackboard_sources), ([], {}, {}))
        self.assertFalse(result.statistics_recorded)
        target.health = 1
        with self.assertRaisesRegex(heal.UnsupportedEncounterRecovery, 'DEAD latch'):
            self.apply(target, owner, 100, hooks=hooks)

    def test_native_requested_amount_nearest_even_and_health_fallback(self):
        for value, expected in ((1.4, 1), (1.5, 2), (2.5, 2), (3.5, 4), (-1.5, -2), (-2.5, -2)):
            self.assertEqual(heal.recovery_request(value, health=True, definition_multiplier=-1), expected)
        self.assertEqual(heal.recovery_request(-1.5, health=True, definition_multiplier=0), (1 << 31) - 1)
        self.assertEqual(heal.recovery_request(-1.5, health=False, definition_multiplier=0), -2)
        self.assertEqual(heal.recovery_request(1 << 31, health=True, definition_multiplier=1), (1 << 31) - 1)

    def test_dead_healer_with_own_bonus_shields_and_children_can_heal_another_unit(self):
        target = Unit('target'); owner = Unit('dead-healer', health=0); seen = []
        hooks = self.hooks(seen)
        def admission(unit):
            if unit is owner:
                return heal.UnitAdmission(0, 1, ('bonus',), ('child',), 'copied-shield-owner')
            return heal.UnitAdmission(unit.owner, 0, (), (), unit.id)
        result = self.apply(target, owner, 20, hooks=replace(hooks, admit=admission))
        self.assertEqual((target.health, owner.health, owner.healing), (70, 0, 20))
        self.assertTrue(result.statistics_recorded)
        self.assertEqual([x[1] for x in seen], [27, 'statistics', 14, 'blackboard', 70])
        self.assertEqual(seen[-1][2]['associated'], 'dead-healer')

    def test_native_module_amount_truncates_maximum_and_orders_context_before_multiplier(self):
        value = heal.recovery_value(11.9, additive=0, multiplier=.8, modifier=1)
        self.assertEqual(heal.recovery_request(value, health=True, definition_multiplier=.8), 9)
        value = heal.recovery_value(100.9, additive=2, multiplier=.25, modifier=.5,
            context=3, context_multiplier=.1, context_max_multiplier=True)
        self.assertEqual(value, 28.5)
        self.assertEqual(heal.recovery_request(value, health=False, definition_multiplier=.25), 28)

    def test_resolved_health_recovery_immunity_constant_is_bound_to_profile(self):
        self.assertEqual(self.mode().health_recovery_immunity_tag, 'health_recovery')
        replace(self.mode(), health_recovery_immunity_tag='health_steal_recovery').validate()
        for tag in ('', None, 'invalid\nkey'):
            with self.subTest(tag=tag), self.assertRaises(heal.UnsupportedEncounterRecovery):
                replace(self.mode(), health_recovery_immunity_tag=tag).validate()


if __name__ == '__main__':
    unittest.main()
