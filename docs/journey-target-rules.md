# Native preferred targets

The NPC adapter now executes supported all/self/random and lowest/highest-survivability preferred
rules through `helper/journey_target_rules.py` when no external rule evaluator
is supplied. Unsupported rule kinds and missing metadata still stop; an empty
native result is retained rather than replaced with an invented target.

## Native meaning

Despite names such as `target_lowest_enemy`, protocol unitSelect7/8 means native
SELECT_LOWEST_SURVIVABILITY6 / SELECT_HIGHEST_SURVIVABILITY7. This is current
health plus current shields, not raw health, a health percentage or just the
first target in the list. Permanent and generated bonus protection both count.

CurrentSurvivability1C3DCB0 caps nonnegative raw HP by the queried max health,
then adds CurrentShield1C3DBE0 using signed32 arithmetic. CurrentShield caps
permanent-plus-bonus balances against max permanent protection plus maximum
bonus pools, preserving the native overflow and float-to-int conversion order.

FilterUnitsBasePool1C36660 binds the original minimum/maximum callbacks
1C37460/1C371E0. They retain every equality and replace the accumulated set only
on a strictly better value. Evaluate1C34150 then chooses one of those ties using the existing signed rule
seed. Its actual jump table routes native selectors2,6,7 (protocol3,7,8) to
1C343BA. Qualification applies before the reduction. The prior implementation
incorrectly returned all extrema ties; this increment corrects that behavior.

The implemented predicates cover actual sides, raw alive/dead state, fled,
deployment, standard/commander class mapping, ordinary category exclusions and
requirements, and actual applied persistent-tag criteria. Base tags are not
active effect tags. The shipped lowest/highest rules' ignore_me and category
exclusions are therefore applied before choosing the extrema.

Unsupported stat filters, reinforcement/summon selectors,
legacy group-negated category shapes and incomplete controller metadata remain
guarded. This does not replace the later native weighted/current-target selector.
The preferred evaluator now returns the native seeded choice from extrema ties.

## Random streams and checks

EvaluateTargetingRule1719960 constructs a fresh targeting context with the source
controller and supplied potential pool. It consumes one owner-ability next32 as
RandomUnitIndex, even for a deterministic rule. The new evaluator receives that
genuine signed seed and consumes no additional RNG. The normal ally choice and
separate opponent-target stream remain with their existing native owners.

Fourteen focused checks cover health-versus-shield preference, seeded ties and pool
order, exclusions, caps, an executed Wampa bonus shield, current active-tag
exclusion, empty results, incomplete-state refusal and Bad Batch Echo's actual
modern preferred-rule metadata selected without an external callback.

`tools/verify_journey_survivability_native.py` checks the installed binary hash
then executes isolated original current-survivability/shield getter bodies with
local structures. Stat queries and bonus-sum callees are explicit controlled
hooks.10000 cases had zero differences, including caps, float conversion and
signed overflow. This is not whole-targeting/native-client trace parity, a live
account encounter or a newly saved quest-counter increase.

Full encounter initialization, remaining battle mechanics, record capture and
live transport are still required. Full encounter readiness remains false.
No account resources were spent on this increment.

## All, self and random selection

Protocol1 returns the qualified pool in supplied order. Protocol4 selects the
source only when it belongs to that qualified pool (native1C343E2 compares the
source pointer). Protocol3 chooses one qualified target, without another random
draw. Native1C343C4..1C343E0 uses signed division followed by Abs of its remainder:
`abs(seed) % count`, not Python's negative-seed modulo. Empty pools stay empty.
The same choice applies after the minimum/maximum reduction for protocol7/8.

The complete installed jump table at1C345A4 maps entries0..10 to:
1C34462,1C34390,1C343BA,1C343E2,1C343E8,1C34408,1C343BA,1C343BA,
1C3441D,1C3442F,1C34441. Abs atD6DD40 uses neg/cmovs; the positive-count
remainder cannot be INT_MIN. Tests include negative seeds, INT_MIN, excluded
candidates before selection, and self absent from the supplied pool. All/self/
random paths do not query unnecessary survivability/shield metadata.

The later `journey-random-effect-targets.md` increment connects retained module
rolls to supported generic random effect targets. Unsupported encounter scripts
and automatic live quest completion remain guarded.
No account mutation or resource consumption was used for these checks.

## Selected-target context and exclusion

PassesAllChecks1C34ECB..1C34EF1 selects the ally pointer only for ALLY_SIDE2;
every other battle side selects the enemy pointer. ExcludeSelectedTarget tests
controller identity against that one pointer before ordinary qualification and
random/minimum/maximum reduction. It does not exclude both pointers. Explicit
null excludes nothing; missing context and stale controller objects are guarded.

Evaluate1C34390..1C343B5 (and EvaluatePotentialTarget1C34C79..1C34CCE) chooses the
selected enemy for BOTH_SIDES1 / ENEMY_SIDE3, the selected ally for ALLY_SIDE2,
and no selected result for PLAYER_SIDE4 / OPPONENT_SIDE5. This selector now uses
those explicit pointer semantics and still requires membership in the qualified
candidate pool. The original source/controller must belong to the current runtime.

The ordinary AI adapter builds a fresh native rule context with both selected
pointers explicitly null, as EvaluateTargetingRule1719960 does; the current attack
target elsewhere in the unit controller is not substituted. Effect-module random
qualification receives its actual selected enemy and explicit null ally; dual
selected-ally ability execution remains a separately guarded path.


The later `journey-survivability-effects.md` increment connects selectors7/8 to
seeded effect modules and adds the native health-percentage range predicate.
The later `journey-stat-target-ranges.md` increment adds current-HP, raw-turn-meter
and unit-stat ranges, followed by turn-meter and total-protection percentages.
Unknown query kinds and missing required state remain guarded.
The original isolated range-comparator checks
are described there separately from the model's percentage computation.


`journey-previous-effect-targets.md` connects protocol5 to explicit prior-target
controller identity. Fresh AI contexts have null previousTargets; executing effect
modules use the last effect-result dictionary keys. No selected-target fallback
is substituted when that collection is empty.


`journey-role-targets.md` adds actual LEADER/SUPPORT role selectors to preferred
and seeded effect targeting. Leader stops after the first qualified match;
support preserves every qualified role match. Class metadata is only required
when the rule supplies a class criterion, as in the native empty-list branch.


`journey-alignment-targets.md` retains definition force alignment in the public
catalogue and native input adapter and enables explicit alignment-list predicates.
Missing required alignment remains guarded; categories never substitute for it.


`journey-class-targets.md` connects the shared standard/commander membership
predicate to ordinary ALL/SELECTED/SELF effects. Class lookup is required only
for nonempty criteria; actual definition class and squad role remain distinct.


`journey-multiple-target-rules.md` adds rule-major multi-rule qualification and
the effect-controller no-rule bypass. Duplicate occurrences are preserved by the
selector and explicitly guarded by execution until occurrence bookkeeping exists.
