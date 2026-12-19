# Cached evasion notifications at effect entry

Source: original build0.41.1 ApplyEffects18D1F20 and RollTargetEvasion18D3060;
image SHA256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
Native/protocol condition numbers below were checked with original
ConditionTypeEnumHelper.Translate; see [the enum audit](journey-condition-number-audit.md).

After actor PREEFFECTEVAL38, target RECEIVEPREEFFECTEVAL39, and ability-record
creation at18D236E, ApplyEffects processes its earlier cached evaders:

1. Outer loop is native apply type0 UNAVOIDABLE,1 PHYSICAL,2 MENTAL
   (protocol1,2,3), at18D2383. It fetches that type's HashSet from dictionary58.
2. For each cached target, DisplayEvasion(target,applyType,AbilityDO) at18D2437.
3. Target DODGED native30/protocol30 at18D2448: recipient=evading target,
   associated unit=ability actor, ability definition descriptive tags.
4. Actor WAS_DODGED native31/protocol31 at18D2459: recipient=ability actor,
   associated unit=that evading target, same ability tags.
5. Query the **evading target's** native owner at18D2463. Only owner0 increments
   BattleStatController.playerSuccessfulEvasions4C at18D2486, after both reactions.

Helpers TargetTriggerDirectedTagCondition18D4460 and
OwnerTriggerDirectedTagCondition18D4540 use plain directed dispatch for an empty
tag list, otherwise the directed-tag helper. No null-associated substitution or
effect-tag substitution is made.

There is no new HP, faction, target-qualification or passed-mask filter in this
notification loop. RollTargetEvasion already computed masks: bit0/1/2 represent
passed native apply types0/1/2. Its builder tests the module's corresponding bit
at18D37B6. A failed bit adds the target to the corresponding evading set at18D3800.
Only module-qualified targets are considered by that earlier builder.

The notification phase does not reroll evasion or recompute masks after pre-effect
reactions. A target stored for two apply types receives both pairs twice, and can
increment the player evasion statistic twice. DODGEDPOSTEVASIONEVAL protocol61
belongs to the earlier once-per-target reporting phase; it does not replace
these per-type DODGED/WAS_DODGED notifications.

## Enumeration order and reentry

RollTargetEvasion clears dictionary58 at18D356E and constructs three **new**
HashSets at18D3590/18D35A2, then stores them under keys0..2 at18D35D9. The builder
only adds to those fresh sets; it does not remove/reuse entries. Duplicate adds
do not create another member. Thus cache insertion order is slot order for this
admitted fresh construction.

Actual HashSet enumerator MoveNext34AB050 scans its slot array in ascending
index, skipping hashCode<0. It does not walk hash buckets. It checks the captured
version at iterator+C against set.version38 on every call. Same-controller
reentry or mutation during a callback cannot be silently treated as a snapshot;
it must retain the native mutation failure or remain guarded. Other unit health,
stat or effect changes do not justify rebuilding the private evasion cache.

After all three sets, ApplyEffects creates the new BattleEffectContext at18D24DF
and begins root module effects/chance application at18D25D5.

## Independent native evidence

`tools/verify_journey_evasion_enumerator_native.py`: 20,000 slot layouts and
20,000 version mismatches, zero mismatches. Original normal MoveNext instructions
execute unchanged; original error destinations are redirected to a local
observer rather than constructing a managed exception. This verifies slot order
and the mutation branch, not HashSet hashing/addition or reaction bodies.

The existing evasion-phase native verifier separately executes the original
builder with controlled collection hooks. Neither comparison proves whole-battle
scheduling, actual visual execution or live quest progress. No game process or
account requests are used.
