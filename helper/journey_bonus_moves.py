"""Native type-7 assist module, with explicit constructed effect identity.

Build 0.41.1 ApplyToTargets13D8280..13D884A and HasValidTarget13D8850.
The caller owns target selection, RNG/chance envelope, presentation callbacks and
PerformBonusMove. This component is not a complete ability or battle executor.
Effect Guid and BattleEffectDO.MaxBonusMoves must come from construction,
not an effect-definition ID or a guessed attempt limit.
"""
from dataclasses import dataclass
import math
from journey_damage import f32


if 'UnsupportedBonusMove' not in globals():
    class UnsupportedBonusMove(ValueError):
        pass


def _int32(value):
    if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
        raise UnsupportedBonusMove('Actual native signed int32 is required')
    return value


def _signed(value):
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)


_previous_instance = globals().get('EffectInstance')


@dataclass(frozen=True)
class EffectInstance:
    guid: bytes
    max_bonus_moves: int

    def validate(self):
        if type(self.guid) is not bytes or len(self.guid) != 16:
            raise UnsupportedBonusMove('Actual constructed effect Guid is required')
        _int32(self.max_bonus_moves)


if _previous_instance is not None:
    _previous_instance.validate = EffectInstance.validate
    EffectInstance = _previous_instance
del _previous_instance


def validate_effect(effect):
    if type(effect) is not dict or effect.get('type') != 7:
        raise UnsupportedBonusMove('Native bonus-move effect is required')
    # Contextual filtering/gates are applied by the common module envelope.
    params = set(effect.get('param', []))
    if params - {'CONTEXTUAL_FILTER', 'CONDITIONAL_FILTER', 'CONTEXTUAL_EXECUTE', 'CONTEXTUAL_SKIP'}:
        raise UnsupportedBonusMove('Unsupported native bonus-move parameters')
    for key in ('additiveAmountDecimal', 'contextMultiplierDecimal'):
        value = effect.get(key, 0)
        if type(value) is str:
            try: value = int(value)
            except ValueError as error:
                raise UnsupportedBonusMove('Native decimal amount is invalid') from error
        _int32(value)


def apply(effect, instance, *, counters, targets, context_scalar, chance_failures,
          enemy_target, ally_target, valid_enemy, paralyzed, recently_summoned,
          before_move, perform_move):
    """Execute the concrete module against its already-qualified target list.

    Native increments the owner's per-instance quota BEFORE testing the
    target's chance failure. Stunned/recently summoned targets consume none.
    The result is the module context, not evidence that PerformMove admitted
    a move, dealt damage, or completed an encounter.
    """
    validate_effect(effect)
    if not isinstance(instance, EffectInstance):
        raise UnsupportedBonusMove('Actual constructed bonus-move instance is required')
    instance.validate()
    if type(counters) is not dict or type(targets) not in (tuple, list) or \
            any(type(value) is not str or not value for value in targets) or len(set(targets)) != len(targets):
        raise UnsupportedBonusMove('Native ordered unique target and quota records are required')
    if type(chance_failures) not in (set, frozenset) or not chance_failures <= set(targets):
        raise UnsupportedBonusMove('Actual qualified-target chance failures are required')
    for callback in (valid_enemy, paralyzed, recently_summoned, before_move, perform_move):
        if not callable(callback):
            raise UnsupportedBonusMove('Native bonus-move execution callbacks are required')
    used = _int32(counters.get(instance.guid, 0))
    # HasValidTarget runs once before GetAmount/iteration. The caller retains
    # owner.EnemyTarget, selecting it through the native controller if null.
    if enemy_target is None:
        return {}
    if type(enemy_target) is not str or not enemy_target or type(ally_target) not in (str, type(None)):
        raise UnsupportedBonusMove('Actual native selected targets are required')
    eligible = valid_enemy(enemy_target)
    if type(eligible) is not bool:
        raise UnsupportedBonusMove('Actual native target health/flee query is required')
    if not eligible:
        return {}
    if type(context_scalar) not in (int, float) or not math.isfinite(context_scalar):
        raise UnsupportedBonusMove('Actual finite global effect context is required')
    amount = f32(f32(f32(context_scalar) * f32(int(effect.get('contextMultiplierDecimal', 0)) / 10000)) +
                 f32(int(effect.get('additiveAmountDecimal', 0)) / 10000))
    # cvttss2si returns INT_MIN for NaN/infinity/out-of-range; leave those
    # unconstructed inputs guarded instead of issuing an invented move count.
    if not math.isfinite(amount) or not -(1 << 31) <= amount < 1 << 31:
        raise UnsupportedBonusMove('Native bonus-move count conversion is outside the admitted range')
    requested = int(amount)
    result = {}
    for target in targets:
        # This is re-read for EACH target because prior assists share quota.
        remaining = _signed(instance.max_bonus_moves - used)
        if remaining == 0:
            break
        count = min(requested, remaining)
        for _ in range(max(0, count)):
            stunned = paralyzed(target)
            if type(stunned) is not bool:
                raise UnsupportedBonusMove('Actual native paralysis/summon state is required')
            if stunned:
                continue
            recent = recently_summoned(target)
            if type(recent) is not bool:
                raise UnsupportedBonusMove('Actual native paralysis/summon state is required')
            if recent:
                continue
            used = _signed(used + 1)
            counters[instance.guid] = used
            if target in chance_failures:
                result[target] = 0.0
                continue
            before_move(target)
            perform_move(target, enemy_target, ally_target)
            result[target] = 1.0
    return result
