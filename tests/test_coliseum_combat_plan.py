"""Pure proper-combat request plans from held neutral account fixtures."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import coliseum_combat_plan as plans
import coliseum_roster as roster
import coliseum_data_qualification as qualification
from protocol import decode, field, first, text
from test_coliseum_roster import initial, owned, cap, ERA
from test_coliseum_data_qualification import DATA, configured


PROOF = qualification.catalogue()
SCHEDULE = roster.ERAS[ERA]
WINDOW = next(row for row in SCHEDULE['schedule']
              if SCHEDULE['bosses'][row['bossIndex']]['identifier']['campaignNodeId'] == 'DRYAX'
              and int(row['startTime']) >= int(SCHEDULE['unitRelease']['MOROFF']))
NOW = int(WINDOW['startTime']) // 1000 + 60


def held(tier=1):
    source = initial()
    source[84] = [field(1, ERA) + field(2, field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX')
                   + field(2, tier - 1) + field(6, 23)))
                   + field(3, field(1, 'MOROFF') + field(2, 3)) + field(5, 30)]
    return source


def qualified(planned, **changes):
    values = dict(metadata_version=PROOF['metadataVersion'],
                  segmented_content_version='ZFUcTlojRiCT6tJj6d2c8w',
                  configuration=configured(planned['mission']['mission']))
    values.update(changes)
    return plans.preflight_data(planned, DATA, **values)


class ProperCombatPlan(unittest.TestCase):
    def test_unqualified_boss_can_offer_only_a_legal_native_participation_plan(self):
        window=next(w for w in SCHEDULE['schedule'] if
            SCHEDULE['bosses'][w['bossIndex']]['identifier']['campaignNodeId'] not in ('DRYAX','TERENTATEK','PIRATEATST')
            and int(w['startTime'])>=int(SCHEDULE['unitRelease']['MOROFF']))
        now=int(window['startTime'])//1000+60;source=held()
        self.assertIsNone(plans.plan(source,now))
        result=plans.status(source,now)
        self.assertFalse(result['supported']);self.assertTrue(result['nativeEntryFallback'])
        self.assertEqual(result['nativeEntryFallbackReason'],'boss-unavailable')
        source[5]=[b''];self.assertFalse(plans.status(source,now)['nativeEntryFallback'])
    def test_explicit_moroff_leader_and_four_loans_use_actual_boss_squad_type(self):
        source = held()
        result = plans.plan(source, NOW)
        self.assertIsNotNone(result, plans.status(source, NOW))
        self.assertEqual([row['base'] for row in result['roster']],
                         ['MOROFF', 'PAO', 'SAWGERRERA', 'K2SO', 'BAZEMALBUS'])
        self.assertEqual([row['owned'] for row in result['roster']], [True, False, False, False, False])
        self.assertEqual([row['role'] for row in result['roster']], [2, 1, 1, 1, 1])
        self.assertEqual(result['ownedBases'], ['MOROFF'])
        self.assertEqual(result['squadType'], 63)
        self.assertEqual(first(decode(result['squad']), 4), 63)
        self.assertEqual(first(decode(result['request']), 7), 11)
        self.assertFalse(result['combatReady'])
        self.assertTrue(result['requiresDataQualification'])
        for raw in decode(result['squad'])[1]:
            self.assertEqual(set(decode(raw)), {1, 2, 3, 11, 12})
            self.assertEqual(decode(raw)[11], [1])

    def test_owned_regular_alternatives_do_not_replace_the_selected_loans(self):
        source = held()
        source[5][0] += b''.join(field(1, owned(base, 'owned-' + base))
                                 for base in ('PAO', 'SAWGERRERA', 'K2SO', 'BAZEMALBUS'))
        result = plans.plan(source, NOW)
        self.assertIsNotNone(result)
        self.assertTrue(all(row['definition'].endswith(':LOANED') for row in result['roster'][1:]))
        real_candidates = roster._candidates
        def with_alternatives(*arguments):
            rows = real_candidates(*arguments)
            return rows + [dict(row, owned=True, definition=row['base'] + ':THREE_STAR',
                               id='owned-' + row['base']) for row in rows if not row['owned']]
        with patch.object(roster, '_candidates', side_effect=with_alternatives):
            after = plans.plan(source, NOW)
        self.assertEqual(after['squad'], result['squad'])

    def test_event_window_retains_actual_era_and_schedule_seconds(self):
        result = plans.plan(held(), NOW)
        event = result['eventWindow']
        self.assertEqual(event, dict(event_id=ERA,
            era_start=int(SCHEDULE['start']) // 1000, era_end=int(SCHEDULE['end']) // 1000,
            start=int(WINDOW['startTime']) // 1000, review_time=int(WINDOW['reviewTime']) // 1000,
            end=int(WINDOW['endTime']) // 1000, server_time=NOW))
        self.assertEqual(result['closesAt'], event['review_time'])
        self.assertEqual(result['review_time'], event['review_time'])
        self.assertEqual(result['dayIndex'], WINDOW['eraDayIndex'])

    def test_supported_tiers_use_exact_native_free_caps_and_ignore_paid_resets(self):
        for tier, maximum in ((1, 15), (2, 10), *[(tier,5) for tier in range(3,12)]):
            source = held(tier)
            result = plans.plan(source, NOW)
            self.assertEqual(result['status']['maxAttempts'], maximum)
            source[33] = [cap(result['mission']['cap'], maximum - 1, purchases=2)]
            self.assertEqual(plans.plan(source, NOW)['status']['remaining'], 1)
            source[33] = [cap(result['mission']['cap'], maximum, purchases=2)]
            self.assertIsNone(plans.plan(source, NOW))
        self.assertIsNone(plans.plan(held(12), NOW))

    def test_missing_unreleased_or_ambiguous_owned_moroff_is_blocked(self):
        for mode in ('missing', 'different', 'duplicate', 'zero-era-level'):
            source = held()
            if mode == 'missing':
                source[5] = [b'']
            elif mode == 'different':
                source[5] = [field(1, owned('GENERALMERRICK'))]
            elif mode == 'duplicate':
                source[5][0] += field(1, owned(identity='duplicate'))
            else:
                source[84] = [field(1, ERA) + field(3, field(1, 'MOROFF') + field(2, 0)) + field(5, 30)]
            with self.subTest(mode=mode):
                self.assertIsNone(plans.plan(source, NOW))
        before_release = next(row for row in SCHEDULE['schedule']
            if SCHEDULE['bosses'][row['bossIndex']]['identifier']['campaignNodeId'] == 'DRYAX'
            and int(row['startTime']) < int(SCHEDULE['unitRelease']['MOROFF']))
        self.assertIsNone(plans.plan(held(), int(before_release['startTime']) // 1000 + 60))

    def test_changed_restrictions_cap_loan_or_no_entry_cannot_relax_the_proof(self):
        source = held()
        result = plans.plan(source, NOW)
        key = ':'.join(str(result['mission'][key]) for key in ('campaign', 'map', 'node', 'difficulty', 'mission'))
        entry = deepcopy(roster.ENTRY[key])
        entry['requirements'][0]['minimumOwnedUnitQuantity'] = 0
        with patch.dict(roster.ENTRY, {key: entry}):
            self.assertIsNone(plans.plan(source, NOW))
        with patch.dict(roster.ENTRY, {key: None}):
            self.assertIsNone(plans.plan(source, NOW))
        changed_cap = dict(roster.CAPS[result['mission']['cap']], maxActions=999)
        with patch.dict(roster.CAPS, {result['mission']['cap']: changed_cap}):
            self.assertIsNone(plans.plan(source, NOW))
        changed_era = deepcopy(SCHEDULE)
        next(row for row in changed_era['loaned'] if row['id'] == 'PAO')['expireTime'] = str(NOW * 1000)
        with patch.dict(roster.ERAS, {ERA: changed_era}):
            self.assertIsNone(plans.plan(source, NOW))

    def test_cooldown_closed_window_and_noninteger_time_are_blocked(self):
        source = held()
        result = plans.plan(source, NOW)
        source[31] = [field(1, 'PVE:ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, NOW + 10)]
        self.assertIsNone(plans.plan(source, NOW))
        self.assertIsNone(plans.plan(held(), result['closesAt']))
        self.assertIsNone(plans.plan(held(), float(NOW)))

    def test_pure_preflight_checks_actual_metadata_data_and_planned_wire(self):
        result = plans.plan(held(), NOW)
        receipt = qualified(result)
        self.assertTrue(receipt['qualified'])
        self.assertFalse(receipt['combatReady'])
        self.assertTrue(receipt['isEraBattle'])
        with self.assertRaises(qualification.UnsupportedQualification):
            qualified(result, segmented_content_version='unknown')
        changed = dict(result, request=result['request'] + field(8, 1))
        with self.assertRaises(plans.UnsupportedCombatPlan):
            qualified(changed)
        without_required = b''
        for actor in decode(result['squad'])[1]:
            row = decode(actor)
            without_required += field(1, b''.join(field(tag, values[0])
                                                 for tag, values in row.items() if tag != 11))
        without_required += field(4, result['squadType'])
        changed = dict(result, squad=without_required)
        changed['request'] = field(1, result['identifier']) + field(4, without_required) + field(7, 11)
        with self.assertRaises(plans.UnsupportedCombatPlan):
            qualified(changed)
        changed = dict(result, squad=result['squad'] + field(11, 1))
        changed['request'] = field(1, result['identifier']) + field(4, changed['squad']) + field(7, 11)
        with self.assertRaises(plans.UnsupportedCombatPlan):
            qualified(changed)
        with self.assertRaises(plans.UnsupportedCombatPlan):
            qualified(dict(result, squadType=999))

    def test_planned_native_cells_construct_fresh_actors_with_required_player_membership(self):
        from test_coliseum_runtime_inputs import native_battle, CONSTANTS, EPSILON
        import coliseum_runtime_inputs as inputs
        planned = plans.plan(held(), NOW)
        result = inputs.build(native_battle(), planned['squad'], held(), NOW, planned['mission'],
                              constants=CONSTANTS, blackboard_epsilon=EPSILON)
        self.assertTrue(result['initialized'], result['blockers'])
        runtime = result['runtime']
        players = [unit for unit in runtime.units.values() if unit.side == 'player']
        self.assertEqual(len(players), 5)
        self.assertTrue(all(unit.death_required_for_encounter for unit in players))
        self.assertEqual(runtime.trace, [])
        self.assertFalse(result['combatReady'])

    def test_new_proper_planning_preserves_existing_minimal_plan(self):
        source = held()
        before = roster.plan(source, NOW)
        self.assertIsNotNone(before)
        self.assertEqual(before['roster'][0]['base'], 'SAWGERRERA')
        self.assertIsNotNone(plans.plan(source, NOW))
        self.assertEqual(roster.plan(source, NOW), before)


if __name__ == '__main__':
    unittest.main()
