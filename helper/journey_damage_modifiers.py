"""Native finite-input MODIFY_DAMAGE tracker construction and reduction.

Client 0.41.1 GameAssembly SHA-256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
PersistentEffectModule13E2C17..13E2C8E captures the amount. GetEffectData
1AF1920 selects internal type28 (protocol29) and direction45/46. The private
GetModifyEffectAmount1AF0670 filters tags and reduces positive/negative
stacking lines separately. Wrapper1AF0570 combines outgoing and incoming.
DamageModule13DA487..13DA4A8 queries this after critical, before mitigation.

This module performs no target qualification, chance/context gating, tracker
installation, condition registration/expiry or damage. The caller supplies
the actual resolved context, resolved stacking line, current category/effect
tag queries, and the damage definition's descriptive tags. Unknown inputs
are rejected. All effects/trackers passed here must already be admitted.
"""
from dataclasses import dataclass
import math

from journey_damage import f32
from journey_health_limits import _approximately, _epsilon


class UnsupportedDamageModifier(ValueError):
    pass


_DIRECTIONS = frozenset(('INCOMING', 'OUTGOING'))
# Concrete observed Coliseum shapes only. Common module target/chance/context
# handling remains outside this pure component even for these parameters.
_PARAMETERS = _DIRECTIONS | frozenset(('UNRESISTABLE', 'CONTEXTUAL_EXECUTE', 'CONTEXTUAL_SKIP'))


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise UnsupportedDamageModifier('An explicit finite native float32 value is required')
    try:
        return f32(value)
    except (ValueError, OverflowError) as error:
        raise UnsupportedDamageModifier('Native damage modifier exceeds finite float32 range') from error


def _amount(effect, key):
    if key not in effect:
        raise UnsupportedDamageModifier('Native damage modifier coefficient is absent: ' + key)
    value = effect[key]
    if type(value) is str and len(value) <= 20 and value.removeprefix('-').isascii() and value.removeprefix('-').isdigit():
        value = int(value)
    if type(value) is not int or not -(1 << 63) <= value < 1 << 63:
        raise UnsupportedDamageModifier('Native fixed-point damage modifier coefficient is invalid')
    return _number(value / 10000)


def _line(value):
    # The runtime replaces each native DISTINCT_STACKING_LINE GUID with a
    # unique opaque tuple. Ordinary/overridden native lines are strings.
    if isinstance(value, str) and value:
        return value
    if (type(value) is tuple and len(value) == 2 and value[0] == 'distinct'
            and type(value[1]) is int and value[1] > 0):
        return value
    raise UnsupportedDamageModifier('The resolved native stacking line is required')


def _strings(values, description):
    if not isinstance(values, (set, frozenset, tuple, list)) or any(not isinstance(v, str) or not v for v in values):
        raise UnsupportedDamageModifier('Explicit ' + description + ' are required')
    return frozenset(values)


def _criteria(values):
    if not isinstance(values, (tuple, list)):
        raise UnsupportedDamageModifier('Native affected-tag criteria are absent')
    result = []
    for row in values:
        if (not isinstance(row, dict) or not isinstance(row.get('tag'), str)
                or not row['tag'] or type(row.get('exclude')) is not bool):
            raise UnsupportedDamageModifier('Native affected-tag criterion is invalid')
        result.append((row['tag'], row['exclude']))
    if len({tag for tag, _ in result}) != len(result):
        raise UnsupportedDamageModifier('Native affected-tag criteria repeat a Listionary key')
    return tuple(result)


@dataclass(frozen=True)
class Modifier:
    """One active native tracker. Amount is captured once on application."""
    effect_id: str
    amount: float
    stacking_line: str | tuple
    directions: frozenset
    affected_tags: tuple

    def validate(self):
        if not isinstance(self.effect_id, str) or not self.effect_id:
            raise UnsupportedDamageModifier('Native tracker effect identity is absent')
        _number(self.amount)
        _line(self.stacking_line)
        if not isinstance(self.directions, frozenset) or not self.directions or self.directions - _DIRECTIONS:
            raise UnsupportedDamageModifier('Native tracker direction bits are absent')
        if not isinstance(self.affected_tags, tuple) or any(type(row) is not tuple or len(row) != 2 for row in self.affected_tags):
            raise UnsupportedDamageModifier('Native tracker affected-tag criteria are absent')
        _criteria([dict(tag=tag, exclude=exclude) for tag, exclude in self.affected_tags])


def validate_effect(effect):
    """Admit only the concrete known amount/filter shapes, before installation."""
    if not isinstance(effect, dict) or type(effect.get('type')) is not int or effect['type'] != 29:
        raise UnsupportedDamageModifier('An actual protocol MODIFY_DAMAGE definition is required')
    if not isinstance(effect.get('id'), str) or not effect['id']:
        raise UnsupportedDamageModifier('Native damage modifier effect identity is absent')
    flags = effect.get('param')
    if (not isinstance(flags, (tuple, list)) or any(not isinstance(flag, str) for flag in flags)
            or len(set(flags)) != len(flags) or set(flags) - _PARAMETERS
            or not set(flags) & _DIRECTIONS
            or {'CONTEXTUAL_EXECUTE', 'CONTEXTUAL_SKIP'} <= set(flags)):
        raise UnsupportedDamageModifier('Unsupported or ambiguous damage modifier parameters')
    for key in ('additiveAmountDecimal', 'contextMultiplierDecimal', 'multiplierAmountDecimal'):
        _amount(effect, key)
    _criteria(effect.get('effectedTag'))


def capture(effect, context_scalar, *, stacking_line, epsilon):
    """Build the actual captured tracker after common module admission/gating.

    The protocol29 branch ignores multiplierAmount and CONTEXT_MAX_MULTIPLIER
    is outside the admitted shapes. Context scalar is already resolved by
    GetContextValue, including the original graph/reference context indexes.
    Returns None for native's zero-amount application skip.
    """
    validate_effect(effect)
    epsilon = _epsilon(epsilon)
    line = _line(stacking_line)
    scalar = _number(context_scalar)
    additive = _amount(effect, 'additiveAmountDecimal')
    value = _number(_number(scalar * _amount(effect, 'contextMultiplierDecimal')) + additive)
    # FloatEqualCB0ED0 uses abs(additive)<float32(1e-6). Definition decimal
    # coefficients are integer/10000, so this is equivalent to additive==0.
    if additive == 0 and _approximately(value, 0, epsilon):
        return None
    return Modifier(effect['id'], value, line, frozenset(effect['param']) & _DIRECTIONS,
                    _criteria(effect['effectedTag']))


def matches(tracker, *, other_categories, other_active_effect_tags, damage_descriptive_tags):
    """Exact affected-tag test for the other unit and this damage definition.

    HasCategory1C3F9D0, IsEffectActive1C4EC00 and the damage definition's
    descriptive-string list are ORed for each tag. Any positive tag suffices,
    and any matching excluded tag rejects. An empty/all-excluded list needs
    no positive match. Active-effect tags must not include a unit's base tags.
    """
    if not isinstance(tracker, Modifier):
        raise UnsupportedDamageModifier('An initialized native damage tracker is required')
    tracker.validate()
    candidates = (_strings(other_categories, 'current native categories')
                  | _strings(other_active_effect_tags, 'current native active-effect tags')
                  | _strings(damage_descriptive_tags, 'native damage-definition descriptive tags'))
    included = [tag for tag, excluded in tracker.affected_tags if not excluded]
    excluded = [tag for tag, excluded in tracker.affected_tags if excluded]
    return not any(tag in candidates for tag in excluded) and (not included or any(tag in candidates for tag in included))


def reduce(trackers, *, direction, other_categories, other_active_effect_tags, damage_descriptive_tags):
    """Native finite-input reduction of already active type29 trackers.

    Positive and negative trackers occupy separate dictionaries, even on the
    same stacking line. Select max positive/min negative for each line. Sum
    positive lines first, then negative lines, in first-insertion order, with
    float32 rounding at each addition. Equal candidates retain the first.
    """
    if direction not in _DIRECTIONS or not isinstance(trackers, (tuple, list)):
        raise UnsupportedDamageModifier('An ordered native tracker list and query direction are required')
    categories = _strings(other_categories, 'current native categories')
    active = _strings(other_active_effect_tags, 'current native active-effect tags')
    descriptive = _strings(damage_descriptive_tags, 'native damage-definition descriptive tags')
    positive, negative = {}, {}
    for tracker in trackers:
        if not isinstance(tracker, Modifier):
            raise UnsupportedDamageModifier('An initialized native damage tracker is required')
        tracker.validate()
        if direction not in tracker.directions or not matches(tracker, other_categories=categories,
                other_active_effect_tags=active, damage_descriptive_tags=descriptive):
            continue
        value = _number(tracker.amount)
        table = positive if value > 0 else negative if value < 0 else None
        if table is None:
            continue
        key = tracker.stacking_line
        replace = key not in table
        if not replace:
            replace = value > table[key] if value > 0 else value < table[key]
        if replace:
            table[key] = value
    result = _number(0)
    for value in (*positive.values(), *negative.values()):
        result = _number(result + value)
    return result


def multiplier(outgoing, incoming):
    """Public native wrapper, after reducing each unit's trackers separately."""
    out = _number(_number(outgoing) + _number(1))
    inc = _number(_number(incoming) + _number(1))
    return max(_number(0), _number(out * inc))
