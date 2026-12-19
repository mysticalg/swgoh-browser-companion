"""Held group levels plus exact public native tiers; no account operations."""
from copy import deepcopy
import unittest

import test_coliseum_era_inputs as fixture
from test_coliseum_upgrades import setUpModule
import coliseum_era_inputs as era
import journey_native_stats as native
from journey_damage import f32
from protocol import field

HEALTH = 'max_health_percent_speed_stat_group_01'
OFFENSE = 'offense_percent_speed_stat_group_01'
POTENCY = 'potency_speed_stat_group_01'


def bound_data():
    data = fixture.catalogue()
    proof = era._overcharge_catalogue()
    data['coliseumCurrentData'] = dict(metadataVersion=proof['metadataVersion'],
                                      segmentedContentVersion=proof['segments'][1])
    return data


def group_status(identity, level, *, loaned=False):
    return field(3 if loaned else 4, field(1,identity)+field(3,level))


class NativeOverchargeTests(unittest.TestCase):
    def test_exact_current_tier_capacities_are_consumed_in_native_order(self):
        data = bound_data()
        value, proof = era.overcharge_stats(fixture.ERA,{HEALTH:5,OFFENSE:13},enabled=True,data=data)
        self.assertEqual(value[55], native._add(native._mul(4,.12), native._mul(1,.08)))
        self.assertEqual(value[48],native._add(native._add(native._mul(4,.12),native._mul(8,.09)),.09))
        self.assertEqual(value[5], 65)  # Health20+4; Offense16+24+1.
        self.assertEqual(proof['metadataVersion'],data['coliseumCurrentData']['metadataVersion'])
        # Actual native loop naturally exhausts its three tiers. It does not
        # turn an out-of-range remainder into an extra guessed tier.
        full,_ = era.overcharge_stats(fixture.ERA,{HEALTH:24},enabled=True,data=data)
        overflow,_ = era.overcharge_stats(fixture.ERA,{HEALTH:25},enabled=True,data=data)
        self.assertEqual(full,overflow)
        self.assertEqual(full[5],76)

    def test_held_dictionary_order_does_not_replace_native_slot_order(self):
        first,_ = era.overcharge_stats(fixture.ERA,{HEALTH:5,OFFENSE:13,POTENCY:7},enabled=True,data=bound_data())
        other,_ = era.overcharge_stats(fixture.ERA,{POTENCY:7,OFFENSE:13,HEALTH:5},enabled=True,data=bound_data())
        self.assertEqual(first,other)
        self.assertEqual(first[17],native._add(native._mul(4,.12),native._mul(3,.06)))

    def test_owned_stats_query_percent_aliases_before_pool_initialization(self):
        data = bound_data()
        initial = fixture.fixture(extra_status=group_status(HEALTH,5)+group_status(OFFENSE,13)+field(3,180))
        before = deepcopy(initial)
        baseline = era.resolve(fixture.fixture(),fixture.squad(),fixture.NOW,data=data)['units'][0]
        resolved = era.resolve(initial,fixture.squad(),fixture.NOW,data=data,era_overcharge_enabled=True)
        self.assertTrue(resolved['nativeKnown'],resolved)
        row = resolved['units'][0]
        raw = row['computed']['overchargeContribution']
        expected_health = int(native._mul(baseline['computed']['nativeStats']['1'],native._add(1,raw[55])))
        expected_physical = int(native._mul(baseline['computed']['nativeStats']['6'],native._add(1,raw[48])))
        expected_special = int(native._mul(baseline['computed']['nativeStats']['7'],native._add(1,raw[48])))
        self.assertEqual(row['computed']['nativeStats']['1'],expected_health)
        self.assertEqual(row['computed']['nativeStats']['6'],expected_physical)
        self.assertEqual(row['computed']['nativeStats']['7'],expected_special)
        self.assertEqual(row['computed']['nativeStats']['5'],baseline['computed']['nativeStats']['5']+65)
        self.assertEqual(row['initialState']['currentHealth'],expected_health)
        self.assertTrue(row['computed']['completeForEra'])
        self.assertTrue(row['computed']['includesOvercharge'])
        self.assertEqual(initial,before)

    def test_false_actual_flag_and_empty_groups_follow_native_zero_branch(self):
        initial = fixture.fixture(extra_status=group_status(HEALTH,5))
        baseline = era.resolve(fixture.fixture(),fixture.squad(),fixture.NOW,data=fixture.catalogue())
        disabled = era.resolve(initial,fixture.squad(),fixture.NOW,data=fixture.catalogue(),era_overcharge_enabled=False)
        self.assertTrue(disabled['nativeKnown'],disabled)
        self.assertEqual(disabled['units'][0]['computed']['nativeStats'],baseline['units'][0]['computed']['nativeStats'])
        self.assertFalse(disabled['units'][0]['computed']['includesOvercharge'])
        # Applied points are bookkeeping. The complete actual empty status
        # dictionary contributes zero; points cannot invent a stat group.
        points_only = era.resolve(fixture.fixture(extra_status=field(3,40)),fixture.squad(),fixture.NOW,data=fixture.catalogue())
        self.assertTrue(points_only['nativeKnown'],points_only)

    def test_percent_overcharge_combines_with_mods_before_multiplication(self):
        row = era.resolve(fixture.fixture(),fixture.squad(),fixture.NOW,data=bound_data())['units'][0]
        unit = deepcopy(row['unitInput'])
        unmodified = native.character(unit,era.journey_stats.DATA)['stats']
        # One incomplete mod set contributes no set bonus. Native percent
        # additions share one multiplier; Overcharge is not a multiplier of
        # already-modified HP/offense and cannot be added after the query.
        unit['mods'] = [dict(set=1,level=1,stats=[(55,10000000),(48,10000000)])]
        unit['overchargeStats'] = {55:f32(.12),48:f32(.12)}
        actual = native.character(unit,era.journey_stats.DATA)['stats']
        multiplier = native._add(1,native._add(.1,.12))
        self.assertEqual(actual['1'],int(native._mul(unmodified['1'],multiplier)))
        self.assertEqual(actual['6'],int(native._mul(unmodified['6'],multiplier)))
        self.assertEqual(actual['7'],int(native._mul(unmodified['7'],multiplier)))

    def test_noncompound_rounding_occurs_after_mod_and_overcharge_sum(self):
        row = era.resolve(fixture.fixture(),fixture.squad(),fixture.NOW,data=bound_data())['units'][0]
        unit = deepcopy(row['unitInput'])
        unmodified = native.character(unit,era.journey_stats.DATA)['stats']
        # Controlled component values exercise the native integer rounding
        # boundary. No current public group is claimed to grant half speed.
        unit['mods'] = [dict(set=1,level=1,stats=[(5,75000000)])]
        unit['overchargeStats'] = {5:f32(.5)}
        actual = native.character(unit,era.journey_stats.DATA)['stats']
        self.assertEqual(actual['5'],unmodified['5']+1)

    def test_missing_enablement_unknown_groups_or_metadata_fail_before_admission(self):
        initial = fixture.fixture(extra_status=group_status(HEALTH,5))
        for enabled,data in ((None,bound_data()),(True,fixture.catalogue())):
            value = era.resolve(initial,fixture.squad(),fixture.NOW,data=data,era_overcharge_enabled=enabled)
            self.assertFalse(value['nativeKnown'])
            self.assertFalse(value['units'][0]['computed']['completeForEra'])
            self.assertIn('Overcharge',value['units'][0]['reason'])
        with self.assertRaisesRegex(era.UnsupportedEraInput,'outside the current Era'):
            era.overcharge_stats(fixture.ERA,{'unknown':1},enabled=True,data=bound_data())
        stale = bound_data();stale['coliseumCurrentData']['metadataVersion']='another-build'
        with self.assertRaisesRegex(era.UnsupportedEraInput,'metadata and segment'):
            era.overcharge_stats(fixture.ERA,{HEALTH:1},enabled=True,data=stale)

    def test_loaned_groups_use_the_same_exact_native_constructor_contribution(self):
        initial = fixture.fixture()
        initial[84][0] += field(5,18)+field(8,field(1,'SAWGERRERA')+group_status(POTENCY,7,loaned=True))
        data = era._catalogue()
        data = dict(data,coliseumCurrentData=bound_data()['coliseumCurrentData'])
        resolved = era.resolve(initial,fixture.squad('SAWGERRERA:LOANED','SAWGERRERA:LOANED'),
                               fixture.NOW,data=data,era_overcharge_enabled=True)
        self.assertTrue(resolved['nativeKnown'],resolved)
        row = resolved['units'][0]
        self.assertEqual(row['computed']['overchargeContribution'][5],39)
        self.assertEqual(row['computed']['nativeStats'],native.character(row['unitInput'],era.journey_stats.DATA)['stats'])
        self.assertTrue(row['computed']['completeForEra'])


if __name__ == '__main__':unittest.main()
