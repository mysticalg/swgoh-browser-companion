"""Original Coliseum initialization/status leaves on actual local controllers."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import unittest
import importlib

import coliseum_encounter as encounter
import coliseum_battle_score as scoring
from journey_squad_blackboard import SquadBlackboards
import journey_squad_blackboard as squad_blackboard
from journey_lifecycle import EncounterStatus
from protocol import field


MISSION = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
ENTRY = field(1, 10) + field(4, field(3, '1'))


def opponent(health=1, summoned=False, transformed=False, unit_class=0):
    return SimpleNamespace(health=health, summoned=summoned, transformed=transformed, unit_class=unit_class)


class ColiseumEncounter(unittest.TestCase):
    def fixture(self):
        score = scoring.ScoreAccumulator(MISSION, ENTRY)
        boards = SquadBlackboards(epsilon=2 ** -149)
        binding = encounter.initialize_points(MISSION, score, ENTRY, squad_blackboards=boards)
        return score, boards, binding

    def status(self, score, binding, enemies=(), *, expired=False):
        return encounter.calculate_status(1, score, enemies, time_ran_out=expired, initialization=binding)

    def test_idle_board_reload_preserves_concrete_controller_and_score_binding(self):
        score,boards,binding=self.fixture()
        boards.values['player']['coliseum_point_source']=12.0
        previous=squad_blackboard.SquadBlackboards
        importlib.reload(squad_blackboard)
        self.assertIs(squad_blackboard.SquadBlackboards,previous)
        self.assertIs(binding.squad_blackboards,boards)
        self.assertEqual(self.status(score,binding),EncounterStatus.IN_PROGRESS)
        self.assertEqual(score.points,12)

    def test_initialization_takes_actual_mission_cap_and_resets_only_module_counter(self):
        score, _, binding = self.fixture()
        self.assertEqual(binding.target_points, 21000)
        self.assertEqual(binding.initial_current_points, 0)
        self.assertIsNone(score.points)
        with self.assertRaises(scoring.UnsupportedScore):
            score.serialize(ENTRY)

    def test_known_empty_controller_can_remain_zero_across_pre_damage_checkpoints(self):
        score, boards, binding = self.fixture()
        for count in range(4):
            boards.values['player']['unrelated_source'] = count
            self.assertEqual(self.status(score, binding, [opponent()]), EncounterStatus.IN_PROGRESS)
            self.assertEqual(score.points, 0)
        self.assertNotIn('coliseum_point_source', boards.values['player'])

    def test_status_refreshes_current_actual_board_before_comparing_target_or_timer(self):
        score, boards, binding = self.fixture()
        boards.values['player']['coliseum_point_source'] = 21000.75
        # Target victory precedes even an unread/unknown timer or opponent list.
        self.assertEqual(self.status(score, binding, None, expired=None), EncounterStatus.VICTORY)
        self.assertEqual(score.points, 21000)

    def test_native_missing_key_is_zero_only_on_known_full_controller(self):
        score, boards, binding = self.fixture()
        boards.values['player']['coliseum_point_source'] = 100
        self.status(score, binding)
        self.assertEqual(score.points, 100)
        del boards.values['player']['coliseum_point_source']
        self.status(score, binding)
        self.assertEqual(score.points, 0)
        boards.values['player'] = None
        with self.assertRaises(encounter.UnsupportedEncounter):
            self.status(score, binding)

    def test_timeout_uses_opponent_survival_and_original_summon_class_short_circuits(self):
        for enemies, expected in (([opponent()], 3), ([opponent(0)], 2),
                                  ([opponent(summoned=True)], 2),
                                  ([opponent(summoned=True, transformed=True)], 3),
                                  ([opponent(unit_class=1)], 2), ([], 2)):
            with self.subTest(enemies=enemies):
                score, _, binding = self.fixture()
                self.assertEqual(self.status(score, binding, enemies, expired=True), expected)
        score, _, binding = self.fixture()
        self.assertEqual(self.status(score, binding, None, expired=False), 1)

    def test_unknown_timeout_flags_or_living_unit_metadata_do_not_choose_an_outcome(self):
        for expired, enemies in ((None, []), (1, []), (True, [opponent(summoned=None)]),
                                 (True, [opponent(summoned=True, transformed=None)]),
                                 (True, [opponent(unit_class=None)])):
            with self.subTest(expired=expired, enemies=enemies):
                score, _, binding = self.fixture()
                with self.assertRaises(ValueError):
                    self.status(score, binding, enemies, expired=expired)

    def test_unbound_or_failed_score_never_uses_initial_zero(self):
        score, boards, binding = self.fixture()
        other = scoring.ScoreAccumulator(MISSION, ENTRY)
        with self.assertRaises(encounter.UnsupportedEncounter):
            self.status(other, binding)
        boards.values['player']['coliseum_point_source'] = float('nan')
        with self.assertRaises(encounter.UnsupportedEncounter):
            self.status(score, binding)
        boards.values['player'].clear(); score._failed = True
        with self.assertRaises(encounter.UnsupportedEncounter):
            self.status(score, binding)

    def test_target_or_entry_substitution_cannot_force_victory(self):
        score, boards, binding = self.fixture()
        boards.values['player']['coliseum_point_source'] = 1
        for changed in (replace(binding, target_points=1), replace(binding, initial_current_points=1),
                        replace(binding, encounter_id='other'), replace(binding, entry_digest='different')):
            with self.subTest(binding=changed), self.assertRaises(encounter.UnsupportedEncounter):
                self.status(score, changed)
        with self.assertRaises(encounter.UnsupportedEncounter):
            encounter.initialize_points(dict(MISSION, mission='DIFF02'), score, ENTRY, squad_blackboards=boards)

    def test_initialize_rejects_partial_capture_boards_or_resetting_observed_attempt(self):
        score, boards, _ = self.fixture()
        with self.assertRaises(encounter.UnsupportedEncounter):
            encounter.initialize_points(MISSION, score, ENTRY, squad_blackboards={'player': {}})
        boards.values['player']['coliseum_point_source'] = 10
        score.observe('1', boards.values['player'], encounter_status=1)
        with self.assertRaises(encounter.UnsupportedEncounter):
            encounter.initialize_points(MISSION, score, ENTRY, squad_blackboards=boards)

    def test_deepcopy_preserves_actual_score_board_binding_aliases(self):
        score, boards, binding = self.fixture()
        copied_score, copied_boards, copied_binding = deepcopy((score, boards, binding))
        self.assertIs(copied_binding.score, copied_score)
        self.assertIs(copied_binding.squad_blackboards, copied_boards)
        copied_boards.values['player']['coliseum_point_source'] = 100
        self.status(copied_score, copied_binding)
        self.assertEqual(copied_score.points, 100)
        self.assertIsNone(score.points)

    def test_owner_skips_module_hook_for_non_progress_statuses(self):
        score, _, binding = self.fixture()
        for current in (0, 2, 3, 4, 5):
            with self.subTest(current=current), self.assertRaises(encounter.UnsupportedEncounter):
                encounter.calculate_status(current, score, [], time_ran_out=False, initialization=binding)


if __name__ == '__main__':
    unittest.main()
