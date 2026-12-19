# Seeded random character effect targets

The native character ability path now retains each root module's existing signed
selection roll, uses it in ally/enemy qualification and reuses it during actual
module application. Triggered children receive one fresh module roll and pass it
through their existing qualification checkpoint. No extra target-choice draw is
introduced. Empty pools stay empty; immunity is removed before random selection.

## Native sources and RNG ownership correction

BattleEffectControllerModule.RollRandomUnitSelection13DF420..13DF46B reads
module38 (BattleContext), then context160 (BattleRandom), advances JavaRandom's
48-bit state and stores its signed next32 in module44. ModuleCanBeApplied13DF675
copies module44 to TargetingContext38. The immunity enumeration13DF747 precedes
target evaluation1034DB0. ApplyToValidTargets13DE619 calls CanBeApplied again,
reusing that stored roll over its current execution candidates.

The previous local implementation incorrectly used the owner's AI ability-choice
stream for combat draws. This increment corrects that ownership for the existing
seeded effect path: chance13DF490, evasion18D42FD, resistance1C4F3C4, variance
13DA509 and critical13DB16B also read context160. PlayerAbilitySelectionRandom168
and OpponentAbilitySelectionRandom170 remain separate streams used by AI choice.
Tests that asserted the previous ownership were corrected against these sources.

The target evaluator uses Abs of the signed remainder, preserving native negative
seeds and original qualified-pool order. Complete native filter/controller metadata
is required. No fallback from unknown class, missing seed or unsupported filter is
used. Unseeded effect replay continues to reject random selectors.

## Objective choices and tested graphs

Objective-directed player planning now counts at most one potential recipient for
a random root without consuming RNG. Its fixed seed is for cardinality only; it
does not predict execution's recipient or guarantee an application. Actual start
triggers, chance, resistance and execution determine local counters.

Original character graphs checked offline include Fulcrum Ahsoka's basic granting
self and one other ally Protection Up, Rose's random Resistance Tenacity Up,
Magmatrooper's secondary random hit, and Chirrut's random heal-over-time attempt.
Fourteen focused checks include objective-policy execution, immunity before selection,
triggered random Target Lock, single-draw reuse, rollback on unknown metadata and
explicit refusal of repeated random modules without distinct instance identities.

`tools/verify_journey_module_selection_native.py` executes the unmodified original
13DF420 body in this tool's own process with valid local module/context/five-RNG
structures. The installed binary hash is checked first. 10000 cases produced zero
differences in signed roll/state and left all four AI RNGs unchanged. There is no
game process access or account mutation. This is a component comparison, not proof
of full encounter parity or live quest-counter advancement.

Repeated root instances now retain ordinal native module identities as described
below. Selected-target exclusion is connected to the native pointer context (see
`journey-target-rules.md`). Alignment and other stat predicates remain guarded; the later survivability-effect
increment adds explicit health-percentage ranges. Full
encounter initialization, remaining mechanics and verified records/transport are
still required. Full encounter readiness and live result submission stay false.

## Dooku selected-exclusion increment

The original graph tier0 `specialability_countdooku01` now marks one other enemy by
excluding the selected enemy before its random choice. Its original instant
Republic query selects the corresponding follow-up branch. Subsequent module
qualification finds the actually applied marker; stun/shock chance rolls name
that marked enemy. Tests cover both Republic and non-Republic branches and a
battle with no other eligible enemy. No extra recipient is invented in that case.
Local effect-attempt counters include the selected and random follow-up attempts,
while applied tags still depend on the actual chance results.

The objective player provider can now select and execute this original ability
for Shock objectives with its current squad/target metadata. Planning is unchanged
in being read-only potential coverage; the original graph determines actual local
attempt counts. No account counter has been submitted or verified by these tests.

## Repeated module identities

Initialize18D133B calls AddEffect18D1470 for every reference. AddEffect calls the
module factory13E0C90, initializes the returned module and appends it at18D1565..
18D15DD. There is no definition-ID deduplication. RollRandomUnitSelection18D3AD0
walks that stored module list (18D3BDF..18D3C4C), drawing once per instance.

The runtime now binds every root to its ordinal reference index, stores the
complete ordered tuple of effect definitions and signed selection rolls, and
qualifies both side pools using that instance key. Application validates owner,
index and definition identity before retrieving that same instance's seed.
Repeated effect IDs no longer overwrite earlier seeds. Triggered child modules
keep their existing fresh-roll checkpoint and cannot overwrite the root tuple.

The trace includes moduleIndex for root selection draws and a per-instance
qualified-target record with the retained roll. Original Dengar graph tier0 runs its
area hit plus two independent random hits. Original Hoth Leia graph tier0 runs all six
random hits, original per-target hit markers, then Ability Block qualification
on enemies hit more than once. These paths have no invented extra hits/counters.

Tests compare every root roll against the original JavaRandom sequence, retain
repeated-definition instances separately, compare application choice against the
actual combined execution-pool order, verify Leia's marker-driven Ability Block,
and execute her graph through the objective player provider for an ability-use
objective. Corrupted owner/index/definition identities are rejected before root
execution. The side-pool component also has an explicit ordinal-key ordering check.

This is still offline native component/graph evidence. It does not establish a
live saved quest increment or full encounter readiness; no account resources
were spent and no battle result was submitted.
