"""Native affected-target/attacker lifetime, separate from damage or animation.

SelectUnitsForAbility1C48B20 clears actor.affectedTargets268, appends ally then
enemy CanBeApplied results, and registers the actor only on enemy-result
attackingUnits270 before evasion. ResolveAbility1C4A160 removes one actor and
requests PlayDeath for HP<=0 when no attackers remain. Duplicate requests are
intentional: UnitFSMController.PlayDeath applies its own IsPlayingDeath guard.
"""
from dataclasses import dataclass, field


class UnsupportedAttackRegistration(ValueError):
    pass


def _identity(value):
    if not isinstance(value, str) or not value:
        raise UnsupportedAttackRegistration('Native unit identity is absent')
    return value


@dataclass
class AttackRegistrations:
    affected_targets: dict = field(default_factory=dict)
    attacking_units: dict = field(default_factory=dict)

    def select(self, actor, allied_result, enemy_result):
        actor = _identity(actor)
        allied_result, enemy_result = list(allied_result), list(enemy_result)
        for result in (allied_result, enemy_result):
            if any(_identity(target) != target for target in result) or len(set(result)) != len(result):
                raise UnsupportedAttackRegistration('Expected native insertion-ordered LinkedHashSet result')
        # Native clears only actor.affectedTargets. It does not silently remove
        # old registrations from other units if a reentrant selection occurs.
        self.affected_targets[actor] = allied_result + enemy_result
        for target in enemy_result:
            self.attacking_units.setdefault(target, []).append(actor)

    def inline_death_request_allowed(self, target):
        # ApplyAttackDamage1C49AF0: count<=1, not count==1. Triggered damage
        # without a normal selected ability can legitimately have zero.
        return len(self.attacking_units.get(_identity(target), ())) <= 1

    def resolve(self, actor, target, current_hp, *, request_death):
        actor, target = _identity(actor), _identity(target)
        if type(current_hp) is not int or not callable(request_death):
            raise UnsupportedAttackRegistration('Current native HP and death-request callback are required')
        attackers = self.attacking_units.setdefault(target, [])
        try:
            attackers.remove(actor)  # Native List.Remove: first match only.
            removed = True
        except ValueError:
            removed = False
        if current_hp <= 0 and not attackers:
            request_death(target)
        return removed

    def finish_targets(self, actor, *, receive_post_effect, current_hp, request_death):
        """ApplyEffects completion closure18D4D00 per-target callback order.

        Actor POST_EFFECT_EVAL protocol40 and module shutdown follow this method in the
        caller. It must not be run before the ability's native effect callbacks
        actually complete. Transaction/rollback belongs to that caller.
        """
        actor = _identity(actor)
        if any(not callable(callback) for callback in (receive_post_effect, current_hp, request_death)):
            raise UnsupportedAttackRegistration('Native completion callbacks are required')
        targets = self.affected_targets.get(actor)
        if targets is None:
            raise UnsupportedAttackRegistration('Ability selection has not registered affected targets')
        snapshot = tuple(targets)
        for target in snapshot:
            receive_post_effect(actor, target)
            if self.affected_targets.get(actor) is not targets or tuple(targets) != snapshot:
                raise UnsupportedAttackRegistration('Affected-target mutation during native enumeration is unsupported')
            self.resolve(actor, target, current_hp(target), request_death=request_death)
        # Native retains affectedTargets until the next SelectUnitsForAbility;
        # clearing here would lose observed state and change reentry behavior.
