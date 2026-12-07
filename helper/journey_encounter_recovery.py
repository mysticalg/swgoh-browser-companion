"""Native character-PvE recovery between encounters, without RPCs.

Build0.41.1 ProcessEncounterRecovery1D84720 and its restricted
ApplyHeal1C4A300(self, null, NONE8, amount, 0, false, false, false, true).
Functional health/condition/blackboard changes are performed here. Explicit
admission makes the original no-op module/view/game-event calls removable;
bonus shields, child prefabs and inconsistent dead latches are guarded.
The integrator owns transactional rollback when a reaction is unsupported.
"""
from dataclasses import dataclass
import math
from journey_damage import f32


class UnsupportedEncounterRecovery(ValueError):
    pass


def i32(value):
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)


def cvttss2si(value):
    """SSE single-to-signed-int conversion, including indefinite overflow."""
    value = float(value)
    if not math.isfinite(value):
        return -(1 << 31)
    try:
        value = f32(value)
    except OverflowError:
        return -(1 << 31)
    if value < -(1 << 31) or value >= 1 << 31:
        return -(1 << 31)
    return int(value)


def recovery_amount(maximum, percent):
    # Native truncates max stat BEFORE float32 multiplication, then truncates
    # the product. Multiplication by an untruncated stat is observably wrong.
    return cvttss2si(f32(f32(cvttss2si(maximum)) * f32(percent)))


@dataclass(frozen=True)
class RecoveryMode:
    factory_flags: int
    player_module: str
    view_type: str
    combat_type: int
    health_percent: float
    shield_percent: float
    recent_recovery_key: str

    def validate(self):
        if type(self.factory_flags) is not int or not 0 <= self.factory_flags <= 31:
            raise UnsupportedEncounterRecovery('Native battle factory flags are absent')
        if not self.factory_flags & 1 or self.factory_flags & 16:
            raise UnsupportedEncounterRecovery('Requires native HEADLESS with game events disabled')
        if self.player_module != 'BattleUnitControllerPvePlayerModule' or self.view_type != 'NoOpBattleView':
            raise UnsupportedEncounterRecovery('Only the verified PvE player/no-op view profile is implemented')
        if type(self.combat_type) is not int or self.combat_type != 1:
            raise UnsupportedEncounterRecovery('Ship encounter recovery is not implemented')
        for value in (self.health_percent, self.shield_percent):
            if not math.isfinite(f32(value)):
                raise UnsupportedEncounterRecovery('Native encounter recovery percentages are absent')
        if not isinstance(self.recent_recovery_key, str) or not self.recent_recovery_key:
            raise UnsupportedEncounterRecovery('Native recent-recovery blackboard key is absent')


@dataclass(frozen=True)
class UnitAdmission:
    """Native fields not inferable from current HP or absence of a renderer."""
    owner: int
    health_state: int
    bonus_shields: tuple
    child_prefabs: tuple
    shield_owner_id: str

    def validate(self, unit):
        if type(self.owner) is not int or self.owner != 0:
            raise UnsupportedEncounterRecovery('Player-list recovery requires the native player module')
        if type(self.health_state) is not int or self.health_state != 0:
            raise UnsupportedEncounterRecovery('Positive-HP native DEAD latch requires revival handling')
        if type(self.bonus_shields) is not tuple or type(self.child_prefabs) is not tuple:
            raise UnsupportedEncounterRecovery('Explicit current bonus-shield/child-prefab collections are required')
        if self.bonus_shields or self.child_prefabs:
            raise UnsupportedEncounterRecovery('Bonus shields/child-prefab health callbacks are not implemented')
        if self.shield_owner_id != unit.id:
            raise UnsupportedEncounterRecovery('Copied shield-controller owner is not implemented')
        for value in (unit.health, unit.protection):
            if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
                raise UnsupportedEncounterRecovery('Native health/protection integers are absent')
        if type(unit.fled) is not bool:
            raise UnsupportedEncounterRecovery('Native fled flag is absent')


@dataclass(frozen=True)
class RecoveryHooks:
    """Actual runtime queries and synchronous reactions; no decision tape.

    stat(unit, protocol_stat) returns the current modified native stat.
    limit(unit, truncated_max_health, maximum) returns native HEALTH_LIMIT
    aggregation as float or None; maximum=True is MAX_HEALTH_LIMIT.
    condition(unit, protocol_condition, **payload) dispatches real reactions.
    set_blackboard(unit, key, value) performs the null-source-effect write,
    including native storage clamps (the setter emits no condition events).
    admit(unit) returns explicit
    current UnitAdmission and must remain current after all reactions.
    """
    stat: object
    limit: object
    condition: object
    set_blackboard: object
    admit: object

    def validate(self):
        if any(not callable(x) for x in (self.stat, self.limit, self.condition, self.set_blackboard, self.admit)):
            raise UnsupportedEncounterRecovery('A functional recovery query/callback is missing')


def _admit(unit, hooks):
    admission = hooks.admit(unit)
    if not isinstance(admission, UnitAdmission):
        raise UnsupportedEncounterRecovery('Explicit current native unit admission is required')
    admission.validate(unit)


def _health(unit, hooks):
    return min(max(0, unit.health), cvttss2si(hooks.stat(unit, 1)))


def _limit(unit, hooks, maximum):
    maximum_health = cvttss2si(hooks.stat(unit, 1))
    value = hooks.limit(unit, f32(maximum_health), maximum)
    return None if value is None else cvttss2si(value)


def update_health_no_ui(unit, health_delta, shield_delta, *, hooks, trace=None, point_burst=0):
    """Functional UpdateHealth1C4ABB0 for the admitted empty-bonus profile.

    The original module OnHealthUpdated and NoOpBattleView health update
    really are no-ops (BBB6A0). An admitted empty child-prefab collection has
    no callbacks. Protection recovery does NOT dispatch protection-heal
    conditions: ProcessEncounterRecovery calls UpdateHealth directly.
    """
    hooks.validate()
    _admit(unit, hooks)
    if any(type(x) is not int or not -(1 << 31) <= x < 1 << 31 for x in (health_delta, shield_delta)):
        raise UnsupportedEncounterRecovery('Native recovery deltas must be signed int32')
    before = _health(unit, hooks)
    if shield_delta > 0:
        unit.protection = min(max(0, i32(unit.protection + shield_delta)), cvttss2si(hooks.stat(unit, 28)))
        # Native offers the remainder to UpdateBonusShields. The admitted
        # empty bonus-shield collection leaves it unused.
    elif shield_delta < 0:
        unit.protection = max(0, i32(unit.protection + shield_delta))
    # Native queries health again after the shield branch, then again for
    # the upper clamp. Preserve these distinct live query boundaries.
    current = _health(unit, hooks)
    unit.health = min(max(0, i32(current + health_delta)), cvttss2si(hooks.stat(unit, 1)))
    if health_delta < 0:
        minimum = _limit(unit, hooks, False)
        if minimum is not None:
            if before > minimum:
                if unit.health < minimum:
                    unit.health = minimum
            elif unit.health <= minimum:
                unit.health = before
    elif health_delta > 0:
        maximum = _limit(unit, hooks, True)
        if maximum is not None:
            if before < maximum:
                if unit.health > maximum:
                    unit.health = maximum
            elif unit.health >= maximum:
                unit.health = before
    if trace is not None:
        trace.append(dict(action='native health updated', unit=unit.id, healthDelta=health_delta,
                          shieldDelta=shield_delta, before=before, after=unit.health,
                          protection=unit.protection, pointBurst=point_burst))
    if unit.health != before and unit.health > 0:
        hooks.condition(unit, 26 if unit.health < before else 27,
                        before=before, after=unit.health,
                        maximum=cvttss2si(hooks.stat(unit, 1)))
    # The native method then updates child prefabs. Re-check admission after
    # the synchronous health-change reaction instead of assuming emptiness.
    _admit(unit, hooks)
    return unit.health - before


def apply_encounter_heal(unit, amount, *, mode, hooks, trace=None):
    """Execute the actual self/null/noUI ApplyHeal path used by stage47/50.

    There is no immunity or MODIFY_RECOVER check in this direct native
    ApplyHeal path. These checks belong to effect modules, which are not
    called by ProcessEncounterRecovery. Do not route this through RECOVER.
    """
    mode.validate()
    hooks.validate()
    _admit(unit, hooks)
    before = _health(unit, hooks)
    if unit.health <= 0:
        return 0
    update_health_no_ui(unit, amount, 0, hooks=hooks, trace=trace, point_burst=1)
    immediately_after = _health(unit, hooks)
    # Post-update ApplyHeal query can observe health-limit changes caused
    # by HEALTH_INCREASE/DECREASE callbacks. It is a separate limit query.
    maximum = _limit(unit, hooks, True)
    if maximum is not None and before < maximum and _health(unit, hooks) == maximum:
        hooks.condition(unit, 62)
    # showHealVfx=false: no VFX/callback path occurs between these snapshots.
    final_health = _health(unit, hooks)
    actual = i32(final_health - before)
    if trace is not None:
        # This is native BATTLE_PLAYER_UNIT_HEALED108 with amount1 even for
        # zero healing. Admitted NoOpGameEventDispatch does not mutate state.
        trace.append(dict(action='native no-op game event', unit=unit.id, event=108, amount=1))
    if amount > 0:
        hooks.condition(unit, 14, associated=unit.id, event_tags=None)
    # Native tests its IMMEDIATE snapshot, while the blackboard amount uses
    # FINAL snapshot. The intended-heal reaction can mutate state afterwards
    # without changing the saved actual amount or this condition predicate.
    if immediately_after > before:
        hooks.set_blackboard(unit, mode.recent_recovery_key, f32(actual))
        hooks.condition(unit, 70, associated=unit.id, event_tags=None)
    _admit(unit, hooks)
    return actual


def process_encounter_recovery(player_units, *, mode, hooks, trace=None):
    """Process the actual native player list in current list order.

    The list is intentionally not snapshotted: native reevaluates Count and
    obtains the current entry each iteration, so reactions can append/remove
    units. Caller must supply that current mutable native player list.
    No API calls, RNG draws, rewards or encounter completion are performed.
    """
    mode.validate()
    hooks.validate()
    if not isinstance(player_units, list):
        raise UnsupportedEncounterRecovery('Current ordered native player list is required')
    results = []
    index = 0
    while index < len(player_units):
        unit = player_units[index]
        index += 1
        if type(unit.fled) is not bool:
            raise UnsupportedEncounterRecovery('Native fled flag is absent')
        if unit.fled or unit.health <= 0:
            continue
        _admit(unit, hooks)
        health = recovery_amount(hooks.stat(unit, 1), mode.health_percent)
        # Native queries max health again before querying HEALTH_REGEN35.
        maximum = hooks.stat(unit, 1)
        regeneration = recovery_amount(maximum, hooks.stat(unit, 30))
        amount = i32(health + regeneration)
        healed = apply_encounter_heal(unit, amount, mode=mode, hooks=hooks, trace=trace)
        shield_amount = None
        # This is permanent protection AFTER every ApplyHeal reaction. A
        # fully depleted shield does not get recovered, even if max>0.
        if max(0, unit.protection) > 0:
            shield_amount = recovery_amount(hooks.stat(unit, 28), mode.shield_percent)
            update_health_no_ui(unit, 0, shield_amount, hooks=hooks, trace=trace)
        results.append(dict(unit=unit.id, healthRequested=amount, healthActual=healed,
                            shieldRequested=shield_amount))
    return results
