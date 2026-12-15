"""Pure type 11 configuration checks; no account or game process is accessed."""
from dataclasses import FrozenInstanceError, replace
import gzip
import hashlib
import json
import importlib
from pathlib import Path
from types import SimpleNamespace
import unittest

from test_coliseum_upgrades import setUpModule
import coliseum_configuration as config


MISSION = dict(campaign='ERA', map='COLISEUM', difficulty=4, node='DRYAX', mission='DIFF01')
CONSTANTS = config.NativeConstants(config.DATA_VERSION, 'TARGET_RANDOM_WEIGHTED_SWITCH',
                                   'default_pve', False)


class ColiseumConfigurationTests(unittest.TestCase):
    def resolve(self, *, mission=None, constants=CONSTANTS, version=config.DATA_VERSION,
                battle_type=11, encounter='1'):
        return config.configuration(version, battle_type, MISSION if mission is None else mission,
                                    encounter, constants=constants)

    def test_idle_reload_keeps_typed_constants_and_profile_valid(self):
        constants_type=config.NativeConstants;profile_type=config.ColiseumConfiguration
        profile=self.resolve();importlib.reload(config)
        self.assertIs(config.NativeConstants,constants_type)
        self.assertIs(config.ColiseumConfiguration,profile_type)
        self.assertEqual(config.validate_bound(profile,config.DATA_VERSION,11,MISSION,'1'),profile)
        self.assertEqual(self.resolve(),profile)

    def test_current_encounter_uses_coliseum_shared_auto_getters_and_chance_field(self):
        result = self.resolve()
        self.assertEqual((result.version, result.battle_type, result.campaign, result.map,
                          result.difficulty, result.node, result.mission, result.encounter_id),
                         (config.DATA_VERSION, 11, 'ERA', 'COLISEUM', 4, 'DRYAX', 'DIFF01', '1'))
        self.assertEqual((result.player_tactic, result.player_weight_set_id), (4, 'default_pve'))
        self.assertIs(result.allow_chance_mechanics, True)
        self.assertEqual((result.max_deployed_squad_size, result.encounter_duration_limit,
                          result.auto_battle_enabled, result.battle_duration_limit), (6, 0, True, 0))
        self.assertIs(result.reduce_coliseum_random, False)
        self.assertEqual(result.opponent_node_chance, 70)
        with self.assertRaises(FrozenInstanceError):
            result.encounter_id = '2'

    def test_explicit_random_reduction_selects_actual_opponent_chance_independently(self):
        result = self.resolve(constants=replace(CONSTANTS, reduce_coliseum_random=True))
        self.assertEqual(result.opponent_node_chance, 100)
        self.assertIs(result.allow_chance_mechanics, True)
        for missing in (None, 0, 1, 'false', 'true'):
            with self.subTest(missing=missing), self.assertRaises(config.UnsupportedConfiguration):
                self.resolve(constants=replace(CONSTANTS, reduce_coliseum_random=missing))
        with self.assertRaises(TypeError):
            config.NativeConstants(config.DATA_VERSION, 'TARGET_RANDOM_WEIGHTED_SWITCH', 'default_pve')

    def test_all_campaign_rows_match_independent_source_projection(self):
        rows = config.mission_projection(config.DATA_VERSION)
        self.assertEqual(len(rows), 168)
        checksum = hashlib.sha256(json.dumps(sorted(rows), separators=(',', ':')).encode()).hexdigest()
        # Independently extracted campaign.json, pinned full source SHA-256 in
        # config.CAMPAIGN_SHA256. This is not generated from the implementation.
        self.assertEqual(checksum, '1342fc3380ff0c9d3b747629a5612a7fabc4ef657ecef24844cf7cc44727a907')
        self.assertEqual(config.MISSION_PROJECTION_SHA256, checksum)
        with gzip.open(Path(__file__).resolve().parents[1] / 'helper' / 'activity-catalogue.json.gz') as source:
            missions = [row for row in json.load(source)['missions'] if row['map'] == 'COLISEUM']
        self.assertEqual({(row[0], row[1]) for row in rows},
                         {(row['node'], row['mission']) for row in missions})
        for mission in missions:
            self.assertEqual(self.resolve(mission=mission).encounter_id, '1')

    def test_explicit_supported_enum_labels_are_converted_without_protocol_remapping(self):
        for name, value in [('TARGET_RANDOM', 0), ('TARGET_RANDOM_SWITCH', 1),
                            ('TARGET_FIXED_SLOT', 3), ('TARGET_RANDOM_WEIGHTED_SWITCH', 4)]:
            with self.subTest(name=name):
                self.assertEqual(self.resolve(constants=replace(
                    CONSTANTS, player_auto_targeting_tactic_type=name)).player_tactic, value)
        for value in ('TARGET_RANDOM_OVERKILL', 'UNKNOWN', '', 4, True, None):
            with self.subTest(value=value), self.assertRaises(config.UnsupportedConfiguration):
                self.resolve(constants=replace(CONSTANTS, player_auto_targeting_tactic_type=value))

    def test_no_implicit_constants_or_weight_set(self):
        for constants in (None, {}, SimpleNamespace(**vars(CONSTANTS))):
            with self.subTest(constants=constants), self.assertRaises(config.UnsupportedConfiguration):
                self.resolve(constants=constants)
        for weight_set in (None, '', 4, True):
            with self.subTest(weight_set=weight_set), self.assertRaises(config.UnsupportedConfiguration):
                self.resolve(constants=replace(CONSTANTS, player_auto_targeting_weight_set_id=weight_set))
        # Preserve an explicit other set rather than substituting default_pve.
        self.assertEqual(self.resolve(constants=replace(
            CONSTANTS, player_auto_targeting_weight_set_id='explicit_native_set')).player_weight_set_id,
                         'explicit_native_set')

    def test_unknown_version_type_mission_or_encounter_never_inherits_profile(self):
        for change in (dict(version=None), dict(version='old'), dict(battle_type=1),
                       dict(battle_type=True), dict(encounter=''), dict(encounter='2'), dict(encounter=1)):
            with self.subTest(change=change), self.assertRaises(config.UnsupportedConfiguration):
                self.resolve(**change)
        with self.assertRaises(config.UnsupportedConfiguration):
            self.resolve(constants=replace(CONSTANTS, version='old'))
        with self.assertRaises(config.UnsupportedConfiguration):
            config.mission_projection('old')
        for change in (dict(campaign='PVE'), dict(map='COLISEUM_EVENT'), dict(difficulty=True),
                       dict(difficulty=1), dict(node='UNKNOWN'), dict(mission='DIFF00'),
                       dict(mission='DIFF13'), dict(node='DRYAX_NOLU', mission='DIFF09'),
                       dict(encounterId='2'), dict(allowChanceMechanics=False),
                       dict(allowChanceMechanics=1), dict(maxDeployedSquadSize=5),
                       dict(maxDeployedSquadSize=True), dict(autoBattleEnabled=False),
                       dict(encounterDurationLimit='1'), dict(battleDurationLimit='1')):
            with self.subTest(change=change), self.assertRaises(config.UnsupportedConfiguration):
                self.resolve(mission=dict(MISSION, **change))


if __name__ == '__main__':
    unittest.main()
