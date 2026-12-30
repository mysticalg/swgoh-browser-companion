"""Pirate current-source scope and pure preflight; never an entered battle."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from copy import deepcopy
import unittest
from unittest.mock import patch

import coliseum_combat_plan as plans
import coliseum_data_qualification as qualification
import coliseum_roster as roster
import journey_combat as combat
import coliseum_era_inputs as era_inputs
from protocol import field
from test_coliseum_data_qualification import DATA, PARTY, configured
from test_coliseum_roster import initial, ERA


class PirateQualificationTests(unittest.TestCase):
    def setUp(self):
        self.proof = qualification.boss_catalogue('PIRATEATST')
        self.segment = next(iter(self.proof['segments']))
        self.mission = dict(campaign='ERA', map='COLISEUM', difficulty=4,
                            node='PIRATEATST', mission='DIFF04')
        self.options = dict(metadata_version=self.proof['metadataVersion'],
                            segmented_content_version=self.segment)

    def data(self):
        return qualification.current_data(DATA, self.mission, **self.options)

    def test_current_handler_is_executed_and_all_four_actual_boss_graphs_are_admitted(self):
        data = self.data()
        identity = 'uniqueability_pirateatst01_coliseum_SOE_handler'
        self.assertEqual(len(DATA['effect'][identity]['effectReference']), 5)
        self.assertEqual(len(data['effect'][identity]['effectReference']), 3)
        for ability in ('basicability_pirateatst_coliseum', 'specialability_pirateatst01_coliseum',
                        'specialability_pirateatst02_coliseum', 'uniqueability_pirateatst01_coliseum'):
            combat.ability_plan(ability, -1, data, passive=ability.startswith('unique'))
        config = dict(configured('DIFF04'), node='PIRATEATST')
        receipt = qualification.qualify(data, self.mission, configuration=config, party=PARTY, **self.options)
        self.assertTrue(receipt['qualified'])
        self.assertFalse(receipt['combatReady'])
        self.assertEqual(receipt['sourceMission']['maxPointsPerAttempt'], 120000)

    def test_other_metadata_segments_and_mutated_current_handler_are_rejected(self):
        for changes in (dict(metadata_version=qualification.catalogue()['metadataVersion']),
                        dict(segmented_content_version='unknown')):
            with self.subTest(changes=changes), self.assertRaises(qualification.UnsupportedQualification):
                qualification.current_data(DATA, self.mission, **dict(self.options, **changes))
        data = deepcopy(self.data())
        data['effect']['uniqueability_pirateatst01_coliseum_SOE_handler']['effectReference'].pop()
        with self.assertRaises(qualification.UnsupportedQualification):
            qualification.current_data(data, self.mission, **self.options)

    def test_current_overcharge_uses_compared_values_and_rejects_catalogue_drift(self):
        catalogue = era_inputs._overcharge_catalogue()
        definition = catalogue['definitions'][catalogue['eras'][ERA]]
        groups = {definition['statGroupId'][0]: 5}
        current, evidence = era_inputs.overcharge_stats(ERA, groups, enabled=True, data=self.data())
        old = dict(DATA, coliseumCurrentData=dict(metadataVersion=catalogue['metadataVersion'],
            segmentedContentVersion=catalogue['segments'][0]))
        reference, _ = era_inputs.overcharge_stats(ERA, groups, enabled=True, data=old)
        self.assertTrue(current)
        self.assertEqual(current, reference)
        self.assertEqual(evidence['metadataVersion'], self.proof['metadataVersion'])
        changed = deepcopy(catalogue)
        changed['sourceProjectionSha256'] = 'unqualified'
        with patch.object(era_inputs, '_overcharge_catalogue', return_value=changed):
            with self.assertRaises(era_inputs.UnsupportedEraInput):
                era_inputs.overcharge_stats(ERA, groups, enabled=True, data=self.data())

    def test_pure_held_account_plan_and_preflight_use_pirate_source(self):
        schedule = roster.ERAS[ERA]
        window = next(row for row in schedule['schedule']
            if schedule['bosses'][row['bossIndex']]['identifier']['campaignNodeId'] == 'PIRATEATST'
            and int(row['startTime']) >= int(schedule['unitRelease']['MOROFF']))
        now = int(window['startTime']) // 1000 + 60
        source = initial()
        source[84] = [field(1, ERA) + field(2, field(1,
            field(1, 'ERA:COLISEUM:NORMAL_DIFF:PIRATEATST') + field(2, 3)
            + field(6, window['eraDayIndex'])))
            + field(3, field(1, 'MOROFF') + field(2, 3)) + field(5, 30)]
        result = plans.plan(source, now)
        self.assertIsNotNone(result, plans.status(source, now))
        self.assertEqual(result['mission']['node'], 'PIRATEATST')
        receipt = plans.preflight_data(result, self.data(),
            configuration=dict(configured('DIFF04'), node='PIRATEATST'), **self.options)
        self.assertTrue(receipt['qualified'])

    def test_endless_tier_is_excluded_and_delta_tables_need_independent_boss_proof(self):
        self.assertEqual(len(qualification.qualified_missions('PIRATEATST')), 12)
        self.assertNotIn('DIFF12', qualification.playable_missions('PIRATEATST'))
        values = qualification.delta_table('era-level-delta', node='PIRATEATST', **self.options)
        self.assertEqual(values[10], 1.5)
        # Dryax and Terentatek have independent current-source comparisons;
        # an unsupported boss still cannot inherit the Pirate revision.
        self.assertEqual(qualification.delta_table('era-level-delta', node='DRYAX', **self.options),values)
        self.assertEqual(qualification.delta_table('era-level-delta', node='TERENTATEK', **self.options),values)
        with self.assertRaises(qualification.UnsupportedQualification):
            qualification.delta_table('era-level-delta', node='KRAYTDRAGON', **self.options)


if __name__ == '__main__':
    unittest.main()
