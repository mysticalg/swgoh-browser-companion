"""Native MODIFY_RECOVER33 amounts and the shared modifier reducer.

Pinned0.41.1 GameAssembly SHA256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
PersistentEffectModule13E2864 sends internal32 to the same13E2C17 amount
and zero-skip branch as MODIFY_DAMAGE28. MultiplierAmount is not consumed.
ProcessRecoverModification13E84A0/Unit.GetModifyEffectAmount1C530F0 pass
internal32 plus HEALTH0/SPEED_FILL1/ABILITY_COOLDOWN2/SHIELD3. Reducer
1AF0670's32 branch selects the exact recovery discriminator at1AF0930..
1AF0B59, then uses the same tag/stack/sign reduction as damage. The unit
wrapper combines outgoing46 and incoming45 at1C53144..1C531F4.

The source-shared damage helper supplies that exact finite-input arithmetic;
its type29 projection is only an implementation adapter, never a different
gameplay effect. Native context, current categories/active-effect tags,
descriptive tags, resolved stacking lines and explicit epsilon are required.
Chance/resistance/targeting, registration and expiry remain runtime work.
Direct Unit.ApplyHeal, encounter recovery and health steal do not call this
effect-module modifier query.
"""
from dataclasses import dataclass

import journey_damage_modifiers as common


if 'UnsupportedRecoveryModifier' not in globals():
    class UnsupportedRecoveryModifier(ValueError):pass


RECOVERY_TYPES = dict(HEALTH=0, SPEED_FILL=1, ABILITY_COOLDOWN=2, SHIELD=3)
_DIRECTIONS = frozenset(('INCOMING', 'OUTGOING'))
_PARAMETERS = (_DIRECTIONS | frozenset(RECOVERY_TYPES)
    | frozenset(('UNRESISTABLE', 'CONTEXTUAL_EXECUTE', 'CONTEXTUAL_SKIP',
                 'FORCE_BUFF', 'FORCE_DEBUFF')))
_previous_modifier = globals().get('Modifier')


@dataclass(frozen=True)
class Modifier:
    effect_id: str
    amount: float
    stacking_line: str | tuple
    directions: frozenset
    affected_tags: tuple
    recovery_type: int

    def validate(self):
        if type(self.recovery_type) is not int or self.recovery_type not in RECOVERY_TYPES.values():
            raise UnsupportedRecoveryModifier('The native recovery discriminator is required')
        try:_generic(self).validate()
        except common.UnsupportedDamageModifier as failure:
            raise UnsupportedRecoveryModifier(str(failure)) from failure


if _previous_modifier is not None:
    _previous_modifier.validate = Modifier.validate
    Modifier = _previous_modifier
del _previous_modifier


def _generic(value):
    return common.Modifier(value.effect_id, value.amount, value.stacking_line,
                           value.directions, value.affected_tags)


def _projection(effect):
    return dict(effect, type=29, param=[flag for flag in effect['param']
        if flag not in RECOVERY_TYPES and flag not in ('FORCE_BUFF', 'FORCE_DEBUFF')])


def validate_effect(effect):
    if (type(effect) is not dict or type(effect.get('type')) is not int or effect['type'] != 33
            or type(effect.get('param')) not in (tuple, list)):
        raise UnsupportedRecoveryModifier('An actual protocol MODIFY_RECOVER definition is required')
    flags = effect['param']
    if (any(type(flag) is not str for flag in flags) or len(flags) != len(set(flags))
            or set(flags) - _PARAMETERS or len(set(flags) & set(RECOVERY_TYPES)) != 1
            or {'FORCE_BUFF', 'FORCE_DEBUFF'} <= set(flags)):
        raise UnsupportedRecoveryModifier('Unsupported or ambiguous recovery modifier parameters')
    try:common.validate_effect(_projection(effect))
    except common.UnsupportedDamageModifier as failure:
        raise UnsupportedRecoveryModifier(str(failure)) from failure


def capture(effect, context_scalar, *, stacking_line, epsilon):
    validate_effect(effect)
    try:
        actual = common.capture(_projection(effect), context_scalar,
                                stacking_line=stacking_line, epsilon=epsilon)
    except common.UnsupportedDamageModifier as failure:
        raise UnsupportedRecoveryModifier(str(failure)) from failure
    if actual is None:return None
    selector = next(RECOVERY_TYPES[flag] for flag in effect['param'] if flag in RECOVERY_TYPES)
    return Modifier(actual.effect_id, actual.amount, actual.stacking_line,
                    actual.directions, actual.affected_tags, selector)


def reduce(trackers, *, direction, recovery_type, other_categories,
           other_active_effect_tags, recovery_descriptive_tags):
    if (type(recovery_type) is not int or recovery_type not in RECOVERY_TYPES.values()
            or type(trackers) not in (tuple, list)):
        raise UnsupportedRecoveryModifier('An ordered recovery tracker collection and native discriminator are required')
    rows = []
    for value in trackers:
        if not isinstance(value, Modifier):
            raise UnsupportedRecoveryModifier('An initialized native recovery tracker is required')
        value.validate()
        if value.recovery_type == recovery_type:rows.append(_generic(value))
    try:
        return common.reduce(rows, direction=direction, other_categories=other_categories,
            other_active_effect_tags=other_active_effect_tags,
            damage_descriptive_tags=recovery_descriptive_tags)
    except common.UnsupportedDamageModifier as failure:
        raise UnsupportedRecoveryModifier(str(failure)) from failure


def multiplier(outgoing, incoming):
    try:return common.multiplier(outgoing, incoming)
    except common.UnsupportedDamageModifier as failure:
        raise UnsupportedRecoveryModifier(str(failure)) from failure
