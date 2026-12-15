"""Native separate selected-enemy/selected-ally TargetingContext, build0.41.1.

CanBeApplied13DF60B..13DF679 stores source18, selectedEnemy20, selectedAlly28,
previousTargets30 and the actual module selection roll38 independently.
SelectUnitsForAbility1C48D7D..1C48D91 and1C48F07..1C48F1B forwards BOTH
controller fields258/260 to ability qualification for ally AND enemy pools.
Evaluate1C34390..1C343B5 selects ally only for ALLY_SIDE2; BOTH1/ENEMY3 use
enemy, while PLAYER4/OPPONENT5 match no SELECTED_TARGET candidate. Exclusion
is different: PassesAllChecks1C34ECB..1C34EF1 uses ally for2, enemy otherwise.

PerformMove1C482E0/1C482E7 retains BOTH supplied controller pointers even when
the chosen basic has no AllyTargetingRuleId. Null/dead/fled enemy reaches
1C487AE -> PerformNextMoveIfAvailable1C48840 and returns false; there is no
enemy retargeting in that branch. This module never chooses a missing target.
"""
from collections.abc import Mapping
from dataclasses import dataclass


class UnsupportedSelectedTargets(ValueError):
    pass


@dataclass(frozen=True)
class TargetingContext:
    potential_targets: tuple
    self_unit: object
    selected_enemy: object | None
    selected_ally: object | None
    previous_targets: tuple | None
    random_unit_index: int


def _side(value):
    if type(value) is not int or value not in (1, 2, 3, 4, 5):
        raise UnsupportedSelectedTargets('Actual native target-rule battle side is required')
    return value


def selected_for_rule(context, battle_side):
    """SELECTED_TARGET reducer. BOTH means selected ENEMY, not a union."""
    if not isinstance(context, TargetingContext):
        raise UnsupportedSelectedTargets('Actual separate selected-target context is required')
    side = _side(battle_side)
    return context.selected_ally if side == 2 else context.selected_enemy if side in (1, 3) else None


def excluded_for_rule(context, battle_side):
    """excludeSelectedTarget predicate. PLAYER/OPPONENT also use ENEMY."""
    if not isinstance(context, TargetingContext):
        raise UnsupportedSelectedTargets('Actual separate selected-target context is required')
    return context.selected_ally if _side(battle_side) == 2 else context.selected_enemy


def context_from_ids(units, owner, *, potential, selected_enemy, selected_ally,
                     previous_targets, seed):
    """Preserve explicit controller fields, including null and unused ally.

    IDs resolve to the CURRENT controller objects. Selected pointers need not
    belong to this module's potential pool; they are predicates, not additions
    to that pool. No health, side, self-target or null fallback is inferred.
    """
    if not isinstance(units, Mapping):
        raise UnsupportedSelectedTargets('Actual current controller map is required')
    if type(seed) is not int or not -(1 << 31) <= seed < 1 << 31:
        raise UnsupportedSelectedTargets('Actual native signed module selection roll is required')

    def controller(identity, nullable=False):
        if nullable and identity is None:
            return None
        if type(identity) is not str or not identity or identity not in units:
            raise UnsupportedSelectedTargets('Unknown native selected/context controller')
        current = units[identity]
        if getattr(current, 'id', None) != identity:
            raise UnsupportedSelectedTargets('Native controller map identity is ambiguous')
        return current

    def ordered(identities):
        if (type(identities) not in (list, tuple)
                or any(type(identity) is not str for identity in identities)
                or len(identities) != len(set(identities))):
            raise UnsupportedSelectedTargets('Actual unique native ordered controller IDs are required')
        return tuple(controller(identity) for identity in identities)

    return TargetingContext(ordered(potential), controller(owner),
        controller(selected_enemy, True), controller(selected_ally, True),
        None if previous_targets is None else ordered(previous_targets), seed)


def resolve_context(runtime, rules, context):
    """Run complete existing native predicates/reducers with both selections.

    Effect application and query targets use the same targeting evaluator.
    This consumes no RNG, ignores no ally field, and preserves rule-major
    output order, including repetitions across distinct rules. The supplied
    module selection roll owns random/survivability tie reduction.
    """
    if not isinstance(context, TargetingContext):
        raise UnsupportedSelectedTargets('Actual separate selected-target context is required')
    from journey_target_rules import evaluate_preferred_rules, UnsupportedTargetRule
    try:
        return evaluate_preferred_rules(runtime, rules, context.potential_targets, context,
                                         context.random_unit_index)
    except UnsupportedTargetRule as error:
        raise UnsupportedSelectedTargets(str(error)) from error


def resolve(runtime, rules, owner, *, potential, selected_enemy, selected_ally,
            previous_targets, seed):
    """Convenient full resolver for module prepass and effect/query execution."""
    context = context_from_ids(runtime.units, owner, potential=potential,
        selected_enemy=selected_enemy, selected_ally=selected_ally,
        previous_targets=previous_targets, seed=seed)
    return resolve_context(runtime, rules, context)
