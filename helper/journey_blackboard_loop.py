"""Native BlackboardLoop13D6BC0 iteration arithmetic, without battle I/O.

13D6E66..13D6E85 tests Mathf.Approximately(step,0), divides float32,
then floors to int. GameConstants125B829 initializes BlackboardLoopLimit100.
Each iteration creates its own BattleEffectContext13D6EDA..13D6EF6; children
share that iteration's context, never their parent's result slots.
"""
from dataclasses import dataclass
import math

from journey_damage import f32
from journey_health_limits import _approximately, _epsilon


class UnsupportedBlackboardLoop(ValueError):
    pass


LIMIT = 100


@dataclass(frozen=True)
class ChildOrigin:
    source: str
    stacking_line: str


def count(value, additive, context_multiplier, context_value, *, epsilon):
    values = (value, additive, context_multiplier, context_value, epsilon)
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in values) or epsilon <= 0:
        raise UnsupportedBlackboardLoop('Finite native blackboard inputs and Mathf.Epsilon are required')
    epsilon = _epsilon(epsilon)
    step = f32(f32(f32(context_value) * f32(context_multiplier)) + f32(additive))
    if _approximately(step, 0, epsilon):
        return 0
    ratio = f32(f32(value) / step)
    # Guard the platform-specific out-of-int32 conversion; current Pirate
    # counters are ordinary nonnegative integer counts, far inside this range.
    if not math.isfinite(ratio) or not -2147483648 <= ratio < 2147483648:
        raise UnsupportedBlackboardLoop('Native blackboard loop count exceeds int32')
    return min(math.floor(ratio), LIMIT)
