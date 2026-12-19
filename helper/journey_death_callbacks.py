"""Ordered native death callbacks for an explicitly admitted headless PvE mode.

This is a callback adapter, not a PlayDeath scheduler. Build0.41.1:
UnitDeathStarted1C504F0, UnitDeathFinished1C50310 and
UnitFSMHeadlessController.OnDeathFinished1048BD0. Admission requires an
explicit native NoOpBattleView/headless-object profile; HEADLESS alone does
not prove its view selection. Without ENABLE_GAME_EVENTS the native factory
uses NoOpGameEventDispatch for headless mode.
"""
from dataclasses import dataclass, field
from collections.abc import Callable


class UnsupportedDeathCallbacks(ValueError):
    pass


@dataclass(frozen=True)
class CallbackMode:
    """Explicit native factory/module inputs; never inferred from no renderer."""

    factory_flags: int
    player_module: str
    opponent_module: str
    combat_type: int  # Protocol CHARACTER=1, not native CombatTypeEnum=0.
    view_type: str
    unit_component_type: str
    unit_go_type: str
    extra_started_subscribers: tuple = ()
    extra_finished_subscribers: tuple = ()

    def validate(self):
        flags = self.factory_flags
        if type(flags) is not int or not 0 <= flags <= 31:
            raise UnsupportedDeathCallbacks('Native factory mode flags are absent')
        if not flags & 1 or flags & 16:
            raise UnsupportedDeathCallbacks('Requires native headless mode with game events disabled')
        if (self.player_module, self.opponent_module) != (
            'BattleUnitControllerPvePlayerModule',
            'BattleUnitControllerPveOpponentModule',
        ):
            raise UnsupportedDeathCallbacks('Only verified PvE unit modules are supported')
        if type(self.combat_type) is not int or self.combat_type != 1:
            raise UnsupportedDeathCallbacks('Ship death unload callbacks are not implemented')
        if (self.view_type, self.unit_component_type, self.unit_go_type) != (
            'NoOpBattleView', 'HeadlessUnitComponent', 'GameObjectHeadless',
        ):
            raise UnsupportedDeathCallbacks('Explicit native no-op view/headless unit objects are required')
        if self.extra_started_subscribers or self.extra_finished_subscribers:
            raise UnsupportedDeathCallbacks('Additional native death subscribers are not implemented')


@dataclass
class UnitCallbacks:
    """Native object/progress state supplied at actual FSM callback boundaries."""

    id: str
    owner: int  # Native BattleTurnOwner PLAYER=0, OPPONENT=1.
    summoned: bool
    transformed: bool
    active: bool
    started_complete: bool = False
    finished_complete: bool = False
    idle_evaluated: bool = False
    headless_state: int | None = None

    def validate(self):
        if not isinstance(self.id, str) or not self.id:
            raise UnsupportedDeathCallbacks('Native unit identity is absent')
        if type(self.owner) is not int or self.owner not in (0, 1):
            raise UnsupportedDeathCallbacks('Unsupported native owner module')
        for value in (self.summoned, self.transformed, self.active):
            if type(value) is not bool:
                raise UnsupportedDeathCallbacks('Native unit lifecycle flags are absent')
        if self.summoned or self.transformed:
            raise UnsupportedDeathCallbacks('Summoned/transformed death cleanup is not implemented')


@dataclass
class DeathStatistics:
    """BattleStatController.UnitDied1C30900 opponent-only bookkeeping."""

    current_enemy_deaths_per_turn: int = 0
    unit_deaths: dict = field(default_factory=dict)
    most_enemy_deaths_per_turn: int = 0

    def unit_died(self, unit: UnitCallbacks):
        unit.validate()
        if unit.owner == 1:
            def increment(value):
                return (value + 1 + (1 << 31)) % (1 << 32) - (1 << 31)
            self.current_enemy_deaths_per_turn = increment(self.current_enemy_deaths_per_turn)
            self.unit_deaths[unit.id] = increment(self.unit_deaths.get(unit.id, 0))

    def turn_started(self):
        # Tracking.TurnStarted1C315B1..1C315C2; called at19B1669 before
        # ReadyToMove and START_OF_TURN, not from EndRound.
        self.most_enemy_deaths_per_turn = max(self.most_enemy_deaths_per_turn,
                                             self.current_enemy_deaths_per_turn)
        self.current_enemy_deaths_per_turn = 0

    def finalize(self):
        # RecordEnemyDeathsFromPreviousTurn/FinalizeStats1C31B80.
        self.turn_started()


def _preflight(mode, unit, callbacks):
    if not isinstance(mode, CallbackMode) or not isinstance(unit, UnitCallbacks):
        raise UnsupportedDeathCallbacks('Explicit native callback inputs are required')
    mode.validate()
    unit.validate()
    if any(not callable(callback) for callback in callbacks):
        raise UnsupportedDeathCallbacks('A native functional callback is missing')


def death_started(mode: CallbackMode, unit: UnitCallbacks, *,
                  record_statistics: Callable, grouped_conditions: Callable):
    """Actual UnitDeathStarted boundary; stats precede grouped reactions.

    AssignSquad binds Units.OnUnitDied to started. InitializeBattleControllers
    binds statistics before condition priority. Onboarding telemetry and
    NoOpBattleView/GameEventDispatch do not mutate admitted combat state.
    Caller owns transactional rollback if a callback is unsupported.
    """
    _preflight(mode, unit, (record_statistics, grouped_conditions))
    if unit.started_complete or unit.finished_complete:
        raise UnsupportedDeathCallbacks('Native death-start boundary already dispatched')
    record_statistics(unit)
    grouped_conditions(unit)
    unit.started_complete = True


def death_finished(mode: CallbackMode, unit: UnitCallbacks, *,
                   own_death: Callable, fsm_finished: Callable,
                   evaluate_idle: Callable):
    """Actual dead-idle entry, including functional callbacks after DEATH.

    Does not claim this entry occurred automatically. Native OnDeathFinished
    sets headless state2, then invokes UnitDeathFinished, UnitSetToIdleState,
    UnloadSummonIfApplicable. Module OnDie is a verified NoOpBattleView call;
    headless GO deactivation precedes own DEATH and the finished subscriber.
    No HP, killedBy, effectKilledBy or native DEAD latch is cleared here.
    """
    _preflight(mode, unit, (own_death, fsm_finished, evaluate_idle))
    if not unit.started_complete or unit.finished_complete:
        raise UnsupportedDeathCallbacks('Native death-finish boundary is unavailable or already dispatched')
    unit.headless_state = 2
    # HeadlessUnitComponent.SuppressDeathSequence=false -> SetActive(false).
    # GameObjectHeadless.OnSetActive(false) leaves its headless FSM unchanged.
    unit.active = False
    own_death(unit)
    fsm_finished(unit)
    # UnitSetToIdleState1C502E0 -> EvaluateTurnConditions19B8340.
    evaluate_idle(unit)
    unit.idle_evaluated = True
    # Native UnloadSummonIfApplicable1C50490 has no operation for admitted
    # non-summoned units. Refuse a reaction that changed that precondition.
    unit.validate()
    unit.finished_complete = True


def callbacks_complete(unit: UnitCallbacks):
    return (isinstance(unit, UnitCallbacks) and unit.started_complete
            and unit.finished_complete and unit.idle_evaluated)
