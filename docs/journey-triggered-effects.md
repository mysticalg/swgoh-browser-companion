# Triggered persistent child execution

Read-only native build0.41.1 source audit, SHA256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
No account requests or battle outcomes were submitted for this audit.

## Per-trigger/per-child random state

Normal condition triggers enter TriggerConditionMet1AED510, which collects
matching BattlePersistentEffectData records and calls ApplyTriggeredEffect
1AEE0C0. AutoTriggerEffect1AEDB30 separately finds the matching applied effect
record by effect identity and enters the same ApplyTriggeredEffect path.

ApplyTriggeredEffect allocates a **new empty BattleEffectContext per persistent
record** at1AEE1F7..1AEE213, obtains that record's child effects, then invokes
Persistent.ApplyEffect1AEE390. Children of that persistent record share this
new context; parent ability numeric result dictionaries are not inherited.
The next persistent record receives another new context. Numeric persistent
ContextValue is not passed into this constructor or seeded as a result here.

For every child enumerated by Persistent.ApplyEffect:

1. Get the child effect and stacking-line override/fallback.
2. Create a fresh controller module through factory13E0C90 at1AEE561.
3. Initialize it with that effect, native UnitMoveType.TRIGGERED_EFFECT5 and
   the current BattleContext at1AEE585.
4. Invoke interface slot5, RollRandomUnitSelection, at1AEE599.
5. Call the module's ApplyToValidTargets directly at1AEE767.
6. Shutdown the module at1AEE77B; child enumeration advances via the supplied
   completion callback1AF2260. Callback synchronization depends on the module.

RollRandomUnitSelection13DF420 always advances the shared battle JavaRandom
once, retaining the upper32 bits as the signed selection integer at module44.
It is next(32), not nextInt(100) or a bounded target-index draw, and occurs even
when a child ultimately qualifies no targets. Modules are recreated; the parent
selection roll is not inherited as a cached child selection value.

GetStackingLine1AEF760 uses an explicit override first, then special-cases only
LEADER_ABILITY3 and UNIQUE_ABILITY6. TRIGGERED_EFFECT5 follows the ordinary
ability-stacking-line default at1AEF83B. Before child module creation,
Persistent.ApplyEffect1AEE537..1AEE561 uses the child's nonempty override or
falls back to the triggering persistent record's parent stacking line; a custom
parent line therefore propagates. Module initialization13DDE70 stores the
effect/move/context and does not overwrite the holder's selected enemy/ally.

This route has **no BattleUnitAbilityController.RollTargetEvasion or
CheckTargetEvasion invocation**. It proceeds directly through the base effect
module, which still performs normal target qualification, chance prepass,
post-chance priority sorting and concrete per-target draws. Do not insert an
ability evasion draw before every triggered child.

## Candidate pool and selected targets

At1AEE5C4 the controller queries IBattleController method slot23,
`get_CombatType`. Native CHARACTER0 (protocol1) supplies
BattleUnitsController._allUnitControllers, field98, directly to the child.
Native SHIP1 (protocol2) concatenates that list first and then the list from
IBattleReinforcementController.GetReinforcements, method slot10, using the
two-element enumerable array assembled at1AEE5F3..1AEE6C7.

RebuildAllUnitsContainer1D81D20 constructs _allUnitControllers by clearing it,
inserting _playerUnitControllers(field88), then _opponentUnitControllers
(field90), at1D81DBB/1D81DF4. Those are native main-controller lists; reserves
not in those lists must not be inserted into the character candidate pool
just because they exist in a Python runtime dictionary. This container rebuild
adds no HP, fled or deployed predicate. Later target qualification applies the
actual target definition's health/deployment/category/tag and other predicates.

Native base ApplyToValidTargets reads the passed owner's EnemyTarget258 and
AllyTarget260 separately at13DE5CB/13DE5D2, and obtains previous targets from
the last result set at13DE5DE..13DE603 before calling CanBeApplied. Triggered
effects therefore do not infer a selected target from the event associate.
An integration must preserve those native stored selections or guard child
definitions requiring an unknown selected enemy/ally. It must also preserve
the actual previous-result context when a target definition uses it.

The explicit triggerUnit is passed as conditionTarget at1AEE6E2/1AEE73C.
CONDITIONAL_FILTER is then a separate native restriction at13DE744..13DE7D6;
it removes every qualified target other than that conditionTarget, including
all targets when it is null. It does not replace the candidate pool or bypass
the ordinary target-definition predicates.

## Affected owner and original creator are different inputs

Persistent.ApplyEffect passes the persistent controller's `_owner` as the
ApplyToValidTargets owner (1AEE6CB/1AEE734). This is the affected effect holder,
not BattlePersistentEffectData.Source. During persistent application, the
child effect's Creator field is populated with the original applier
(13E2EF1); Creator remains a separate value.

Damage.ApplyToTargets initially sets its stat attacker R15 to the owner
argument at13D9F82. The override routing at13DA071..13DA0CC is explicit:

- SOURCE_OVERRIDE_CREATOR bit35 with a nonnull Creator selects Creator as
  source R12. Otherwise source R12 remains the passed owner.
- STAT_OVERRIDE_CREATOR bit36 with a nonnull Creator selects Creator as stat
  attacker R15. Otherwise stat attacker remains the passed owner.

PRE_DAMAGE uses sourceR12 at13DA329. Source damage, critical chance, critical
damage, damage modifiers and mitigation query stat attackerR15. The source
passed into ApplyAttackDamage at13DA75B is R12; its kill attribution follows
that source. A blanket override to PersistentData.Source would contradict the
original function for unflagged child effects.

Current Zam bomb damage parameters include ABILITY_POWER,
DAMAGE_HEALTH_PERCENTAGE, NO_COUNTER_ATTACK and NO_HEALTH_STEAL, with no
SOURCE/STAT_OVERRIDE_CREATOR flag. For those definitions the passed affected
holder is both source and stat attacker. The percentage source arithmetic
replaces the ordinary source-stat damage value, but this does not erase the
separate critical/modifier/kill source semantics.

## Reset and expiry ordering

TriggerConditionMet gathers its matching applied-effect snapshot before
sequential child execution. ApplyTriggeredEffect's callback1AF2210 advances
to the next matching persistent record; the condition trigger completion
callback1AF1FB0 runs after that list finishes. Only then does1AF2014 call
BattleConditionTracker.ResetCondition18474C0 for the triggering condition.
Reset clears its reported flag and count and rerolls a chance condition when
applicable. A chance-condition reroll must consume its native RNG, not reset
to an inferred success.

Consequently the trigger's reported latch remains set during nested reactions.
Matching nested events may increment its count but cannot fire it again before
completion/reset. Other condition instances can still trigger. Persistent
trigger conditions were cloned into per-record instances in
BattlePersistentEffectData.InitializeF90980, so do not globally reset every
condition of the same type/value when one finishes.

AutoTriggerEffect's own completion disposes its temporary list; it does not
call this condition reset. It must not reset unrelated normal trigger counts.
Trigger and expiration callbacks still obey the previously gathered native
priority/registration order. This audit found no eager persistent removal
before child execution in these trigger paths; expiration remains its own
callback and can remove the record after its trigger fires on the same event.

This source audit supports narrowly guarded seeded triggered-child integration.
It does not establish a complete callback scheduler, original trigger-map
enumeration in every event, all chance-condition reset variants, special
battle-type target unions, or an end-to-end Thermal Detonator quest clear.
