"""Static-source-backed native target choice, build 0.41.1.

No account actions or combat results. BattleTargetingController filtering and
tactics use actual controller references and an explicitly supplied targeting
random stream; no owner/slot or battle RNG is guessed from a desired result.
"""
from journey_damage import f32
from journey_targeting import valid
import math
from dataclasses import dataclass, fields


_previous_records = {name: globals().get(name) for name in
                     ('TargetWeight', 'TargetWeightSet', 'WeightQueries', 'TargetHooks')}
_previous_error = globals().get('UnsupportedTargetSelection')


class UnsupportedTargetSelection(ValueError):
    pass


if _previous_error is not None:UnsupportedTargetSelection = _previous_error
del _previous_error


TAUNT_PROTOCOL_STAT = 59  # Native internal UnitStatEnum.TAUNT62.
PRIORITY_EQUAL_EPSILON = f32(.000001)


def _single(value):
    try:
        value = f32(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise UnsupportedTargetSelection('Actual finite native target stat is required') from exc
    if not math.isfinite(value):
        raise UnsupportedTargetSelection('Nonfinite target priority is not admitted')
    return value


def _contains(pool, target):
    # Native controller class has reference equality, not unit definition/id
    # equality. A duplicate record with identical attributes is not this actor.
    return any(row is target for row in pool)


def highest_priority(targets, stat):
    """GetValidTargets1C32E38..1C32ED3 grouping after tactic validity.

    Exact CB0ED0 comparison: abs(float32(priority-anchor)) < float32(1e-6).
    This is NOT relative Mathf.Approximately. An approximately equal higher
    value is appended WITHOUT updating the anchor. Only the first item or a
    non-equal strictly higher value updates it; lower non-equal items skip.
    Supports allnegative/stealthed lists without inserting a zero baseline.
    ``stat(unit,59)`` must query actual modified TAUNT (native62).
    """
    if not callable(stat):
        raise UnsupportedTargetSelection('Functional native TAUNT query is required')
    selected = []; anchor = 0.0
    for target in targets:
        if target is None:
            raise UnsupportedTargetSelection('Priority grouping expects actual validity-filtered controllers')
        priority = _single(stat(target, TAUNT_PROTOCOL_STAT))
        if selected:
            if abs(_single(priority - anchor)) < PRIORITY_EQUAL_EPSILON:
                selected.append(target)
                continue
            if priority <= anchor:
                continue
            selected.clear()
        selected.append(target); anchor = priority
    return selected


def valid_targets(targets, *, tactic, stat, preferred=None):
    """Native GetValidTargets for shared HP/fled validity tactics0/3/4."""
    if type(tactic) is not int or tactic not in (0, 3, 4):
        raise UnsupportedTargetSelection('Only verified RANDOM/FIXED_SLOT/WEIGHTED_SWITCH target validity is admitted')
    targets = highest_priority((row for row in targets if valid(row)), stat)
    # Native preferred override only applies to an already highest-priority
    # controller. It cannot break taunt/stealth or revive an invalid actor.
    return [preferred] if _contains(targets, preferred) else targets


def choose_target(targets, *, tactic, current, preferred=None, targeting_rng=None):
    """Native RANDOM0/FIXED_SLOT3 tactics, separate from controller shortcuts.

    RANDOM1/switch, overkill2 and weighted4 are not silently treated as random.
    Both supported tactics retain a valid current controller only if it is in
    the actual passed pool. Preferred is ignored here: the controller already
    applied its preferred-highest-priority override in GetValidTargets.

    Direct RANDOM with one candidate still draws NextInt(1) if reacquiring.
    The higher-level controller has a singleton bypass that avoids this draw.
    ``targeting_rng`` is the actual native side-specific target stream (context
    player178/opponent180), never the ability-selection/battle RNG or new seed.
    """
    if type(tactic) is not int or tactic not in (0, 3):
        raise UnsupportedTargetSelection('Only native RANDOM0/FIXED_SLOT3 target acquisition is implemented')
    if not isinstance(targets, (tuple, list)):
        raise UnsupportedTargetSelection('Actual ordered native target pool is required')
    if not targets:
        return None
    if valid(current) and _contains(targets, current):
        return current
    if tactic == 3:
        return targets[0]
    if targeting_rng is None or not callable(getattr(targeting_rng, 'next_int', None)):
        raise UnsupportedTargetSelection('Actual native side-specific target RNG is required')
    index = targeting_rng.next_int(len(targets))
    if type(index) is not int or not 0 <= index < len(targets):
        raise UnsupportedTargetSelection('Native target random result is outside its bound')
    return targets[index]


@dataclass(frozen=True)
class TargetWeight:
    kind: int
    parameter: str | None
    value: float

    def validate(self):
        if type(self.kind) is not int or self.kind not in (0, 1, 2, 3):
            raise UnsupportedTargetSelection('Native targeting weight type is unknown')
        if self.kind in (1, 3) and (not isinstance(self.parameter, str) or not self.parameter):
            raise UnsupportedTargetSelection('Actual native category-weight parameter is required')
        if self.kind == 2 and self.parameter is not None and not isinstance(self.parameter, str):
            raise UnsupportedTargetSelection('Actual native health-weight threshold text is required')
        _single(self.value)


@dataclass(frozen=True)
class TargetWeightSet:
    id: str
    weights: tuple

    def validate(self):
        if not isinstance(self.id, str) or not self.id or type(self.weights) is not tuple:
            raise UnsupportedTargetSelection('Actual native targeting-weight set is required')
        for row in self.weights:
            if not isinstance(row, TargetWeight):
                raise UnsupportedTargetSelection('Native targeting-weight definitions are absent')
            row.validate()


@dataclass(frozen=True)
class WeightQueries:
    has_category: object
    health_percent: object

    def validate(self):
        if not callable(self.has_category) or not callable(self.health_percent):
            raise UnsupportedTargetSelection('Actual native category and HP-percentage queries are required')


def _threshold(text):
    # Native Int32.TryParse3B74B80. Game table ASCII integer thresholds are
    # admitted; missing/malformed/out-of-int32 strings fail parse and skip.
    if text is None:
        return None
    if not text.isascii():
        raise UnsupportedTargetSelection('Culture-dependent health-weight threshold is not admitted')
    text = text.strip(' \t\r\n\v\f')
    digits = text[1:] if text[:1] in ('+', '-') else text
    if not digits or any(char not in '0123456789' for char in digits):
        return None
    value = int(text)
    return value if -(1 << 31) <= value < 1 << 31 else None


def _has_category(queries, unit, parameter):
    result = queries.has_category(unit, parameter)
    if type(result) is not bool:
        raise UnsupportedTargetSelection('Native category query returned an unknown result')
    return result


def target_weight(unit, weight_set, queries):
    """Native GetWeight1C29540: f32 sum, positive clamp, CVTTSS2SI.

    CATEGORY1 adds value if native HasCategory. HEALTH_PERCENT2 adds
    (threshold-currentHPpercent)*value only if its first actual HP percentage
    query is below parsed threshold; it makes a second HP query for the math.
    Undefined0/exclusion3 do not add weight here.
    """
    if not isinstance(weight_set, TargetWeightSet) or not isinstance(queries, WeightQueries):
        raise UnsupportedTargetSelection('Explicit native targeting weights/queries are required')
    weight_set.validate(); queries.validate()
    total = 0.0
    for row in weight_set.weights:
        value = _single(row.value)
        if row.kind == 1:
            if _has_category(queries, unit, row.parameter):
                total = _single(total + value)
        elif row.kind == 2:
            threshold = _threshold(row.parameter)
            if threshold is not None and _single(threshold) > _single(queries.health_percent(unit)):
                difference = _single(_single(threshold) - _single(queries.health_percent(unit)))
                total = _single(total + _single(difference * value))
    total = max(0.0, total)
    if total >= 1 << 31:
        raise UnsupportedTargetSelection('Overflowed native targeting weight is not admitted')
    return int(total)


def choose_weighted_target(targets, *, weight_set, queries, targeting_rng):
    """Native weighted-switch4, including otherwise easy-to-miss draws/bias.

    Ignore current/preferred. Exclusion-category3 filtering happens first;
    0/1 included targets return without any draw or weight calculation. With
    >1, calculate each weight, ALWAYS draw a uniform fallback index, then draw
    NextInt(totalWeight) iff the signed int32 weight sum is positive. The
    subsequent native comparison is roll<=weight, not roll<weight, so zero
    weights at the front can win a genuine roll0. Preserve this source rule.
    """
    if not isinstance(weight_set, TargetWeightSet) or not isinstance(queries, WeightQueries):
        raise UnsupportedTargetSelection('Actual native weighted tactic data/queries are required')
    if not isinstance(targets, (tuple, list)):
        raise UnsupportedTargetSelection('Actual ordered native weighted target pool is required')
    weight_set.validate(); queries.validate()
    included = []
    for unit in targets:
        if not any(row.kind == 3 and _has_category(queries, unit, row.parameter) for row in weight_set.weights):
            included.append(unit)
    if not included:
        return None
    if len(included) == 1:
        return included[0]
    weights = [target_weight(unit, weight_set, queries) for unit in included]
    total = 0
    for value in weights:
        total = (total + value + (1 << 31)) % (1 << 32) - (1 << 31)
    if targeting_rng is None or not callable(getattr(targeting_rng, 'next_int', None)):
        raise UnsupportedTargetSelection('Actual native side-specific target RNG is required')
    fallback_index = targeting_rng.next_int(len(included))
    if type(fallback_index) is not int or not 0 <= fallback_index < len(included):
        raise UnsupportedTargetSelection('Native uniform target fallback is outside its bound')
    selected = included[fallback_index]
    if total > 0:
        roll = targeting_rng.next_int(total)
        if type(roll) is not int or not 0 <= roll < total:
            raise UnsupportedTargetSelection('Native weighted target roll is outside its bound')
        for unit, weight in zip(included, weights):
            if roll <= weight:
                selected = unit
                break
            roll -= weight
    return selected


@dataclass(frozen=True)
class TargetHooks:
    """Functional runtime callbacks, including genuine module SetCurrentTarget.

    Setter stores module.currentTarget, dispatches native view/no-op boundaries
    and actual unit-module OnTargeted; the controller then rereads CurrentTarget.
    PvE opponent OnTargeted is not itself a no-op: it builds ability display
    data before sending it to the view. No-op UI admission belongs to caller.
    """
    stat: object
    get_current: object
    set_current: object

    def validate(self):
        if any(not callable(callback) for callback in (self.stat, self.get_current, self.set_current)):
            raise UnsupportedTargetSelection('Functional native target-controller callbacks are required')


def calculate_and_set(all_targets, *, tactic, hooks, targeting_rng=None,
                      targets=None, preferred=None, weight_set=None, weight_queries=None):
    """BattleTargetingController.CalculateAndSetCurrentTarget1C33020.

    Optional ``targets`` is the native AI/ability supplied candidate list.
    Intersect in its original order; replace max-priority valid targets only
    when the intersection is nonempty. An empty supplied list/intersection
    therefore does not eliminate the controller's ordinary valid targets.
    No native candidate is invented for an empty/dead pool.
    """
    if not isinstance(hooks, TargetHooks):
        raise UnsupportedTargetSelection('Explicit native target-controller hooks are required')
    hooks.validate()
    if not isinstance(all_targets, (tuple, list)) or (targets is not None and not isinstance(targets, (tuple, list))):
        raise UnsupportedTargetSelection('Actual native controller/supplied target lists are required')
    # Reject an unsupported acquisition tactic before querying/mutating a
    # partial operation, even if this particular pool might be a singleton.
    if type(tactic) is not int or tactic not in (0, 3, 4):
        raise UnsupportedTargetSelection('Only native RANDOM0/FIXED_SLOT3/WEIGHTED_SWITCH4 controller acquisition is implemented')
    if tactic == 4:
        if not isinstance(weight_set, TargetWeightSet) or not isinstance(weight_queries, WeightQueries):
            raise UnsupportedTargetSelection('Weighted-switch4 requires actual native data and query callbacks')
        weight_set.validate(); weight_queries.validate()
    candidates = valid_targets(all_targets, tactic=tactic, stat=hooks.stat, preferred=preferred)
    if targets is not None:
        intersection = [target for target in targets if _contains(candidates, target)]
        if intersection:
            candidates = intersection
    if not candidates:
        # Source 1C33159..1C331B9 explicitly retains a raw-living/unfled
        # current target even when absent from the new list. No setter call.
        current = hooks.get_current()
        if current is not None:
            current = hooks.get_current()
            if current is None:
                raise UnsupportedTargetSelection('Current target changed across native getter boundary')
            if valid(current):
                return hooks.get_current()
    if len(candidates) == 1:
        selected = candidates[0]
    else:
        current = hooks.get_current()
        if tactic == 4:
            selected = choose_weighted_target(candidates, weight_set=weight_set,
                queries=weight_queries, targeting_rng=targeting_rng)
        else:
            selected = choose_target(candidates, tactic=tactic,
                current=current, preferred=preferred, targeting_rng=targeting_rng)
    hooks.set_current(selected)
    # Native callbacks can change CurrentTarget; return the current value,
    # not an unconditionally cached chosen controller.
    return hooks.get_current()


# Idle feature reloads retain runtimes and imported DTO constructors. Keep
# these exact fixed-schema types, refreshing validation methods in place;
# unrelated objects with matching attributes still fail typed admission.
for _name, _previous in _previous_records.items():
    if _previous is not None:
        _fresh = globals()[_name]
        if [(f.name, f.type, f.default, f.default_factory, f.init, f.kw_only) for f in fields(_previous)] != [
                (f.name, f.type, f.default, f.default_factory, f.init, f.kw_only) for f in fields(_fresh)]:
            raise RuntimeError('Native targeting record schema changed; restart the helper')
        _previous.validate = _fresh.validate
        globals()[_name] = _previous
del _name, _previous, _previous_records
if '_fresh' in globals():del _fresh
