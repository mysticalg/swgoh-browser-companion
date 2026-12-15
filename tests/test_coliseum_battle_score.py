"""No network or account storage. Checkpoints model resolved squad effects."""
from test_coliseum_upgrades import setUpModule
import gzip
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HELPER = Path(__file__).resolve().parents[1] / 'helper'
sys.path.insert(0, str(HELPER))
from coliseum_battle_score import ScoreAccumulator, UnsupportedScore, preflight
from protocol import decode, field

MISSION = dict(campaign='ERA', map='COLISEUM', node='DRYAX', difficulty=4, mission='DIFF01')
SOURCE = 'coliseum_point_source'
ENCOUNTER = field(3, '1') + field(4, 9500)
ENTRY = field(1, 55) + field(4, ENCOUNTER)


class ColiseumBattleScoreTests(unittest.TestCase):
    def test_idle_reload_preserves_type_exceptions_and_accumulated_entry(self):
        module = sys.modules[ScoreAccumulator.__module__]
        accumulator = ScoreAccumulator(MISSION, ENTRY)
        accumulator.observe('1', {SOURCE: 123.75}, encounter_status=1)
        original_observer = ScoreAccumulator.observe

        importlib.reload(module)

        self.assertIs(module.ScoreAccumulator, ScoreAccumulator)
        self.assertIs(module.UnsupportedScore, UnsupportedScore)
        self.assertIsInstance(accumulator, module.ScoreAccumulator)
        self.assertIsNot(ScoreAccumulator.observe, original_observer)
        self.assertEqual(accumulator.points, 123)
        self.assertEqual(accumulator.observe('1', {SOURCE: 654}, encounter_status=1), 654)
        self.assertEqual(accumulator.serialize(ENTRY), field(12, field(1, '1') + field(2, 654)))
        with self.assertRaises(UnsupportedScore):
            module.preflight(dict(MISSION, node='unknown'))

    def test_projection_matches_every_native_campaign_row(self):
        # Hash computed from the independent campaign.json, using mission.id,
        # maxPointsPerAttempt, coliseumPointSource, and the sole encounter ID.
        with gzip.open(HELPER / 'activity-catalogue.json.gz') as source:
            missions = json.load(source)['missions']
        rules = [preflight(m) for m in missions if m['map'] == 'COLISEUM']
        rows = sorted((r.node, r.mission, r.max_points_per_attempt, r.sources, r.encounter_id) for r in rules)
        self.assertEqual(len(rows), 168)
        checksum = hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest()
        self.assertEqual(checksum, '193ed28d1314e535631a095c494f6508238666b9dccd534abc43ed6e083f49d4')

    def test_unrecognized_or_conflicting_mission_is_not_guessed(self):
        for change in (dict(node='OTHER'), dict(campaign='PVE'), dict(map='COLISEUM_EVENT'),
                       dict(mission='DIFF00'), dict(mission='DIFF13'), dict(difficulty=5),
                       dict(node='DRYAX_NOLU', mission='DIFF09'), dict(maxPointsPerAttempt=1),
                       dict(coliseumPointSource=['different'])):
            with self.subTest(change=change), self.assertRaises(UnsupportedScore):
                preflight(dict(MISSION, **change))

    def test_entry_requires_one_explicit_matching_native_encounter(self):
        for data in (None, b'', b'\x80', field(4, b''), field(4, 3), field(4, field(3, '2')),
                     ENTRY + field(4, ENCOUNTER), field(4, ENCOUNTER + field(3, '1'))):
            with self.subTest(data=data), self.assertRaises(UnsupportedScore):
                ScoreAccumulator(MISSION, data)

    def test_no_score_from_start_or_unrelated_changes(self):
        acc = ScoreAccumulator(MISSION, ENTRY)
        self.assertIsNone(acc.points)
        # The returned pre-existing encounter score is not earned during combat.
        self.assertIsNone(acc.observe('1', {'threshold': 2400}, encounter_status=1))
        for state in (0, 2, 3, 4, 5):
            self.assertIsNone(acc.observe('1', {SOURCE: 300}, encounter_status=state))
        with self.assertRaises(UnsupportedScore):
            acc.serialize(ENTRY)

    def test_truncates_native_floats_then_caps_and_replaces_the_record(self):
        acc = ScoreAccumulator(MISSION, ENTRY)
        self.assertEqual(acc.observe('1', {SOURCE: 86.99}, encounter_status=1), 86)
        self.assertEqual(acc.observe('1', {SOURCE: 39.9999999}, encounter_status=1), 40)
        self.assertEqual(acc.observe('1', {SOURCE: 40000}, encounter_status=1), 21000)
        self.assertEqual(acc.observe('1', {SOURCE: 0.7}, encounter_status=1), 0)
        self.assertEqual(acc.serialize(ENTRY), field(12, field(1, '1') + field(2, 0)))

    def test_only_latest_earned_score_is_encoded_under_original_encounter(self):
        acc = ScoreAccumulator(MISSION, ENTRY)
        board = {SOURCE: 99}
        acc.observe('1', board, encounter_status=1)
        board[SOURCE] = 310.3
        acc.observe('1', board, encounter_status=1)
        board[SOURCE] = 865
        self.assertEqual(acc.observe('1', board, encounter_status=3), 310)
        self.assertEqual(acc.points, 310)
        wire = decode(acc.serialize(ENTRY))
        self.assertEqual(list(wire), [12])
        self.assertEqual([decode(row) for row in wire[12]], [{1: [b'1'], 2: [310]}])
        with self.assertRaises(UnsupportedScore):
            acc.serialize(field(1, 56) + field(4, ENCOUNTER))

    def test_unsupported_checkpoint_disables_stale_output(self):
        for identity, board, state in [('other', {SOURCE: 4}, 1), ('1', {}, 1), ('1', 4, 1),
                                       ('1', {SOURCE: 4}, True), ('1', {SOURCE: 4}, 6)] + [
                ('1', {SOURCE: invalid}, 1) for invalid in
                (True, None, '8', -1, 2**31, float('nan'), float('inf'), 10**500)]:
            with self.subTest(identity=identity, board=board, state=state):
                acc = ScoreAccumulator(MISSION, ENTRY)
                acc.observe('1', {SOURCE: 15}, encounter_status=1)
                with self.assertRaises(UnsupportedScore):
                    acc.observe(identity, board, encounter_status=state)
                self.assertIsNone(acc.points)
                with self.assertRaises(UnsupportedScore):
                    acc.serialize(ENTRY)
                with self.assertRaises(UnsupportedScore):
                    acc.observe('1', {SOURCE: 20}, encounter_status=1)


if __name__ == '__main__':
    unittest.main()
