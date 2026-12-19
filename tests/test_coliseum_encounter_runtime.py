"""Native type11 status refresh is atomic and keeps callback transaction aliases."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
import importlib
import unittest

import journey_combat as combat
import journey_lifecycle as lifecycle
import coliseum_battle_score as scores
import coliseum_configuration as config
import coliseum_encounter as encounter
from protocol import field
from test_journey_combat import unit


MISSION = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
ENTRY = field(1, 10) + field(4, field(3, '1'))
CONSTANTS = config.NativeConstants(config.DATA_VERSION, 'TARGET_FIXED_SLOT', 'default_pve', False)


class EncounterRuntime(unittest.TestCase):
    def fixture(self, *, initialize=True):
        actors = [unit('actor'), unit('boss', 'opponent')]
        for actor in actors:
            actor.death_required_for_encounter = True
            actor.summoned = actor.transformed = False; actor.unit_class = 0
        runtime = combat.CombatRuntime(actors)
        runtime.native_input_connected = True; runtime.native_input_battle_type = 11
        runtime.native_battle_data_encounter_id = '1'
        runtime.configure_native_targeting(dict(player=[dict(id='actor', slot=0, role=1)],
                                               opponent=[dict(id='boss', slot=0, role=1)]), dict(player=4, opponent=0))
        runtime.configure_native_squad_blackboards(epsilon=2 ** -149,
            score=scores.ScoreAccumulator(MISSION, ENTRY), encounter_id='1')
        if initialize:
            value = config.configuration(config.DATA_VERSION, 11, MISSION, '1', constants=CONSTANTS)
            runtime.configure_native_coliseum_points(value, MISSION, ENTRY)
        return runtime

    def checkpoint(self, runtime, **extra):
        return runtime.encounter_checkpoint(current_status=1, module='coliseum', time_ran_out=False, **extra)

    def test_actual_bound_status_refreshes_zero_and_preserves_internal_binding_aliases(self):
        runtime = self.fixture()
        self.assertIsNone(runtime.native_coliseum_score.points)
        for _ in range(3):
            self.assertEqual(self.checkpoint(runtime)['status'], 1)
            self.assertEqual(runtime.native_coliseum_score.points, 0)
            self.assertIs(runtime.native_coliseum_points.score, runtime.native_coliseum_score)
            self.assertIs(runtime.native_coliseum_points.squad_blackboards, runtime.native_squad_blackboards)

    def test_cap_victory_comes_from_current_bound_board_before_generic_survival(self):
        runtime = self.fixture()
        runtime.native_squad_blackboards.values['player']['coliseum_point_source'] = 21000
        result = self.checkpoint(runtime)
        self.assertEqual(result['status'], 2)
        self.assertEqual(runtime.native_coliseum_score.points, 21000)
        self.assertGreater(runtime.units['boss'].health, 0)
        self.assertFalse(result['stageAdvanced'])
        self.assertFalse(result['fullCombatReady'])

    def test_late_view_failure_rolls_back_score_and_binding_state(self):
        runtime = self.fixture()
        original = runtime.native_coliseum_score
        before = deepcopy((runtime.units, runtime.trace, runtime.native_squad_blackboards.values))
        with self.assertRaises(combat.UnsupportedCombat):
            self.checkpoint(runtime, views={}, current_unit='actor', portrait_animating=False)
        self.assertIs(runtime.native_coliseum_score, original)
        self.assertIsNone(original.points)
        self.assertEqual((runtime.units, runtime.trace, runtime.native_squad_blackboards.values), before)

    def test_wrong_configuration_or_score_alias_cannot_choose_status(self):
        runtime = self.fixture()
        runtime.native_coliseum_configuration = replace(runtime.native_coliseum_configuration, encounter_id='other')
        with self.assertRaises(combat.UnsupportedCombat):
            self.checkpoint(runtime)
        self.assertIsNone(runtime.native_coliseum_score.points)
        runtime = self.fixture()
        runtime.native_coliseum_score = scores.ScoreAccumulator(MISSION, ENTRY)
        with self.assertRaises(combat.UnsupportedCombat):
            self.checkpoint(runtime)

    def test_connected_coliseum_cannot_fall_back_to_pve_status_or_uninitialized_points(self):
        runtime = self.fixture(initialize=False)
        with self.assertRaises(combat.UnsupportedCombat):
            self.checkpoint(runtime)
        with self.assertRaises(combat.UnsupportedCombat):
            runtime.encounter_checkpoint(current_status=1, module='pve', time_ran_out=False)

    def test_active_callback_uses_existing_transaction_without_replacing_tape_or_machine(self):
        runtime = self.fixture()
        runtime.configure_native_turn_state(lifecycle.TurnMachine('actor', status=1))
        runtime.round_state.move_started = True
        runtime.native_squad_blackboards.values['player']['coliseum_point_source'] = 21000
        tape = combat.DecisionTape(); runtime._active_tape = tape
        machine = runtime.turn_machine
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'current native transaction'):
            self.checkpoint(runtime)
        changed = runtime._evaluate_turn_conditions(views={name: lifecycle.ViewState(True, True) for name in runtime.units},
            module='coliseum', time_ran_out=False, portrait_animating=False, encounter_over=False,
            is_pvp=False, prevent_before_move=True, check_queues=True)
        self.assertTrue(changed)
        self.assertIs(runtime.turn_machine, machine)
        self.assertIs(runtime._active_tape, tape)
        self.assertEqual(machine.status, 2)
        self.assertEqual(machine.immediate_state, 42)

    def test_retained_initialized_points_survives_idle_reload_and_remains_concrete(self):
        runtime = self.fixture()
        binding = runtime.native_coliseum_points
        importlib.reload(encounter)
        self.assertIsInstance(binding, encounter.InitializedPoints)
        self.assertEqual(self.checkpoint(runtime)['status'], 1)


if __name__ == '__main__':
    unittest.main()
