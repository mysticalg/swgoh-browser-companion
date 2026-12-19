# Native ability evasion prepass

`journey_evasion.py` implements the original0.41.1 evasion scalar, gated RNG
decision, module-selection draw loop and ordered evasion-cache algorithm.
Target qualification is an explicit input; the helper does not independently
resolve an encounter or submit quest progress.

## Native selection and target order

BattleUnitController.SelectUnitsForAbility1C48B20 calls
AbilityController.RollRandomUnitSelection18D3AD0 at1C48C50, then calls
RollTargetEvasion18D3060 at1C49158. The selection loop visits the controller's
module list in order. Each module.RollRandomUnitSelection13DF420 consumes one
next(32), even if its actual target definition is SELF or all units.

BattleUnitAbilityTargetingResult stores an insertion-ordered LinkedHashSet
union at field10 and a per-apply-type dictionary of LinkedHashSets at field18.
The prepass uses that union once per target, preserving its enumeration order.
The helper TargetingResult.add preserves first insertion for both the union
and each typed list. Callers must construct these from actual native-qualified
module targets, not guessed roster order or just the selected enemy.

RollTargetEvasion18D3060 executes these phases:

1. Owner PRE_EVASION_EVAL (protocol42), no ability-tag payload.
2. For each affected target: directed RECEIVE_PRE_EVASION_EVAL43, then check
   all three internal apply types0/1/2, then directed RECEIVE_POST_EVASION_EVAL45.
   Target callbacks associate the owner and carry the ability's native tags.
3. Store each target's PASSED bitmask (bits0..2), not a failed mask.
4. Clear and rebuild the controller's evading-units dictionary for all three
   types. Visit modules in native list order and that module type's affected
   list. A failed type bit adds the target to that type's evading set.
5. DODGED_POST_EVASION_EVAL61 fires once per distinct evaded target across those
   modules. This callback is not directed; it carries native ability tags.
6. Owner POST_EVASION_EVAL44, carrying native ability tags when present.

The helper requires synchronous callback execution so a pre-evasion condition
can change stats/flags before its target's actual query. Passing a no-op emit
only validates a fixture with no relevant condition reactions. It is not a
substitute for the combat runtime's condition engine.

The native pass checks physical and special evasion for every affected enemy,
even when the graph only uses physical effects. A six-module Zam special with
two enemy targets and an allied SELF target therefore consumes six selection
next(32) draws and four evasion nextInt(100) draws in a reaction-free fixture,
before any base effect chance draw. Its bomb marker has physical applyType2.

## CheckTargetEvasion and stats

Original method18D3EC0 returns false with no random draw for a target in the
owner module's AllyUnits list, target category matching the configured
BattleBypassEvasionCheckCategory, zero health, stun, fled status, or internal
applyType0 (protocol unavoidable1). Unlike the resistance bypass, this method
does not append ally reinforcements to its explicit ally-list membership test.
Callers must supply actual membership, not infer it from a side label.
The whole prepass also skips CheckTargetEvasion when the native battle mode's
AllowChanceMechanics is false, while still running its callbacks/cache phases.

Physical applyType2 queries target protocol12 dodge rating and19 dodge-percent
additive, versus attacker37 dodge-negate rating and33 negate-percent additive.
Special applyType3 uses target13/20 and attacker38/34. These are protocol IDs;
the native internal enum values differ.

Float32 arithmetic follows original18D40B7..18D4312:

`chance = ((rating-negateRating)/ratingMod + (percent-negatePercent)) + clampedLevelTerm + baseChance`

There is no final lower/upper probability clamp. The level term uses target
level minus attacker level. A read-only validated GameConstants capture gave
both physical and special families: ratingMod1200, levelMin0, levelMax0,
perLevel0, baseChance0.019999999552965164. Bypass category was `cannot_evade`.
When no bypass applies, native nextInt(100) is consumed and evasion is true
iff float32(chance*100)>roll. Even a negative chance still consumes that draw.

The ordinary effect FailedChanceRoll phase remains separate and occurs later;
it consumes chance100 draws even when AllowChanceMechanics is false. No such
battle-mode gate appears in its base ApplyToValidTargets caller.

## Verification and limits

Eight focused regressions cover stat mapping, scalar boundaries, gate draw
consumption, target/type/cache order, callbacks, disabled chance mechanics,
module-selection draws and a representative combined prepass seed.
`tools/verify_journey_evasion_native.py` executes the complete original
CheckTargetEvasion instruction body in isolated local memory with controlled
ally/category/stun/stat-query hooks.6000 cases matched both decisions and final
RNG seeds, including3649 no-draw cases, with zero mismatches.

That verifier does not execute native targeting-result construction or the
entire original RollTargetEvasion callback/cache pass. The helper's pass order
is backed by original control-flow inspection and fixtures. Full ability
selection, triggered-child module creation, condition side effects, attack
callbacks, death/turn/stage execution and battle-record serialization remain
separate requirements before claiming a complete native replay or live quest
advancement. Private native captures stay outside the repository.
