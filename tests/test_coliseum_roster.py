"""Pure Coliseum planning against held protobuf state and public catalogues."""
import copy
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
_store = types.ModuleType('session_store')
_store.StoreError = type('StoreError', (RuntimeError,), {})
def prohibited(*args, **kwargs):
    raise AssertionError('A roster test accessed saved accounts')
for _name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(_store, _name, prohibited)
_store.normalize_ally_code = lambda value: str(value).replace('-', '')
_missing = object()
_previous = sys.modules.get('session_store', _missing)
sys.modules['session_store'] = _store
try:
    import coliseum_roster as roster
    from protocol import decode, field, first, text
finally:
    if _previous is _missing:
        sys.modules.pop('session_store', None)
    else:
        sys.modules['session_store'] = _previous


ERA = 'ERA11_ROGUEONE'
NOW = 1797200000
def owned(base='MOROFF', identity='owned', level=20):
    return field(1, identity) + field(2, base + ':THREE_STAR') + field(8, 3) + field(9, level) + field(19, 1)

def initial():
    return {84: [field(1, ERA) + field(3, field(1, 'MOROFF') + field(2, 3)) + field(5, 30)],
            5: [field(1, owned())]}

def cap(identity, used, expires=0, expiry=0, purchases=0):
    return field(1, identity) + field(2, used) + field(3, purchases) + field(4, expiry) + field(5, expires)


class ColiseumRosterTests(unittest.TestCase):
    def test_active_boss_selects_unique_owned_and_loaned_squad(self):
        result = roster.plan(initial(), NOW)
        self.assertIsNotNone(result)
        self.assertEqual((result['status']['boss'], result['status']['tier'], result['status']['maxAttempts']),
                         ('KRAYTDRAGON', 1, 15))
        self.assertEqual(len(result['roster']), 5)
        self.assertEqual(len({row['base'] for row in result['roster']}), 5)
        self.assertIn('MOROFF', result['ownedBases'])
        self.assertEqual(result['upgradeBases'], ['MOROFF'])
        self.assertEqual(result['roster'][0]['base'], 'SAWGERRERA')
        for row in result['roster']:
            self.assertIn('affiliation_rebelfighter', roster.UNITS[row['base']]['categories'])
        self.assertEqual(first(decode(result['request']), 7), 11)
        self.assertEqual(first(decode(result['squad']), 4), 62)
        self.assertEqual(result['status']['closesAt'], result['closesAt'])
        self.assertEqual(result['status']['dayIndex'], result['dayIndex'])

    def test_limits_follow_native_tiers_not_global_fifteen(self):
        source = initial()
        for tier, maximum in ((1, 15), (2, 10), (3, 5), (7, 5)):
            source[84] = [field(1, ERA) + field(2, field(1, field(1, 'ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON') + field(2, tier - 1) + field(6, 1024)))]
            info = roster.status(source, NOW)
            self.assertEqual((info['tier'], info['maxAttempts'], info['bestScore']), (tier, maximum, 1024))

    def test_full_native_boss_status_key_preserves_current_score_and_index(self):
        source = initial()
        previous = field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, 2) + field(6, 6000)
        current = field(1, 'ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON') + field(2, 1) + field(6, 3027)
        source[84] = [field(1, ERA) + field(2, field(1, previous) + field(1, current))]
        info = roster.status(source, NOW)
        self.assertEqual((info['nativeTierIndex'], info['tier'], info['bestScore']), (1, 2, 3027))
        self.assertTrue(info['bossStatusKnown'])
        self.assertEqual(info['bossStatusId'], 'ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON')

    def test_observed_terentatek_key_retains_partial_score_after_other_bosses(self):
        era = roster.ERAS[ERA]
        window = next(row for row in era['schedule'] if row['eraDayIndex'] == 28)
        now = int(window['startTime']) // 1000 + 60
        source = initial()
        rows = [field(1, 'ERA:COLISEUM:NORMAL_DIFF:' + node) + field(2, 0) + field(6, score)
                for node, score in (('KRAYTDRAGON', 100), ('PIRATEATST', 200), ('DRYAX', 300),
                                    ('TERENTATEK', 3027))]
        source[84] = [field(1, ERA) + field(2, b''.join(field(1, row) for row in rows))]
        info = roster.status(source, now)
        self.assertEqual((info['boss'], info['nativeTierIndex'], info['tier'], info['bestScore']),
                         ('TERENTATEK', 0, 1, 3027))
        self.assertTrue(info['bossStatusKnown'])
        self.assertEqual(info['bossStatusId'], 'ERA:COLISEUM:NORMAL_DIFF:TERENTATEK')

    def test_absent_current_record_is_explicitly_unknown_not_an_observed_zero(self):
        source = initial()
        source[84] = [field(1, ERA) + field(2, field(1,
            field(1, 'ERA:COLISEUM:NORMAL_DIFF:DRYAX') + field(2, 1) + field(6, 9000)))]
        info = roster.status(source, NOW)
        self.assertEqual((info['nativeTierIndex'], info['tier'], info['bestScore']), (0, 1, 0))
        self.assertFalse(info['bossStatusKnown'])
        self.assertIsNotNone(roster.plan(source, NOW))

    def test_bare_or_foreign_status_key_cannot_silently_become_zero(self):
        for identity in ('KRAYTDRAGON', 'ERA:OTHER:NORMAL_DIFF:KRAYTDRAGON',
                         'ERA:COLISEUM:4:KRAYTDRAGON', 'ERA:COLISEUM:NORMAL_DIFF:UNKNOWN'):
            with self.subTest(identity=identity):
                source = initial()
                source[84] = [field(1, ERA) + field(2, field(1,
                    field(1, identity) + field(2, 1) + field(6, 3027)))]
                info = roster.status(source, NOW)
                self.assertIsNone(info['bestScore'])
                self.assertFalse(info['bossStatusKnown'])
                self.assertIsNone(roster.plan(source, NOW))

    def test_all_aliases_usage_and_expiry_and_paid_resets(self):
        source = initial()
        mission = roster.plan(source, NOW)['mission']
        aliases = (mission['cap'], 'PVE:ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON',
                   'PVE:ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON:DIFF01')
        for alias in aliases:
            source[33] = [cap(alias, 14, purchases=1)]
            usage = roster.attempts(source, mission, NOW)
            self.assertEqual((usage['remaining'], usage['used'], usage['maximum']), (1, 14, 15))
            source[33] = [cap(alias, 15, purchases=2)]
            self.assertEqual(roster.attempts(source, mission, NOW)['remaining'], 0)
            self.assertIsNone(roster.plan(source, NOW))
            source[33] = [cap(alias, 15, expires=1, expiry=NOW)]
            self.assertEqual(roster.attempts(source, mission, NOW)['remaining'], 15)
            source[33] = [cap(alias, 15, expires=1, expiry=(NOW+1)*1000)]
            self.assertEqual(roster.attempts(source, mission, NOW)['remaining'], 0)

    def test_conflicting_or_duplicate_native_counters_block(self):
        source = initial()
        mission = roster.plan(source, NOW)['mission']
        source[33] = [cap(mission['cap'], 1), cap('PVE:ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON:DIFF01', 2)]
        self.assertIn('disagree', roster.status(source, NOW)['reason'])
        self.assertIsNone(roster.plan(source, NOW))
        source[33] = [cap(mission['cap'], 1)+field(2, 2)]
        self.assertIn('ambiguous', roster.status(source, NOW)['reason'])

    def test_cooldown_or_review_window_blocks(self):
        source = initial()
        plan = roster.plan(source, NOW)
        source[31] = [field(1, 'PVE:ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON') + field(2, NOW+60)]
        self.assertIn('cooldown', roster.status(source, NOW)['reason'])
        self.assertIsNone(roster.plan(source, NOW))
        self.assertIsNone(roster.plan(initial(), plan['closesAt']))
        self.assertIsNone(roster.plan(initial(), 1))

    def test_saved_valid_squad_is_preserved_then_rebuilt_without_extra_fields(self):
        source = initial()
        plan = roster.plan(source, NOW)
        # Swap members while keeping the valid saved leader.
        rows = list(plan['roster'])
        rows[1], rows[2] = rows[2], rows[1]
        saved = b''.join(field(1, field(1, row['id']) + field(2, row['definition']) + field(3, i))
                         for i, row in enumerate(rows)) + field(4, 62)
        source[5] = [source[5][0] + field(2, saved)]
        after = roster.plan(source, NOW)
        self.assertEqual([row['id'] for row in after['roster']], [row['id'] for row in rows])
        self.assertEqual(first(decode(decode(after['squad'])[1][0]), 12), 2)

    def test_invalid_saved_squad_falls_back_to_current_released_roster(self):
        source = initial()
        saved = b''.join(field(1, field(1, 'removed') + field(2, 'REMOVED:LOANED') + field(3, i))
                         for i in range(5)) + field(4, 62)
        source[5] = [source[5][0] + field(2, saved)]
        result = roster.plan(source, NOW)
        self.assertIsNotNone(result)
        self.assertNotIn('REMOVED', [row['base'] for row in result['roster']])

    def test_no_owned_unit_or_expired_loans_cannot_bypass_mission_rules(self):
        source = initial()
        source[5] = [b'']
        self.assertIsNone(roster.plan(source, NOW))
        self.assertEqual(roster.status(source, NOW)['boss'], 'KRAYTDRAGON')
        era = copy.deepcopy(roster.ERAS[ERA])
        for loan in era['loaned']:
            loan['expireTime'] = str(NOW*1000)
        with patch.dict(roster.ERAS, {ERA: era}):
            self.assertIsNone(roster.plan(initial(), NOW))

    def test_unreleased_or_duplicate_owned_unit_is_excluded_or_blocked(self):
        source = initial()
        source[5] = [field(1, owned('GENERALMERRICK'))]
        self.assertIsNone(roster.plan(source, NOW))
        source[5] = [field(1, owned()) + field(1, owned(identity='another'))]
        self.assertIsNone(roster.plan(source, NOW))

    def test_cost_and_duplicate_boss_states_block_and_today_is_independent(self):
        source = initial()
        plan = roster.plan(source, NOW)
        mission = dict(plan['mission'], cost=[{'quantity': 1}])
        key = ':'.join(str(mission[k]) for k in ('campaign', 'map', 'node', 'difficulty', 'mission'))
        with patch.dict(roster.MISSIONS, {key: mission}):
            self.assertIsNone(roster.plan(source, NOW))
        source[86] = [1]
        self.assertTrue(roster.status(source, NOW)['participatedToday'])
        self.assertEqual(roster.status(source, NOW)['bestScore'], 0)
        boss = field(1, 'ERA:COLISEUM:NORMAL_DIFF:KRAYTDRAGON')+field(2, 1)
        source[84] = [field(1, ERA)+field(2, field(1, boss)+field(1, boss))]
        self.assertIsNone(roster.plan(source, NOW))

    def test_invalid_native_participation_cannot_become_true(self):
        for values in ([2], [0, 1], [b'1']):
            source = initial()
            source[86] = values
            self.assertIsNone(roster.plan(source, NOW))
            self.assertIsNone(roster.status(source, NOW)['participatedToday'])


if __name__ == '__main__':
    unittest.main()
