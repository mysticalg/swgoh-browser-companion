"""Bounded headless Coliseum combat from actual actors and executed effects.

No transport, supplied score/outcome, rewards or BattleFinish submission.
The intentional HEADLESS/NoOp presentation profile retains functional unit,
condition, statistics, score, RNG, turn and death callbacks. Source0.41.1:
ApplyPlayerUnique19AEAE0, ApplyOpponentUnique19B2E40, StartEncounter19B0080,
OnBattleStart1854D10, OnEncounterStart1854D80 and shared State29 onward.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from copy import deepcopy
from collections import deque
from itertools import permutations
import math
import struct
import types

import coliseum_runtime_inputs as inputs
import coliseum_enemy_inputs as enemy_inputs
import coliseum_data_qualification as qualification
import coliseum_records as records
import coliseum_live_clock as live_clock
import journey_combat as combat
import journey_bonus_runtime as bonus_runtime
import journey_combat_update as updates
import journey_death_callbacks as deaths
import journey_death_scheduler as death_scheduler
import journey_death_turns as tails
import journey_encounter_recovery as healing
import journey_lifecycle as lifecycle
import journey_move_finish as moves
import journey_npc_adapter as npc_adapter
import journey_opening_runtime as opening
import journey_opening_stage as opening_stage
import journey_results as statistics
import journey_round_end_stage as rounds
import journey_speed_runtime as speed
import journey_speed_stage as speed_stage
from journey_damage import f32
from journey_final_state import health_percent
from journey_target_selection import WeightQueries
from journey_targeting_data import weight_set
from protocol import decode, first


class UnsupportedColiseumRuntime(ValueError):
    pass


@dataclass(frozen=True)
class RuntimeSettings:
    metadata_version: str
    values: Mapping
    source_damage: object
    controller_deltas: object
    is_era_battle: bool
    turn_order_feature_locked: bool | None = None


@dataclass(frozen=True)
class EventWindow:
    event_id: str
    era_start: int
    era_end: int
    start: int
    review_time: int
    end: int
    server_time: int


_PARTY = {'MOROFF', 'SAWGERRERA', 'PAO', 'K2SO', 'BAZEMALBUS'}
_PROFILE_GUARDS = dict(UnitSpeedFillMax=1000.0, UnitArmorRatingMod=7.5,
    UnitSuppressionRatingMod=7.5, UnitMaxMitigation=.9, UnitBaseCritDamage=1.5,
    UnitBaseCritDamageNegate=0.0, DecimalScale=4, StatDecimalScale=8, UseUniqueAbilityStackingLine=False,
    OpponentPveAbilityAINodeChance=70, OpponentColiseumAbilityAINodeChance=100,
    ConditionPriorityDefaultExpirationValue=100000, ConditionPriorityDefaultTriggerValue=100000)
# These cached actor death actions/transitions and .15/.7 SINGLE timings
# match the pinned Zam CharacterFsm. Normal HEADLESS substitutes its unit
# component1C454D5..FA before reading suppression1C45562..72; its getter
# C4F200 returns false, so even Terentatek's serialized true becomes an
# effective PlayDeathSequence=true1C45601/04. See public death-asset audits.
_DEATH_PREFABS = {
    'char_moroff_pre': ('e5a0fa094179202a850b312ce160eb7e605de8cc3115baa02b939902440e8d59',),
    'char_sawgerrera_pre': ('4ce041b0e4aa531d9faddada48aa460de51664b949aefcbe160d4c7ff000f15b',
                          '9cfa61d6d8ea76f742bc059e9e3f4017c09172e1cd291b609b78a43190ee22fe'),
    'char_pao_pre': ('59fd6c1b8ed83bc1ebe4c420c23fa36e057ffcbdd8af7bb9498734aa0f3b6633',
                     '14115996f7289ba3d15f494d33c8b9dad53ca4671f08703b9e3abdc075b7a70c'),
    'char_k2so_pre': ('8e4d3c69b5378f3027db9df1cc6c363a964be3d9dc3b9c92a25822b8a0362adf',
                      'e4d887722936767f1060c0d3f9c1edda6af984445d2bfe5491027f79cc0ff759'),
    'char_bazemalbus_pre': ('2661da4aed1a063654a6d8ed979a3b96504f020880b5b66919954aee2319458c',
                            '974939c53ff229f7ffc0246b0b3420d6fba3b96c24835692b7690710567462de'),
    'char_dryax_pre': ('5217a16aa5b3179d71c5b7d1e31a65c73ff4210e9a3d565183e8d37fde2e0e97',
                       'b2259c9b059bc10c74f0c50db357920b00294a29b27985c669eca44c89831d12'),
    'char_dryax_variant_pre': ('165dc407b9ab09cfa39803f5d9fb0f3ff5c6d53050f05aad369bd8443f7abf60',
                               '3b9f69ccd06d76a4d959c8a7c39dae7ae7877f33d594048a9b62a2d8b2dd4e1f'),
    'char_terentatek_col_pre': ('8631188f83aabf210c38c081f88a5381f77887c53eb30736bf54ffe9adce6a6c',),
    'char_atst_boss_pre': ('b83867099b441b2fd0022fbb5fd3cc2ffc822c0848f342c3daef8324a25e0853',
                          '7162c2ef730281ad3d8f4cb65622d5323f161f1963e83e3c489c8261ba123746'),
    'char_veh_atst_pirate_pre': ('ce7457d8f9b1bb3063a830d8c107cb32708ffe3c9c9f0e58994b85fb43743c86',
                                 'bc7a926c018b4f984cc8a6ef9aefd3ab0d9f4a689d4885aabad241f157bd18c5'),
}
_AI_FIELDS = dict(ally_health='AbilityAiTeamHealingAllyHealthThreshold',
    median_health='AbilityAiTeamHealingAlliesMedianHealthThreshold',
    self_health='AbilityAiSelfHealingHealthThreshold', kill_health='AbilityAiTeamKillAbilityTargetHealthThreshold',
    target_lock_tag='AbilityAiTargetLockEffectTag', ally_dispel_tag='AbilityAiAllyDispelEffectTag',
    self_dispel_tag='AbilityAiSelfDispelEffectTag', enemy_dispel_tag='AbilityAiEnemyDispelEffectTag',
    aoe_enemies='AbilityAiAOETargetThreshold', ignore_kill_health='AbilityAiTeamIgnoreKillAbilityTargetHealthThreshold',
    taunt_allies='AbilityAiTauntNumAlliesThreshold')


def _require(condition, message):
    if not condition:
        raise UnsupportedColiseumRuntime(message)


def _value(settings, name):
    _require(name in settings.values, 'Actual resolved GameConstants field is unavailable: ' + name)
    return settings.values[name]


def _family(settings, prefix, base, *, evasion=False):
    delta = 'ChanceModLevelDelta' if evasion else 'ChanceLevelDelta'
    return dict(rating_mod=_value(settings, prefix + 'RatingMod'),
        level_min=_value(settings, prefix + delta + 'Min'),
        level_max=_value(settings, prefix + delta + 'Max'),
        per_level=_value(settings, prefix + 'ChancePerLevelDelta'), base_chance=_value(settings, base))


def _validate_settings(settings, window, now):
    _require(isinstance(settings, RuntimeSettings) and isinstance(settings.values, Mapping),
             'Explicit resolved Coliseum runtime settings are required')
    _require(isinstance(settings.metadata_version, str) and settings.metadata_version
             and settings.source_damage.metadata_version == settings.metadata_version,
             'Combat and source-damage metadata versions disagree')
    _require(type(settings.is_era_battle) is bool and settings.is_era_battle,
             'The actual supported boss mission EraExclusive transition flag is required')
    _require(type(_value(settings, 'EraOverchargeEnabled')) is bool,
             'The actual native Era overcharge setting is required')
    for name, expected in _PROFILE_GUARDS.items():
        actual = _value(settings, name)
        if name == 'UseUniqueAbilityStackingLine':
            # GetStackingLine1AEF81C selects another line for unique6 when
            # GameConstants+25D9 is true; only the false branch is ported.
            _require(actual is False, 'Actual native unique stacking-line setting is unsupported: ' + name)
            continue
        if name in ('OpponentPveAbilityAINodeChance', 'OpponentColiseumAbilityAINodeChance',
                    'ConditionPriorityDefaultExpirationValue', 'ConditionPriorityDefaultTriggerValue'):
            _require(type(actual) is int and actual == expected,
                     'Actual native AI/condition scalar differs from the supported primitive: ' + name)
            continue
        if name in ('DecimalScale', 'StatDecimalScale'):
            _require(type(actual) is int and actual == expected,
                     'Actual native decimal exponent differs from the supported decoder: ' + name)
            continue
        _require(type(actual) in (float, int) and f32(actual) == f32(expected),
                 'Native gameplay scalar differs from the supported primitive: ' + name)
    _require(_value(settings, 'BlackboardRecentDamageContextValue') == 'RECENT_DAMAGE_VALUE',
             'Native damage blackboard key differs from the supported primitive')
    _require(type(_value(settings, 'HealthRecoveryImmunityTag')) is str
             and bool(_value(settings, 'HealthRecoveryImmunityTag')),
             'Actual native recovery-immunity tag is required')
    _require(isinstance(window, EventWindow) and isinstance(window.event_id, str) and window.event_id,
             'The actual active Coliseum event window is required')
    _require(all(type(value) is int for value in (window.era_start, window.era_end, window.start,
             window.review_time, window.end, window.server_time, now))
             and window.era_start <= now < window.era_end
             and window.start <= now == window.server_time < window.review_time <= window.end,
             'Held event start/end and server time do not describe an active event')
    threshold = _value(settings, 'ColiseumTimerDisplaySeconds')
    _require(type(threshold) is int and 0 <= threshold < (1 << 31),
             'Actual native Coliseum timer threshold is required')
    # OnEncounterStart1854EAD compares signed remaining time with this exact
    # threshold. Its strictly-less branch starts the real encounter timer.
    _require(window.review_time - now >= threshold,
             'Native near-event-end countdown requires the timed Coliseum adapter')


def _admit_party(runtime):
    players = runtime.native_targeting.members['player']
    bases = {identity: runtime.native_input_units[identity]['definition'].split(':', 1)[0] for identity in players}
    _require(len(players) == 5 and set(bases.values()) == _PARTY
             and enemy_inputs.matches_runtime(runtime, runtime.native_input_mission['node']),
             'Supported party is owned Moroff leader plus loaned Saw, Pao, K2 and Baze')
    for identity in players:
        base = bases[identity]
        _require(runtime.units[identity].squad_role == (2 if base == 'MOROFF' else 1),
                 'Only Moroff may occupy the supported party leader role')
        _require(('loaned_unit' in runtime.units[identity].categories) == (base != 'MOROFF'),
                 'Owned/loaned party construction differs from the supported inputs')
    _require(not any(row['kind'] == 'leader' for unit in runtime.units.values()
                     for row in unit.abilities.values()), 'Active leader bootstrap requires its actual leader executor')
    proof = qualification.boss_catalogue(runtime.native_input_mission['node'])
    if runtime.native_targeting.tactics['opponent'] == 4:
        source = getattr(runtime, 'native_coliseum_opponent_targeting', None)
        _require(type(source) is dict and source.get('tactic') == 4
                 and source.get('weightSet') in proof['targetingChecks']['targetingSet']
                 and source['weightSet'] == runtime.native_coliseum_configuration.player_weight_set_id,
                 'Weighted opponent targeting needs its actual returned separately qualified weight-set binding')
    qualified_abilities = proof['compiledChecks']['ability']
    plans = []
    for identity, unit in runtime.units.items():
        for ability, row in unit.abilities.items():
            _require(ability in qualified_abilities,
                     'Active native ability lacks current source qualification: ' + ability)
            combat.ability_plan(ability, row['tier'], runtime.data,
                passive=row['kind'] == 'unique', defer_triggered_effects=True)
            plans.append((identity, ability, row['tier']))
    return plans


def _feature_locked(initial, settings):
    # FeatureLock75: IsFeatureLocked12DDFF0 default branch12DF210 compares
    # PlayerDO.Level(+F0) with GetFeatureUnlockLevel12557D0 GameConstants+EA8.
    level = first(decode(first(initial, 2, b'')), 3, None)
    threshold = _value(settings, 'FeatureUnlockLevelTurnOrderDisplay')
    _require(type(level) is int and level >= 0 and type(threshold) is int and threshold >= 0,
             'Actual held player level and native turn-order unlock threshold are required')
    locked = level < threshold
    _require(settings.turn_order_feature_locked is None or settings.turn_order_feature_locked is locked,
             'Supplied turn-order feature state disagrees with held player level')
    return locked


def evaluation(runtime):
    """Current ported headless FSM/action state, never HP-derived idle flags."""
    views = {}
    for identity in runtime.units:
        scheduler = runtime.native_character_schedulers.get(identity)
        state = 'Idle-Battle' if scheduler is None else scheduler.state
        view = lifecycle.view_from_fsm_state(fsm_present=True, state_name=state,
                                            destroyed=False, playing_hit=False)
        if runtime.action_states[identity].move_state == 1:
            view = lifecycle.ViewState(True, False, False)
        views[identity] = view
    return dict(views=views, module='coliseum', time_ran_out=False,
        portrait_animating=False, encounter_over=False, is_pvp=False,
        prevent_before_move=False, check_queues=True, shutdown=runtime.turn_machine.loop_suspended)


def _event(runtime, number):
    previous = runtime._active_tape
    runtime._active_tape = combat.SeededAbilityDecisions(runtime.native_rng, runtime.trace)
    runtime._event_budget = 4096
    try:
        runtime._emit(number)
    finally:
        runtime._active_tape = previous
    runtime.trace.append(dict(action='native Coliseum bootstrap condition', event=number))


def _configure(runtime, settings):
    configuration = runtime.native_coliseum_configuration
    members = runtime.native_targeting.members
    allies = {identity: list(members[unit.side]) for identity, unit in runtime.units.items()}
    enemies = {identity: list(members['opponent' if unit.side == 'player' else 'player'])
               for identity, unit in runtime.units.items()}
    runtime.configure_native_source_damage(settings.source_damage, settings.controller_deltas,
                                            is_era_battle=settings.is_era_battle)
    runtime.configure_native_scripted_outcomes(native_build='0.41.1',allowed_overrides=(3,))
    runtime.configure_native_headless_death_callbacks(deaths.CallbackMode(1,
        'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule',
        1, 'NoOpBattleView', 'HeadlessUnitComponent', 'GameObjectHeadless'),
        {identity: dict(summoned=False, transformed=False, active=True) for identity in runtime.units})
    basics = {identity: next(ability for ability, row in unit.abilities.items() if row['kind'] == 'basic')
              for identity, unit in runtime.units.items()}
    # UnitDO.Factory107721F starts Id from definition.Id (loan copies retain
    # it); SquadDO.Factory106B9E3 assigns the supplied NPC cell.UnitId.
    # Owned inventory IDs are already checked by the retained input builder.
    runtime.configure_native_battle_statistics({identity: statistics.StatisticsUnit(identity, identity,
        0 if unit.side == 'player' else 1, tuple(runtime.native_coliseum_definitions[
            runtime.native_input_units[identity]['definition']]['categories']))
        for identity, unit in runtime.units.items()}, original_basic_ids=basics)
    critical = dict(physical=_family(settings, 'UnitAttackCrit', 'UnitBaseAttackCritChance'),
                    special=_family(settings, 'UnitAbilityCrit', 'UnitBaseAbilityCritChance'))
    evasion = dict(physical=_family(settings, 'UnitDodge', 'UnitBaseDodgeChance', evasion=True),
                   special=_family(settings, 'UnitDeflection', 'UnitBaseDeflectionChance', evasion=True))
    resistance = dict(base_chance=_value(settings, 'UnitBaseResistChance'),
        level_min=_value(settings, 'UnitResistChanceModLevelDeltaMin'),
        level_max=_value(settings, 'UnitResistChanceModLevelDeltaMax'),
        per_level=_value(settings, 'UnitResistChancePerLevelDelta'))
    runtime.configure_native_critical_constants(critical, allow_chance_mechanics=configuration.allow_chance_mechanics)
    runtime.configure_native_resistance(resistance, allow_chance_mechanics=configuration.allow_chance_mechanics,
                                        allies_by_unit=allies)
    runtime.configure_native_character_ability_context(evasion,
        allow_chance_mechanics=configuration.allow_chance_mechanics, ally_pools=allies, enemy_pools=enemies,
        main_units=list(runtime.units), bypass_category=_value(settings, 'BattleBypassEvasionCheckCategory'),
        counter_window_open=False)
    epsilon = 2 ** -149 # Verified native Mathf FTZ-disabled profile, not an overrideable GameConstant.
    runtime.configure_native_health_limit_epsilon(epsilon)
    runtime.configure_native_damage_modifiers(epsilon=epsilon)
    runtime.configure_native_recovery_modifiers(epsilon=epsilon)
    runtime.configure_native_blackboards({identity: {} for identity in runtime.units}, epsilon=epsilon)
    runtime.configure_native_battle_type_query(max_deployed_squad_size=configuration.max_deployed_squad_size)
    runtime.configure_native_healing(healing.HealMode(1, 'BattleUnitControllerPvePlayerModule',
        'BattleUnitControllerPveOpponentModule', 'NoOpBattleView', 1,
        _value(settings, 'BlackboardRecentRecoverContextValue'),
        _value(settings, 'HealthRecoveryImmunityTag')),
        {identity: healing.UnitAdmission(0 if unit.side == 'player' else 1, 0, (), (), identity)
         for identity, unit in runtime.units.items()}, {identity: (None, None) for identity in runtime.units})
    runtime.configure_native_move_callbacks(moves.OrdinaryPveSpecialProfile(
        'BattleUnitControllerPvePlayerModule', 'BattleUnitControllerPveOpponentModule', 'NoOpAudioSystem'),
        moves.FreshAbilityObservers(True, 0, 0))
    opening.configure_opening_runtime(runtime, targets={identity: None for identity in runtime.units},
        queues={identity: [] for identity in runtime.units}, all_unit_version=0)
    speed.configure_speed_runtime(runtime, turn_order=[], version=0)
    runtime.native_current_encounter_id = runtime.native_battle_data_encounter_id
    runtime.native_round_record_index = 0
    runtime.configure_native_turn_state(lifecycle.TurnMachine(None, status=0))
    actual_weights = weight_set(configuration.player_weight_set_id, version=runtime.data['version'])
    if runtime.native_targeting.tactics['opponent'] == 4:
        identity = runtime.native_coliseum_opponent_targeting['weightSet']
        opponent_weights = weight_set(identity, version=runtime.data['version'])
        _require(opponent_weights == actual_weights,
                 'Player and independently bound enemy weights need separate chooser bindings')
        runtime.native_coliseum_opponent_weights = opponent_weights
    queries = WeightQueries(lambda unit, category: category in unit.categories,
                            lambda unit: health_percent(unit.health, unit.stat(1), unit.stat(1)))
    runtime.configure_native_bonus_moves({identity: dict(enemy=None, ally=None) for identity in runtime.units},
        select_enemy=lambda current, owner: updates.calculate_opening_target(current, owner,
            weight_set=actual_weights, weight_queries=queries),
        before_move=lambda current, actor: None,
        finish_evaluate=lambda current: current._move_evaluation(evaluation))
    profiles = {}
    evidence = {}
    for identity, metadata in runtime.native_input_units.items():
        prefab = metadata.get('prefab')
        # UnitDef.unitPrefab uses the resource key unit.char_*; the audited
        # cache bundle/container identity is char_* / unit.char_*.prefab.
        asset_prefab = prefab[5:] if isinstance(prefab, str) and prefab.startswith('unit.') else prefab
        _require(asset_prefab in _DEATH_PREFABS, 'Unverified native Coliseum actor death prefab: ' + str(prefab))
        # The actually returned Pirate UnitDef uses the legacy AT-ST boss
        # root: its audited wait is1.5, not the humanoid .15 default.
        wait = 1.5 if asset_prefab == 'char_atst_boss_pre' else .15000000596046448
        profiles[identity] = death_scheduler.renderer_free_wait_profile(
            wait, .699999988079071, True, owner_present=False,
            owner_native_loaded=False, prior_particle_states=0, prior_line_states=0)
        evidence[identity] = dict(definitionPrefab=prefab, assetPrefab=asset_prefab,
            verifiedSourceHashes=_DEATH_PREFABS[asset_prefab], rendererFreeEngineConfiguration=True)
    runtime.configure_native_death_wait_profiles(profiles)
    runtime.configure_native_death_frame(now=0)
    runtime.native_coliseum_death_evidence = evidence
    runtime.defer_triggered_effects = True
    return actual_weights, queries


def prepare(battle_data, squad, initial, now, mission, *, targeting_constants, settings, event_window,
            data=None, finish_settings=None):
    report = dict(runtime=None, prepared=False, bootstrapComplete=False, blockers=[], source='offline native components')
    try:
        _validate_settings(settings, event_window, now)
        feature_locked = _feature_locked(initial, settings)
        built = inputs.build(battle_data, squad, initial, now, mission, data=data,
                              constants=targeting_constants, blackboard_epsilon=2 ** -149,
                              era_overcharge_enabled=_value(settings, 'EraOverchargeEnabled'))
        runtime = built['runtime']
        _require(built['initialized'] and runtime is not None, '; '.join(built['blockers']))
        report['runtime'] = runtime
        runtime.native_coliseum_settings = settings
        runtime.native_coliseum_event_window = event_window
        runtime.native_coliseum_start_timestamp = now
        runtime.native_coliseum_elapsed_seconds = 0.0
        runtime.native_coliseum_current_timestamp = now
        runtime.native_coliseum_clock_provenance = 'offline-fixed-step-counterfactual-v1'
        runtime.native_coliseum_clock_identity = None
        runtime.native_coliseum_clock_frame = -1
        runtime.native_coliseum_clock_sample = None
        runtime.native_coliseum_turn_order_feature_locked = feature_locked
        runtime.native_coliseum_domain_type = 'BattleDomainController'
        runtime.native_coliseum_domain_record_subscribers = ()
        runtime.native_coliseum_domain_speed_subscribers = ()
        # TargetingModule ctor1C33EC0: AutoStatus1 leaves manual mode false.
        # The automatic policy never invokes a UI manual-target callback.
        runtime.native_coliseum_auto_status = 1
        runtime.native_manual_targeting = False
        needed = ('eraInputs', 'enemyInputs', 'emptyGrantCollector', 'contextOrder',
                  'freshUnscathed', 'rng', 'configuration', 'targeting', 'scoreBound')
        _require(all(built['components'].get(name) is True for name in needed),
                 'A required constructor component is unresolved: ' + str(built['components']))
        plans = _admit_party(runtime)
        weights, queries = _configure(runtime, settings)
        if finish_settings is not None:
            _require(finish_settings.metadata_version == settings.metadata_version
                     and finish_settings.segmented_content_version == settings.source_damage.segmented_content_version,
                     'Recording settings disagree with the actual combat metadata')
            records.configure_native_recording(runtime, finish_settings, start_timestamp=now, current_timestamp=now)
        # Per-unit uniques1C434D0 are called by the source player-list loop
        #19AEAE0, then opponent-list loop19B2E40. No reserve list is present.
        owner_order = [identity for side in ('player', 'opponent') for identity in runtime.native_targeting.members[side]
                       if any(row['kind'] == 'unique' for row in runtime.units[identity].abilities.values())]
        runtime.initialize_seeded_passives(owner_order)
        runtime.trace.append(dict(action='native Coliseum unique bootstrap completed', ownerOrder=owner_order))
        # StartEncounter's actual slot48 OnBattleStart, BattleStarted delegate,
        # slot50 OnEncounterStart, slot53 GetEncounterStatus(1), EncounterStarted.
        runtime.configure_native_coliseum_points(runtime.native_coliseum_configuration, mission, battle_data)
        _event(runtime, 4)
        runtime.trace.append(dict(action='native untimed Coliseum OnEncounterStart',
            event=event_window.event_id, remaining=event_window.review_time - now,
            timerDisplaySeconds=_value(settings, 'ColiseumTimerDisplaySeconds'), timerStarted=False))
        checkpoint = runtime.encounter_checkpoint(current_status=1, module='coliseum', time_ran_out=False)
        runtime.turn_machine.status = checkpoint['status']
        _event(runtime, 7)
        # StartEncounter stores _conditionsFired at19B08FF before event7.
        # TriggersCompleted1730830 clears/invokes that callback. Its real
        # tail1AD9EBC increments the shared EncounterStarted record index,
        # before the onFinished transition to26 at1AD9F75. This admitted
        # headless bootstrap has no outstanding asynchronous effect token.
        records.invoke(runtime, 'BattleEncounterStartedRecordDO',
                       encounter_id=runtime.native_battle_data_encounter_id)
        # State27 calls WaitForContextualMessages; NoOp1329600 invokes its
        # finished delegate synchronously. State28's real leader list is
        # empty:1AE2188 branches1AE22D2 and invokes its finished delegate.
        # This branch does not schedule EncounterStartLeaderAbilityDelay.
        runtime.trace.append(dict(action='native no-op contextual messages finished', state=27,
                                  implementation='BattleContextualMessageNoOpController'))
        runtime.trace.append(dict(action='native empty leader phase finished', state=28,
                                  leaderContexts=(), delayScheduled=False))
        runtime.turn_machine.next_state = 29
        runtime.native_coliseum_bootstrap_complete = True
        report.update(prepared=True, bootstrapComplete=True, graphCount=len(plans),
                      weight_set=weights, weight_queries=queries)
    except (ValueError, KeyError, TypeError, ArithmeticError, StopIteration, AttributeError) as failure:
        report['blockers'].append(str(failure))
    return report


def _player_move(runtime, owner, on_move_type):
    """Explicit legal player policy: current constructed basic and native target."""
    basics = [(ability, row) for ability, row in runtime.units[owner].abilities.items() if row['kind'] == 'basic']
    _require(len(basics) == 1, 'Current native player basic is missing or ambiguous')
    ability, row = basics[0]
    runtime.execute_seeded_native_opening_move(owner, ability, row['tier'], runtime.native_opening_targets[owner],
                                             evaluation=evaluation, ally_target=None)
    on_move_type(0)


def _gameplay_checkpoint(runtime, *, legal_record_order=False):
    """Strict ordered object graph; omit only immutable catalogue and trace.

    Unity does not guarantee Update order between PlayMakerFSM instances.
    A simultaneous frame is admitted only when every possible bounded actor
    ordering yields exactly the same gameplay, record objects/index and RNG.
    Presentation trace rows are not consulted by later gameplay callbacks.
    Unknown native representations stop this proof instead of being ignored.
    """
    immutable = {id(runtime.data): ('catalogue', runtime.data['version']),
                 id(runtime.data['effect']): ('effect catalogue', runtime.data['version']),
                 id(runtime.scripts.effects): ('rule catalogue', runtime.data['version']),
                 id(runtime.trace): ('diagnostic trace',)}
    identities = runtime.native_bonus_identities
    if type(identities) is bonus_runtime.DefinitionIdentities:
        # The bijection was already shared by transactional copies. Its
        # constructor now seals both the key map and all domain attributes;
        # actor quota counters remain in the complete mutable graph below.
        immutable[id(identities)] = ('sealed native definition identities',
            identities.checkpoint_token(runtime.data['effect']))
    memo = {}

    def record_content(value):
        # Comparison only. Actual record objects and their chosen source
        # indices/order are retained without modification on the runtime.
        if type(value) in records.translation.TYPES:
            return ('record', type(value).__module__, type(value).__qualname__,
                    tuple((key, record_content(item)) for key, item in value.__dict__.items()
                          if key != 'record_index'))
        if value is None or type(value) in (str, bytes, bool, int):
            return (type(value).__name__, value)
        if type(value) is float:
            return ('double-bits', struct.pack('<d', value))
        if type(value) in (tuple, list):
            return (type(value).__name__, tuple(record_content(item) for item in value))
        raise UnsupportedColiseumRuntime('Unqualified simultaneous diagnostic record content')

    def freeze(value):
        if value is combat._UNSET_SELECTED_ALLY:
            return ('selected ally', 'unset')
        if value is combat._UNKNOWN_SELECTED_ALLY:
            return ('selected ally', 'unknown')
        if value is None or type(value) in (str, bytes, bool, int):
            return (type(value).__name__, value)
        if isinstance(value, int):
            return (type(value).__module__, type(value).__qualname__, int(value))
        if type(value) is float:
            return ('double-bits', struct.pack('<d', value))
        if id(value) in immutable:
            return immutable[id(value)]
        if legal_record_order and value is getattr(runtime, 'native_recording', None):
            _require(isinstance(value, records.NativeRecorder), 'Actual source record controller is required')
            value.validate()
            fields = dict(value.__dict__)
            fields['records'] = tuple(sorted((record_content(row) for row in value.records), key=repr))
            _require(all(type(row) is tuple and len(row) == 4 for row in value.invocations),
                     'Actual source record invocation shape is unavailable')
            fields['invocations'] = tuple(sorted((row[0], row[2], row[3]) for row in value.invocations))
            return ('legal record schedule', freeze(fields))
        if isinstance(value, types.MethodType):
            return ('bound method', id(value.__func__), freeze(value.__self__))
        if isinstance(value, (types.FunctionType, types.BuiltinFunctionType, type)):
            return ('immutable callable', id(value))
        if id(value) in memo:
            return ('reference', memo[id(value)])
        memo[id(value)] = len(memo)
        kind = (type(value).__module__, type(value).__qualname__)
        if isinstance(value, Mapping):
            factory = getattr(value, 'default_factory', None)
            return (kind, freeze(factory), tuple((freeze(key), freeze(item)) for key, item in value.items()))
        if isinstance(value, (tuple, list, deque)):
            return (kind, tuple(freeze(item) for item in value), getattr(value, 'maxlen', None))
        if isinstance(value, (set, frozenset)):
            # Actor/effect sets are unordered, but their contained objects may
            # not create ambiguous reference numbering in a proof checkpoint.
            _require(all(type(item) in (str, bytes, bool, int, float, tuple) for item in value),
                     'Unqualified object identity inside native gameplay set')
            return (kind, tuple(sorted((freeze(item) for item in value), key=repr)))
        if kind[0].startswith(('journey_', 'coliseum_')) and hasattr(value, '__dict__'):
            return (kind, freeze(value.__dict__))
        raise UnsupportedColiseumRuntime('Unqualified simultaneous-death checkpoint type: ' + '.'.join(kind))

    # _event_budget is the interpreter's per-entry recursion guard. Each
    # death transaction and subsequent gameplay entry resets it to4096; it
    # is not a native field. Every candidate already passed that guard.
    return freeze({key: value for key, value in runtime.__dict__.items()
                   if key not in ('trace', '_event_budget')})


def terminal_boundary_ready(runtime, *, require_recording=False):
    """Real evaluated terminal42/44, including source-executed defeat override.

    A resolution module only writes the override. In particular its EOT
    callback may still have sibling effects and turn-tail work to execute.
    Never stop at that store before a later genuine EvaluateTurn requests42.
    """
    _require(isinstance(runtime,combat.CombatRuntime),'Actual native combat runtime is required')
    machine=runtime.turn_machine
    _require(machine is not None,'Actual native turn machine is required')
    if machine.override not in (0,1):
        _require(machine.override==3,'Native scripted lifecycle admits only the audited defeat override')
        runtime.validate_native_scripted_outcome(require_recording=require_recording)
    elif runtime.native_scripted_outcome_events:
        runtime.validate_native_scripted_outcome(require_recording=require_recording)
    if machine.status not in (2,3,4) and machine.override!=3:return False
    if (runtime._active_tape is not None or runtime._event_depth or runtime.outcome
            or runtime._pending_death_lifecycle() or machine.processing_state is not None):return False
    if not (machine.immediate_state==42 or machine.immediate_state is None and lifecycle.pending_state(machine)==44):return False
    _require(any(row.get('action')=='native turn conditions evaluated'
        and row.get('status')==machine.status and row.get('override')==machine.override
        and row.get('immediateState')==42 for row in runtime.trace),
        'Native terminal boundary lacks actual matching status/override evaluation')
    return True


def _quiet_death_frame(runtime, pending, now, delta):
    """Advance proven independent waits without copying unrelated gameplay.

    CharacterWaitScheduler.frame changes only its own Wait/pending/state until
    on_finished. Preview the exact source-ported method on each small actor
    state, with no gameplay callback; commit only when none reaches that hook.
    A real finish is handled by the full transaction/order proof below.
    """
    runtime._require_round_finished()
    _require(runtime._active_tape is None, 'Death frame cannot reenter an active ability')
    runtime._death_decisions((), True)  # Same explicit owner/RNG admission; no draw.
    previews = {}
    for identity in pending:
        runtime._death_checkpoint_guard(identity)
        state = runtime.native_character_schedulers[identity]
        _require(type(state) is death_scheduler.CharacterWaitScheduler
                 and type(state.wait) is lifecycle.NativeWait,
                 'Only the source-ported native independent wait representation is admitted')
        value = deepcopy(state)
        finished = []
        value.frame(now, delta, on_finished=lambda: finished.append(True))
        if finished:
            return False
        previews[identity] = value
    # All fallible validation/preview has completed. There were no native
    # conditions, records, RNG, actor or callback mutations to roll back.
    for identity, value in previews.items():
        runtime.native_character_schedulers[identity].__dict__.update(value.__dict__)
        runtime.trace.append(dict(action='native character death frame executed', unit=identity,
            state=value.state, finished=value.finished,
            completeCallback=deaths.callbacks_complete(runtime.native_death_units.get(identity))))
    runtime._event_budget = 4096
    runtime.trace.append(dict(action='native independent death wait frame advanced', actors=tuple(pending),
                              functionalCallbacks=False))
    return True


def _callback_confluence_checkpoint(runtime):
    """Compare gameplay after legal instance updates, retaining record config.

    PlayMakerFSM.Update3D35500 runs each real CharacterFsm independently.
    ExpirationConditionMet1AECD59 / TriggerConditionMet1AEDA43 log before
    their removal/child work. Different legal death orders can therefore
    reach different LogConditionRecord1C2AFE0 calls, including its index++
    when the row is suppressed. This fresh domain has no record listeners;
    the record list, invocation history and shared log index are outputs,
    not inputs to gameplay. Each candidate must still validate that output.

    Only this comparison sees the projection. The chosen runtime retains
    every real record and index, and the full capture/finish checkpoint is
    unchanged. No actual runtime object or record collection is rewritten.
    """
    recorder = getattr(runtime, 'native_recording', None)
    if recorder is None:
        return _gameplay_checkpoint(runtime)
    _require(type(recorder) is records.NativeRecorder
             and getattr(runtime, 'native_coliseum_domain_type', None) == 'BattleDomainController'
             and getattr(runtime, 'native_coliseum_domain_record_subscribers', None) == (),
             'Callback record independence requires the fresh native domain without record listeners')
    recorder.validate()
    view = object.__new__(type(runtime))
    view.__dict__.update(runtime.__dict__)
    view.native_recording = ('source record controller configuration', {
        key: value for key, value in recorder.__dict__.items()
        if key not in ('record_index', 'records', 'invocations')})
    return _gameplay_checkpoint(view)


def _death_frame(runtime, pending, now, delta):
    """One real CharacterFsm frame, admitting no unspecified gameplay order."""
    # The qualified parties contain five player actors and at most two boss
    # actors. Independent waits have no gameplay callback and need no update
    # ordering proof; even all seven may therefore advance on a quiet frame.
    _require(0 < len(pending) <= 7,
             'Native independent death waits are bounded to seven actual party actors')
    if _quiet_death_frame(runtime, pending, now, delta):
        return
    # The current boss can lethally hit all five players in one AoE. Retain
    # the exact exhaustive proof below rather than selecting a Unity order:
    # five callbacks require all120 legal permutations to agree. Larger
    # functional callback sets remain outside this bounded admission.
    _require(len(pending) <= 5,
             'Simultaneous CharacterFsm callback proof is bounded to five actual pending deaths')
    if len(pending) == 1:
        runtime.advance_native_character_death(pending[0], now=now, scaled_delta=delta,
                                              evaluation=evaluation, native_rolls=True)
        return
    result = None
    checkpoint = None
    semantic_checkpoint = None
    record_order_varies = False
    for order in permutations(pending):
        candidate = runtime._copy()
        for identity in order:
            state = candidate.native_character_schedulers[identity]
            _require(not state.finished, 'A simultaneous callback changed another pending actor lifecycle')
            candidate._advance_native_character_death(identity, now=now, scaled_delta=delta,
                                                     evaluation=evaluation, native_rolls=True)
        actual = _gameplay_checkpoint(candidate)
        if result is None:
            result, checkpoint = candidate, actual
        else:
            if actual != checkpoint:
                # Every candidate is an executed legal instance schedule.
                # Compare complete gameplay/RNG while validating each fresh
                # domain's independent record output. Keep the first genuine
                # output sequence/index intact, including suppressed calls.
                if semantic_checkpoint is None:
                    semantic_checkpoint = _callback_confluence_checkpoint(result)
                semantic_actual = _callback_confluence_checkpoint(candidate)
                _require(semantic_actual == semantic_checkpoint,
                         'Simultaneous CharacterFsm callbacks have different gameplay/records/RNG by update order: '
                         + _checkpoint_difference(semantic_checkpoint, semantic_actual))
                record_order_varies = True
    runtime.__dict__.update(result.__dict__)
    runtime.trace.append(dict(action='native simultaneous death frame commutativity verified',
        actors=tuple(pending), orders=math.factorial(len(pending)),
        diagnosticRecordOrderVaries=record_order_varies, diagnosticRecordStateVaries=record_order_varies,
        chosenOrder=tuple(pending)))


def _checkpoint_difference(first, second, path='runtime'):
    """A bounded field path for a failed proof, without dumping battle state."""
    if first == second:
        return ''
    if type(first) is tuple and type(second) is tuple:
        if (len(first) == len(second) == 3 and type(first[0]) is tuple and type(second[0]) is tuple
                and first[0] == second[0] and first[0][1] in ('dict', 'defaultdict', '_FrozenDict')):
            a, b = first[2], second[2]
            if len(a) != len(b):
                return path + '.mapping length'
            for (ka, va), (kb, vb) in zip(a, b):
                if ka != kb:
                    return path + '.mapping key order'
                if va != vb:
                    key = ka[1] if len(ka) == 2 and ka[0] in ('str', 'int') else '<key>'
                    return _checkpoint_difference(va, vb, path + '[' + str(key) + ']')
        for index, (a, b) in enumerate(zip(first, second)):
            if a != b:
                return _checkpoint_difference(a, b, path + '[' + str(index) + ']')
    return path


def run(battle_data, squad, initial, now, mission, *, targeting_constants, settings, event_window,
        data=None, finish_settings=None, clock=None, max_turns=200, max_actions=1000, max_frames=20000):
    """Execute bounded turns with explicit offline or synchronized real time.

    A live provider stays local to this driver and never enters runtime copies.
    No account, entry, attempt or result operation is performed here.
    """
    report = prepare(battle_data, squad, initial, now, mission, targeting_constants=targeting_constants,
                     settings=settings, event_window=event_window, data=data, finish_settings=finish_settings)
    report.update(completedEncounter=False, encounterStatus=None, score=None, turns=0, actions=0, frames=0,
                  resultSubmitted=False, fullCombatReady=False)
    if not report['prepared']:
        return report
    runtime = report['runtime']
    try:
        if clock is not None:
            _require(isinstance(clock, live_clock.RealtimeClock) and clock.start_timestamp == now
                     and clock.last_frame == -1 and clock.last_sample is None,
                     'Fresh synchronized clock must be bound to this accepted entry timestamp')
            runtime.native_coliseum_clock_provenance = clock.provenance
            runtime.native_coliseum_clock_identity = clock.identity
        _require(all(type(value) is int and value > 0 for value in (max_turns, max_actions, max_frames)),
                 'Explicit positive offline execution bounds are required')
        options = dict(
            speed_profile=speed_stage.SpeedStageProfile('NoOpBattleView', 'NoOpGameEventDispatch',
                runtime.native_coliseum_domain_type, 'BattleControllerCombatTypeCharacterModule',
                'BattleSpotlightNoOpController', 'GameObjectHeadless', True,
                runtime.native_coliseum_turn_order_feature_locked, False,
                domain_speed_subscribers=runtime.native_coliseum_domain_speed_subscribers),
            opening_profile=opening_stage.OpeningStageProfile('BattleLayout', 'NoOpBattleView',
                'NoOpGameEventDispatch', 'BattleControllerCombatTypeCharacterModule', 1, True, 1, False,
                False, False, False, False),
            round_profile=rounds.RoundEndProfile(False, True, 1, ('BattleConditionPriorityController.OnRoundEnded',)),
            boundary_profile=tails.TurnBoundaryProfile('BattleCinematicNoOpController', 'BattleLayout',
                                                      False, False, False, True),
            opening_options=dict(auto_status=runtime.native_coliseum_auto_status,
                encounter_start_leader_delay=_value(settings, 'EncounterStartLeaderAbilityDelay'),
                suppress_death_by_unit={identity: False for identity in runtime.units}, leader_contexts=(),
                spotlight_type='BattleSpotlightNoOpController'), evaluation=evaluation,
            player_move_provider=_player_move, round_start_subscribers=('BattleConditionPriorityController.OnRoundStarted',),
            round_end_observer=lambda current: dict(record_index=current.native_round_record_index, recording=False),
            npc_context_provider=npc_adapter.retained_runtime_contexts,
            npc_options=dict(provider_constants={key: _value(settings, name) for key, name in _AI_FIELDS.items()}),
            weight_set=report.pop('weight_set'), weight_queries=report.pop('weight_queries'),
            loop_suspended=False, diagnostics_enabled=False, stop_before_states=(42, 44, 47))
        for frame in range(max_frames):
            report['frames'] = frame
            report['turns'] = runtime.round_state.turn_count
            report['actions'] = sum(row.get('action') == 'native ability targeting and evasion replayed'
                                    for row in runtime.trace)
            _require(report['turns'] < max_turns and report['actions'] < max_actions,
                     'Offline native turn/action bound reached')
            report['score'] = runtime.native_coliseum_score.points
            report['encounterStatus'] = runtime.turn_machine.status
            report['encounterOverride'] = runtime.turn_machine.override
            if terminal_boundary_ready(runtime,require_recording=getattr(runtime,'native_recording',None) is not None):
                report['completedEncounter'] = True
                break
            pending = [identity for identity, state in runtime.native_character_schedulers.items() if not state.finished]
            sample = ((frame / 60, f32(1 / 60), now + math.floor(frame / 60))
                      if clock is None else clock.sample(frame))
            _require(type(sample) is tuple and len(sample) == 3,
                     'Actual frame elapsed/delta/timestamp sample is required')
            elapsed, delta, timestamp = sample
            _require(type(elapsed) in (float, int) and math.isfinite(elapsed)
                     and elapsed >= runtime.native_coliseum_elapsed_seconds
                     and type(delta) in (float, int) and math.isfinite(delta) and delta >= 0
                     and type(timestamp) is int and runtime.native_coliseum_current_timestamp <= timestamp < (1 << 63),
                     'Frame clock must retain finite monotonic elapsed time and native seconds')
            time = f32(elapsed)
            runtime.native_coliseum_clock_frame = frame
            runtime.native_coliseum_clock_sample = sample
            runtime.native_coliseum_elapsed_seconds = elapsed
            runtime.native_coliseum_current_timestamp = timestamp
            if getattr(runtime, 'native_recording', None) is not None:
                records.advance_record_clock(runtime, runtime.native_coliseum_current_timestamp)
            _require(timestamp < event_window.review_time and elapsed < event_window.review_time - now,
                     'Held event window expired during offline execution')
            runtime.configure_native_death_frame(now=time)
            if pending:
                _death_frame(runtime, pending, time, f32(delta))
                continue
            updates.advance_combat_update(runtime, **options)
        else:
            raise UnsupportedColiseumRuntime('Offline native frame bound reached')
    except (ValueError, KeyError, TypeError, ArithmeticError, StopIteration, AttributeError) as failure:
        report['blockers'].append(str(failure))
    report.update(encounterStatus=runtime.turn_machine.status, encounterOverride=runtime.turn_machine.override,
                  score=runtime.native_coliseum_score.points)
    return report
