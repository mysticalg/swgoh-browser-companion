"""Seven fresh actors from native boss fixtures and synthetic held Era state."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from test_coliseum_upgrades import setUpModule
from test_coliseum_era_inputs import fixture as account_fixture, NOW, ID, DEF
import coliseum_configuration as configuration
import coliseum_runtime_inputs as inputs
import journey_combat as combat
import journey_state
from journey_rng import BattleRandomStreams
from protocol import decode,field,first


MISSION = dict(campaign='ERA', map='COLISEUM', difficulty=4, node='DRYAX', mission='DIFF01')
CONSTANTS = configuration.NativeConstants(configuration.DATA_VERSION,
    'TARGET_RANDOM_WEIGHTED_SWITCH', 'default_pve', False)
EPSILON = 2 ** -149
SEED = 18446744072842868301


def integer(tag, value):
    return field(tag, value if value >= 0 else value + (1 << 64))


def stats(rows):
    result = b''
    for row in rows:
        entry = field(3, row['id'])
        for key, tag in (('legacyDecimal', 5), ('unscaled', 6), ('scalar', 8)):
            if row.get(key) is not None:
                entry += integer(tag, row[key])
        result += field(19, entry)
    return result


def definition(row):
    result = b''
    for key, tag in (('id', 1), ('prefab', 2), ('base', 26), ('combatType', 19),
                     ('forceAlignment', 13), ('unitClass', 70), ('squadPositionPriority', 79),
                     ('actionCountMin', 17), ('actionCountMax', 18), ('rarity', 11),
                     ('primaryStat', 65), ('progression', 33)):
        value = row[key]
        result += integer(tag, value) if type(value) is int else field(tag, value)
    for category in row['categories']:
        result += field(34, category)
    result += field(50, stats(row['baseStats']))
    for tier in row['tierStats']:
        result += field(52, field(1, tier['tier']) + field(3, stats(tier['stats'])))
    for ref in row['skillReferences']:
        result += field(42, field(1, ref['id']) + field(3, ref['requiredTier'])
                        + field(4, ref['requiredRarity']) + field(5, ref['requiredRelicTier']))
    for ref in row['abilityReferences']:
        value = field(1, ref['id'])
        for key, tag in (('requiredTier', 2), ('requiredRarity', 3), ('requiredSkillTier', 4), ('requiredRelicTier', 5)):
            value += integer(tag, ref[key])
        value += field(11, ref['unlockRecipeId']) + field(12, ref['inheritMappingId'])
        result += field(dict(basic=59, leader=60, special=61, unique=62)[ref['kind']], value)
    return result


def native_battle(extra=b'',source=None):
    # Re-encode only the sanitized captured enemy definitions/cells. This is
    # fixture wire data, not a complete battle trace or live response claim.
    source = source or json.loads((Path(__file__).parent / 'fixtures/coliseum-dryax-tier1.json').read_text(encoding='utf8'))
    encounter = source['enemyEncounters'][0]
    squad = b''
    for cell in encounter['cells']:
        controls = cell['statControls']
        supplied = field(7, stats(cell['battleStats'])) + field(8, cell['level']) + field(9, cell['gear'])
        supplied += field(15, controls['relicTier']) + field(23, controls['eraLevel'])
        encoded = field(1, cell['id']) + field(2, cell['definition']) + field(3, cell['slot'])
        encoded += field(6, supplied) + field(11, int(cell['deathRequiredForEncounter'])) + field(12, cell['role'])
        squad += field(1, encoded)
    squad += field(3, encounter['targeting']['tactic'])
    squad += field(4, encounter['targeting']['squadType']) + field(5, encounter['targeting']['weightSet'])
    result = field(1, SEED) + field(9, 7) + field(10, 0) + field(4, field(1, squad) + field(3, encounter['id']))
    result += b''.join(field(11, definition(row)) for row in source['definitions'])
    return result + extra


def held_inputs(*, empty_grants=False):
    data = combat.catalogue()
    raw = field(1, ID) + field(2, DEF) + field(8, 3) + field(9, 1) + field(19, 1)
    raw += b''.join(field(16, field(1, ref['id']) + field(2, 0)) for ref in data['unit'][DEF]['skillReferences'])
    initial = account_fixture(level=12, raw=raw)
    initial[84][0] += field(5, 18)
    cells = []
    party = ('PAO', 'K2SO', 'BAZEMALBUS', 'CHIRRUTIMWE') if empty_grants else ('SAWGERRERA', 'BAZEMALBUS', 'CHIRRUTIMWE', 'CASSIANANDOR')
    for slot, base in enumerate(party, 1 if empty_grants else 0):
        cells.append(field(1, base + ':LOANED') + field(2, base + ':LOANED') + field(3, slot) + field(12, 2 if slot == 0 else 1))
    cells.append(field(1, ID) + field(2, DEF) + field(3, 0 if empty_grants else 4) + field(12, 2 if empty_grants else 1))
    squad = b''.join(field(1, cell) for cell in reversed(cells)) + field(4, 62)
    return initial, squad


def construct(**options):
    initial, squad = held_inputs()
    return inputs.build(native_battle(), squad, initial, NOW, MISSION, **options)


class RuntimeInputs(unittest.TestCase):
    def test_all_seven_actors_keep_actual_definition_metadata_and_slot_creation_order(self):
        report = construct(constants=CONSTANTS, blackboard_epsilon=EPSILON)
        self.assertTrue(report['initialized'], report['blockers'])
        runtime = report['runtime']
        self.assertEqual(list(runtime.units)[:5], ['SAWGERRERA:LOANED', 'BAZEMALBUS:LOANED',
            'CHIRRUTIMWE:LOANED', 'CASSIANANDOR:LOANED', ID])
        self.assertEqual(len(runtime.units), 7)
        self.assertIn('loaned_unit', runtime.units['SAWGERRERA:LOANED'].categories)
        self.assertNotIn('loaned_unit', runtime.units[ID].categories)
        self.assertEqual(runtime.units[ID].native_era_level, 12)
        self.assertEqual(runtime.units['SAWGERRERA:LOANED'].native_era_level, 18)
        self.assertEqual(runtime.native_input_units[ID]['prefab'], 'unit.char_moroff_pre')
        self.assertEqual(runtime.native_input_units['SAWGERRERA:LOANED']['prefab'], 'unit.char_sawgerrera_pre')
        self.assertTrue(all(type(row['prefab']) is str and row['prefab']
                            for row in runtime.native_input_units.values()))
        self.assertTrue(all(unit.native_era_level == 10 for unit in runtime.units.values() if unit.side == 'opponent'))
        self.assertTrue(all(unit.native_relic_tier == 0 and unit.summoned is False and unit.transformed is False for unit in runtime.units.values()))
        self.assertEqual([unit.cell_index for unit in runtime.units.values() if unit.side == 'player'], list(range(5)))
        self.assertTrue(all(type(unit.cell_index) is int and unit.cell_index == runtime.native_input_units[identity]['slot']
                            for identity, unit in runtime.units.items()))
        copied = deepcopy(runtime.units)
        self.assertEqual({identity: unit.cell_index for identity, unit in copied.items()},
                         {identity: unit.cell_index for identity, unit in runtime.units.items()})

    def test_fresh_ability_contexts_have_exact_ranks_and_no_executed_actions(self):
        report = construct()
        self.assertTrue(report['initialized'], report['blockers'])
        runtime = report['runtime']
        # Type11's override uses mission grants, ignoring ordinary definition
        # grants such as the one on Saw's leader definition.
        self.assertTrue(report['components']['emptyGrantCollector'])
        self.assertTrue(report['components']['contextOrder'])
        for unit in runtime.units.values():
            self.assertTrue(all(row['freshContext'] and row['unlockVerified'] for row in unit.abilities.values()))
            self.assertTrue(all(row['hasBeenGranted'] is True for row in unit.abilities.values()))
            self.assertTrue(all(counter == 0 for counter in unit.cooldowns.values()))
            self.assertTrue(all(row['tier'] in (-1, 0) for row in unit.abilities.values()))
            self.assertFalse(unit.effects)
        self.assertEqual(runtime.trace, [])
        self.assertFalse(runtime.opening_applied)
        self.assertIsNone(runtime.turn_machine)
        self.assertEqual(report['abilitiesExecuted'], 0)
        self.assertFalse(report['combatReady'])
        self.assertFalse(runtime.full_encounter_ready)

    def test_coliseum_collector_ignores_ordinary_leader_definition_grants(self):
        data = combat.catalogue()
        self.assertEqual(data['effect']['leaderability_sawgerrera_grantedability_initial']['type'], 19)
        report = construct()
        self.assertTrue(report['components']['emptyGrantCollector'])
        self.assertTrue(all(row['hasBeenGranted'] is True for row in report['runtime'].units['SAWGERRERA:LOANED'].abilities.values()))

    def test_proven_empty_party_retains_actual_order_and_granted_flags(self):
        initial, squad = held_inputs(empty_grants=True)
        report = inputs.build(native_battle(), squad, initial, NOW, MISSION)
        self.assertTrue(report['initialized'], report['blockers'])
        self.assertTrue(report['components']['emptyGrantCollector'])
        self.assertTrue(report['components']['contextOrder'])
        self.assertEqual(list(report['runtime'].units)[:5], [ID, 'PAO:LOANED', 'K2SO:LOANED', 'BAZEMALBUS:LOANED', 'CHIRRUTIMWE:LOANED'])
        for unit in report['runtime'].units.values():
            self.assertTrue(all(row['hasBeenGranted'] is True for row in unit.abilities.values()))

    def test_unsigned_protocol_seed_constructs_five_independent_native_streams_without_draws(self):
        report = construct()
        self.assertTrue(report['initialized'], report['blockers'])
        runtime = report['runtime']
        reference = BattleRandomStreams.fresh(configuration.DATA_VERSION, SEED)
        self.assertEqual(runtime.native_battle_seed, -866683315)
        self.assertEqual(first(decode(runtime.native_original_battle_data), 1), SEED)
        self.assertEqual(runtime.native_rng.seed, reference.battle.seed)
        streams = vars(runtime.native_random_streams)
        self.assertEqual(len({id(stream) for stream in streams.values()}), 5)
        self.assertTrue(all(stream.calls == 0 for stream in streams.values()))
        self.assertTrue(all(stream.seed == reference.battle.seed for stream in streams.values()))

    def test_type11_configuration_and_layout_only_bind_explicit_resolved_constants(self):
        missing = construct()
        self.assertTrue(missing['initialized'], missing['blockers'])
        self.assertIsNone(missing['runtime'].native_targeting)
        self.assertTrue(any('resolved Coliseum' in reason for reason in missing['blockers']))
        present = construct(constants=CONSTANTS)
        self.assertTrue(present['components']['configuration'])
        self.assertEqual(len(present['runtime'].native_targeting.members['player']), 5)
        self.assertEqual(len(present['runtime'].native_targeting.members['opponent']), 2)
        self.assertEqual(present['runtime'].native_coliseum_configuration.battle_type, 11)
        self.assertEqual(present['runtime'].native_input_mission, MISSION)

    def test_fresh_unscathed_and_unit_do_maxima_cover_all_real_controllers(self):
        runtime = construct()['runtime']
        self.assertEqual(set(runtime.native_unit_do_stats), set(runtime.units))
        self.assertTrue(all(latch.value for latch in runtime.native_unscathed_latches.values()))
        self.assertEqual(runtime.native_initial_reinforcements, dict(player=(), opponent=()))
        self.assertEqual(runtime.native_reinforcement_input_encounter, '1')
        self.assertTrue(all(unit.health == unit.stat(1) and unit.protection == unit.stat(28) for unit in runtime.units.values()))
        self.assertEqual(runtime.native_input_battle_type, 11)

    def test_score_binding_requires_original_bytes_and_explicit_mathf_epsilon(self):
        report = construct(blackboard_epsilon=EPSILON)
        self.assertTrue(report['components']['scoreBound'])
        self.assertIsNone(report['runtime'].native_coliseum_score.points)
        self.assertEqual(report['runtime'].native_squad_blackboards.values, dict(player={}, opponent={}))
        initial, squad = held_inputs()
        state = journey_state.adapt(native_battle(), squad, battle_type=11)
        report = inputs.from_native_inputs(state, initial, squad, NOW, MISSION, blackboard_epsilon=EPSILON)
        self.assertTrue(report['initialized'], report['blockers'])
        self.assertIsNone(report['runtime'].native_coliseum_score)
        self.assertFalse(report['components']['scoreBound'])
        self.assertTrue(any('Original bound BattleData' in reason for reason in report['blockers']))
        self.assertIsNone(construct()['runtime'].native_squad_blackboards)

    def test_bound_state_cannot_change_seed_or_requested_squad(self):
        initial, squad = held_inputs()
        raw = native_battle()
        state = journey_state.adapt(raw, squad, battle_type=11)
        state['seed'] = 42
        report = inputs.from_native_inputs(state, initial, squad, NOW, MISSION, battle_data=raw)
        self.assertFalse(report['initialized'])
        self.assertTrue(any('bound original BattleData' in reason for reason in report['blockers']))
        state = journey_state.adapt(raw, squad, battle_type=11)
        state['playerCells'][0]['role'] = 2
        self.assertFalse(inputs.from_native_inputs(state, initial, squad, NOW, MISSION)['initialized'])

    def test_resume_wrong_version_and_missing_era_do_not_construct_partial_actors(self):
        initial, squad = held_inputs()
        for scenario in ('resume', 'version', 'era', 'enemy-scaling'):
            with self.subTest(scenario=scenario):
                state = journey_state.adapt(native_battle(), squad, battle_type=11)
                owned = deepcopy(initial)
                options = {}
                if scenario == 'resume':state['encounters'][0]['unitStates'] = [dict(id='enemy-0')]
                elif scenario == 'version':options['data'] = dict(combat.catalogue(), version='unknown')
                elif scenario == 'era':owned.pop(84)
                else:state['encounters'][0]['cells'][0]['statControls']['multiplier'] = 2
                report = inputs.from_native_inputs(state, owned, squad, NOW, MISSION, **options)
                self.assertFalse(report['initialized'])
                self.assertIsNone(report['runtime'])

    def test_additional_grants_leave_special_availability_unknown(self):
        initial, squad = held_inputs(empty_grants=True)
        raw = native_battle(field(12, field(1, 'native-unresolved-addition')))
        report = inputs.build(raw, squad, initial, NOW, MISSION)
        self.assertTrue(report['initialized'], report['blockers'])
        self.assertFalse(report['components']['emptyGrantCollector'])
        self.assertFalse(report['components']['contextOrder'])
        specials = [row for unit in report['runtime'].units.values() for row in unit.abilities.values() if row['kind'] == 'special']
        self.assertTrue(specials)
        self.assertTrue(all(row['hasBeenGranted'] is None for row in specials))
        self.assertTrue(any('unknown grants/additional' in reason for reason in report['blockers']))

    def test_constructor_does_not_mutate_held_account_or_decoded_entry(self):
        initial, squad = held_inputs()
        raw = native_battle()
        state = journey_state.adapt(raw, squad, battle_type=11)
        before = deepcopy((initial, state))
        report = inputs.from_native_inputs(state, initial, squad, NOW, MISSION, battle_data=raw)
        self.assertTrue(report['initialized'], report['blockers'])
        self.assertEqual((initial, state), before)


if __name__ == '__main__':
    unittest.main()
