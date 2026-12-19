# Native Journey random-stream implementation plan

This plan identifies original0.41.1 instruction paths needed to replace
externally supplied combat decisions. It is source evidence, not proof of a
seed-correct full encounter or a server-confirmed quest clear. No account
action was performed for this audit.

## Shared base path and module behavior

Addressed metadata declares ApplyToValidTargets only on
BattleEffectControllerModule13DDF80 for the relevant concrete modules below.
They override ApplyToTargets, so the base filtering/chance/attempt path still
applies. In the normal non-SINGLE_CHANCE_ROLL path, the base draws one chance
roll for every qualified target at13DEBAC..13DECC7, including effect chance100,
then records attempt metrics13DF028, then dispatches the concrete module at
13DF08E. These chance draws precede that module's per-target operations.

| Operation | Original concrete method | Behavior after base chance flags |
| --- | --- | --- |
| QUERY_STAT | QueryStat.ApplyToTargets13E53A0 | Tests chance flag13E5555; a passed target queries its current stat at13E5594; an absent/failed query stores zero. No additional RNG in the stat read itself is established. |
| MODIFY_STAT | PersistentEffect.ApplyToTargets13E2200 | Tests chance flag13E25D7. Failed target skips application. A passed target reaches resistance unless it is a buff or UNRESISTABLE, then numeric amount/application/callbacks. |
| Triggered APPLY_EFFECT | Same persistent module13E2200 | Same chance/resistance prefix. Installs marker and its trigger/expiry trackers; children execute later through native trigger callbacks, each with its own normal effect-module path. |
| QUERY_COUNT | QueryCount.ApplyToTargets13E4520 | Chance flag at13E47DF; failure stores per-target zero at13E4B24. Ordinary success stores one at13E4AE7. COUNT_ACTIVE_EFFECTS enters a separate per-instance/tag-count branch13E4812..13E4A4C. |
| RECOVER_SPEED_FILL | Recovery.ApplyToTargets13E6C10 | Tests chance flag13E6E05; failure stores per-target zero13E6EB4; success calls ApplyToTarget13E6E3F. Speed-fill-specific bypass/amount/callback behavior belongs to ApplyToTarget13E6FA0, not the chance preloop. |
| DAMAGE | Damage.ApplyToTargets13D9F30 | Tests chance dictionary13DA304 before damage13DA32F. This flag is not the ability's evasion result. A passed target reaches pre-damage, source/percentage arithmetic, critical, damage-modifier, mitigation, variance and health application in native order. |

Zam's special graph contains query-stat, potency MODIFY_STAT, bomb APPLY_EFFECT,
and Speed Up MODIFY_STAT operations. Its basic additionally uses QUERY_COUNT
and RECOVER_SPEED_FILL in the quicken handler. Do not replace their per-target
context values with list lengths that ignore failed chance flags.

## Chance, resistance, critical and variance

FailedChanceRoll13DF480 always draws nextInt(100), including chance0 and100,
then returns roll>=Chance. The standalone original-method verifier confirms
both output and final RNG seed. SINGLE_CHANCE_ROLL instead draws once earlier
at13DE331; failure aborts the operation and success uses false per-target
failure flags. Context gates and their early-exit order must also remain native.

Persistent resistance follows its already-computed chance flag. The original
per-target loop completes resistance, application and callbacks before moving
to the next target. The independently verified helper
journey_resistance.py covers native float32 arithmetic, explicit draw and
source-backed bypasses. The allied bypass requires the target controller's
actual AllyUnits plus AllyReinforcements membership; ownership labels alone
are insufficient. See thermal-graph-audit.md for formulas and original ranges.

Damage calls ProcessCritChance13DAE10 for physical/special damage when
the battle-type module's AllowChanceMechanics interface slot19 returns true
at13DA3E6. This is not the effect-parameter enum with value19. Percentage damage does not itself
skip the critical draw. The chance and strict nextInt(100) comparison are
separate from the effect's chance flag and from the ability's evasion decision.
Type28 MODIFY_DAMAGE outgoing/incoming aggregation is called13DA487, then
mitigation13DA49F, before the variance calculation.

Variance13DA4AD..13DA542 tests positive pre-variance damage and a predicate on
ResultVariance before computing spread=int32(float32(damage*variance)). If that
branch executes it calls nextInt((spread*2)|1) at13DA52F and subtracts spread.
Thus a nonzero variance with a truncated spread of zero still draws
nextInt(1). Merely checking `if spread` would silently desynchronize the stream.
The exact tiny-value predicate C78270 at13DA4D9 remains to be identified before
claiming generalized float-boundary compatibility.

## Earlier random-selection and evasion phases

BattleEffectControllerModule.RollRandomUnitSelection13DF420 is especially
important: its entire51-byte method unconditionally advances JavaRandom once,
extracts next(32), and stores it at module field44. There is no SELF/all-target
exemption inside this method. AbilityController.RollRandomUnitSelection18D3AD0
is the module-loop entry point. It visits `_controllerModules` (field28) in
native list order and invokes interface slot5 at18D3C4C for every module.

Module construction is top-level in the verified normal and selected-tier
paths. Initialize18D1290..18D133B iterates AbilityDefinitionDO.EffectReference
(definition fieldB8), converts each reference through factory1056720 and calls
AddEffect18D1470 once. The selected-tier branch18D10E0..18D115D similarly
iterates AbilityTierDO.EffectReference(field40). AddEffect creates and appends
one module and does not recursively call itself for child references. The
native ability mapping/selected-tier identity must still be known from input;
do not substitute the catalogue base list for an upgraded or replaced list.

The caller is Unit.SelectUnitsForAbility1C48B20: it invokes that prepass at
1C48C50, then RollTargetEvasion18D3060 at1C49158 before returning. PerformMove
calls SelectUnitsForAbility at1C4868C immediately after its special-cooldown
assignment1C48672 and before activation callbacks. Another direct path calls
SelectUnits1C436AA followed immediately by ApplyEffects1C436BF. Thus ability
effect execution begins after a module-selection prepass and target-evasion
phase; consuming only chance/resistance/critical draws is insufficient.

A restricted seeded graph replay must therefore require an explicitly
identified checkpoint after both earlier phases, or implement those phases.
Do not accept a battle-start seed and silently pretend it is the graph's
starting stream state. Persistent-triggered children need their own verified
module construction/selection path; the top-level ability prepass is not proof
that every triggered child repeats the same prepass.

Ability-level evasion is an earlier separate path:
BattleUnitAbilityController.RollTargetEvasion18D3060 and
CheckTargetEvasion18D3EC0. ApplyEffects18D1F20/ApplyEffect18D26B0 sequence concrete
modules and callbacks. These sites must provide the ordering and caching of
per-target evasion by apply type; a fresh Boolean hit per damage effect is not
evidence of native evasion-stream consumption. Their formulas, bypasses,
draw count, target ordering and callback ordering remain required evidence.
CheckTargetEvasion18D4036..18D4054 returns without RNG for internal applyType0
(protocol UNAVOIDABLE1); internal1/2 enter physical/special evasion arithmetic.
Zam's bomb handler is protocol applyType2, so its special is not an entirely
unavoidable graph. Further no-draw checks include ally-list membership,
target health, stun and fled status. RollTargetEvasion18D3450..18D34B2 loops
all three apply types per target in its inspected path; cache/list construction
must be understood before assuming a single physical-only draw for the special.

## Untriggered APPLY_EFFECT wrappers

Do not assume that recursively executing a wrapper's children consumes no
wrapper-level random draw. AbilityController.AddEffect18D1470 obtains a concrete
module through factory13E0C90 and initializes/appends it; the exact untriggered
APPLY_EFFECT construction/activation path still needs verification. The
persistent module's normal path calls Unit.ApplyPersistentEffect1C4C4E0 at
13E3085. That method calls AutoTriggerEffect1AEDB30 only for the definition's
TriggerOnApplication field13 at1C4C742..75A. Empty trigger lists and an explicit
TriggerOnApplication flag are not interchangeable facts. Until the factory and
tracker initialization path is verified, keep those wrappers outside any claim
of complete seed-correct execution rather than inventing their draw count.

## Concrete next implementation gates

1. Implement the confirmed selection-prepass/evasion/effect phases and resolve
   the remaining evasion formulas, target qualification and persistent-triggered
   child construction/selection order.
2. Feed a single transactional JavaRandom state through those stages; preserve
   all chance100 and nextInt(1) draws and rollback RNG state on unsupported paths.
3. Preserve chance flags and zero result contexts, then per-target resistance,
   critical, variance and nested callbacks in original list/priority order.
4. Independently compare original-byte execution and resulting RNG state for
   representative complete effect/ability sequences, not just leaf formulas.
5. Connect automatic turns, deaths and stages and compare the complete battle
   record before any live completion submission or quest-counter claim.

Existing leaf verifiers are necessary evidence for their stated scopes. They
do not prove steps1,4,5 or a full Journey clear.
