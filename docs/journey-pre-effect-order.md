# Pre-effect evaluation ordering and identifiers

Native ConditionTypeEnum and Protos.ConditionType are distinct enums. For
these events, checked directly against the original addressed definitions:

| Native | Protocol |
|---|---|
| PRE_EFFECT_EVAL39 | PREEFFECTEVAL38 |
| RECEIVE_PRE_EFFECT_EVAL40 | RECEIVEPREEFFECTEVAL39 |
| POST_EFFECT_EVAL41 | POSTEFFECTEVAL40 |
| RECEIVE_POST_EFFECT_EVAL42 | RECEIVEPOSTEFFECTEVAL41 |

There is no universal native-to-protocol numeric offset. Definitions are
`Assembly-CSharp/ConditionTypeEnum.cs` and
`ProtoOutput/Protos/ConditionType.cs` in the private addressed source export.

## Exact native path

The following is source evidence from GameAssembly build0.41.1 SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

1. PerformMove invokes SelectUnitsForAbility1C48B20 at1C4868C. That method
   calls RollRandomUnitSelection18D3AD0 at1C48C50, performs qualification,
   populates CurrentTargets/attacker membership and finally calls
   RollTargetEvasion18D3060 at1C49158. This precedes ability activation and
   ApplyEffects; pre-effect callbacks do not cause a second evasion roll.
2. PerformMove invokes OnAbilityStarted subscribers at1C486A6, then
   ActivateAbility at1C487A5. The immediate branch forwards to
   ApplyAbilityImmediately, which eventually calls ApplyEffects18D1F20.
3. ApplyEffects records ability execution using BattleStatController at
   18D20E3, before either pre-effect event.
4. Actor PRE_EFFECT_EVAL native39/proto38 is emitted at18D20FA via plain
   ConditionTriggered_Battle1C511F0. R8 is explicitly null at18D20F5.
   **This actor event has no ability descriptive tags or associated unit.**
5. The method then reads actor.CurrentTargets268 at18D210C and enumerates
   that actual list. Each target receives native40/proto39, associated with
   the actor loaded from controller.ownerUnit30. If the ability definition's
   DescriptiveTags list is empty,18D2225 calls directed1C51800; otherwise
   18D2263 calls tagged-directed1C51AE0 using Definition70.DescriptiveTagsA8.
   These are ability tags, not the current root effect's tags. No extra
   alive, fled, side or evasion-cache filter is added to this loop.
6. After all target pre-effect callbacks,18D236E constructs a battle ability
   record through1C29920, using the actor UnitDO/owner, ability and existing
   evadingUnits dictionary. The ability modules already exist from controller
   initialization; this call does not reroll their target selections.
7. It then iterates the existing evasion sets for native apply types0/1/2,
   sends cached DODGED/WAS_DODGED notifications at18D2448/18D2459 and updates
   player evasion statistics. These notifications occur **after** pre-effect
   callbacks, while the actual evasion rolls occurred earlier.
8. A new BattleEffectContext(BattleContext) is constructed at18D24DF through
   13D54D0. The controller-module enumerator is boxed/stored at18D253E/2546.
   Root ApplyEffect18D26B0 starts at18D25D5. Root module failed-chance rolls,
   sorting and concrete effect application are later than both pre-effect
   events and use this newly created root context.

A pre-effect reaction may change combat stats used by later root effects,
but does not imply that the earlier qualification or evasion cache should
be recomputed. Native list enumerators are version checked; dynamic changes
to CurrentTargets need their own supported behavior rather than silently
being substituted by a snapshot.

Private original source disassembly: ApplyEffects.asm.txt,
death-SelectUnitsForAbility.asm.txt and ability-order-PerformMove.asm.txt under
work/analysis. This is not an end-to-end battle or server-counter validation;
no game/account actions were used.
