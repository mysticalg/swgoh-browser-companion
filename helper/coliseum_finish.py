"""Executed type11 terminal gameplay and runtime-bound native finish payload.

No transport is installed. Source0.41.1: ProcessState42 skips43 and queues44;
EndRound19B2700 dispatches ENDOFROUND then ROUNDCOUNT; EndEncounter19B32D0
executes common operations and module finish, victory recovery, increments the
mode encounter ID, logs encounter end and dispatches its game event. State50
sets core VICTORY before a SECOND genuine recovery. Shared134/135 dispatch
the real outcome; headless90/114/108 queue93/116/110. Coliseum IsPvP=false
(C4F200) and OnBattleFinishRequest1854BB0 invokes FinishBattle(true,...,
practice=false). FinishBattle19AD7F1..87E uses Coliseum module._score70;
CreateBattleFinishRequestF91D30 serializes those earned scores into field12.
Its BattleRound collection is never written; round records use field8/type16.

OnEncounterFinish18550A0 only stops an encounter-source timer when not timed
out. This adapter admits the actual untimed initialized source0 branch only.
OnBattleFinish1854D20 stops any timer; that later response/presentation hook
is not falsely claimed to have executed before a request has been submitted.
"""
from dataclasses import dataclass, field
import hashlib
import math

import coliseum_battle_score as scores
import coliseum_combat_runtime as execution
import coliseum_configuration as configuration
import coliseum_encounter as encounter
import coliseum_enemy_inputs as enemy_inputs
import coliseum_data_qualification as qualification
import coliseum_journal as journal_module
import coliseum_live_clock as live_clock_module
import coliseum_records as recording
import coliseum_settings as settings
import journey_combat as combat
import journey_encounter_recovery as recovery
import journey_final_state as final_state
import journey_lifecycle as lifecycle
import journey_record_translation as translation
import journey_round_end_stage as round_end
import journey_stages as stages
import journey_update_runtime as update
from journey_results import native_outcome
from journey_runtime_state import CAPTURE_FIELDS, capture_runtime_state
from journey_statistics_capture import CaptureInputs, capture_statistics
from journey_wire import encode
from protocol import field as wire_field


if 'UnsupportedColiseumFinish' not in globals():
    class UnsupportedColiseumFinish(ValueError):pass


def _require(condition, message):
    if not condition:raise UnsupportedColiseumFinish(message)


def _sha(value):return hashlib.sha256(value).hexdigest()


_previous_entry = globals().get('EntryBinding')
_previous_prepared = globals().get('PreparedColiseumFinish')


@dataclass(frozen=True)
class EntryBinding:
    journal: object = field(repr=False)
    token: str
    context: dict = field(repr=False)
    request_hash: str
    entry_hash: str
    runtime_identity: int
    live_clock: object = field(default=None, repr=False)
    acknowledged: tuple = field(default=(), repr=False)


def bind_entry(runtime, journal, token, context, start_request, *, live_clock=None, acknowledged=()):
    """Bind the actual quarantined start receipt; performs no journal write."""
    _require(isinstance(journal, journal_module.Journal), 'Actual account attempt journal is required')
    _require(type(start_request) is bytes and bool(start_request), 'Actual native start request is required')
    raw = getattr(runtime, 'native_original_battle_data', None)
    _require(type(raw) is bytes and bool(raw), 'Retained original native BattleData is required')
    squad = getattr(runtime, 'native_original_battle_start_squad', None)
    mission = getattr(runtime, 'native_input_mission', None)
    _require(type(squad) is bytes and bool(squad) and type(mission) is dict,
             'Retained original native start squad and mission are required')
    try:
        identifier = b''.join(wire_field(index + 1, mission[key]) for index, key in enumerate(
            ('campaign', 'map', 'node', 'difficulty', 'mission')))
    except (KeyError, TypeError, ValueError) as failure:
        raise UnsupportedColiseumFinish('Original native start mission is unavailable') from failure
    _require(start_request == wire_field(1, identifier) + wire_field(4, squad) + wire_field(7, 11),
             'Quarantined start request differs from the actual constructed mission/squad')
    _require(type(acknowledged) is tuple and len(acknowledged) <= 15
        and len(acknowledged) == len(set(acknowledged))
        and all(type(prior) is str for prior in acknowledged) and token not in acknowledged,
        'Explicit unique earlier same-job acknowledgement tokens are required')
    value = EntryBinding(journal, token, journal._context(context), _sha(start_request), _sha(raw),
                         id(runtime), live_clock, acknowledged)
    _validate_entry(runtime, value)
    return value


def _validate_entry(runtime, entry):
    _require(isinstance(entry, EntryBinding) and entry.runtime_identity == id(runtime),
             'Result belongs to another runtime or lacks an actual quarantined entry')
    _require(_sha(runtime.native_original_battle_data) == entry.entry_hash,
             'Result entry bytes differ from the quarantined start receipt')
    rows = entry.journal._read(); row = rows.get(entry.token)
    _require(isinstance(row, dict) and row.get('state') in ('started', 'finishing'),
             'Quarantined attempt is not awaiting its first completed native result')
    _require(row.get('requestHash') == entry.request_hash and row.get('receiptHash') == entry.entry_hash,
             'Quarantined start request/receipt hashes do not match executed gameplay')
    _require(all(row.get(key) == value for key, value in entry.context.items()),
             'Quarantined account/event/squad context changed during gameplay')
    same_job = ('playerHash', 'eraId', 'boss', 'dayIndex', 'runId', 'closesAt')
    for token in entry.acknowledged:
        prior = rows.get(token)
        _require(isinstance(prior, dict) and prior.get('state') == 'acknowledged'
            and all(prior.get(key) == row.get(key) for key in same_job)
            and journal_module._valid_hash(prior.get('receiptHash')),
            'Earlier acknowledgement is not an exact accepted same-job attempt')
    _require(not any(token != entry.token and other.get('playerHash') == row['playerHash']
        and other.get('state') in journal_module._PENDING and token not in entry.acknowledged
        for token, other in rows.items()), 'Another account attempt remains quarantined')
    now = getattr(runtime, 'native_coliseum_current_timestamp', None)
    if entry.live_clock is not None:
        now = live_clock_module.validate_runtime(entry.live_clock, runtime)
    _require(type(now) is int and now < row['closesAt'], 'Quarantined Coliseum entry window has closed')


def _snapshot(runtime):
    """Seal the complete current ordered gameplay graph, including aliases.

    The runner's strict projection excludes only its immutable catalogue,
    diagnostic trace and per-entry-reset interpreter budget. It retains all
    actions, queues, selected targets, callbacks, original entry, score,
    settings, capture inputs, records, indices and RNG; never normalize record
    order when sealing the actual bytes prepared at this terminal boundary.
    """
    return execution._gameplay_checkpoint(runtime)


@dataclass(frozen=True)
class PreparedColiseumFinish:
    payload: bytes = field(repr=False)
    native_outcome: int
    protocol_outcome: int
    score: int
    entry_hash: str
    send_state: int
    blockers: tuple
    can_submit: bool
    runtime_identity: int = field(repr=False)
    final_snapshot: object = field(repr=False)
    entry: EntryBinding | None = field(repr=False)


# Immutable result/entry records may survive an idle helper reload. Their
# fixed schemas contain no resolver methods requiring descriptor refresh.
if _previous_entry is not None:EntryBinding = _previous_entry
if _previous_prepared is not None:PreparedColiseumFinish = _previous_prepared
del _previous_entry, _previous_prepared


def validate_prepared(runtime, value):
    """Recheck immediately before a caller's separately owned transport step."""
    _require(isinstance(value, PreparedColiseumFinish) and value.can_submit,
             'A complete runtime-bound Coliseum result is required')
    _require(value.runtime_identity == id(runtime) and _snapshot(runtime) == value.final_snapshot,
             'Gameplay changed after the native final capture')
    _require(lifecycle.pending_state(runtime.turn_machine) == value.send_state,
             'Native result send boundary changed after capture')
    _require(value.entry is not None and value.entry.live_clock is not None,
             'An actual executed real battle clock is required before submission')
    _validate_entry(runtime, value.entry)
    return value.payload


def _runtime(runtime, report, combat_settings, finish_settings, event_window):
    _require(isinstance(runtime, combat.CombatRuntime) and type(report) is dict and report.get('runtime') is runtime,
             'The exact executed Coliseum runner report is required')
    _require(report.get('prepared') is True and report.get('bootstrapComplete') is True
        and report.get('completedEncounter') is True and report.get('blockers') == [],
        'Complete executed bootstrap, turns and terminal callbacks are required')
    _require(runtime.data.get('version') == configuration.DATA_VERSION
        and runtime.native_input_connected is True and runtime.native_input_battle_type == 11,
        'Actual version-qualified native type11 runtime is required')
    _require(getattr(runtime, 'native_coliseum_bootstrap_complete', False) is True
        and runtime.opening_applied and any(row.get('action') == 'native opening move completed' for row in runtime.trace),
        'Terminal state has no complete native bootstrap/opening-move provenance')
    machine = runtime.turn_machine
    _require(machine is not None and machine.status in (1, 2, 3, 4) and machine.override in (0, 1, 3)
        and machine.core_status == 0 and not machine.has_quit and machine.processing_state is None
        and (machine.immediate_state == 42 or machine.immediate_state is None and lifecycle.pending_state(machine) == 44),
        'Actual pending native terminal42/44 checkpoint is required')
    try:terminal=execution.terminal_boundary_ready(runtime,require_recording=True)
    except ValueError as error:raise UnsupportedColiseumFinish(str(error)) from error
    _require(terminal,'A terminal integer cannot substitute for actual native turn-condition completion')
    _require(runtime._active_tape is None and not runtime._event_depth and not runtime._pending_death_lifecycle()
        and not runtime.outcome, 'Native gameplay callbacks or scripted status remain unresolved')
    _require(isinstance(combat_settings, settings.CombatSettings) and type(combat_settings) is not settings.FinishSettings
        and isinstance(finish_settings, settings.FinishSettings), 'Actual typed combat and finish settings are required')
    held = getattr(runtime, 'native_coliseum_settings', None)
    _require(held is not None and held.metadata_version == combat_settings.metadata_version == finish_settings.metadata_version
        and dict(held.values) == combat_settings.values, 'Final settings differ from the executed native configuration')
    _require(getattr(runtime, 'native_coliseum_event_window', None) == event_window,
             'Final event/timer context differs from the executed bootstrap')
    elapsed = getattr(runtime, 'native_coliseum_elapsed_seconds', None)
    start = getattr(runtime, 'native_coliseum_start_timestamp', None)
    now = getattr(runtime, 'native_coliseum_current_timestamp', None)
    _require(type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed >= 0
        and type(start) is int and start == event_window.server_time
        and type(now) is int and now == start + math.floor(elapsed)
        and elapsed < event_window.review_time - start,
        'Actual modeled native record/statistics clock or event window is unavailable')
    threshold = combat_settings.values['ColiseumTimerDisplaySeconds']
    _require(event_window.review_time - start >= threshold and any(
        row.get('action') == 'native untimed Coliseum OnEncounterStart'
        and row.get('timerStarted') is False and row.get('timerDisplaySeconds') == threshold for row in runtime.trace),
        'Only the source-qualified initialized untimed Coliseum timer branch is admitted')
    recorder = getattr(runtime, 'native_recording', None)
    _require(isinstance(recorder, recording.NativeRecorder), 'Native callback record controller is required')
    recorder.validate()
    _require(recorder.version == finish_settings.version == runtime.data['version']
        and recorder.metadata_version == finish_settings.metadata_version
        and recorder.segmented_content_version == finish_settings.segmented_content_version,
        'Native record controller differs from the executed finish metadata')
    expected_callbacks = frozenset(('ability', 'effect', 'condition', 'auto-trigger',
        'persistent-application', 'expiry-null-parent-gate', 'damage', 'recovery',
        'opening', 'round', 'encounter-start', 'encounter-end'))
    _require(recorder.connected_callbacks == expected_callbacks and recorder.invocations
        and recorder.invocations[0][1] == 0,
        'Native recording did not cover the complete fresh gameplay callback sequence')
    if recorder.logging_flags['LogDamageRecordsToServer']:
        _require(sum(isinstance(row, translation.DamageRecord) for row in recorder.records)
            == sum(row.get('action') == 'damage' for row in runtime.trace),
            'An executed native damage callback is absent from the record list')
    if recorder.logging_flags['LogOpeningMoveRecordsToServer']:
        _require(sum(isinstance(row, translation.OpeningMoveRecord) for row in recorder.records)
            == sum(row.get('action') == 'native opening move completed' for row in runtime.trace),
            'An executed native opening callback is absent from the record list')
    _require(recorder.logging_flags == finish_settings.values and recorder.start_timestamp == start
        and recorder.current_timestamp == now, 'Native record filter/clock capture changed during gameplay')
    point_source = getattr(runtime, 'native_coliseum_points', None)
    _require(isinstance(point_source, encounter.InitializedPoints)
        and point_source.score is runtime.native_coliseum_score
        and point_source.squad_blackboards is runtime.native_squad_blackboards
        and isinstance(runtime.native_coliseum_score, scores.ScoreAccumulator)
        and runtime.native_coliseum_score.points is not None
        and runtime.native_coliseum_score._battle_data == runtime.native_original_battle_data,
        'Actual executed score and original entry/controller binding are required')
    configuration.validate_bound(runtime.native_coliseum_configuration, runtime.data['version'], 11,
        runtime.native_input_mission, runtime.native_battle_data_encounter_id)
    _require(runtime.native_coliseum_configuration.encounter_id == '1'
        and runtime.native_coliseum_configuration.node in enemy_inputs.ENCOUNTERS
        and runtime.native_coliseum_configuration.mission in qualification.playable_missions(
            runtime.native_coliseum_configuration.node),
        'Only the source-qualified single-encounter boss and party are admitted')
    players = runtime.native_targeting.members['player']
    _require(len(players) == 5
        and enemy_inputs.matches_runtime(runtime, runtime.native_input_mission['node'])
        and set(runtime.native_input_units) == set(runtime.units)
        and {runtime.native_input_units[key]['definition'].split(':', 1)[0] for key in players}
            == {'MOROFF', 'SAWGERRERA', 'PAO', 'K2SO', 'BAZEMALBUS'}
        and all(unit.summoned is False and unit.transformed is False and unit.squad_role != 5
                for unit in runtime.units.values()),
        'Native final membership differs from the admitted minimal ordinary party')
    _require(runtime.native_death_mode.factory_flags == 1
        and runtime.native_heal_mode.factory_flags == 1
        and runtime.native_heal_mode.view_type == 'NoOpBattleView',
        'Actual headless/no-game-events/no-op-view gameplay profile is required')
    _require(getattr(runtime, 'native_coliseum_domain_type', None) == 'BattleDomainController'
        and getattr(runtime, 'native_coliseum_domain_record_subscribers', None) == (),
        'Actual fresh native domain has unqualified record listeners')
    # Native TurnOffManualMode1C33320 returns immediately when the retained
    # module.IsManualTargetingMode is false. Ctor1C33F23/31 derives that flag
    # from AutoBattleController status0; the admitted runner executes status1
    # with no UI/manual-target calls, so there is no missing target reset.
    _require(getattr(runtime, 'native_coliseum_auto_status', None) == 1
        and getattr(runtime, 'native_manual_targeting', None) is False,
        'Actual automatic targeting mode is required for terminal cleanup')


def _complete_round(runtime):
    rs = runtime.round_state; machine = runtime.turn_machine; recorder = runtime.native_recording
    state = round_end.RoundEndState(rs.turn_count, rs.player_turn_count, rs.opponent_turn_count,
        rs.move_started, recorder.record_index, recorder.start_timestamp)
    def unit(identity):
        value = runtime.units[identity]
        return round_end.RoundEndUnit(runtime._statistics_unit(identity).unit_id,
            0 if value.side == 'player' else 1, value.unload_on_turn_end, value.remove_on_turn_end)
    current = None if machine.current_unit is None else unit(machine.current_unit)
    members = [unit(identity) for side in ('player', 'opponent') for identity in runtime.native_targeting.members[side]]
    def sync():
        rs.turn_count = state.turn_count; rs.player_turn_count = state.player_turn_count
        rs.opponent_turn_count = state.opponent_turn_count; rs.move_started = state.move_started
    def should_log():
        sync(); recorder.invoke('BattleRoundIncrementedRecordDO'); return False
    def emit(event, associate):
        sync(); runtime._emit(event, associate)
        _require(not runtime._pending_death_lifecycle(), 'End-round death continuation remains unresolved')
    def unsupported(*args):raise UnsupportedColiseumFinish('Native round-end removal/unload is not admitted')
    round_end.end_round(round_end.RoundEndProfile(False, True, 1,
        ('BattleConditionPriorityController.OnRoundEnded',)), state,
        round_end.RoundEndContext(current, members), should_log_round=should_log,
        read_timestamp=lambda: recorder.current_timestamp, add_round_record=unsupported,
        dispatch_condition=emit, unload_unit=unsupported, remove_unit=unsupported)
    sync(); rs.started = False; rs.pending_owner = None; rs.turn_owner = None
    rs.selected_owner = None; rs.clock_advanced = False
    runtime.native_round_record_index = recorder.record_index
    runtime.trace.append(dict(action='native Coliseum OnEncounterFinish executed', timerSource=0, timeRanOut=False))
    machine.next_state = 45


def _discharge(runtime):
    """Only exact completed constructor work can remove its own blocker."""
    pending = runtime.initialization_blockers
    _require(type(pending) is list and all(type(row) is str for row in pending),
             'Actual initialization blockers must be retained')
    completed = {f'Pending native opening unique: {ability}' for owner, ability in runtime.opening_applied}
    completed.add('Native opening, complete turn execution and terminal reporting have not been executed by this constructor')
    unknown = [row for row in pending if row not in completed]
    _require(not unknown, 'Unresolved initialization work remains: ' + '; '.join(unknown))
    runtime.initialization_blockers = []


def complete(report, *, combat_settings, finish_settings, event_window,
             capture_state_inputs, capture_statistics_inputs, capture_metadata, entry=None):
    """Execute terminal gameplay atomically, then compose actual type11 bytes.

    A diagnostic without entry context and its executed real clock remains
    non-submittable. Every enabled record is an actual callback DTO;
    statistics/state are independently read from the completed runtime.
    Neither desired score nor outcome is accepted.
    """
    runtime = report.get('runtime') if type(report) is dict else None
    _runtime(runtime, report, combat_settings, finish_settings, event_window)
    _require(all(callable(fn) for fn in (capture_state_inputs, capture_statistics_inputs, capture_metadata)),
             'Complete runtime-bound native capture providers are required')
    if entry is not None:_validate_entry(runtime, entry)
    shadow = runtime._copy(); machine = shadow.turn_machine
    if machine.immediate_state == 42:update.enter_encounter_end(shadow); machine = shadow.turn_machine
    _require(lifecycle.pending_state(machine) == 44, 'Native State44 is not pending')
    shadow._active_tape = combat.SeededAbilityDecisions(shadow.native_rng, shadow.trace); shadow._event_budget = 4096
    _complete_round(shadow)
    #45: BattleCinematicNoOpController has no pending cutscene;46: the
    #source-qualified headless layout has no live panned-camera continuation.
    shadow.trace.append(dict(action='native Coliseum presentation45/46 executed', nextState=47))
    machine.next_state = 47
    #EndEncounter common operations precede its fresh effective-status read.
    shadow.native_encounter_over = True; shadow.native_time_scale = 1.0
    shadow.native_manual_targeting = False
    shadow.trace.append(dict(action='native headless encounter common operations executed',
        pauseController='BattlePauseNoOpController', view='NoOpBattleView', timerSource=0))
    shadow.trace.append(dict(action='native Coliseum OnEncounterFinish executed', timerSource=0, timeRanOut=False))
    players = shadow.native_targeting.members['player']; values = combat_settings.values
    mode = recovery.RecoveryMode(1, 'BattleUnitControllerPvePlayerModule', 'NoOpBattleView', 1,
        values['UnitHealthRecoveryPercentPerEncounter'], values['UnitShieldRecoveryPercentPerEncounter'],
        values['BlackboardRecentRecoverContextValue'])
    shadow.configure_native_encounter_recovery(mode,
        {identity: shadow.native_heal_admissions[identity] for identity in players},
        {identity: shadow.native_heal_blackboard_bounds[identity] for identity in players})
    decision = stages.end_decision(machine.status, machine.override, shadow.native_current_encounter_id, 1)
    _require(not decision.continuing, 'Unexpected continuing Coliseum encounter')
    if decision.process_recovery:
        shadow._process_native_encounter_recovery()
        shadow.native_current_encounter_id = decision.encounter_id
    shadow.native_encounter_route_status = decision.status
    recording.invoke(shadow, 'BattleEncounterEndedRecordDO')
    #Factory flag1 has no game-event dispatch; no encounter-ended gameplay
    #delegate occurs on this final (noncontinuing) branch.
    machine.next_state = int(decision.state)
    machine.core_status = {48: 3, 49: 2, 50: 1}[machine.next_state]
    if machine.next_state == 50:shadow._process_native_encounter_recovery()
    machine.next_state = 134
    #134 captured+1 ->135 EvaluateOutcome; IsPvP=false; headless start branch.
    start_state = {1: 90, 2: 114, 3: 108}[machine.core_status]
    send_state = {90: 93, 114: 116, 108: 110}[start_state]
    machine.next_state = send_state; shadow._active_tape = None
    _require(not shadow._event_depth and not shadow._pending_death_lifecycle(),
             'Terminal cleanup produced unresolved native gameplay callbacks')
    shadow.trace.append(dict(action='native Coliseum terminal gameplay completed',
        coreStatus=machine.core_status, sendState=send_state, recoveryCount=2 if decision.process_recovery else 0))
    shadow.battle_statistics.finalize_enemy_deaths(); shadow.battle_tracking.finalize_stats()
    metadata = capture_metadata(shadow)
    required = {'star_override_count', 'is_editor', 'crash_recovery', 'timed_out',
                'pending_operations', 'rounds', 'records'}
    _require(type(metadata) is dict and set(metadata) == required, 'Complete native finish metadata is required')
    _require(all(metadata[name] is False for name in ('is_editor', 'crash_recovery', 'timed_out'))
        and metadata['pending_operations'] == () and metadata['rounds'] == (),
        'Only the ordinary untimed non-recovery native Coliseum finish is admitted')
    _require(type(metadata['records']) is tuple and metadata['records'] == recording.records(shadow),
             'Final records differ from executed native callback objects')
    stars = metadata['star_override_count']
    _require(type(stars) is int and 0 <= stars <= 3, 'Actual native prior-progress star override is required')
    statistics_inputs = capture_statistics_inputs(shadow)
    _require(isinstance(statistics_inputs, CaptureInputs), 'Actual complete statistics inputs are required')
    statistics = capture_statistics(shadow, statistics_inputs)
    state_inputs = capture_state_inputs(shadow)
    _require(type(state_inputs) is dict and set(state_inputs) == CAPTURE_FIELDS,
             'Complete runtime-bound native final-state inputs are required')
    for key, attribute in (('encounter_id', 'native_current_encounter_id'),
        ('battle_data_encounter_id', 'native_battle_data_encounter_id'), ('battle_seed', 'native_battle_seed')):
        _require(state_inputs[key] == getattr(shadow, attribute), 'Final-state native identity changed: ' + key)
    state = capture_runtime_state(shadow, **state_inputs)
    translated = translation.translate_records(metadata['records'], logging_flags=finish_settings.values,
                                               version=shadow.data['version'])
    outcome = native_outcome(machine.status, machine.override)
    _require(outcome in (0, 1, 3), 'Retreat/forfeit is not an executed terminal Coliseum outcome')
    proto = {0: 1, 1: 2, 3: 4}[outcome]
    payload = encode('BattleFinishRequest', dict(battleOutcome=proto, isEditor=False,
        battleTimedOut=False, type=11, appCrashRecovery=False, progress=1 if stars == 0 else stars + 4,
        submitResults=True, battleRound=(), battleRecord=translated))
    payload += wire_field(2, state.proto(battle_type=11, won=outcome == 0, pending_operations=()))
    payload += wire_field(10, encode('BattleCriteriaStats', statistics))
    payload += shadow.native_coliseum_score.serialize(shadow.native_original_battle_data)
    _discharge(shadow)
    shadow.trace.append(dict(action='native Coliseum finish request prepared', score=shadow.native_coliseum_score.points,
        records=len(translated), resultSubmitted=False))
    if entry is not None:_validate_entry(runtime, entry)
    #Commit only after every gameplay callback and independent capture passed.
    runtime.__dict__.update(shadow.__dict__)
    blockers = (() if entry is not None and entry.live_clock is not None else
        ('Actual quarantined account entry context is required',) if entry is None else
        ('Actual executed real battle clock is required before submission',))
    value = PreparedColiseumFinish(payload, outcome, proto, runtime.native_coliseum_score.points,
        _sha(runtime.native_original_battle_data), send_state, blockers, not blockers,
        id(runtime), _snapshot(runtime), entry)
    return value
