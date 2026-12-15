"""Native mode-query graphs retain protocol/native and auxiliary distinctions."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import gzip
import json
from pathlib import Path
import unittest

import journey_battle_type_query as query

DATA = json.loads(gzip.decompress((Path(__file__).parents[1] / 'helper' / 'ability-catalogue.json.gz').read_bytes()))


class BattleTypeQuery(unittest.TestCase):
    def effect(self, identity):
        return DATA['effect'][identity]

    def run_query(self, identity, battle_type, **inputs):
        return query.query(self.effect(identity), battle_type, ['unit'], {'unit': False}, **inputs)['unit']

    def test_all_catalogue_queries_have_explicit_supported_shapes(self):
        definitions = [row for row in DATA['effect'].values() if row.get('type') == 32]
        self.assertEqual(len(definitions), 29)
        for row in definitions:
            with self.subTest(effect=row['id']):
                query.validate_effect(row)

    def test_current_coliseum_context_does_not_enter_tw_gac_or_event_branches(self):
        for row in DATA['effect'].values():
            if row.get('type') != 32:
                continue
            with self.subTest(effect=row['id']):
                actual = query.query(row, 11, ['Moroff'], {'Moroff': False})
                self.assertEqual(actual, {'Moroff': float(row['id'] == 'query_battle_type_coliseum')})

    def test_protocol_to_native_translation_is_explicit_for_arena_and_coliseum(self):
        self.assertEqual(query.native_name(11), 'COLISEUM_BATTLE')
        self.assertEqual(query.native_name(9), 'TERRITORY_TOURNAMENT_BATTLE')
        self.assertEqual(self.run_query('query_battle_type_arena', 2), 1)
        self.assertEqual(self.run_query('query_battle_type_arena', 1), 0)
        self.assertEqual(self.run_query('query_battle_type_territorywar', 7), 1)
        self.assertEqual(self.run_query('query_battle_type_territorybattle_both', 5), 1)
        self.assertEqual(self.run_query('query_battle_type_territorybattle_both', 6), 1)

    def test_gac_submode_queries_require_actual_combat_module_maximum(self):
        self.assertEqual(self.run_query('query_battle_type_grandarena', 9), 1)
        with self.assertRaises(query.UnsupportedBattleTypeQuery):
            self.run_query('query_battle_type_grandarena_3v3', 9)
        self.assertEqual(self.run_query('query_battle_type_grandarena_3v3', 9, max_deployed_squad_size=3), 1)
        self.assertEqual(self.run_query('query_battle_type_grandarena_5v5', 9, max_deployed_squad_size=3), 0)
        self.assertEqual(self.run_query('query_battle_type_grandarena_5v5', 9, max_deployed_squad_size=5), 1)

    def test_original_query_module_does_not_invert_exclude_tag_field(self):
        self.assertEqual(self.run_query('query_battle_type_exclude_grandarena_3v3_CS', 9, max_deployed_squad_size=3), 1)
        self.assertEqual(self.run_query('query_battle_type_exclude_grandarena_3v3_CS', 11), 0)

    def test_gc_requires_original_return_state_type_comparison_and_maximum(self):
        identity = 'query_battle_type_galacticchallenge'
        with self.assertRaises(query.UnsupportedBattleTypeQuery):
            self.run_query(identity, 1)
        self.assertEqual(self.run_query(identity, 1, galactic_challenge_return_state_matches=False), 0)
        with self.assertRaises(query.UnsupportedBattleTypeQuery):
            self.run_query(identity, 1, galactic_challenge_return_state_matches=True)
        profile = dict(galactic_challenge_return_state_matches=True, max_deployed_squad_size=3)
        self.assertEqual(self.run_query(identity, 1, **profile), 1)
        self.assertEqual(self.run_query(identity + '_3v3', 1, **profile), 1)
        self.assertEqual(self.run_query(identity + '_5v5', 1, **profile), 0)

    def test_event_query_uses_exact_event_identifier_only_in_native_pve(self):
        identity = 'query_battle_type_starkillerevent'
        with self.assertRaises(query.UnsupportedBattleTypeQuery):
            self.run_query(identity, 1)
        self.assertEqual(self.run_query(identity, 1, event_id='progressionevent_THE_FORCE_UNLEASHED'), 1)
        self.assertEqual(self.run_query(identity, 1, event_id='PROGRESSIONEVENT_THE_FORCE_UNLEASHED'), 0)
        self.assertEqual(self.run_query(identity, 1, event_id=''), 0)
        self.assertEqual(self.run_query(identity, 11), 0)

    def test_matching_tags_are_counted_per_target_with_zero_for_chance_failure(self):
        effect = deepcopy(self.effect('query_battle_type_galacticchallenge'))
        effect['effectedTag'].append(dict(tag='GALACTIC_CHALLENGE:3', exclude=False))
        profile = dict(galactic_challenge_return_state_matches=True, max_deployed_squad_size=3)
        self.assertEqual(query.query(effect, 1, ['one', 'two'], {'one': False, 'two': True}, **profile), {'one': 2, 'two': 0})
        self.assertEqual(query.query(effect, 1, ['one'], {'one'}), {'one': 0})
        self.assertEqual(query.query(effect, 1, [], set()), {})

    def test_unknown_mode_inputs_and_guessed_query_shapes_fail_explicitly(self):
        effect = self.effect('query_battle_type_coliseum')
        for mode in (None, True, 0, 8, 255, '11'):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                query.query(effect, mode, ['unit'], set())
        for changes in (dict(type=31), dict(param=['GUESS']), dict(applyType=2),
                        dict(contextMultiplierDecimal=1), dict(effectedTag=[dict(tag='coliseum_battle', exclude=False)])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                query.query(dict(effect, **changes), 11, ['unit'], set())
        for failures in (None, {}, {'unit': 1}, {'different': False}):
            with self.subTest(failures=failures), self.assertRaises(ValueError):
                query.query(effect, 11, ['unit'], failures)


if __name__ == '__main__':
    unittest.main()
