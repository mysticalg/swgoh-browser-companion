"""Static-source BattleFsm State31..34 and opening-move adapters.

Native code is never executed. This module orders functional callbacks; it
does not choose an AI move, skip leader abilities or report a battle result.
The caller owns transaction rollback and consuming queued FSM transitions.
"""
from collections.abc import Callable
from dataclasses import dataclass, replace

from journey_damage import f32
from journey_lifecycle import TurnMachine
from journey_turns import ActionState, RoundState, action_span, action_count


class UnsupportedOpeningStage(ValueError):
    pass


@dataclass(frozen=True)
class OpeningStageProfile:
    layout_type: str
    view_type: str
    event_dispatch_type: str
    combat_module_type: str
    combat_type: int
    timer_never_started: bool
    quality_level_count: int
    render_actor_turn: bool
    multi_marker_logging: bool
    relic_delta_enabled: bool
    era_delta_enabled: bool
    attempted_to_reset_lock: bool

    def validate(self):
        if (self.layout_type, self.view_type, self.event_dispatch_type,
                self.combat_module_type) != ('BattleLayout', 'NoOpBattleView',
                'NoOpGameEventDispatch', 'BattleControllerCombatTypeCharacterModule'):
            raise UnsupportedOpeningStage('Actual native layout/no-op presentation profile is required')
        if type(self.combat_type) is not int or self.combat_type != 1:
            raise UnsupportedOpeningStage('Actual protocol character combat type is required')
        flags = (self.timer_never_started, self.render_actor_turn,
                 self.multi_marker_logging, self.relic_delta_enabled,
                 self.era_delta_enabled, self.attempted_to_reset_lock)
        if any(type(value) is not bool for value in flags):
            raise UnsupportedOpeningStage('Actual native feature/timer/lock flags are absent')
        if not self.timer_never_started:
            raise UnsupportedOpeningStage('Registered battle timer observers are not implemented here')
        if type(self.quality_level_count) is not int or not 0 <= self.quality_level_count < 2:
            raise UnsupportedOpeningStage('Quality-level auto-fallback must be separately implemented')
        if any((self.multi_marker_logging, self.relic_delta_enabled,
                self.era_delta_enabled, self.attempted_to_reset_lock)):
            raise UnsupportedOpeningStage('Active marker/delta/debug presentation branches are not admitted')


@dataclass
class OpeningUnit:
    id: str
    owner: int
    unit_class: int
    health: int
    fled: bool
    action_min: int
    action_max: int
    suppress_death_sequence: bool
    bonus_moves_given: dict
    queued_moves: list
    speed_fill: float = 0.0
    speed_overflow: float = 0.0
    enemy_target: str | None = None

    def validate(self):
        if not isinstance(self.id, str) or not self.id:
            raise UnsupportedOpeningStage('Native actor identity is absent')
        if type(self.owner) is not int or self.owner not in (0, 1):
            raise UnsupportedOpeningStage('Native actor owner is absent')
        if type(self.unit_class) is not int or self.unit_class != 0:
            raise UnsupportedOpeningStage('This adapter admits actual standard-class characters only')
        if type(self.health) is not int or not -(1 << 31) <= self.health < (1 << 31):
            raise UnsupportedOpeningStage('Native signed32 current health is absent')
        if type(self.fled) is not bool or type(self.suppress_death_sequence) is not bool:
            raise UnsupportedOpeningStage('Native flee/death-component observations are absent')
        if not isinstance(self.bonus_moves_given, dict) or not isinstance(self.queued_moves, list):
            raise UnsupportedOpeningStage('Native bonus-counter/move-queue input is absent')
        action_span(self.action_min, self.action_max)


@dataclass
class OpeningContext:
    current_unit: OpeningUnit | None
    all_units: list
    all_version: int = 0


@dataclass
class OpeningContinuation:
    source_state: int
    completion_count: int = 0

    @property
    def pending(self):
        return self.completion_count == 0


def _callbacks(*callbacks):
    if any(not callable(value) for value in callbacks):
        raise UnsupportedOpeningStage('A functional native opening-stage callback is absent')


def _context(profile, machine, context):
    if not isinstance(profile, OpeningStageProfile) or not isinstance(machine, TurnMachine):
        raise UnsupportedOpeningStage('Explicit opening profile/machine is required')
    profile.validate()
    if not isinstance(context, OpeningContext) or not isinstance(context.all_units, list):
        raise UnsupportedOpeningStage('Native current-unit/all-controller context is absent')
    if type(context.all_version) is not int:
        raise UnsupportedOpeningStage('Native all-controller list version is absent')
    current = context.current_unit
    if not isinstance(current, OpeningUnit) or machine.current_unit != current.id:
        raise UnsupportedOpeningStage('Actual native CurrentUnit is absent or inconsistent')
    current.validate()
    return current


def prelude_state(profile: OpeningStageProfile, machine: TurnMachine,
                  context: OpeningContext, source_state: int, turn_count: int, *,
                  encounter_start_leader_delay, perform_leader_phase: Callable,
                  send_game_event: Callable, request_state: Callable):
    """Run one State31/32/33 handler, preserving a real leader continuation.

    perform_leader_phase(delay, on_finished) must execute the supported native
    leader graph, or raise; an empty phase can invoke on_finished immediately.
    A returned pending continuation is not proof that the phase has finished.
    The callback captures source_state, as native closure1ADAFE0 does.
    """
    _context(profile, machine, context)
    _callbacks(perform_leader_phase, send_game_event, request_state)
    if type(source_state) is not int or source_state not in (31, 32, 33):
        raise UnsupportedOpeningStage('Only native State31/32/33 is admitted')
    if type(turn_count) is not int or not -(1 << 31) <= turn_count < (1 << 31):
        raise UnsupportedOpeningStage('Actual native total turn count is absent')
    continuation = OpeningContinuation(source_state)

    def finish():
        continuation.completion_count += 1
        # This requests, rather than recursively executing, the next handler.
        return request_state(machine, source_state + 1)

    if source_state == 31:
        # BattleLayout.PanToCurrentUnit1235A92..AA8 invokes its callback
        # synchronously for standard class0, without camera-pivot inspection.
        finish()
    elif source_state == 32:
        if turn_count == 0:
            if type(encounter_start_leader_delay) not in (int, float):
                raise UnsupportedOpeningStage('Captured EncounterStartLeaderAbilityDelay is absent')
            try:
                delay = f32(encounter_start_leader_delay)
            except (TypeError, ValueError, OverflowError):
                raise UnsupportedOpeningStage('Native first-turn leader delay is not finite') from None
        else:
            delay = 0.0
        perform_leader_phase(delay, finish)
    else:
        send_game_event(7)
        finish()
    return continuation


def start_unit_turn(profile: OpeningStageProfile, machine: TurnMachine,
                    round_state: RoundState, context: OpeningContext,
                    actions: dict, *, set_active_unit_stunned: Callable,
                    read_auto_status: Callable, show_actor_turn: Callable,
                    record_turn_statistics: Callable, next_int: Callable,
                    dispatch_condition: Callable, calculate_current_target: Callable,
                    trigger_turn_started: Callable, request_state: Callable):
    """Run StartUnitTurn19B1190 through its authentic living/dead boundary.

    record_turn_statistics(actor) must implement BattleStatController.TurnStarted
    INCLUDING its nested BattleStatTrackingController.TurnStarted; neither is
    an optional UI callback. dispatch_condition(25, actor) completes the whole
    native owner-scoped START_OF_TURN group. Targeting must use the real target
    RNG/pool, not a guessed enemy. next_int is the battle RNG, even for bound1.
    """
    _context(profile, machine, context)
    _callbacks(set_active_unit_stunned, read_auto_status, show_actor_turn,
               record_turn_statistics, next_int, dispatch_condition,
               calculate_current_target, trigger_turn_started, request_state)
    if not isinstance(round_state, RoundState) or not isinstance(actions, dict):
        raise UnsupportedOpeningStage('Native round/action state is absent')
    if any(type(value) is not int or value not in range(6)
           for value in (machine.status, machine.override)):
        raise UnsupportedOpeningStage('Native encounter/override status is absent')
    for unit in context.all_units:
        if not isinstance(unit, OpeningUnit):
            raise UnsupportedOpeningStage('Native all-controller unit is absent')
        unit.validate()

    set_active_unit_stunned(False)  # IBattleController slot12,19B1290.
    round_state.end_reached = False
    round_state.counter_pending = True
    auto = read_auto_status()
    if type(auto) is not int or auto not in (0, 1, 2):
        raise UnsupportedOpeningStage('Native auto status is absent')
    #19B1373 captures the actor after the core setter and auto query, before
    # the optional actor-turn view callback and all-controller enumeration.
    actor = context.current_unit
    if not isinstance(actor, OpeningUnit) or not isinstance(actions.get(actor.id), ActionState):
        raise UnsupportedOpeningStage('Native actor/action state is absent after auto query')
    actor.validate()
    if profile.render_actor_turn:
        show_actor_turn(actor, auto == 0)

    # ResetBonusMovesGiven1C49DC0 on ALL controllers, including recently
    # summoned/dead actors. This is not counter phase's smaller subset.
    version, members = context.all_version, tuple(map(id, context.all_units))
    for unit in context.all_units:
        if context.all_version != version or tuple(map(id, context.all_units)) != members:
            raise UnsupportedOpeningStage('Native all-controller enumeration was invalidated')
        unit.bonus_moves_given.clear()
    record_turn_statistics(actor)

    # SetReadyToMove writes READY/awaiting/action count/clears moves BEFORE
    # drawing the action budget. A failed RNG must not silently skip the draw.
    actions[actor.id] = replace(actions[actor.id], move_state=0,
        awaiting_opening=True, actions=0, queued=0)
    actor.queued_moves.clear()
    bound = action_span(actor.action_min, actor.action_max)
    draw = next_int(bound)
    maximum = action_count(actor.action_min, actor.action_max, draw)
    actions[actor.id] = replace(actions[actor.id], maximum=maximum)
    dispatch_condition(25, actor)
    # The returned target is written to THIS captured actor, even if the
    # condition or target selector changed context.CurrentUnit in a callback.
    target = calculate_current_target(actor)
    if target is not None and (not isinstance(target, str) or not target):
        raise UnsupportedOpeningStage('Native nullable target identity is absent')
    actor.enemy_target = target

    if actor.health > 0:
        trigger_turn_started()
        return dict(bound=bound, draw=draw, maximum=maximum,
                    boundary='TriggerTurnStarted', requestedState=None)
    # Native skips death-wait state requests only on terminal2/3/4 status.
    if machine.status in (2, 3, 4) or machine.override in (2, 3, 4):
        return dict(bound=bound, draw=draw, maximum=maximum,
                    boundary='terminal-death', requestedState=None)
    requested = 37 if actor.suppress_death_sequence else 36
    request_state(machine, requested)
    return dict(bound=bound, draw=draw, maximum=maximum,
                boundary='death-sequence', requestedState=requested)


def resume_waiting_for_revive(profile, machine, context, source_state, *, may_proceed,
                             trigger_turn_started, request_state):
    """Native State36, ProcessState19AAF32..63; no invented revival.

    EncounterMayProceed19B82A0 owns readiness. False yields a real frame and
    requests36 again; true calls the ordinary TriggerTurnStarted19BABE0.
    This handler never replays SOT, resets quotas or draws an action budget.
    """
    _context(profile, machine, context)
    if type(source_state) is not int or source_state != 36 or type(may_proceed) is not bool:
        raise UnsupportedOpeningStage('Actual State36 and native readiness are required')
    _callbacks(trigger_turn_started, request_state)
    if may_proceed:
        trigger_turn_started()
        return dict(boundary='TriggerTurnStarted', requestedState=None)
    machine.skip_frame_on_next_update = True
    request_state(machine, 36)
    return dict(boundary='awaiting native idle state', requestedState=36)


def trigger_opening_turn(profile: OpeningStageProfile, machine: TurnMachine,
                         context: OpeningContext, *, read_auto_status: Callable,
                         manual_turn_eligible: Callable, is_stunned: Callable,
                         start_ability_select: Callable, notify_speed: Callable,
                         start_player_move: Callable):
    """TriggerTurnStarted19BABE0 manual gate or fill/overflow reset path."""
    _context(profile, machine, context)
    _callbacks(read_auto_status, manual_turn_eligible, is_stunned,
               start_ability_select, notify_speed, start_player_move)
    auto = read_auto_status()
    eligible = manual_turn_eligible()  # Queried even in an automatic mode.
    if type(auto) is not int or auto not in (0, 1, 2) or type(eligible) is not bool:
        raise UnsupportedOpeningStage('Actual native auto/manual-eligibility result is absent')
    if auto == 0 and eligible:
        actor = context.current_unit
        if actor is None:
            raise UnsupportedOpeningStage('Native manual actor is absent')
        if actor.health > 0:
            stunned = is_stunned(actor)
            if type(stunned) is not bool:
                raise UnsupportedOpeningStage('Actual native paralysis query is absent')
            if not stunned and not actor.fled:
                start_ability_select()
                return 'manual-selection'
    actor = context.current_unit
    if actor is None:
        raise UnsupportedOpeningStage('Native nonmanual actor is absent')
    actor.speed_fill = 0.0
    notify_speed(actor)  # SetSpeedFill invokes presentation before overflow.
    # The original re-reads CurrentUnit after the callback.
    actor = context.current_unit
    if actor is None:
        raise UnsupportedOpeningStage('Native actor disappeared during speed notification')
    actor.speed_overflow = 0.0
    start_player_move()
    return 'opening-move'


def start_player_opening_move(profile: OpeningStageProfile, machine: TurnMachine,
                              round_state: RoundState, context: OpeningContext,
                              actions: dict, *, hide_current_messaging: Callable,
                              start_ability_view: Callable, is_stunned: Callable,
                              do_move: Callable, send_game_event: Callable,
                              evaluate_turn: Callable):
    """StartPlayerUnitMove19B1B60; actual input-provider execution is required.

    do_move(actor, on_move_type) performs a genuine supported opening move.
    The callback only emits the native player-side game event5/6; it is NOT a
    request to synthesize an ability or declare a successful move. Ability
    execution itself clears AwaitingOpeningMove via PerformOpeningMove.
    """
    _context(profile, machine, context)
    _callbacks(hide_current_messaging, start_ability_view, is_stunned,
               do_move, send_game_event, evaluate_turn)
    if not isinstance(round_state, RoundState) or not isinstance(actions, dict):
        raise UnsupportedOpeningStage('Native opening round/action state is absent')
    round_state.move_started = True
    hide_current_messaging()
    start_ability_view()
    actor = context.current_unit
    if not isinstance(actor, OpeningUnit) or not isinstance(actions.get(actor.id), ActionState):
        raise UnsupportedOpeningStage('Native opening current-unit/action state is absent')
    machine.last_unit = actor.id
    stunned = False
    if actor.health > 0:
        stunned = is_stunned(actor)
        if type(stunned) is not bool:
            raise UnsupportedOpeningStage('Actual native paralysis query is absent')
    if actor.health <= 0 or stunned or actor.fled:
        actions[actor.id] = replace(actions[actor.id], awaiting_opening=False)
        return evaluate_turn()

    def on_move_type(move_type):
        if type(move_type) is not int or move_type not in range(9):
            raise UnsupportedOpeningStage('Native input-provider move type is absent')
        if actor.owner == 0:
            send_game_event(6 if move_type == 1 else 5)

    return do_move(actor, on_move_type)
