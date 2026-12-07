# Native damage RNG boundaries

This is a read-only source audit of build0.41.1, GameAssembly SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
It establishes control-flow evidence, not a complete seeded battle or live quest
clear. Native enums below are explicitly translated to protocol values.

## Evasion precedes effect execution

`BattleUnitAbilityController.RollTargetEvasion`18D3060 is separate from
`BattleEffectControllerDamageModule.ApplyToTargets`13D9F30. The damage module
does not independently roll a hit before each damage target.

RollTargetEvasion iterates affected targets and native apply types0,1,2 at
18D3450..18D34B2, before concrete effect execution. These correspond to
protocol applyType1 UNAVOIDABLE,2 PHYSICAL,3 MENTAL. At18D347E it queries
the battle-type module's `AllowChanceMechanics`; false bypasses the check.
When true it invokes CheckTargetEvasion18D3EC0 for each apply type.

CheckTargetEvasion returns false without a draw for an allied target
(owner.IBattleUnitControllerModule.AllyUnits contains target), the native
bypass-evasion category, nonpositive target HP, stun, fled state, or unavoidable
applyType0 (18D3F7E..18D4042). Otherwise physical/mental stat and constant
families are selected, a nextInt(100) draw occurs at18D4317..18D436F, and
`chance * 100 > roll` is tested. There is no final probability clamp in the
observed arithmetic. The level-delta term is independently clamped.

The loop evaluates all three apply types for each affected target, even when
the current ability's modules subsequently use only one type. Therefore an
unavoidable damage effect does not prove the entire ability consumed no prior
evasion draws. The exact preceding ability phase and affected-target order
must already be known before using its RNG state for a direct effect replay.

Evaded sets are retained by apply type in the ability controller. ApplyEffect
18D28B0..18D29B9 removes targets found in the matching evaded set before calling
the concrete module's base ApplyToValidTargets. It does not replace the effect
chance-failure map with an evasion map. Module.CanBeApplied13DF520 filters
immunity/targeting predicates; it is not the physical hit RNG routine.

## Effect chance draws are a separate prepass

Base ApplyToValidTargets13DDF80 calls FailedChanceRoll13DF480. The normal path
at13DEC84 calls it for every qualified target, even when effect.chance is100.
FailedChanceRoll always consumes nextInt(100), then tests `roll >= chance`.
All target chance flags are prepared at13DEBAC..13DECC7 before concrete
per-target damage processing starts.

SINGLE_CHANCE_ROLL is different: native parameter bit13 causes a single early
draw at13DE32C..13DE33D. Failure exits the effect; the later per-target loop
records false flags without additional draws at13DEC77..13DEC82. Context
skip/execute gates may also terminate the base effect. Do not infer those
paths from the normal per-target case.

Order matters twice. Chance draws follow the qualified-target list order.
After that prepass, List.Sort occurs at13DEDCA. The comparator13E0C20 compares
`UnitDefinitionDO.SquadPositionPriority` (field170) ascending. This originates
from Proto UnitDef field79 `squad_position_priority`, an int32 value. Concrete
damage then uses the sorted order. Creation/cell order is not this comparator.
Equal-priority ordering is not universally stable. The later original-code
verification documented in journey-effect-order.md establishes the native
small-list branches through16 targets, including three-element tie reversal.
A seeded adapter needs both the
prepass order and concrete order, a validated native sort implementation, or
a single-target restriction; assigning each draw to an arbitrary Python
dictionary order is insufficient.

## Per successful damage target

Damage.ApplyToTargets13DA304 reads the previously prepared chance flag. A
failed flag skips the damage path. A passing target follows this sequence:

1. Source/target directed PRE_DAMAGE notification at13DA32F. Its reactions
   can change stats or consume more RNG before the remaining calculations.
2. Source/percentage damage arithmetic at13DA340..13DA3C2.
3. Query BattleTypeModule.AllowChanceMechanics at13DA3E6..13DA3F9. If true,
   call ProcessCritChance13DAE10. Native damageType0 UNMITIGABLE (protocol1)
   returns false without a critical draw. Native physical/special types1/2
   (protocol2/3) calculate chance and consume nextInt(100). Critical reactions
   and the critical multiplier follow when the outcome is critical.
4. Damage modifier aggregation13DA487, then mitigation13DA49F.
5. Optional variance draw13DA4AD..13DA542.
6. Clamp resulting damage to at least1, split protection/HP, and invoke
   ApplyAttackDamage13DA767. Counter, damage, kill, death, and health-steal
   processing have further separate reaction/callback ordering requirements.

The critical gate is **not** EffectParamEnum19 SUPPRESS_VISUALS. The ecx19
argument to the generic interface getter at13DA3F2 is interface method slot19,
`IBattleControllerBattleTypeModule.get_AllowChanceMechanics`. Native interface
metadata method order confirms that identity. Percentage damage by itself
does not skip critical processing or mitigation when its damageType is physical
or special.

## Variance consumes a draw even when the integer spread is zero

The native variance path is entered when prevariance damage is positive and
the effect variance is not approximately zero. It computes:

```
spread = int32(float32(damage * resultVariance))
bound = int32((spread * 2) | 1)
offset = nextInt(bound) - spread
damage = float32(damage + float32(offset))
```

For verified nonnegative finite spread within int32 bounds this produces an
inclusive offset range[-spread,+spread]. A nonzero variance with spread0 still
calls nextInt(1) and consumes RNG. An implementation guarded by `if spread`
would skip that draw incorrectly. `Mathf.Approximately`-style zero comparison
is called throughC78270 at13DA4D9; it compares absolute difference against the
larger relative/epsilon threshold. Fixed variance0 avoids this entire path.
Negative variance, overflowing spread/bound, nonfinite values and unsupported
epsilon/static initialization should remain guarded until separately checked.

## Smallest source-backed seeded damage boundary

A direct effect replay can initially support unavoidable fixed-percentage,
unmitigable, nonlethal damage with variance0 and no source/stat override,
counter, health-steal, modifier, immunity, health-limit or nested reaction
dependencies. Require an explicit verified RNG state at this exact effect
boundary and known qualified/concrete target ordering. Base chance draws still
must occur, including at100 percent. With a single passing target, fixed
unmitigable percentage damage then adds no critical or variance draw.

This boundary does not establish a seeded top-level ability: its earlier
target selection and evasion pass can consume draws. Nonlethal/counter-free
conditions also do not make the full encounter ready. Pre-damage/reaction
guards, criterion bookkeeping and turn/stage handling remain necessary.

The damage result map is populated with the final floating damage value
(XMM8) at13DA925..13DA937 and zero for a failed chance flag. It is not simply
actual HP lost. That separate result-context integration also needs care
before children use a damage effect's output.
