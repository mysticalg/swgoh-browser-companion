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
Eleven focused checks include objective-policy execution, immunity before selection,
triggered random Target Lock, single-draw reuse, rollback on unknown metadata and
explicit refusal of repeated random modules without distinct instance identities.

`tools/verify_journey_module_selection_native.py` executes the unmodified original
13DF420 body in this tool's own process with valid local module/context/five-RNG
structures. The installed binary hash is checked first. 10000 cases produced zero
differences in signed roll/state and left all four AI RNGs unchanged. There is no
game process access or account mutation. This is a component comparison, not proof
of full encounter parity or live quest-counter advancement.

Repeated instances such as Dengar's multi-hit roots remain guarded until distinct
native instance identities are retained. Selected-target exclusion is now connected to the native pointer context (see
`journey-target-rules.md`). Alignment/stat predicates remain guarded. Full
encounter initialization, remaining mechanics and verified records/transport are
still required. Full encounter readiness and live result submission stay false.

## Dooku selected-exclusion increment

The original rank1 `specialability_countdooku01` now marks one other enemy by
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
