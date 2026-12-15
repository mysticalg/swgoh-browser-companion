"""Neutral catalogue/metadata qualification. No saved accounts or battle calls."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import coliseum_data_qualification as qualification
import journey_targeting_data as targeting
import journey_combat as combat


ROOT = Path(__file__).resolve().parents[1]
with gzip.open(ROOT / 'helper/ability-catalogue.json.gz', 'rt', encoding='utf8') as source:
    DATA = json.load(source)
PROOF = qualification.catalogue()
MISSION = dict(campaign='ERA', map='COLISEUM', difficulty=4, node='DRYAX', mission='DIFF01')
PARTY = [dict(definition='MOROFF:THREE_STAR', role=2, slot=0)] + [
    dict(definition=identity, role=1, slot=slot)
    for slot, identity in enumerate(('PAO:LOANED', 'SAWGERRERA:LOANED',
                                    'K2SO:LOANED', 'BAZEMALBUS:LOANED'), 1)]


def configured(identity='DIFF01'):
    return dict(version=DATA['version'], battle_type=11, campaign='ERA', map='COLISEUM',
                difficulty=4, node='DRYAX', mission=identity, encounter_id='1',
                allow_chance_mechanics=True, max_deployed_squad_size=6,
                encounter_duration_limit=0, auto_battle_enabled=True,
                battle_duration_limit=0, reduce_coliseum_random=True,
                player_tactic=4, player_weight_set_id='default_pve', opponent_node_chance=100)


def qualify(data=None, mission=None, **changes):
    options = dict(metadata_version=PROOF['metadataVersion'],
                   segmented_content_version=next(iter(PROOF['segments'])),
                   configuration=configured(), party=PARTY)
    options.update(changes)
    return qualification.qualify(DATA if data is None else data,
                                 MISSION if mission is None else mission, **options)


def copy_rows(kind, *identities):
    data = dict(DATA)
    data[kind] = dict(DATA[kind])
    for identity in identities:
        data[kind][identity] = deepcopy(DATA[kind][identity])
    return data


class DataQualification(unittest.TestCase):
    def test_delta_tables_keep_native_float32_values_and_strict_source_identity(self):
        for segment in PROOF['segments']:
            for identity in ('era-level-delta', 'relic-level-delta'):
                result = qualification.delta_table(identity, metadata_version=PROOF['metadataVersion'],
                                                     segmented_content_version=segment)
                self.assertEqual(result, {row['key']: row['f32']
                                         for row in PROOF['deltaTables'][identity]['rows']})
                self.assertEqual(len(result), 21 if identity.startswith('era') else 11)
        for identity, segment in (('unknown', next(iter(PROOF['segments']))),
                                  ('era-level-delta', 'unknown')):
            with self.assertRaises(qualification.UnsupportedQualification):
                qualification.delta_table(identity, metadata_version=PROOF['metadataVersion'],
                                          segmented_content_version=segment)

    def test_owned_prefab_is_the_exact_qualified_native_unit_field(self):
        for identity in PROOF['ownedMetadata']:
            self.assertEqual(qualification.owned_prefab(identity, DATA), 'unit.char_moroff_pre')
        with self.assertRaises(qualification.UnsupportedQualification):
            qualification.owned_prefab('CHIRRUTIMWE:SEVEN_STAR', DATA)
        data = copy_rows('unit', 'MOROFF:THREE_STAR')
        data['unit']['MOROFF:THREE_STAR']['categories'].append('unknown')
        with self.assertRaises(qualification.UnsupportedQualification):
            qualification.owned_prefab('MOROFF:THREE_STAR', data)

    def test_both_actual_segments_and_all_four_tiers_have_narrow_receipts(self):
        for segment in PROOF['segments']:
            for identity in ('DIFF01', 'DIFF02', 'DIFF03', 'DIFF04'):
                with self.subTest(segment=segment, mission=identity):
                    mission = dict(MISSION, mission=identity)
                    result = qualify(mission=mission, segmented_content_version=segment,
                                     configuration=configured(identity))
                    self.assertTrue(result['qualified'])
                    self.assertTrue(result['isEraBattle'])
                    self.assertFalse(result['combatReady'])
                    self.assertTrue(result['nativeTargetingCriteriaQualified'])
                    self.assertEqual(result['targetingQualification']['weightSet'], 'default_pve')
                    self.assertEqual(result['targetingQualification']['externalRuleIds'], ['target_lowest_tank_enemy'])
                    self.assertEqual(result['sourceMission']['entryCategoryAllowed']['maximumAllowedUnitQuantity'], 5)
                    self.assertEqual(result['sourceMission']['grantedAbilities'], [])

    def test_unknown_versions_segments_and_implicit_segment_are_rejected(self):
        for values in (dict(metadata_version='unknown'), dict(segmented_content_version='unknown'),
                       dict(segmented_content_version=None)):
            with self.subTest(values=values), self.assertRaises(qualification.UnsupportedQualification):
                qualify(**values)
        changed = dict(DATA, version=PROOF['metadataVersion'])
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'catalogue version'):
            qualify(data=changed)

    def test_current_weight_values_row_order_and_external_rule_are_bound(self):
        for change in ('weight', 'order', 'rule', 'missing-rule'):
            data = deepcopy(targeting.catalogue())
            if change == 'weight':
                data['targetingSet']['default_pve']['weight'][0]['valueDecimal'] += 1
            elif change == 'order':
                data['targetingSet']['default_pve']['weight'].reverse()
            elif change == 'rule':
                data['battleTargetingRule']['target_lowest_tank_enemy']['unitSelect'] = 1
            else:
                del data['battleTargetingRule']['target_lowest_tank_enemy']
            with self.subTest(change=change), self.assertRaisesRegex(qualification.UnsupportedQualification, 'Targeting'):
                qualify(targeting_data=data)
        config = configured()
        config['player_weight_set_id'] = 'default_pvp'
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'weight set'):
            qualify(configuration=config)

    def test_actual_loaded_query_map_and_all_enum_source_rows_are_bound(self):
        data = deepcopy(combat.STAT_QUERY_DATA)
        data['stats']['ACCURACY']['protocol'] = 18
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'enum catalogue'):
            qualify(query_data=data)
        changed = dict(combat.QUERY_STATS, ACCURACY=18)
        with patch.object(combat, 'QUERY_STATS', changed):
            with self.assertRaisesRegex(qualification.UnsupportedQualification, 'name mapping'):
                qualify()
        data = deepcopy(combat.STAT_QUERY_DATA)
        data['sources']['nativeEnumSha256'] = 'different'
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'enum catalogue'):
            qualify(query_data=data)

    def test_unused_targeting_rows_do_not_expand_the_narrow_qualification(self):
        data = deepcopy(targeting.catalogue())
        other = next(identity for identity in data['battleTargetingRule'] if identity != 'target_lowest_tank_enemy')
        data['battleTargetingRule'][other]['unitSelect'] = 999
        self.assertTrue(qualify(targeting_data=data)['qualified'])

    def test_mutated_recursive_effect_and_high_ability_rank_are_rejected(self):
        effect = next(iter(PROOF['compiledChecks']['effect']))
        data = copy_rows('effect', effect)
        data['effect'][effect]['chance'] = 101
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'effect changed'):
            qualify(data=data)
        data = copy_rows('ability', 'basicability_moroff')
        data['ability']['basicability_moroff']['tier'][-1]['cooldown'] = 44
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'ability changed'):
            qualify(data=data)

    def test_only_the_two_exact_disabled_special_text_keys_may_differ(self):
        data = copy_rows('ability', 'specialability_moroff01')
        for row in PROOF['explicitTextOnlyDifferences']:
            self.assertFalse(row['usedByPolicy'])
            data['ability'][row['ability']]['tier'][row['tier']][row['field']] = row['native']
        result = qualify(data=data)
        self.assertTrue(result['explicitCosmeticDrift'])
        self.assertFalse(qualify()['explicitCosmeticDrift'])
        data['ability']['specialability_moroff01']['tier'][6]['cooldown'] = 12
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'ability changed'):
            qualify(data=data)

    def test_skill_unlock_change_and_owned_reference_change_are_rejected(self):
        skill = next(iter(PROOF['compiledChecks']['skill']))
        data = copy_rows('skill', skill)
        data['skill'][skill]['tier'][0]['recipeId'] = 'other'
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'skill changed'):
            qualify(data=data)
        data = copy_rows('unit', 'MOROFF:THREE_STAR')
        data['unit']['MOROFF:THREE_STAR']['abilityReferences'][0]['requiredTier'] += 1
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'unit changed'):
            qualify(data=data)

    def test_other_party_leader_duplicate_and_reserve_are_rejected(self):
        for mutation in ('different', 'leader', 'duplicate', 'reserve', 'definition'):
            party = deepcopy(PARTY)
            if mutation == 'different':
                party[1]['definition'] = 'CHIRRUTIMWE:LOANED'
            elif mutation == 'leader':
                party[0]['role'], party[2]['role'] = 1, 2
            elif mutation == 'duplicate':
                party[1]['definition'] = party[2]['definition']
            elif mutation == 'reserve':
                party[1]['role'] = 6
            else:
                party[1]['definition'] = []
            with self.subTest(mutation=mutation), self.assertRaises(qualification.UnsupportedQualification):
                qualify(party=party)

    def test_another_boss_tier_or_tampered_source_row_is_rejected(self):
        for mission in (dict(MISSION, node='KRAYTDRAGON'), dict(MISSION, mission='DIFF05'),
                        dict(MISSION, difficulty=True), dict(MISSION, mission=[])):
            with self.subTest(mission=mission), self.assertRaises(qualification.UnsupportedQualification):
                qualify(mission=mission)
        source = deepcopy(PROOF['missionInputs']['DIFF01'])
        source['entryCategoryAllowed']['eraExclusive'] = False
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'source mission'):
            qualify(mission_data=source)
        cap = deepcopy(PROOF['dailyActionCaps'][PROOF['missionInputs']['DIFF01']['dailyBattleCapKey']])
        cap['id'] = 'different'
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'daily action cap'):
            qualify(daily_action_cap=cap)

    def test_missing_or_changed_constructed_configuration_is_rejected(self):
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'actual constructed'):
            qualify(configuration=None)
        for key, value in [('allow_chance_mechanics', 1), ('encounter_id', '2'),
                           ('opponent_node_chance', 70), ('reduce_coliseum_random', 1)]:
            config = configured()
            config[key] = value
            with self.subTest(field=key), self.assertRaises(qualification.UnsupportedQualification):
                qualify(configuration=config)

    def test_changed_loan_stats_era_threshold_or_schedule_are_rejected(self):
        cases = [
            ('loaned_data', 'coliseum-loaned-catalogue.json.gz'),
            ('stat_data', 'stat-catalogue.json.gz'),
            ('era_data', 'era-upgrade-catalogue.json.gz'),
            ('schedule_data', 'era-catalogue.json.gz')]
        for name, filename in cases:
            with gzip.open(ROOT / 'helper' / filename, 'rt', encoding='utf8') as source:
                actual = json.load(source)
            if name == 'loaned_data':
                actual['units']['PAO:LOANED']['categories'].append('unknown')
            elif name == 'stat_data':
                actual['unitData']['MOROFF']['primaryStat'] = -1
            elif name == 'era_data':
                actual['eras']['ERA11_ROGUEONE']['eraLevel'][0]['currentUnitLevel'] = -1
            else:
                actual['ERA11_ROGUEONE']['loaned'] = []
            with self.subTest(input=name), self.assertRaises(qualification.UnsupportedQualification):
                qualify(**{name: actual})

    def test_unrelated_rows_are_not_hashed_and_receipt_cannot_mutate_proof(self):
        data = dict(DATA, effect=dict(DATA['effect'], unrelated={'unknown': True}))
        result = qualify(data=data)
        result['sourceMission']['entryCategoryAllowed']['eraExclusive'] = False
        self.assertTrue(qualify()['isEraBattle'])


if __name__ == '__main__':
    unittest.main()
