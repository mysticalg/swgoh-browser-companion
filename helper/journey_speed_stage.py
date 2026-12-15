"""ProcessUnitSpeed19B0A10 wrapper, with explicit functional callbacks.

This executes the wrapper's ordering and status gates. The supplied native
evaluator and normal clock selector retain their own prerequisites. No battle
win, automatic actor AI, resource action or server result is synthesized.
"""
from dataclasses import dataclass
from collections.abc import Callable

from journey_lifecycle import TurnMachine


class UnsupportedSpeedStage(ValueError):
    pass


@dataclass(frozen=True)
class SpeedStageProfile:
    view_type: str
    event_dispatch_type: str
    domain_type: str
    combat_module_type: str
    spotlight_type: str
    unit_go_type: str
    timer_never_started: bool
    turn_order_feature_locked: bool
    is_pvp: bool
    extra_speed_observers: tuple = ()
    domain_speed_subscribers: tuple | None = None

    def validate(self):
        names = (self.view_type, self.event_dispatch_type, self.domain_type,
                 self.combat_module_type, self.spotlight_type, self.unit_go_type)
        expected = ('NoOpBattleView', 'NoOpGameEventDispatch', self.domain_type,
                    'BattleControllerCombatTypeCharacterModule',
                    'BattleSpotlightNoOpController', 'GameObjectHeadless')
        if names != expected or self.domain_type not in ('BattleDomainSimulationController', 'BattleDomainController'):
            raise UnsupportedSpeedStage('Explicit native no-op presentation/simulation-domain profile is required')
        # HEADLESS flag1 chooses real BattleDomainController, whereas
        # SIMULATION bit2 chooses its simulation counterpart. Real domain
        # NotifyUnitSpeedProcessed111FF50 only invokes its event+48 when
        # nonnull. A fresh owned no-listener domain is explicitly admitted.
        if self.domain_type == 'BattleDomainController' and self.domain_speed_subscribers != ():
            raise UnsupportedSpeedStage('Actual real-domain speed subscriber list is required')
        if self.domain_speed_subscribers not in (None, ()):
            raise UnsupportedSpeedStage('Registered domain speed subscribers are not implemented')
        if any(type(x) is not bool for x in (self.timer_never_started,
                                             self.turn_order_feature_locked, self.is_pvp)):
            raise UnsupportedSpeedStage('Native feature/timer/PvP flags are absent')
        if not self.timer_never_started or self.extra_speed_observers:
            raise UnsupportedSpeedStage('Registered timer/speed observers are not implemented')
        if self.is_pvp:
            raise UnsupportedSpeedStage('This admission covers untimed PvE character stages')


@dataclass
class SpeedStageUnit:
    id: str
    health: int
    fled: bool
    owner: int  # Native BattleTurnOwner: player0/opponent1.

    def validate(self):
        if not isinstance(self.id, str) or not self.id:
            raise UnsupportedSpeedStage('Native unit identity is absent')
        if type(self.health) is not int or not -(1 << 31) <= self.health < 1 << 31:
            raise UnsupportedSpeedStage('Native current HP is absent')
        if type(self.fled) is not bool or type(self.owner) is not int or self.owner not in (0, 1):
            raise UnsupportedSpeedStage('Native unit flee/owner inputs are absent')


@dataclass
class NativeTurnOrder:
    items: list | None = None
    version: int = 0

    def clear(self):
        if self.items is None:
            self.items = []
            self.version = 0
        if not isinstance(self.items, list) or type(self.version) is not int:
            raise UnsupportedSpeedStage('Native ordered-turn list is absent')
        self.items.clear()
        self.version = (self.version + 1 + (1 << 31)) % (1 << 32) - (1 << 31)


def process_unit_speed(profile: SpeedStageProfile, machine: TurnMachine,
                       player_main, turn_order: NativeTurnOrder, *,
                       evaluate: Callable, process_speed: Callable,
                       set_turn_order: Callable, send_game_event: Callable,
                       show_current_messaging: Callable,
                       notify_speed_processed: Callable, request_state: Callable):
    """Run State30's original order; caller owns transactional rollback.

    process_speed(ordered_list) must perform the separately supported native
    clock/normal-selection path and return a SpeedStageUnit or None. Under the
    explicit NoOpBattleView, forecast-only list contents may be projected out
    because its native SetTurnOrder is BBB6A0 and observes no arguments. It must
    not silently replace unknown priority/bonus, cooldown or RNG mechanics.
    request_state(machine, id) is the real continuation boundary; this helper
    does not run the requested handler or replace its native gates.
    """
    if not isinstance(profile, SpeedStageProfile) or not isinstance(machine, TurnMachine):
        raise UnsupportedSpeedStage('Explicit native stage profile and machine are required')
    profile.validate()
    if not isinstance(turn_order, NativeTurnOrder) or not isinstance(player_main, (list, tuple)):
        raise UnsupportedSpeedStage('Native main-unit and turn-order lists are required')
    callbacks = (evaluate, process_speed, set_turn_order, send_game_event,
                 show_current_messaging, notify_speed_processed, request_state)
    if any(not callable(x) for x in callbacks):
        raise UnsupportedSpeedStage('A functional State30 callback is missing')
    if type(machine.status) is not int or machine.status not in range(6):
        raise UnsupportedSpeedStage('Native encounter status is absent')
    if machine.has_quit or machine.override or machine.immediate_state is not None:
        raise UnsupportedSpeedStage('Non-fresh evaluator/continuation gates require their native implementation')
    for unit in player_main:
        if not isinstance(unit, SpeedStageUnit):
            raise UnsupportedSpeedStage('Explicit native player-main unit input is required')
        unit.validate()
    # Native stores this boolean before the evaluator. A callback's later HP
    # change does not cause a second main-list scan.
    has_player = any(unit.health > 0 and not unit.fled for unit in player_main)
    evaluate(machine)
    if type(machine.status) is not int or machine.status not in range(6):
        raise UnsupportedSpeedStage('Evaluator produced an unknown native status')
    if not has_player and machine.status == 1:
        machine.status = 3
    if machine.status in (2, 3, 4):
        request_state(machine, 42)
        return dict(selected=None, requestedState=42, resolution=True)
    turn_order.clear()
    selected = process_speed(turn_order.items)
    if selected is not None:
        if not isinstance(selected, SpeedStageUnit):
            raise UnsupportedSpeedStage('Native clock selector returned an unknown unit')
        selected.validate()
    machine.current_unit = None if selected is None else selected.id
    if not profile.turn_order_feature_locked:
        set_turn_order(turn_order.items)
    if selected is not None and selected.owner == 1:
        send_game_event(11)
    else:
        # Source includes a null selection in the player-side event branch.
        send_game_event(10)
        send_game_event(335)
    if selected is not None:
        show_current_messaging(selected)
    # Always reached on the normal branch, even with null CurrentUnit. A
    # no-op domain is explicit, never inferred from an absent renderer.
    notify_speed_processed()
    request_state(machine, 31)
    return dict(selected=machine.current_unit, requestedState=31, resolution=False)
