# Native queries and blackboard callbacks

Source: original build0.41.1 GameAssembly.dll, SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
These are local combat operations, not account result submissions.

## Named stat queries

UnitStatQuery13E5587..13E5594 calls GetStatValue1C3EE20 with the actual native
definition stat byte and bypassStatOverride=false. Its context result remains
a float. `stat-query-catalogue.json.gz` records all 62 name mappings from the
original native and protocol enums, with their source hashes. The enums differ:
native ACCURACY18 is protocol17, and native MAX_SHIELD25 is protocol28. The
runtime never casts between the two. It reads the existing stat cache plus
admitted active direct/alias/percentage contributions through the same runtime
stat query as damage/recovery. Missing input stats are rejected transactionally.

This extends the former four-stat query restriction to shipped speed, armor,
resistance, accuracy, critical, health-steal and mastery queries. Graphs with
multiple stat names, unsupported target rules, or unimplemented prerequisite
effects stay guarded. Original Mission Vao speed and self-armor query graphs
have offline tests; no battle entry, result submission or account progress is
established by these tests.

## Active effect counts

QueryCount.ApplyToTargets13E4520 checks the prepared failed-chance set at
13E47BF..13E47E6. A failed target receives0. Ordinary passed targets receive1.
COUNT_ACTIVE_EFFECTS changes this to an enumeration of GetAppliedEffects
1AEB820 followed by each instance's descriptive tags. The increment is inside
the inner tag loop13E49BC..13E4A04: an instance with two matching tags counts2,
not1. An empty affected-tag filter counts all descriptive tags. Repeated
instances are counted separately. Runtime trackers without matching retained
native tag provenance are rejected transactionally.

The original Padawan Obi-Wan `HoT_count_self` and contextual blackboard-write
subgraph are tested together. This does not establish his complete basic;
its armor-penetration branch still needs support.

## Blackboard queries

BlackboardQuery13D7D20 reads the named float at13D7F43. Its comparison
threshold is float32(additive + float32(context * ContextMultiplier)), using
native definition offsets28 and2C. Offset24 is MultiplierAmount; it is not
the query's context coefficient. Four exact relational flags are implemented
in native precedence: greater, less, greater-or-equal, less-or-equal.
No comparison flag returns the stored float. Equality/inequality use the native
Mathf.Approximately comparison with an explicit validated epsilon profile.
EQUAL is tested before the four relational flags; NOT_EQUAL follows them.
Source:13D7F70/13D80F3 and13D7FE9/13D806C. Odd/even operations remain guarded.

This module does not consult chanceRollFailures while enumerating targets
(13D7EFF..13D8111). The base chance draw still runs. A chance0 query can
therefore return a nonzero query result; replacing it with zero is incorrect.

## Blackboard modifications and named reactions

BlackboardModify13D7610 also ignores the prepared failed-chance flags. The
amount at13D78C7..13D78D4 is old*MultiplierAmount + AdditiveAmount + the graph
context contribution, with float32 rounding in source order. The optional
CONTEXT_MAX_MULTIPLIER scales the context contribution by the old value.
BLACKBOARD_OVERRIDE sets rather than adds this amount. Unit.AddBlackboardValue
1C4F520 and SetBlackboardValue1C4F470 preserve the actual modifying effect.

The runtime requires an explicit per-unit named-limit profile and comparison
epsilon. Empty maps explicitly admit no installed limits; existing named
values can supply actual min/max bounds. New keys are created without the
existing-key clamp (171DFBF..171E01D versus171E03C..171E0A5). Default bounds
are +/-float32 max, as returned by171E8C0 and171E980.

Native C78270 is the relative Mathf.Approximately comparison, distinct from
CB0ED0's absolute1e-6 check used by contextual gates. A read-only metadata
inspection of the running official client confirmed Mathf.Epsilon as
1.401298464324817e-45 in UnityEngine.CoreModule.dll; the runtime still requires
the applicable epsilon explicitly. This inspection invoked no battle/account
operations.

After an actual non-approximately-equal change, dispatch follows the native
amount's direction: protocol100 BLACKBOARDINCREASED or101 BLACKBOARDDECREASED.
Limits are then queried after this synchronous reaction. Max99 is dispatched
before min98, using the stored value captured before the reaction. Named
callbacks execute installed handlers and can fail/roll back the whole ability.
Unknown dynamic limit trackers remain guarded. BattleRecordController output
for these modifications is not serialized yet; the trace states this explicitly.

## Input roles

The live-input adapter now retains eligible leader contexts for protocol
LEADER2 and SUPPORT4 after native unlock checks. DEFAULT1, COMMANDER3 and
REINFORCEMENT5 do not activate that leader reference. Source:
SetupUnitLeaderAbilities1AE184B..1AE187F. Uniques/contracts remain independent
of this role filter. Retained leaders are pending execution, never silently
treated as an empty leader phase.

Flee and summon condition subscriptions52/53/54 and72/73/74 can now be
registered using the already verified ConditionStatus matcher. They do not
execute a producer. FLEE protocol15 and SUMMON protocol24 remain unsupported,
and attempting to emit any of those events raises before changing runtime
state. This permits native handlers sharing START_OF_ENCOUNTER with
ENEMYSUMMONED to register without assuming a summon has occurred or suppressing
their ordinary encounter-start path. Zam's original unique and contract
register together in the explicit-decision component fixture; this is not
proof of complete seeded/global opening order or a live battle.

## Validation and limits

`test_native_query_runtime.py` exercises the unmodified Master Qui-Gon
special02 graph through five explicit ready/cooldown checkpoints. Its health
and protection increases stop after the native four-use blackboard cap.
These are ability checkpoints, not five simulated turns or an account battle.
Other tests cover exact comparison boundaries/precedence, context arithmetic,
repeated effect instances, matching-tag counts, failed-chance differences,
named reactions, capped writes, tiny changes and transactional rollback.

Full captured battle initialization, complete opening passives/leader phase,
the automatic encounter driver and live100/100 quest/reward verification are
still incomplete. This component work does not remove those guards.
