"""Native character-PvE recovery between encounters, without RPCs.

Build0.41.1 ProcessEncounterRecovery1D84720 and its restricted
ApplyHeal1C4A300(self, null, NONE8, amount, 0, false, false, false, true).
Functional health/condition/blackboard changes are performed here. Explicit
admission makes the original no-op module/view/game-event calls removable;
unknown restored bonus shields, child prefabs and inconsistent dead latches
are guarded. Executed bonus grants use real tracker-depletion callbacks.
The integrator owns transactional rollback when a reaction is unsupported.
"""
from dataclasses import dataclass,field
import math
from journey_damage import f32
import journey_shields as shields

BUILD_0411_HEALTH_RECOVERY_IMMUNITY_TAG = 'health_recovery'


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

    def validate(self, unit, *, allow_opponent=False, allow_generated_bonus_shields=False):
        if type(self.owner) is not int or self.owner not in ((0, 1) if allow_opponent else (0,)):
            raise UnsupportedEncounterRecovery('Player-list recovery requires the native player module')
        if type(self.health_state) is not int or self.health_state != 0:
            raise UnsupportedEncounterRecovery('Positive-HP native DEAD latch requires revival handling')
        if type(self.bonus_shields) is not tuple or type(self.child_prefabs) is not tuple:
            raise UnsupportedEncounterRecovery('Explicit current bonus-shield/child-prefab collections are required')
        if self.bonus_shields or self.child_prefabs:
            raise UnsupportedEncounterRecovery('Bonus shields/child-prefab health callbacks are not implemented')
        if getattr(unit,'bonus_shields',[]):
            if not allow_generated_bonus_shields:
                raise UnsupportedEncounterRecovery('Generated bonus shields require real depletion callbacks')
            try:shields.validate_generated_pools(unit)
            except shields.UnsupportedShield as error:raise UnsupportedEncounterRecovery(str(error)) from error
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
    shield_depleted: object=field(default=None,kw_only=True)

    def validate(self):
        if any(not callable(x) for x in (self.stat, self.limit, self.condition, self.set_blackboard, self.admit)):
            raise UnsupportedEncounterRecovery('A functional recovery query/callback is missing')
        if self.shield_depleted is not None and not callable(self.shield_depleted):
            raise UnsupportedEncounterRecovery('A functional bonus-shield depletion callback is required')


def _admit(unit, hooks, *, allow_opponent=False):
    admission = hooks.admit(unit)
    if not isinstance(admission, UnitAdmission):
        raise UnsupportedEncounterRecovery('Explicit current native unit admission is required')
    admission.validate(unit, allow_opponent=allow_opponent,allow_generated_bonus_shields=callable(hooks.shield_depleted))
    return admission


def _healer_owner(unit, hooks):
    """ApplyHeal reads the healer's Owner; it never updates healer health.

    Native 1C4A943..1C4A966 only queries actor owner for statistics. A dead
    healer, bonus shields or child prefabs on the healer do not enter the
    target UpdateHealth/revival branch and therefore do not block this call.
    """
    admission = hooks.admit(unit)
    if not isinstance(admission, UnitAdmission) or type(admission.owner) is not int or admission.owner not in (0, 1):
        raise UnsupportedEncounterRecovery('Explicit current native healer owner is required')
    return admission.owner


def _health(unit, hooks):
    return min(max(0, unit.health), cvttss2si(hooks.stat(unit, 1)))


def _limit(unit, hooks, maximum):
    maximum_health = cvttss2si(hooks.stat(unit, 1))
    value = hooks.limit(unit, f32(maximum_health), maximum)
    return None if value is None else cvttss2si(value)


def update_health_no_ui(unit, health_delta, shield_delta, *, hooks, trace=None, point_burst=0, allow_opponent=False):
    """Functional UpdateHealth1C4ABB0 for admitted native shield state.

    The original module OnHealthUpdated and NoOpBattleView health update
    really are no-ops (BBB6A0). An admitted empty child-prefab collection has
    no callbacks. Protection recovery does NOT dispatch protection-heal
    conditions: ProcessEncounterRecovery calls UpdateHealth directly.
    """
    hooks.validate()
    _admit(unit, hooks, allow_opponent=allow_opponent)
    if any(type(x) is not int or not -(1 << 31) <= x < 1 << 31 for x in (health_delta, shield_delta)):
        raise UnsupportedEncounterRecovery('Native recovery deltas must be signed int32')
    before = _health(unit, hooks)
    if callable(hooks.shield_depleted) and shield_delta:
        try:
            maximum=cvttss2si(hooks.stat(unit,28)) if shield_delta>0 else 0
            shields.UnitShieldPool(unit).update(shield_delta,maximum,on_depleted=lambda tracker:hooks.shield_depleted(unit,tracker))
        except shields.UnsupportedShield as error:raise UnsupportedEncounterRecovery(str(error)) from error
    elif shield_delta > 0:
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
    _admit(unit, hooks, allow_opponent=allow_opponent)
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


@dataclass(frozen=True)
class HealMode:
    """Explicit native noUI character-PvE admission, both owner modules."""
    factory_flags: int
    player_module: str
    opponent_module: str
    view_type: str
    combat_type: int
    recent_recovery_key: str
    health_recovery_immunity_tag: str = BUILD_0411_HEALTH_RECOVERY_IMMUNITY_TAG

    def validate(self):
        RecoveryMode(self.factory_flags, self.player_module, self.view_type,
                     self.combat_type, 0, 0, self.recent_recovery_key).validate()
        if self.opponent_module != 'BattleUnitControllerPveOpponentModule':
            raise UnsupportedEncounterRecovery('Verified native PvE opponent module is required')
        # The native damage health-steal path reads resolved GameConstants;
        # account/global overrides are not constrained to the ctor literal.
        # Keep the existing explicit profile boundary, admitting a real named
        # tag rather than substituting an older configured snapshot value.
        tag = self.health_recovery_immunity_tag
        if not isinstance(tag, str) or not tag or len(tag) > 256 or not tag.isascii() or any(ord(c) < 32 for c in tag):
            raise UnsupportedEncounterRecovery('Explicit native health-recovery immunity tag is required')


@dataclass(frozen=True)
class HealSource:
    """Actual source-effect identity and native descriptive tags, or None."""
    id: str
    tags: tuple

    def validate(self):
        if not isinstance(self.id, str) or not self.id or type(self.tags) is not tuple:
            raise UnsupportedEncounterRecovery('Actual healing source-effect metadata is absent')
        if any(not isinstance(tag, str) or not tag for tag in self.tags):
            raise UnsupportedEncounterRecovery('Native source-effect descriptive tags are absent')


@dataclass(frozen=True)
class HealHooks(RecoveryHooks):
    """Generic noUI healing callbacks.

    set_blackboard(unit,key,value,source) preserves the actual HealSource or
    None; the native setter clamps storage but emits no change conditions.
    record_healing(healer,health_actual,shield_actual) is the actual native
    statistics callback, invoked only with track=true/player target/player
    healer/positive
    lower-clamped combined gain. No generic effect immunity or recovery
    modifier evaluation occurs inside Unit.ApplyHeal.
    """
    record_healing: object


@dataclass(frozen=True)
class HealResult:
    requested_health: int
    requested_shield: int
    before_health: int
    before_shield: int
    immediately_after_health: int
    immediately_after_shield: int
    final_health: int
    final_shield: int
    actual_health: int
    actual_shield: int
    statistics_recorded: bool


def recovery_value(maximum, *, additive, multiplier, modifier,
                   context=0, context_multiplier=0, context_max_multiplier=False):
    """Native health/shield RECOVER amount BEFORE nearest-even conversion.

    Health uses float32(CVTTSS2SI(max-health)); the admitted empty-bonus
    protection path uses the same conversion for max permanent protection.
    Native modifier aggregation must have run or its absence be verified;
    ``modifier`` is deliberately required. This arithmetic does not bypass
    module immunity or implement unknown MODIFY_RECOVER trackers.
    """
    if type(context_max_multiplier) is not bool:
        raise UnsupportedEncounterRecovery('Native recovery context-max flag is absent')
    maximum = f32(cvttss2si(maximum))
    contribution = f32(f32(context) * f32(context_multiplier))
    if context_max_multiplier:
        contribution = f32(contribution * maximum)
    amount = f32(f32(f32(additive) + contribution) + f32(maximum * f32(multiplier)))
    return f32(f32(modifier) * amount)


def recovery_request(value, *, health, definition_multiplier):
    """RECOVER module's final float->requested-int boundary.

    Native C9A0 rounds float32-as-double to nearest/even before CVTTSD2SI.
    Health's negative result with nonnegative definition multiplier logs an
    overflow/error and passes INT32_MAX (13E8012..13E8068); shield has no such
    fallback. This is not the health-steal truncation boundary. Caller must
    supply the actual already-modified native recovery amount, after module
    immunity, context and MODIFY_RECOVER processing or verified absence.
    """
    if type(health) is not bool:
        raise UnsupportedEncounterRecovery('Native recovery kind is absent')
    value = f32(value)
    multiplier = f32(definition_multiplier)
    rounded = round(float(value))
    requested = rounded if -(1 << 31) <= rounded < 1 << 31 else -(1 << 31)
    return (1 << 31) - 1 if health and requested < 0 and multiplier >= 0 else requested


def apply_heal_no_ui(unit, healer, health_amount, shield_amount, *, source,
                     mode, hooks, track_healing_stat, resolve_heal_triggers,
                     trace=None):
    """Authentic Unit.ApplyHeal for admitted noUI/noVFX character units.

    The normal RECOVER module supplies track=true/resolve=true; native health
    steal and stage recovery supply track=false/resolve=true. Explicit amounts
    are signed int32 at ApplyHeal entry. Resolve applies to health conditions;
    protection-heal conditions are outside that gate in the original method.
    Synchronous reactions can mutate state, so each native snapshot boundary
    is preserved. Caller owns transactional rollback on unsupported reactions.
    """
    if not isinstance(mode, HealMode) or not isinstance(hooks, HealHooks):
        raise UnsupportedEncounterRecovery('Explicit generic native healing admission is required')
    mode.validate(); hooks.validate()
    if any(type(flag) is not bool for flag in (track_healing_stat, resolve_heal_triggers)):
        raise UnsupportedEncounterRecovery('Native healing tracking/trigger flags are absent')
    for value in (health_amount, shield_amount):
        if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
            raise UnsupportedEncounterRecovery('Native ApplyHeal amounts must be signed int32')
    if source is not None:
        if not isinstance(source, HealSource):
            raise UnsupportedEncounterRecovery('Actual healing source-effect metadata is required')
        source.validate()
    # ApplyHeal snapshots clamped HP/permanent shield before its raw-HP guard
    # (1C4A3A0..1C4A3FB). The DEAD-latch/revival branch is later, at 1C4A401.
    # In particular a genuinely dead target with nonpositive raw HP returns
    # without querying owners, dispatching events, or resetting its death state.
    for value in (unit.health, unit.protection):
        if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
            raise UnsupportedEncounterRecovery('Native health/protection integers are absent')
    before_health = _health(unit, hooks)
    before_shield = max(0, unit.protection)
    if unit.health <= 0:
        return HealResult(health_amount, shield_amount, before_health, before_shield,
                          before_health, before_shield, before_health, before_shield, 0, 0, False)
    target_admission = _admit(unit, hooks, allow_opponent=True)
    update_health_no_ui(unit, health_amount, shield_amount, hooks=hooks,
                        trace=trace, point_burst=1, allow_opponent=True)
    immediate_health = _health(unit, hooks)
    immediate_shield = max(0, unit.protection)
    maximum = _limit(unit, hooks, True)
    if maximum is not None and before_health < maximum and _health(unit, hooks) == maximum:
        hooks.condition(unit, 62)
    # showHealVfx=false; no optional VFX callback occurs here.
    final_health = _health(unit, hooks)
    final_shield = max(0, unit.protection)
    actual_health = i32(final_health - before_health)
    actual_shield = i32(final_shield - before_shield)
    target_admission = _admit(unit, hooks, allow_opponent=True)
    if trace is not None:
        trace.append(dict(action='native no-op game event', unit=unit.id,
                          event=107 if target_admission.owner == 1 else 108, amount=1))
    statistics_recorded = False
    if target_admission.owner == 0 and track_healing_stat and healer is not None and _healer_owner(healer, hooks) == 0:
        if f32(max(0, f32(actual_health)) + max(0, f32(actual_shield))) > 0:
            if not callable(hooks.record_healing):
                raise UnsupportedEncounterRecovery('Native healing-statistics callback is missing')
            hooks.record_healing(healer, f32(actual_health), f32(actual_shield))
            statistics_recorded = True
    associated = None if healer is None else healer.id
    event_tags = None if source is None or not source.tags else source.tags
    directed = dict(associated=associated, event_tags=event_tags)
    # Protection conditions intentionally do not depend on resolve-heal flag.
    if shield_amount > 0:
        hooks.condition(unit, 64, **directed)
        if immediate_shield > before_shield:
            hooks.set_blackboard(unit, mode.recent_recovery_key, f32(actual_shield), source)
            hooks.condition(unit, 67, **directed)
    if resolve_heal_triggers and healer is not None:
        if health_amount > 0:
            hooks.condition(unit, 14, **directed)
        if immediate_health > before_health:
            hooks.set_blackboard(unit, mode.recent_recovery_key, f32(actual_health), source)
            hooks.condition(unit, 70, **directed)
    _admit(unit, hooks, allow_opponent=True)
    return HealResult(health_amount, shield_amount, before_health, before_shield,
                      immediate_health, immediate_shield, final_health, final_shield,
                      actual_health, actual_shield, statistics_recorded)
