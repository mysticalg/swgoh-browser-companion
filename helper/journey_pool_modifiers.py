"""Native MODIFY_STAT pool adjustments after installation/removal callbacks.

Build0.41.1 ResolveModifiedHealth1AEF380 / Shield1AEF600. Ordinary Python,
no native execution or account operations. These are requested deltas; the
real ApplyHeal/UpdateHealth implementations still own clamps/events/limits.
Protocol stat28 is native MAX_SHIELD25. Native MASTERY61 is deliberately
guarded until its actual contribution/override query is connected.
"""
from dataclasses import dataclass
import math
from journey_damage import f32
from journey_encounter_recovery import cvttss2si, i32


class UnsupportedPoolModifier(ValueError):
    pass


def _finite(value):
    result = f32(value)
    if not math.isfinite(result):
        raise UnsupportedPoolModifier('Finite native pool query is required')
    return result


def health_request(old_percent, current_percent, maximum, *, limit_ratio=1):
    """1AEF502..581: capped missing percentage, then nearest/even integer.

    current_percent must be queried AFTER tracker/tag callbacks using the
    native health-percent query, not computed from old maximum. maximum is
    the final GetStatValue(MAX_HEALTH) result. limit_ratio is1 absent an
    actual upper HP effect limit; otherwise it is float32(limit / truncated
    separately queried maximum). Call ApplyHeal even for returned zero.
    """
    old_percent = _finite(old_percent); current_percent = _finite(current_percent)
    ratio = _finite(limit_ratio)
    if ratio < 0:
        raise UnsupportedPoolModifier('Negative native health-limit ratio is not admitted')
    maximum = cvttss2si(_finite(maximum))
    if maximum <= 0:
        raise UnsupportedPoolModifier('Positive native max health is required')
    fraction = f32(f32(old_percent - current_percent) / f32(100))
    fraction = ratio if fraction > ratio else 0.0 if fraction < 0 else fraction
    value = f32(f32(maximum) * fraction)
    rounded = round(float(value))  # C9A0: System.Math.Round(double), nearest/even
    return rounded if -(1 << 31) <= rounded < 1 << 31 else -(1 << 31)


def upper_limit_ratio(limit, maximum):
    """Actual1AEF4DB..4F4 limit/new-max path, or constant1 when absent."""
    if limit is None:
        return f32(1)
    maximum = cvttss2si(_finite(maximum))
    if maximum <= 0:
        raise UnsupportedPoolModifier('Positive native max health is required')
    return f32(_finite(limit) / f32(maximum))


def total_shield_max(permanent_maximum, bonus_maximum):
    if type(bonus_maximum) is not int:
        raise UnsupportedPoolModifier('Actual native max bonus shield is required')
    return i32(cvttss2si(_finite(permanent_maximum)) + bonus_maximum)


def shield_delta(old_total_maximum, permanent_maximum, bonus_maximum):
    """1AEF730..733: new TOTAL maximum minus old TOTAL maximum."""
    if type(old_total_maximum) is not int:
        raise UnsupportedPoolModifier('Actual pre-mutation total max shield is required')
    return i32(total_shield_max(permanent_maximum, bonus_maximum) - old_total_maximum)


@dataclass(frozen=True)
class PoolSnapshot:
    health_percent: float
    total_shield_maximum: int


@dataclass(frozen=True)
class PoolHooks:
    health_percent: object
    stat: object
    max_bonus_shield: object
    max_health_limit: object
    apply_heal: object
    update_health: object


def snapshot(unit, hooks):
    """AddPersistentEffect1AE8DD9..908C, BEFORE tracker mutation/callbacks."""
    return PoolSnapshot(_finite(hooks.health_percent(unit)),
        total_shield_max(hooks.stat(unit, 28), hooks.max_bonus_shield(unit)))


def resolve_modified_pool(unit, tracker, before, *, hooks):
    """Call AFTER installed/removed tracker and ALL its tag callbacks.

    tracker.kind/stat are the runtime's protocol identifiers. The callbacks
    must execute real health changes, not just return a fabricated result.
    apply_heal receives tracker/source identity and must use UI/VFX/track/
    resolve=false as ResolveModifiedHealth does. update_health receives the
    real protection delta; bonus-shield routing remains its responsibility.
    Neither this operation nor healing clears a DEAD latch.
    """
    if not isinstance(before, PoolSnapshot) or not isinstance(hooks, PoolHooks):
        raise UnsupportedPoolModifier('Actual pre-mutation snapshot/callbacks are required')
    if tracker.kind != 8:
        return None
    if tracker.stat == 61:  # MASTERY61 in both protocol and native enums
        raise UnsupportedPoolModifier('Native mastery pool contribution must be queried explicitly')
    if tracker.stat == 1:
        current = hooks.health_percent(unit)
        limit = hooks.max_health_limit(unit, cvttss2si(hooks.stat(unit, 1)))
        ratio = upper_limit_ratio(limit, hooks.stat(unit, 1)) if limit is not None else f32(1)
        request = health_request(before.health_percent, current, hooks.stat(unit, 1), limit_ratio=ratio)
        hooks.apply_heal(unit, tracker, request)
        return request
    if tracker.stat == 28:
        delta = shield_delta(before.total_shield_maximum, hooks.stat(unit, 28), hooks.max_bonus_shield(unit))
        hooks.update_health(unit, tracker, delta)
        return delta
    return None
