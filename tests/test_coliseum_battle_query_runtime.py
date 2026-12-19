"""Original battle-type queries at explicit native qualification checkpoints."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import unittest

import journey_combat as combat
from journey_rng import JavaRandom
from test_journey_combat import unit


class BattleQueryRuntime(unittest.TestCase):
    def fixture(self, mode=11):
        actors = [unit('moroff'), unit('ally'), unit('boss', 'opponent')]
        for index, actor in enumerate(actors):
            actor.squad_position_priority = index
        runtime = combat.CombatRuntime(actors)
        runtime.native_input_battle_type = mode
        runtime.configure_native_random_state(12345679)
        return runtime

    def checkpoint(self, runtime, identity, targets=('boss', 'moroff', 'ally')):
        # With no authored target rule, the original common qualifier keeps
        # the supplied native pool (subject to actual immunity/removal).
        qualified = runtime._native_qualify(identity, 'moroff', targets, None)
        self.assertEqual(qualified, list(targets))
        return runtime.replay_seeded_effect_checkpoint(identity, 'moroff', qualified_targets=qualified)[-1]

    def test_actual_moroff_tw_query_is_false_for_verified_coliseum_context(self):
        runtime = self.fixture()
        self.assertEqual(self.checkpoint(runtime, 'query_battle_type_territorywar'),
                         {'moroff': 0, 'ally': 0, 'boss': 0})
        self.assertFalse(runtime.full_encounter_ready)
        self.assertFalse(runtime.native_draw_order_verified)

    def test_original_coliseum_query_returns_one_for_each_actual_qualified_target(self):
        runtime = self.fixture()
        expected = JavaRandom(0); expected.seed = runtime.native_rng.seed
        for _ in runtime.units:
            expected.next_int(100)
        self.assertEqual(self.checkpoint(runtime, 'query_battle_type_coliseum'),
                         {'moroff': 1, 'ally': 1, 'boss': 1})
        self.assertEqual(runtime.native_rng.seed, expected.seed)
        rolls = [row['target'] for row in runtime.trace if row.get('kind') == 'chanceRoll']
        self.assertEqual(rolls, ['boss', 'moroff', 'ally'])
        sort = next(row for row in runtime.trace if row.get('action') == 'native effect targets sorted')
        self.assertEqual(sort['applicationOrder'], ['moroff', 'ally', 'boss'])

    def test_chance_failed_targets_return_zero_and_still_consume_each_draw(self):
        runtime = self.fixture()
        identity = 'query_battle_type_coliseum'
        definition = dict(runtime.data['effect'][identity], chance=0)
        runtime.data = dict(runtime.data, effect=dict(runtime.data['effect'], **{identity: definition}))
        expected = JavaRandom(0); expected.seed = runtime.native_rng.seed
        for _ in runtime.units:
            expected.next_int(100)
        self.assertEqual(self.checkpoint(runtime, identity), {'moroff': 0, 'ally': 0, 'boss': 0})
        self.assertEqual(runtime.native_rng.seed, expected.seed)

    def test_unknown_battle_type_rolls_back_chance_draws_and_runtime_state(self):
        for mode in (None, True, 8, 255):
            with self.subTest(mode=mode):
                runtime = self.fixture(mode)
                before = deepcopy((runtime.units, runtime.trace, runtime.native_rng.seed, runtime.criteria))
                with self.assertRaises(combat.UnsupportedCombat):
                    self.checkpoint(runtime, 'query_battle_type_coliseum')
                self.assertEqual((runtime.units, runtime.trace, runtime.native_rng.seed, runtime.criteria), before)

    def test_missing_gac_squad_profile_rolls_back_until_actual_maximum_is_bound(self):
        runtime = self.fixture(9)
        before = deepcopy((runtime.units, runtime.trace, runtime.native_rng.seed, runtime.criteria))
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'GetMaxDeployedBattleSquadSize'):
            self.checkpoint(runtime, 'query_battle_type_grandarena_3v3')
        self.assertEqual((runtime.units, runtime.trace, runtime.native_rng.seed, runtime.criteria), before)
        runtime.configure_native_battle_type_query(max_deployed_squad_size=3)
        self.assertEqual(self.checkpoint(runtime, 'query_battle_type_grandarena_3v3'),
                         {'moroff': 1, 'ally': 1, 'boss': 1})
        self.assertEqual(self.checkpoint(runtime, 'query_battle_type_exclude_grandarena_3v3_CS'),
                         {'moroff': 1, 'ally': 1, 'boss': 1})

    def test_gc_return_state_comparison_is_unknown_until_explicitly_bound(self):
        runtime = self.fixture(1)
        self.assertEqual(runtime.native_battle_type_query_profile, {})
        before = deepcopy((runtime.units, runtime.trace, runtime.native_rng.seed, runtime.criteria))
        with self.assertRaisesRegex(combat.UnsupportedCombat, 'ReturnToStateType'):
            self.checkpoint(runtime, 'query_battle_type_galacticchallenge')
        self.assertEqual((runtime.units, runtime.trace, runtime.native_rng.seed, runtime.criteria), before)
        runtime.configure_native_battle_type_query(galactic_challenge_return_state_matches=False)
        self.assertEqual(self.checkpoint(runtime, 'query_battle_type_galacticchallenge'),
                         {'moroff': 0, 'ally': 0, 'boss': 0})
        runtime.configure_native_battle_type_query(galactic_challenge_return_state_matches=True,
                                                   max_deployed_squad_size=3)
        self.assertEqual(self.checkpoint(runtime, 'query_battle_type_galacticchallenge_3v3'),
                         {'moroff': 1, 'ally': 1, 'boss': 1})

    def test_invalid_auxiliary_configuration_does_not_replace_existing_profile(self):
        runtime = self.fixture()
        runtime.configure_native_battle_type_query(max_deployed_squad_size=3)
        before = deepcopy(runtime.native_battle_type_query_profile)
        for profile in (dict(max_deployed_squad_size=True), dict(galactic_challenge_return_state_matches=0),
                        dict(event_id=1)):
            with self.subTest(profile=profile), self.assertRaises(combat.UnsupportedCombat):
                runtime.configure_native_battle_type_query(**profile)
            self.assertEqual(runtime.native_battle_type_query_profile, before)

    def test_all_original_queries_pass_runtime_admission_without_unsupported_tag_inversion(self):
        for identity, definition in combat.catalogue()['effect'].items():
            if definition['type'] == 32:
                with self.subTest(effect=identity):
                    combat.validate_effect(combat.catalogue()['effect'], identity)


if __name__ == '__main__':
    unittest.main()
