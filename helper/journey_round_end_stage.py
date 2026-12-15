"""Static-source EndRound19B2700 adapter for State39 and State44.

No native code is executed by this module. Record/condition/cleanup callbacks
are explicit functional boundaries. The caller owns transaction/continuation
and must not replace unavailable callbacks with guessed successful results.
"""
from dataclasses import dataclass
from collections.abc import Callable


class UnsupportedRoundEnd(ValueError):
    pass


def signed32(value):
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)


def signed64(value):
    return (value + (1 << 63)) % (1 << 64) - (1 << 63)


@dataclass(frozen=True)
class RoundEndProfile:
    was_shutdown: bool
    timer_never_started: bool
    combat_type: int  # Protocol character1/ship2; native character0/ship1.
    round_ended_subscribers: tuple

    def validate(self):
        if type(self.was_shutdown) is not bool or type(self.timer_never_started) is not bool:
            raise UnsupportedRoundEnd('Explicit native shutdown/timer observations are required')
        if self.was_shutdown or not self.timer_never_started:
            raise UnsupportedRoundEnd('Shutdown or previously registered timer observers are not admitted')
        if type(self.combat_type) is not int or self.combat_type not in (1, 2):
            raise UnsupportedRoundEnd('Native combat type is absent')
        if self.round_ended_subscribers != ('BattleConditionPriorityController.OnRoundEnded',):
            raise UnsupportedRoundEnd('The actual native RoundEnded observer set is not supported')


@dataclass
class RoundEndUnit:
    id: str
    owner: int | None
    unload_on_turn_end: bool | None
    remove_on_turn_end: bool | None

    def identity(self):
        if not isinstance(self.id, str) or not self.id:
            raise UnsupportedRoundEnd('Native unit identity is absent')

    def native_owner(self):
        self.identity()
        if type(self.owner) is not int or self.owner not in (0, 1):
            raise UnsupportedRoundEnd('Native current-unit owner is absent')
        return self.owner


@dataclass
class RoundEndContext:
    current_unit: RoundEndUnit | None
    main_units: list
    main_version: int = 0


@dataclass
class RoundEndState:
    turn_count: int
    player_turn_count: int
    opponent_turn_count: int
    move_started: bool
    record_index: int
    battle_start_time: int | None = None


_previous_round_record = globals().get('RoundIncrementRecord')


@dataclass(frozen=True)
class RoundIncrementRecord:
    unit: str
    owner: int
    turn_count: int
    record_index: int
    elapsed_time: int
    from_cheat: bool = False


if _previous_round_record is not None:RoundIncrementRecord = _previous_round_record
del _previous_round_record


def end_round(profile: RoundEndProfile, state: RoundEndState,
              context: RoundEndContext, *, should_log_round: Callable,
              read_timestamp: Callable, add_round_record: Callable,
              dispatch_condition: Callable, unload_unit: Callable,
              remove_unit: Callable):
    """Run the source-backed admitted EndRound body; CurrentUnit may be null.

    dispatch_condition(protocol_id, associated_unit) must complete a whole
    native grouped dispatch before returning. Cleanup callbacks implement the
    actual operations or raise UnsupportedRoundEnd; their predicates alone
    are not evidence that unloading/removal has been implemented.
    """
    if not isinstance(profile, RoundEndProfile) or not isinstance(state, RoundEndState) or not isinstance(context, RoundEndContext):
        raise UnsupportedRoundEnd('Explicit native round-end state is required')
    profile.validate()
    if not isinstance(context.main_units, list) or type(context.main_version) is not int:
        raise UnsupportedRoundEnd('The actual native main-unit list is required')
    callbacks = (should_log_round, read_timestamp, add_round_record,
                 dispatch_condition, unload_unit, remove_unit)
    if any(not callable(callback) for callback in callbacks):
        raise UnsupportedRoundEnd('A functional native round-end callback is absent')
    for value in (state.turn_count, state.player_turn_count,
                  state.opponent_turn_count, state.record_index):
        if type(value) is not int or not -(1 << 31) <= value < (1 << 31):
            raise UnsupportedRoundEnd('Native signed32 round/record counters are absent')
    if type(state.move_started) is not bool:
        raise UnsupportedRoundEnd('Native move-started latch is absent')
    current = context.current_unit
    if current is not None and not isinstance(current, RoundEndUnit):
        raise UnsupportedRoundEnd('Native nullable CurrentUnit is absent')
    owner = 0 if current is None else current.native_owner()
    #19B27A4 occurs before the shutdown gate; shutdown is explicitly rejected.
    state.turn_count = signed32(state.turn_count + 1)
    if owner == 1:
        state.opponent_turn_count = signed32(state.opponent_turn_count + 1)
    else:
        #19B282C also executes for a null current unit.
        state.player_turn_count = signed32(state.player_turn_count + 1)
    if current is not None:
        # Native captures the UnitDO/owner/turn-count before its filter call.
        unit_id, record_owner, round_count = current.id, current.native_owner(), state.turn_count
        logging = should_log_round()
        if type(logging) is not bool:
            raise UnsupportedRoundEnd('Native round-record filter result is absent')
        if logging:
            now = read_timestamp()
            if (type(now) is not int or not -(1 << 63) <= now < (1 << 63)
                    or type(state.battle_start_time) is not int
                    or not -(1 << 63) <= state.battle_start_time < (1 << 63)):
                raise UnsupportedRoundEnd('Native battle-record timestamps are absent')
            record = RoundIncrementRecord(unit_id, record_owner, round_count,
                state.record_index, signed64(now - state.battle_start_time))
            add_round_record(record)
        #19B29B3 is outside the logging-filter branch, but inside nonnull unit.
        state.record_index = signed32(state.record_index + 1)
    # Priority.OnRoundEnded172F5D0 completes ENDOFROUND before ROUNDCOUNT;
    # neither dispatch has an associated unit. New trackers from the first
    # callback must participate in the second, not an earlier snapshot.
    dispatch_condition(2, None)
    dispatch_condition(1, None)
    state.move_started = False
    if profile.combat_type == 2:
        source_list = context.main_units
        version = context.main_version
        initial_members = tuple(id(unit) for unit in source_list)
        for unit in source_list:
            if (context.main_units is not source_list or context.main_version != version
                    or tuple(id(row) for row in source_list) != initial_members):
                raise UnsupportedRoundEnd('Native ship-unload list changed during its version-checked enumeration')
            if not isinstance(unit, RoundEndUnit):
                raise UnsupportedRoundEnd('Native ship main-unit input is absent')
            unit.identity()
            if type(unit.unload_on_turn_end) is not bool:
                raise UnsupportedRoundEnd('Native unload-on-turn-end flag is absent')
            if unit.unload_on_turn_end:
                unload_unit(unit)
        if (context.main_units is not source_list or context.main_version != version
                or tuple(id(row) for row in source_list) != initial_members):
            raise UnsupportedRoundEnd('Native ship-unload list changed during its version-checked enumeration')
    #19B2B69 rereads CurrentUnit after the subscribers/asset-unload callbacks.
    current = context.current_unit
    if current is not None:
        if not isinstance(current, RoundEndUnit):
            raise UnsupportedRoundEnd('Native cleanup CurrentUnit is absent')
        current.identity()
        if type(current.remove_on_turn_end) is not bool:
            raise UnsupportedRoundEnd('Native current-unit removal flag is absent')
        if current.remove_on_turn_end:
            remove_unit(current)
    # No current-unit/death-latch clearing, timer update, view notification,
    # domain notification, cooldown action or next-state request occurs here.
    return dict(turnCount=state.turn_count, playerTurnCount=state.player_turn_count,
                opponentTurnCount=state.opponent_turn_count, recordIndex=state.record_index)
