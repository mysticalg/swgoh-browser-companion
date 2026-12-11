# Standard and commander target conditions

Ordinary ALL, SELECTED and SELF effect paths now apply the same standard/
commander unit-class predicate as preferred and seeded-choice targeting.
Validation admits only protocol STANDARD6 and COMMANDER7, translated to native
0 and1. A unit's squad role (leader/support/ordinary) is a separate field and
cannot substitute for its definition class.

## Native evidence

BattleEffectTargetDO.CanBeApplied105A195..105A1E6 reads the class list at28.
An empty list bypasses class lookup. A nonempty list reads the controller's
UnitDO98, its definition40 and class byteC4, then calls the native class-list
Contains helper16F20. Multiple classes therefore form a membership union.
The UnitDef native input adapter already retains this definition class through
unit_class_from_protocol; this increment connects it to ordinary effects.

Unknown/missing classes are rejected when the predicate needs them. Empty
criteria and candidates excluded by the ordinary side/selection pool do not
require a class value. Missing classes are never inferred from roster position,
squad role, character name or faction. Qualification consumes no additional RNG.

Seven focused tests exercise ALL, SELF, SELECTED, the class union, ordinary versus
preferred agreement, read-only qualification and invalid metadata. The original
`generic_target_lock_all_unavoidable` effect is executed as a triggered child:
two standard enemies receive Target Lock and its actual local feat counter
increments twice; a commander enemy is excluded. This is an offline original-
effect check, not a live account counter increase or complete character ability.

The current catalogue has1885 nonempty class-filter target rows using ordinary
ALL/SELECTED/SELF selectors, including definition/tier variants. This number is
not a count of newly executable abilities or completed quests. Fleet encounter
execution is not established by admitting a shared unit-class predicate.

Full encounter readiness and finish submission remain false. No account requests,
resource spending or synthetic win submission were used for this increment.
