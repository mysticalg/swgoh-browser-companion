"""Native HEALTH_LIMIT tracker encoding and aggregation, without combat IO.

Build0.41.1 GetPersistentEffectAmount13E0B21..13E0BB5,
TryGetMinStatLimit1AEFD20 and TryGetMaxStatLimit1AF0180. Inputs are actual
tracker Amount values, not invented percentages or cached UI health limits.
Native Mathf.Epsilon is explicit because its initializer depends on FTZ mode.
"""
from dataclasses import dataclass
import math
from journey_damage import f32


class UnsupportedHealthLimit(ValueError):
    pass


def _epsilon(value):
    value = f32(value)
    if value not in (f32(2 ** -149), f32(2 ** -126)):
        raise UnsupportedHealthLimit('Explicit native Mathf.Epsilon is required')
    return value


def _approximately(a, b, epsilon):
    a = f32(a); b = f32(b)
    threshold = max(f32(f32(.000001) * max(abs(a), abs(b))), f32(8 * epsilon))
    return abs(f32(a - b)) < threshold


def encode_amount(additive, multiplier, context=0, *, context_additive=False, epsilon):
    """Actual HEALTH_LIMIT branch of GetPersistentEffectAmount.

    ``context`` is the ALREADY resolved context contribution passed to this
    native method, not a graph context scalar. The caller must implement or
    reject its earlier CONTEXT_MAX_MULTIPLIER/target-stat path separately.
    Without STAT_LIMIT_CONTEXT_ADDITIVE, context modifies the fractional
    multiplier. With that parameter, its truncated integer modifies additive.
    A combined multiplier>=1 is encoded as epsilon, not as an integer part.
    """
    epsilon = _epsilon(epsilon)
    if type(context_additive) is not bool:
        raise UnsupportedHealthLimit('Native stat-limit context flag is absent')
    additive = f32(additive); multiplier = f32(multiplier); context = f32(context)
    percentage = multiplier if context_additive else f32(multiplier + context)
    if percentage >= 1:
        percentage = epsilon
    value = f32(percentage + additive)
    if context_additive:
        integer = int(context) if -(1 << 31) <= context < 1 << 31 else -(1 << 31)
        value = f32(value + f32(integer))
    return value


@dataclass(frozen=True)
class LimitTracker:
    amount: float
    parameters: int  # Actual native BattleEffectDefinitionDO parameter bitset.
    effect_type: int = 19  # Native HEALTH_LIMIT, protocol effect20.
    stat: int = 1          # Native MAX_HEALTH, protocol stat1.

    def validate(self):
        f32(self.amount)
        if type(self.parameters) is not int or not 0 <= self.parameters < 1 << 64:
            raise UnsupportedHealthLimit('Native effect parameter bitset is absent')
        if any(type(x) is not int or not 0 <= x < 256 for x in (self.effect_type, self.stat)):
            raise UnsupportedHealthLimit('Native effect type/stat bytes are absent')


@dataclass(frozen=True)
class LimitResult:
    present: bool
    value: float


def query(current_maximum, trackers, *, upper, epsilon, shutdown=False):
    """Complete finite-input HEALTH_LIMIT aggregation, including no-match.

    The native effect dictionary groups by effect-type/stat/recovery. For
    this query recovery is unrestricted; finite min/max reduction is order
    independent. Each matching tracker counts even if its candidate doesn't
    change the result. The upper limit starts at current maximum; the lower
    limit starts at float32(INT32_MIN), then restores current maximum if no
    tracker matched. Native shutdown returns false before that restoration.
    """
    epsilon = _epsilon(epsilon)
    if type(upper) is not bool or type(shutdown) is not bool:
        raise UnsupportedHealthLimit('Native health-limit query flags are absent')
    current_maximum = f32(current_maximum)
    value = current_maximum if upper else f32(-(1 << 31))
    if shutdown:
        return LimitResult(False, value)
    present = False
    for tracker in trackers:
        if not isinstance(tracker, LimitTracker):
            raise UnsupportedHealthLimit('Actual native limit tracker inputs are required')
        tracker.validate()
        if tracker.effect_type != 19 or tracker.stat != 1:
            continue
        parameter = 25 if upper else 24
        if not tracker.parameters & (1 << parameter):
            continue
        present = True
        amount = f32(tracker.amount)
        whole = f32(math.floor(amount))
        fraction = f32(amount - whole)
        if _approximately(fraction, epsilon, epsilon):
            fraction = 1.0
        candidate = f32(f32(fraction * current_maximum) + whole)
        value = min(value, candidate) if upper else max(value, candidate)
    if not present:
        value = current_maximum
    return LimitResult(present, value)


def health_limit(current_maximum, trackers, *, upper, epsilon):
    """RecoveryHooks.limit adapter: current float limit, or None if absent."""
    result = query(current_maximum, trackers, upper=upper, epsilon=epsilon)
    return result.value if result.present else None
