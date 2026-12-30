"""Construct fresh type11 runtime inputs without opening or playing a battle.

Era UnitDO and captured boss stat construction have separate source-backed
adapters. This binds their output to the existing CombatRuntime constructor.
Native AssignSquad slot order, context defaults and fresh RNG streams are
retained. Unknown additions/configuration remain explicit blockers.
"""
from copy import deepcopy
import math

import coliseum_battle_score as scores
import coliseum_configuration as configuration
import coliseum_data_qualification as qualification
import coliseum_enemy_inputs as enemies
import coliseum_era_inputs as era
import coliseum_loaned_inputs as loans
import journey_ability_grants as grants
import journey_ability_unlocks as unlocks
import journey_combat as combat
import journey_final_state as final_state
from journey_rng import BattleRandomStreams
import journey_state
import journey_stats
import journey_targeting as targeting
from journey_target_rules import force_alignment_from_protocol
from protocol import decode, first, text


class UnsupportedRuntimeInput(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise UnsupportedRuntimeInput(reason)


def _fresh(state, squad, mission, data, battle_data):
    _require(isinstance(state, dict) and state.get('battleType') == 11,
             'An actual Coliseum type11 input is required')
    _require(data.get('version') == journey_stats.DATA['version'] == configuration.DATA_VERSION,
             'Coliseum runtime data versions disagree')
    scores.preflight(mission, battle_data)
    known = qualification.playable_missions(mission.get('node')) if mission.get('node') in enemies.ENCOUNTERS else {}
    _require(mission.get('mission') in known,
             'Only a source-qualified captured boss mission constructor is supported')
    _require(type(state.get('encounterIndex')) is int and state['encounterIndex'] == 0,
             'Continued Coliseum encounter construction is not implemented')
    encounters = state.get('encounters')
    _require(isinstance(encounters, list) and len(encounters) == 1 and encounters[0].get('id') == '1',
             'Exactly one captured fresh boss encounter is required')
    opponent_cells = encounters[0].get('cells', [])
    expected_enemies = (enemies.DRYAX_TIER5 if mission['node']=='DRYAX' and mission['mission'] in {f'DIFF{tier:02d}' for tier in range(5,12)} else enemies.ENCOUNTERS[mission['node']])
    _require(len(opponent_cells) == len(expected_enemies)
             and {cell.get('definition') for cell in opponent_cells} == expected_enemies,
             'The actual enemy set differs from this source-qualified boss')
    cells = state.get('playerCells')
    _require(isinstance(cells, list) and len(cells) == 5,
             'The supported Coliseum constructor requires the actual five-unit squad')
    decoded_squad = journey_state.adapt(b'', squad, battle_type=11)['playerCells']
    _require(cells == decoded_squad, 'Retained player cells do not match the actual requested squad')
    all_cells = cells + encounters[0].get('cells', [])
    identities = [cell.get('id') for cell in all_cells]
    _require(len(set(identities)) == len(identities) and all(type(value) is str and value for value in identities),
             'Native player and enemy controller identities are ambiguous')
    _require(not encounters[0].get('unitStates') and all(cell.get('state') is None for cell in all_cells),
             'Resumed unit/cooldown/unscathed inputs are not implemented')
    _require(all(not cell.get('inheritedSource') and cell.get('role') in (1, 2, 3, 4) for cell in all_cells),
             'Inherited-source or reinforcement Coliseum construction is not implemented')
    _require(type(state.get('grantedAbilities')) is list,
             'Actual mission additional ability membership is required')
    if battle_data is not None:
        _require(isinstance(battle_data, bytes) and bool(battle_data), 'The original BattleData bytes are required')
        actual = journey_state.adapt(battle_data, squad, battle_type=11)
        keys = ('seed', 'targetingSeed', 'encounterIndex', 'battleType', 'definitions',
                'playerCells', 'playerSquadTargeting', 'encounters', 'grantedAbilities')
        _require(all(state.get(key) == actual[key] for key in keys),
                 'Retained runtime state does not match the bound original BattleData')
    return encounters[0]


def _empty_grants(mission, data):
    """The actual type11 module ignores ordinary unitGrantedAbilities.

    GetAbilitiesForUnit1855C10..1855EFC loops only GetMission1853810's
    CampaignNodeMissionDO.GrantedAbilities(+108). It never reads its fifth
    unitGrantedAbilities argument. Nonempty mission grants would run their
    CanBeTargeted1433A20/UnlockRequirement filters and need a new adapter.

    All168 pinned missions have explicit empty protocol field41. The sorted
    node/mission/grantedAbilities projection SHA256 is
    593695afbd15b1c20beb1f6b91b2e58e271535fb9e82cc37563b6f3a4acc2a87,
    from configuration.CAMPAIGN_SHA256. Unknown versions/missions stay guarded.
    """
    known = {(row[0], row[1]) for row in configuration.mission_projection(data['version'])}
    _require((mission['node'], mission['mission']) in known,
             'Actual type11 mission grant membership is unavailable')
    _require('grantedAbilities' not in mission or mission['grantedAbilities'] == [],
             'Retained mission grants differ from the verified Coliseum mission')
    return True


def _active(definition, row, role, purchased, data, empty_grants, blockers):
    unit, skills = row['unitInput'], row.get('skills', {})
    _require(type(skills) is dict, 'The actual UnitDO skill dictionary is required')
    mapped = {}
    for ref in definition['skillReferences']:
        skill = data['skill'].get(ref['id'])
        _require(skill is not None and isinstance(skill.get('abilityReference'), str),
                 'An exact skill-to-ability mapping is unavailable')
        mapped.setdefault(skill['abilityReference'], ref['id'])
    unlock_state = unlocks.UnitUnlockState(unit['gear'] - 1, unit['relic'] - 1,
        unlocks.rarity_from_protocol(definition['rarity']), skills, purchased)
    result = {}
    for ref in definition['abilityReferences']:
        identity, kind = ref['id'], ref['kind']
        _require(identity not in result and kind in ('basic', 'special', 'unique', 'leader'),
                 'Native ability context references are duplicate or unknown')
        ability = data['ability'].get(identity)
        _require(ability is not None, 'The exact active ability definition is unavailable')
        if not unlocks.is_unlocked(unlocks.AbilityReference.from_protocol(ref), unlock_state,
                                   mapped_skill_id=mapped.get(identity)):
            continue
        if kind == 'leader' and role not in (2, 4):
            continue
        native_tier = skills.get(mapped.get(identity), 0)
        _require(type(native_tier) is int and native_tier >= 0, 'Native context skill rank is invalid')
        tier = native_tier if ability.get('tier') else -1
        _require(0 <= tier < len(ability['tier']) if ability.get('tier') else tier == -1,
                 'Native context rank is outside its exact ability definition')
        granted = True if kind != 'special' or empty_grants else None
        result[identity] = dict(kind=kind, tier=tier, nativeSkillTier=native_tier,
            mappedSkill=mapped.get(identity), tierSource='explicit native skill' if mapped.get(identity) in skills else 'native AbilityContext default',
            cooldownCounter=0, hasBeenGranted=granted, freshContext=True, unlockVerified=True,
            nativeSummonProofTier=tier, inheritedSource=None)
        try:
            result[identity]['nativeSummonEffectAbsent'] = grants.native_summon_effect_absent(data, identity, tier)
        except grants.UnsupportedAbilityGrants as failure:
            result[identity]['nativeSummonEffectAbsent'] = None
            result[identity]['nativeSummonProofBlocker'] = str(failure)
            blockers.append('Native summon-context metadata unavailable: ' + str(failure))
        if kind in ('leader', 'unique'):
            blockers.append('Pending native ' + ('leader' if kind == 'leader' else 'opening unique') + ': ' + identity)
    return result


def from_native_inputs(state, initial, squad, now, mission, *, battle_data=None,
                       data=None, constants=None, blackboard_epsilon=None, era_overcharge_enabled=None):
    """Bind inputs only. A returned runtime has executed zero combat actions.

    Passing decoded state alone permits inspection, but cannot bind scoring.
    The original bytes must match that state before a ScoreAccumulator exists.
    Configuration and Mathf epsilon must be explicit resolved source inputs.
    Nonempty Overcharge groups also need the actual native enabled flag;
    owned group presence never selects that GameConstants branch.
    """
    report = dict(runtime=None, initialized=False, combatReady=False, abilitiesExecuted=0,
                  blockers=[], components={})
    blockers, components = report['blockers'], report['components']
    data = combat.catalogue() if data is None else data
    try:
        encounter = _fresh(state, squad, mission, data, battle_data)
        players = era.resolve(initial, squad, now, data=data, era_overcharge_enabled=era_overcharge_enabled)
        opponents = enemies.resolve(state)
        components.update(eraInputs=players['nativeKnown'], enemyInputs=opponents['nativeKnown'])
        _require(players['nativeKnown'], '; '.join(players['blockers']) or 'Native Era inputs are unavailable')
        _require(opponents['nativeKnown'], '; '.join(opponents['blockers']) or 'Native boss inputs are unavailable')
        definitions = dict(data['unit'])
        definitions.update(loans.catalogue()['units'])
        player_ids = {cell['definition'] for cell in state['playerCells']}
        _require(not any(definition['id'] in player_ids for definition in state['definitions']),
                 'Returned NPC definitions conflict with requested player definitions')
        definitions.update({definition['id']: definition for definition in state['definitions']})
        empty_grants = False
        try:
            empty_grants = _empty_grants(mission, data) and not state['grantedAbilities']
        except (ValueError, KeyError, TypeError) as failure:
            blockers.append('Native grant membership unavailable: ' + str(failure))
        components['emptyGrantCollector'] = empty_grants
        if not empty_grants:
            blockers.append('Nonempty or unknown grants/additional abilities require native object provenance')
        inventory = {text(decode(raw), 1): decode(raw) for raw in decode(first(initial, 5, b'')).get(1, [])}
        stats = {row['id']: row for row in players['units'] + opponents['units']}
        units, maxima, context_orders, input_units = [], {}, {}, {}
        sides = (('player', state['playerCells']), ('opponent', encounter['cells']))
        for side, cells in sides:
            for cell in cells:
                identity, definition = cell['id'], definitions[cell['definition']]
                row = stats[identity]
                if side == 'opponent':
                    row = dict(row, skills={skill['id']: skill['tier'] for skill in cell['skills']})
                    _require(len(row['skills']) == len(cell['skills']), 'Native enemy skills repeat an identity')
                raw = inventory.get(identity, {}) if side == 'player' and row.get('owned') else {}
                purchased = tuple(value.decode('utf8', 'strict') for value in raw.get(23, []))
                active = _active(definition, row, cell['role'], purchased, data, empty_grants, blockers)
                computed, pools = row['computed'], row['initialState']
                native_stats = computed.get('nativeStats')
                _require(isinstance(native_stats, dict) and set(native_stats) == set(map(str, range(1, 63))),
                         'All sixty-two exact native starting queries are required')
                native_pools = {}
                for key in ('currentHealth', 'currentProtection'):
                    value = pools[key]
                    _require(type(value) in (int, float) and math.isfinite(value) and value == int(value)
                             and 0 <= value < (1 << 31), 'An actual native integer starting pool is required')
                    native_pools[key] = int(value)
                _require(native_stats['1'] == pools['maxHealth'] and native_stats['28'] == pools['maxProtection'],
                         'Fresh UnitDO maxima disagree with starting pools')
                unit = combat.CombatUnit(identity, side, categories=set(definition['categories']),
                    alive=pools['alive'], deployed=True, stats=dict(native_stats),
                    health=native_pools['currentHealth'], protection=native_pools['currentProtection'],
                    level=row['unitInput']['level'], abilities=active, cooldowns={key: 0 for key in active},
                    squad_role=cell['role'], squad_position_priority=definition['squadPositionPriority'],
                    combat_type=definition['combatType'], unit_class=unlocks.unit_class_from_protocol(definition['unitClass']),
                    force_alignment=force_alignment_from_protocol(definition['forceAlignment']),
                    death_required_for_encounter=cell['deathRequiredForEncounter'],
                    action_count_min=definition['actionCountMin'], action_count_max=definition['actionCountMax'],
                    native_relic_tier=row['unitInput']['relic'] - 1,
                    native_era_level=row['eraLevel'] if side == 'player' else row['nativeEraLevel'],
                    summoned=False, transformed=False)
                # Initialize 1C40A4E..51 copies SquadCellDO.CellIndex(+18) to
                # controller+90; get_CellIndex C87C90 returns that exact slot.
                unit.cell_index = cell['slot']
                maxima[identity] = {key: native_stats[str(key)] for key in (1, 28)}
                prefab = definition.get('prefab')
                if side == 'player' and row.get('owned'):
                    prefab = qualification.owned_prefab(cell['definition'], data)
                _require(type(prefab) is str and bool(prefab),
                         'Exact native actor prefab metadata is unavailable')
                input_units[identity] = dict(definition=cell['definition'], prefab=prefab,
                    side=side, slot=cell['slot'], role=cell['role'], unitClass=unit.unit_class,
                    forceAlignment=unit.force_alignment, combatType=unit.combat_type,
                    resumed=False, inheritedSource=None, statSource=computed['source'],
                    nativeRelicTier=unit.native_relic_tier, nativeEraLevel=unit.native_era_level)
                try:
                    context_orders[identity] = grants.ordinary_context_order(definition, active,
                        version=data['version'], empty_grants=empty_grants,
                        additional_abilities=state['grantedAbilities'], equipped_mods=bool(row['unitInput']['mods']),
                        inherited_source=False, resumed=False)
                except grants.UnsupportedAbilityGrants as failure:
                    blockers.append('Native context order unavailable: ' + str(failure))
                units.append(unit)
        order = targeting.creation_order(state['playerCells']) + targeting.creation_order(encounter['cells'])
        by_id = {unit.id: unit for unit in units}
        runtime = combat.CombatRuntime([by_id[identity] for identity in order], data)
        runtime.native_input_connected = True
        runtime.native_input_battle_type = 11
        runtime.native_input_mission = deepcopy(mission)
        # Proto BattleData.BattleSeed is signed int32. Decode keeps the raw
        # ten-byte negative varint; native factories store its low32 bits.
        # Keep original BattleData unchanged for entry/score binding.
        runtime.native_battle_seed = journey_state.signed32(state['seed'])
        runtime.native_battle_data_encounter_id = encounter['id']
        runtime.native_ability_context_order = deepcopy(context_orders)
        runtime.native_unit_do_stats = deepcopy(maxima)
        runtime.native_input_units = deepcopy(input_units)
        runtime.native_unscathed_latches = {identity: final_state.UnscathedLatch.initialized() for identity in order}
        runtime.native_initial_reinforcement_membership = {unit.id: (unit.side, unit.squad_role) for unit in runtime.units.values()}
        runtime.native_initial_reinforcements = dict(player=(), opponent=())
        runtime.native_reinforcement_input_encounter = encounter['id']
        runtime.native_coliseum_definitions = {cell['definition']: deepcopy(definitions[cell['definition']])
            for cell in state['playerCells'] + encounter['cells']}
        runtime.native_original_battle_data = battle_data
        # Preserve the actual returned enemy Squad targeting inputs. A player
        # GameConstants weight-set choice cannot substitute this source.
        runtime.native_coliseum_opponent_targeting = deepcopy(encounter['targeting'])
        runtime.native_original_battle_start_squad = bytes(squad)
        components.update(actors=len(runtime.units), contextOrder=len(context_orders) == len(runtime.units),
                          freshUnscathed=True, rng=False, configuration=False, targeting=False, scoreBound=False)
        try:
            runtime.native_random_streams = BattleRandomStreams.fresh(data['version'], state.get('seed'))
            runtime.native_rng = runtime.native_random_streams.battle
            components['rng'] = True
        except ValueError as failure:
            blockers.append('Native fresh RNG state unavailable: ' + str(failure))
        if constants is None:
            blockers.append('Actual resolved Coliseum targeting and randomness constants are required')
        else:
            try:
                config = configuration.configuration(data['version'], 11, mission, encounter['id'], constants=constants)
                opponent_tactic = targeting.tactic(encounter['targeting']['tactic'], protocol=True)
                runtime.configure_native_targeting(dict(sides), dict(player=config.player_tactic, opponent=opponent_tactic))
                runtime.native_coliseum_configuration = config
                runtime.native_allow_chance_mechanics = config.allow_chance_mechanics
                components.update(configuration=True, targeting=True)
            except (ValueError, KeyError, TypeError) as failure:
                blockers.append('Native Coliseum configuration unavailable: ' + str(failure))
        if blackboard_epsilon is None:
            blockers.append('Actual native Mathf epsilon is required for squad blackboards')
        else:
            try:
                score = None if battle_data is None else scores.ScoreAccumulator(mission, battle_data)
                runtime.configure_native_squad_blackboards(epsilon=blackboard_epsilon, score=score, encounter_id=encounter['id'])
                components['scoreBound'] = score is not None
            except (ValueError, KeyError, TypeError) as failure:
                blockers.append('Native squad scoring inputs unavailable: ' + str(failure))
        if battle_data is None:
            blockers.append('Original bound BattleData is required before a native score accumulator can be created')
        blockers.append('Native opening, complete turn execution and terminal reporting have not been executed by this constructor')
        runtime.initialization_blockers = blockers
        runtime.native_coliseum_input_components = deepcopy(components)
        report.update(runtime=runtime, initialized=True)
    except (ValueError, KeyError, TypeError, ArithmeticError) as failure:
        blockers.append(str(failure))
    return report


def build(battle_data, squad, initial, now, mission, **options):
    """Decode retained original BattleData and bind it to the requested squad."""
    try:
        _require(isinstance(battle_data, bytes) and bool(battle_data), 'Original BattleData bytes are required')
        state = journey_state.adapt(battle_data, squad, battle_type=11)
    except (ValueError, TypeError, KeyError) as failure:
        return dict(runtime=None, initialized=False, combatReady=False, abilitiesExecuted=0,
                    blockers=[str(failure)], components={})
    return from_native_inputs(state, initial, squad, now, mission, battle_data=battle_data, **options)
