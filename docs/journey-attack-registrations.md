# Ability affected targets and attacker ownership

`helper/journey_attack_registrations.py` models original unit fields
`_affectedTargets268` and `_attackingUnits270`. These determine the authentic
inline death versus assist-window path. A sequential executor must derive their
counts from registration, rather than assume every damage operation has one
attacker.

Original build0.41.1 `GameAssembly.dll` SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

## Selection and lifetime

SelectUnitsForAbility1C48B20 clears only the actor's affectedTargets at
`1C48C14`–`1C48C3D`, then resets native ability targeting state at `1C48C50`.
It makes two ordered CanBeApplied18D2B50 calls:

| Pass | Candidate pool | Result handling |
|---|---|---|
| First, call `1C48D91` | Unit module AllyUnits(slot8), plus ally reinforcements(slot13) for ships | Insert its result's insertion-ordered affected LinkedHashSet into actor.affectedTargets at `1C48DDA`. |
| Second, call `1C48F1B` | EnemyUnits(slot9), plus enemy reinforcements(slot14) for ships | Insert its affected result at `1C48F61`; enumerate **this second result only** and append actor to every target.attackingUnits at `1C4905C`–`1C490D7`. |

Both lists are actual native lists. A target registration appends without
deduplicating existing attackers. The affected list contains ally results then
enemy results; overlap between the two pools is not silently removed from this
list. Each individual CanBeApplied result is a LinkedHashSet. Combined targeting
results used for later evasion are a separate object.

Registration occurs before RollTargetEvasion18D3060, called at `1C49158`.
It therefore cannot be based only on hits, damage effects or unevaded targets.
Allied-result targets are affected but do not receive an attacker registration
from this selection path.

Starting a new selection clears the actor's old affected list. It does not
silently repair stale target attacker lists left by an incomplete/reentrant
previous ability. The helper reproduces this distinction; complete same-actor
reentry remains separately guarded by the engine.

## Completion and death requests

ApplyEffects completion closure18D4D00 enumerates actor.affectedTargets. For each
target:

1. Emit RECEIVE_POST_EFFECT_EVAL native42/protocol41 with actor association and
   the ability tags (`18D4EB2`/`18D4EED`).
2. Remove one first matching actor from target.attackingUnits (`18D4F4F`).
3. Read current target HP. If HP<=0 and the list is now empty, request unit FSM
   PlayDeath(slot7) at `18D4FC7`.

This includes allied affected targets, even when removal finds no actor entry.
After all targets, actor POST_EFFECT_EVAL native41/protocol40 is emitted
(`18D509F`/`18D50CC`), then module disposal/completion callbacks follow. The helper
stops at the per-target sequence so the engine preserves those later boundaries.
Native affectedTargets is retained until the next selection; completion does
not clear it.

Payloads use AbilityDO38→AbilityDefinitionDO70→DescriptiveTagsA8. Target41 has
associated unit=actor, with those ability tags when nonempty. Actor40 has no
associated unit; it uses the same ability tags. These are not an effect's tags.

The renderer-free completion order is pinned through actual delegates:
ApplyEffects refs `18D2043`/`18D255B` encode6000D1B3→completion closure18D4D00.
After target cleanup and actor40, that closure disposes its module enumerator
at18D50E3 and invokes supplied onFinish at18D50F9. For ApplyAbilityImmediately,
reference18D1B6C encodes6000D1AB→closure18D4BA0. It clears persistent effect data
at18D4BEF, invokes onEffectsApplied18D4C05, then onFinish18D4C1E.

PerformMove binds onEffectsApplied at1C48749 (6000278B) to closure1D7A3F0,
which invokes AttackFinished1C491E0. Its onFinish is the different closure1D7A260
(binding1C486CE,60002787), and1C48725/60002789 supplies onVFXSetup. ActivateAbility
call1C487A5 passes these as RDX/R8/R9 respectively. Therefore target41/remove/
death request and actor40 precede AttackFinished's basic11 or special12 followed
by generic10 on this immediate path. They must not be appended after those end
conditions merely because they are described as completion callbacks.

ResolveAbility1C4A160 implements the same remove-first followed by dead/empty
test. It checks dead/empty even when removal found no entry. Therefore repeated
PlayDeath requests are a real native possibility.

ApplyAttackDamage checks `_attackingUnits.Count<=1` at `1C49AF0` before requesting
inline PlayDeath. Count0 is valid, including damage from a triggered effect
without normal ability selection. Count>1 instead uses the death-assist-window
path; later remove-last completion can request PlayDeath.

## Repeated PlayDeath is guarded by the unit FSM

Normal UnitFSMController.PlayDeath1047970 calls get_IsPlayingDeath1046690 at
`104799F`, returning without sending the global event when true. Headless
PlayDeath1048AF0 checks the same underlying predicate. Original recognized names:

`Start Death`, `Check Play Death`, `Play Death`, `Play Death Fade`, `Death Shake`,
`Death Selection`, `Death Spiral`, `Death Crash`, `Death Crash Skid`, `Dead Idle`.

`CharacterWaitScheduler.request` exposes this guard. It is correct to retain and
then ignore the repeated request while already dying/dead-idle; it is incorrect
to replay death-start conditions or throw merely because ResolveAbility requested
the same death again. Direct `start` remains a strict initialization API.

## Validation and boundaries

Six tests cover ally/enemy ordering, multi-attacker assist windows, callback HP
changes, missing registrations, duplicates, retained affected lists, re-selection
and unsupported mutation during native enumeration.

`tools/verify_journey_attack_registrations_native.py` checks the source hash and
selection call/field sites, then executes complete original AddAttacker1C46B20
and ResolveAbility1C4A160 using local objects: 10,000 randomized cases, zero
mismatches. The external CLR List.Remove primitive is controlled with its
first-match semantics; an FSM observer records PlayDeath requests. This proves
the original append/conditional-request behavior, not complete target selection,
evasion, every effect-completion callback, animation delivery or live battle
completion. No game process or account calls occurred.
