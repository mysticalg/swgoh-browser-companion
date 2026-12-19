# Native ability target construction

This audit covers character-mode SelectUnitsForAbility1C48B20, its target
results, and later cached-evasion filtering. Target predicates remain the
combat runtime's responsibility. No account action was performed.

## Side qualification and two different combined orders

After the module-selection random prepass, SelectUnits asks the owner's
controller module for AllyUnits (interface slot8) and calls
Ability.CanBeApplied18D2B50 at1C48D91. It then obtains EnemyUnits (slot9) and
calls the same method at1C48F1B. For ships, CombatTypeEnum.SHIP1 additionally
concatenates ally/enemy reinforcements (slots13/14). Character-mode qualification
must not silently add those pools.

Ability.CanBeApplied iterates top-level controller modules in list order.
Each module gets its own temporary valid-target list, calls the base
CanBeApplied13DF520 via interface slot4 at18D2E2D, then calls
TargetingResult.AddAffectedUnitsF99B90 with that list and the module's apply type
at18D2EB2. AddAffectedUnits creates a missing typed dictionary key BEFORE it
enumerates targets (F99C32..F99CF0), so an empty list still records that type's
insertion position.

Native uses those results in two different ways:

- The owner's `_affectedTargets` execution candidate list receives AddRange of
  the ALLY global affected list at1C48DDA, then AddRange of the ENEMY global
  affected list at1C48F61. This is ally-first.
- Evasion receives CombineResults with FIRST=enemy, SECOND=ally at1C49101/142.
  CombineResultsF99E50 enumerates each input's typed dictionary keys in entry
  order, obtains that key's target list, and re-adds it through AddAffectedUnits.
  It does not simply concatenate the inputs' global affected lists. The evasion
  union is therefore enemy-first, grouped by first-seen apply-type keys.

`TargetingResult.type_order` and `.combine` retain this empty-key and typed-list
ordering. `journey_ability_targets.AbilityTargets` exposes separate
`evasion_result` and `affected_candidates` values. A Zam-style fixture with
SELF query/potency roots followed by physical bomb application produces enemy
targets before owner in the evasion union, but owner before enemies in the
execution candidate list.

## Qualification predicates and timing

The base CanBeApplied13DF520 first filters potential candidates against native
effect-tag immunity using13DF747 -> IsImmuneToEffect13E0820, then invokes target
evaluation1034DB0. It does not consult the ability's previous evasion cache.
No CONTEXTUAL_EXECUTE, CONTEXTUAL_SKIP, or CONDITIONAL_FILTER execution gate is
applied here; those belong to the later ApplyToValidTargets path.

For a single admitted target definition using protocol unitSelect1 ALL,
2 SELECTED,4 SELF or the already-validated role selectors9/10, native
EvaluateSingle1C34150 loops context.PotentialTargets in order at1C3425D. The
SELF branch compares context.Source to the current candidate at1C343E2; it
cannot select an owner who was absent from that side's candidate pool.
Ordinary health, deployment, category, active-effect, exclusion and flee checks
still apply. Thus a restricted runtime can qualify each actual native side
pool, preserve its order, and call TargetingResult.add per top-level module.
Calling `_targets` across arbitrary dictionary unit order and immediately
adding the result is insufficient. Multiple target-definition rule union/order
and broader selectors need separate validation before using this shortcut.

SELECTED also has two distinct native context fields. EvaluateSingle's branch
at1C34390 routes BattleSide1 BOTH or3 ENEMY to SelectedEnemy(field20), and
BattleSide2 ALLY to SelectedAlly(field28). PLAYER/OPPONENT sides4/5 fall through
without a selected match in that branch. A single `selected` argument cannot
stand for both fields. Until dual-selection handling is implemented, restrict
seeded SELECTED rules to sides1/3 and require a supplied selected enemy to
belong to the owner's actual enemy pool. An empty allyTargetingRuleId alone
does not establish that the graph has no selected-ally effect.

`character_targets` accepts an ordered module list, actual ally/enemy pools,
and a native-qualified callback. It enforces that every returned unit belongs
to that pool and preserves pool order for this restricted single-rule scope.
It does not itself infer immunity or other target predicates.

## Applying the cached evasion result

At execution, Ability.ApplyEffect18D26B0 iterates the owner's `_affectedTargets`
field268 at18D28B0..18D29B9. For the current module's apply type it excludes
units present in the cached evading set, then passes that resulting UNION pool
to base ApplyToValidTargets. The base re-runs CanBeApplied against current
state before effect chance and application. It does not freeze the current
module's earlier qualification result, and it does not introduce arbitrary
units absent from the owner's initial affected candidate list.

`AbilityTargets.execution_candidates` supplies this pool; the runtime must
then re-evaluate native predicates. Post-chance SquadPositionPriority sorting
is a separate later phase and must not change which target received each
earlier chance draw.

Six focused tests cover native empty-key behavior, enemy/ally phase order,
typed-key recombination, execution cache filtering, pool containment and
restricted order preservation. This audit does not prove full targeting,
complete ability random-stream alignment or live quest advancement.

## Integration review boundaries

The integrated ability setup belongs after PerformMove's special cooldown
assignment and before ability-effect metrics/execution, matching1C48672..68C.
Immunity is filtered before ordinary predicates in the original qualifier;
rejecting an unsupported active immunity state is conservative. Fled and pending
removal states remain guarded: the target predicate's remove-on-turn-end check
must not be confused with HasFled or silently replaced by a guessed filter.
A prior ability's
evading cache does not participate in CanBeApplied; cache clearing happens
later in RollTargetEvasion at18D355A. Reusing cached evasion only for the later
execution union is therefore required.

These checks cover the reviewed phase and predicate boundaries. Full original
callback/record comparison remains necessary for complete ability replay.
