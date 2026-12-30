"""Current Terentatek graph input overlay; never a combat/readiness claim."""
from copy import deepcopy
from types import SimpleNamespace
import time
import unittest
from unittest.mock import Mock, patch

from test_coliseum_upgrades import setUpModule
from test_coliseum_data_qualification import DATA, PARTY, configured
from test_coliseum_combat_environment import actual
from test_coliseum_combat_plan import held
import coliseum_combat_environment as environment
import coliseum_combat_plan as plans
import coliseum_combat_driver as driver
import coliseum_data_qualification as qualification
import coliseum_roster as roster
from protocol import field

NODE = 'TERENTATEK'
EFFECT = 'generic_bleed_part1of3_single_physical_unresistable_CE'
PROOF = qualification.boss_catalogue(NODE)
VERSION = PROOF['metadataVersion']
SEGMENTS = tuple(PROOF['segments'])
MISSION = dict(campaign='ERA', map='COLISEUM', node=NODE, difficulty=4, mission='DIFF01')


def overlay(data=DATA, mission=MISSION, segment=SEGMENTS[0]):
    return qualification.current_data(data, mission, metadata_version=VERSION, segmented_content_version=segment)


def held_boss(tier=1):
    era = roster.ERAS['ERA11_ROGUEONE']
    window = next(row for row in era['schedule'] if era['bosses'][row['bossIndex']]['identifier']['campaignNodeId'] == NODE
                  and int(row['startTime']) >= int(era['unitRelease']['MOROFF']))
    now = int(window['startTime']) // 1000 + 60
    initial = held()
    initial[84] = [field(1, 'ERA11_ROGUEONE') + field(2, field(1,
        field(1, 'ERA:COLISEUM:NORMAL_DIFF:' + NODE) + field(2, tier - 1) + field(6, 23)))
        + field(3, field(1, 'MOROFF') + field(2, 3)) + field(5, 30)]
    return initial, now


def planned(tier=1):
    initial, now = held_boss(tier)
    result = plans.plan(initial, now)
    if result is None:
        raise AssertionError(plans.status(initial, now))
    return result


class CurrentColiseumData(unittest.TestCase):
    def test_exact_current_tag_executes_from_copied_map_for_both_segments(self):
        before = deepcopy(DATA['effect'][EFFECT])
        for segment in SEGMENTS:
            result = overlay(segment=segment)
            self.assertIsNot(result, DATA)
            self.assertIsNot(result['effect'], DATA['effect'])
            self.assertIs(result['ability'], DATA['ability'])
            self.assertIn('featcounter_bleed_debuff', [row['tag'] for row in result['effect'][EFFECT]['descriptiveTag']])
            self.assertEqual(qualification._digest(result['effect'][EFFECT]), PROOF['currentEffects'][EFFECT]['currentSha256'])
            self.assertEqual(result['coliseumCurrentData']['segmentedContentVersion'], segment)
            self.assertIs(overlay(result, segment=segment), result)
            receipt = qualification.qualify(result, MISSION, metadata_version=VERSION,
                segmented_content_version=segment, configuration=dict(configured(), node=NODE), party=PARTY)
            self.assertTrue(receipt['qualified'])
            self.assertFalse(receipt['combatReady'])
            self.assertEqual(receipt['node'], NODE)
        self.assertEqual(DATA['effect'][EFFECT], before)

    def test_compiled_graph_or_changed_current_row_cannot_pass_current_qualification(self):
        options = dict(metadata_version=VERSION, segmented_content_version=SEGMENTS[0],
                       configuration=dict(configured(), node=NODE), party=PARTY)
        with self.assertRaisesRegex(qualification.UnsupportedQualification, 'executed'):
            qualification.qualify(DATA, MISSION, **options)
        current = overlay()
        current['effect'][EFFECT]['descriptiveTag'].pop()
        with self.assertRaises(qualification.UnsupportedQualification):
            qualification.qualify(current, MISSION, **options)
        with self.assertRaises(qualification.UnsupportedQualification):
            overlay(current)

    def test_unknown_source_or_mixed_binding_never_applies_override(self):
        for metadata, segment in (('unqualified', SEGMENTS[0]), (VERSION, 'unknown')):
            with self.subTest(metadata=metadata, segment=segment), self.assertRaises(qualification.UnsupportedQualification):
                qualification.current_data(DATA, MISSION, metadata_version=metadata, segmented_content_version=segment)
        current = overlay()
        with self.assertRaises(qualification.UnsupportedQualification):
            overlay(current, segment=SEGMENTS[1])
        unbound = dict(current)
        unbound.pop('coliseumCurrentData')
        with self.assertRaises(qualification.UnsupportedQualification):
            overlay(unbound)
        with self.assertRaises(qualification.UnsupportedQualification):
            qualification.current_data(current, dict(MISSION, node='DRYAX'), metadata_version=VERSION,
                segmented_content_version=SEGMENTS[0])

    def test_public_mission_scope_and_actual_environment_share_one_executed_overlay(self):
        self.assertEqual(set(qualification.qualified_missions('DRYAX')), {'DIFF%02d' % tier for tier in range(1,12)})
        rows = qualification.qualified_missions(NODE)
        self.assertEqual(set(rows), {'DIFF%02d' % tier for tier in range(1,13)})
        rows['DIFF01']['id'] = 'changed'
        self.assertEqual(qualification.qualified_missions(NODE)['DIFF01']['id'], 'DIFF01')
        self.assertEqual(set(qualification.playable_missions(NODE)), {'DIFF%02d' % tier for tier in range(1,12)})
        for tier in (1, 4, 11):
            plan = planned(tier)
            result = environment.bind(plan, **actual())
            self.assertEqual(result.qualification['node'], NODE)
            self.assertIs(result.run_options()['data'], result.data)
            self.assertIn('featcounter_bleed_debuff', [row['tag'] for row in result.data['effect'][EFFECT]['descriptiveTag']])
            self.assertFalse(result.qualification['combatReady'])

    def test_endless_mission_keeps_static_proof_but_cannot_plan_or_send_an_entry(self):
        mission = dict(MISSION, mission='DIFF12')
        result = qualification.qualify(overlay(mission=mission), mission, metadata_version=VERSION,
            segmented_content_version=SEGMENTS[0], configuration=dict(configured('DIFF12'), node=NODE), party=PARTY)
        self.assertTrue(result['qualified'])
        self.assertFalse(result['combatReady'])
        initial, now = held_boss(12)
        self.assertIsNone(plans.plan(initial, now))
        reason = plans.status(initial, now)['reason']
        self.assertIn('ENDLESS', reason)
        account = SimpleNamespace(_initial=initial, server_time=now, _server_clock_anchor=(now,time.monotonic()))
        account.rpc = Mock(side_effect=AssertionError('No entry or metadata request is permitted'))
        with patch.object(driver.environment, 'read') as environment_read:
            _, report = driver.run(account, dict(serverTime=now), maximum=15, upgrade=False, progress=lambda row:None)
        environment_read.assert_not_called()
        account.rpc.assert_not_called()
        self.assertEqual(report['battles'],0)
        self.assertIn('ENDLESS',report['error'])
        forged = planned(11)
        forged['mission'] = mission
        with self.assertRaisesRegex(plans.UnsupportedCombatPlan,'ENDLESS'):
            plans.preflight_data(forged, overlay(mission=mission), metadata_version=VERSION,
                segmented_content_version=SEGMENTS[0], configuration=dict(configured('DIFF12'), node=NODE))


if __name__ == '__main__':
    unittest.main()
