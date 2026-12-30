"""Starting queries for the exact captured fresh Coliseum enemy sets.

Factory10771E8 copies UnitBattleStatDO.EraLevel(+28) and10774A2 sets
UnitDO.CurrentEraLevel(+D4). ApplyUnitBattleStat1071759 replaces stats.
The NPC caller1078435..1078465 passes no EraLevelDefinition, so the
captured Era level remains metadata and never adds owned Era progression.
Coliseum ApplyTargetedStatModifications0BBB6A0 is a return-only method.
These are initial queries. Boss abilities and live combat remain separate.
"""
from decimal import Decimal

import journey_native_stats
import journey_state
import journey_stats


ENCOUNTERS = {
    'DRYAX': frozenset(('PVE_DRYAX:COLISEUM_A_NORMAL_T1_T4',
                        'PVE_DRYAX:COLISEUM_B_NORMAL_T1_T4')),
    # Captured native tier1 packet, sanitized enemy-only fixture:
    # tests/fixtures/coliseum-terentatek-tier1.json. The server supplies the
    # replacement stat rows; no definition base stat or Era level is guessed.
    'TERENTATEK': frozenset(('PVE_TERENTATEK:COLISEUM_NORMAL',)),
    # Exact native Campaign4001 displayable enemy ID for Pirate DIFF01..11.
    # Actual returned definitions/stats must still satisfy every guard below.
    'PIRATEATST': frozenset(('PVE_PIRATEATST:COLISEUM_NORMAL',)),
}
DRYAX_TIER5 = frozenset(('PVE_DRYAX:COLISEUM_A_NORMAL_T5_T8',
                         'PVE_DRYAX:COLISEUM_B_NORMAL_T5_T8'))
DEFINITIONS = frozenset().union(*ENCOUNTERS.values(),DRYAX_TIER5)


def encounter_sets(node):
    expected=ENCOUNTERS.get(node)
    return (expected,DRYAX_TIER5) if node=='DRYAX' else (expected,) if expected is not None else ()
_CONTROLS = frozenset(('multiplier', 'multiplierStats', 'table', 'skipOverwrite',
                      'eraLevel', 'statGroups', 'equipment', 'mods', 'relicTier'))


class UnsupportedEnemyInput(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise UnsupportedEnemyInput(reason)


def _integer(value, minimum, maximum, reason):
    _require(type(value) is int and minimum <= value <= maximum, reason)
    return value


def matches_runtime(runtime, node):
    """Check the exact source-bound boss membership, never a name prefix."""
    try:
        expected = encounter_sets(node)
        if not expected:return False
        members = runtime.native_targeting.members
        players, opponents = members['player'], members['opponent']
        units, inputs = runtime.units, runtime.native_input_units
        if (type(players) is not list or type(opponents) is not list
                or len(set(players)) != len(players) or len(set(opponents)) != len(opponents)
                or set(players) & set(opponents)
                or set(units) != set(players) | set(opponents) or set(inputs) != set(units)
                or not any(len(opponents)==len(group) and {inputs[key]['definition'] for key in opponents}==group for group in expected)):return False
        for side in ('player', 'opponent'):
            for key in members[side]:
                unit, metadata = units[key], inputs[key]
                if (unit.id != key or unit.side != side or metadata['side'] != side
                        or metadata['role'] != unit.squad_role
                        or metadata['unitClass'] != unit.unit_class
                        or metadata['combatType'] != unit.combat_type):return False
        return True
    except (AttributeError, KeyError, TypeError):return False


def project(cell, definition):
    """Resolve the exact fresh NPC replacement path without dropping EraLevel."""
    _require(isinstance(cell, dict) and isinstance(definition, dict),
             'Native captured Coliseum cell and definition are required')
    identity = cell.get('definition')
    _require(identity in DEFINITIONS and definition.get('id') == identity,
             'The captured enemy definition must match its cell')
    if identity in DRYAX_TIER5:
        import coliseum_data_qualification as qualification
        proof=qualification._load('coliseum-dryax-tier5-qualification.json.gz')
        _require(qualification._digest(definition)==proof['enemyDefinitions'][identity],
                 'The native tier-5 enemy definition differs from its captured source')
    _require(definition.get('combatType') == 1 and definition.get('unitClass') == 6
             and definition.get('rarity') == 8 and definition.get('primaryStat') in (2, 3, 4),
             'This projection requires the captured no-star ordinary character definition')
    _require(definition.get('progression') in journey_stats.DATA['emptyAdditiveProgressions'],
             'NPC progression is not a verified empty additive table')
    _require(not cell.get('inheritedSource') and cell.get('state') is None,
             'Inherited or resumed NPC inputs are not implemented')
    controls = cell.get('statControls')
    _require(isinstance(controls, dict) and controls.keys() == _CONTROLS,
             'The complete captured NPC stat controls are required')
    _require(controls['skipOverwrite'] is False and controls['statGroups'] is False
             and controls['equipment'] is False and controls['mods'] is False,
             'NPC overwrite, Overcharge, equipment or mod controls are unsupported')
    _require(controls['multiplier'] in (None, 0) and controls['multiplierStats'] == []
             and controls['table'] == '' and controls['relicTier'] == 1,
             'NPC scaling or relic overrides are unsupported')
    era_level = _integer(controls['eraLevel'], 0, 0x7fffffff, 'NPC Era level is invalid')
    level = _integer(cell.get('level'), 1, 85, 'NPC character level is invalid')
    tier = _integer(cell.get('gear'), 1, 20, 'NPC gear tier is invalid')
    values = {}
    rows = cell.get('battleStats')
    _require(isinstance(rows, list) and bool(rows), 'NPC replacement stats are absent')
    for row in rows:
        _require(isinstance(row, dict), 'NPC replacement stat row is invalid')
        key = _integer(row.get('id'), 1, 62, 'NPC stat ID is invalid')
        _require(key not in values, 'NPC replacement stats repeat a stat ID')
        value, error = journey_state.normalized_stat(row)
        _require(error is None, error or 'NPC stat encoding is unsupported')
        values[key] = Decimal(value)
    _require(1 in values and 5 in values, 'NPC replacement health and speed are required')
    _require(not any(values.get(key, 0) for key in (55, 56, 57, 61)),
             'NPC percent or mastery interactions are not admitted')
    _require(values[1] > 0 and values[5] > 0 and values.get(28, 0) >= 0,
             'NPC replacement survival stats are invalid')
    # ApplyUnitBattleStat replaces the initial definition. It supplies no
    # equipment or mods, and the retained progression contributes zero.
    virtual = dict(journey_stats.DATA, unitData={identity: dict(
        combatType=1, primaryStat=definition['primaryStat'],
        gearLvl={str(tier): dict(stats={str(key): int(value * journey_stats.SCALE)
                                     for key, value in values.items()})},
        growthModifiers={'8': {'2': 0, '3': 0, '4': 0}})})
    unit_input = dict(base=identity, level=level, rarity=8, gear=tier, relic=1,
                      equipment=[], mods=[])
    computed = journey_native_stats.character(unit_input, virtual)
    computed.update(stats=dict(computed['stats']), nativeStats=dict(computed['stats']),
                    source='Native NPC replacement stats with retained CurrentEraLevel',
                    partial=False, combatEffectsApplied=False)
    return dict(definition=identity, nativeKnown=True, nativeEraLevel=era_level,
                nativeRelicTier=0, unitInput=unit_input, computed=computed,
                initialState=journey_stats.initialize(computed))


def resolve(state):
    """Resolve one exact captured fresh boss set, retaining each failure."""
    report = dict(nativeKnown=False, units=[], blockers=[], combatReady=False)
    try:
        _require(isinstance(state, dict) and state.get('battleType') == 11,
                 'A native Coliseum encounter is required')
        encounters = state.get('encounters')
        _require(isinstance(encounters, list) and len(encounters) == 1
                 and encounters[0].get('id') == '1', 'The captured fresh Coliseum encounter is required')
        encounter = encounters[0]
        _require(not encounter.get('unitStates'), 'Resumed NPC states are not implemented')
        cells = encounter.get('cells')
        _require(isinstance(cells, list)
                 and any(len(cells) == len(expected) and {row.get('definition') for row in cells} == expected
                         for expected in (*ENCOUNTERS.values(),DRYAX_TIER5))
                 and len({row.get('id') for row in cells}) == len(cells)
                 and all(isinstance(row.get('id'), str) and row['id'] for row in cells),
                 'One complete exact captured boss enemy set is required')
        definitions = {}
        for definition in state.get('definitions', []):
            key = definition.get('id')
            _require(key not in definitions, 'Native enemy definitions repeat an identity')
            definitions[key] = definition
        for cell in cells:
            try:
                row = project(cell, definitions.get(cell['definition']))
                report['units'].append(dict(row, id=cell['id'], encounter='1'))
            except (ValueError, TypeError, KeyError, ArithmeticError) as failure:
                report['units'].append(dict(id=cell['id'], definition=cell['definition'],
                                            nativeKnown=False, reason=str(failure)))
                report['blockers'].append(f"{cell['definition']}: {failure}")
        report['nativeKnown'] = all(row['nativeKnown'] for row in report['units'])
    except (ValueError, TypeError, KeyError, ArithmeticError) as failure:
        report['blockers'].append(str(failure))
    return report
