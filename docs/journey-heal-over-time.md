# Conditional Healing Over Time and independent stack triggers

General Kenobi special1's complete original context-tier0 graph now passes through the shared CONTEXTUAL_FILTER path for type9 persistent handlers. The native base ApplyToValidTargets at13DE638..13DE741 filters by controller-keyed AggregateContextualValues13E0339..13E03DD before concrete module dispatch; it is not specific to numeric type8 modifiers. Ordinary side/health/deployment rules still apply. Negative nonzero context values qualify, zero/cancelling values do not. No ability-evasion prepass is replaced by this filter.

## Actual original-graph tests

A Nightsister Initiate basic applies a real DoT to one ally. General Kenobi's full original conversion graph removes it and grants one Healing Over Time instance to that holder, leaving the clean ally unaffected. With no matching debuffs it grants no HoT and no HoT counter progress.

The holder's start-of-turn event25 executes the original recover_health_10pct_self child, including native recovery/healing statistics. Another unit's start does not heal the holder. The next holder start heals a second time, then the original expiration condition removes the instance; a third start adds no healing.

Gamorrean Guard's original basic supplies two removed DoT instances and therefore two HoT instances. Vader's original special2 supplies two DoTs to each of two allies: General Kenobi records four real HoT applications, and each holder's start heals only that holder. Child owner and original creator retain their native separate identities. An objective-player-provider test executes the full conversion and reports the actual one-instance local counter change rather than claiming live account progress.

## Corrected duplicate-stack guard

The old guard keyed seeded triggers by holder/effect-ID/condition-type/value. That conflated separate cloned conditions on equal-ID persistent instances. BattlePersistentEffectData.InitializeF90980 creates per-record condition instances; BattleConditionDO has no value-equality override. In the matched TriggerConditionMet code,1AED7ED reads the triggering condition and1AED7F1 reads each record's trigger-instance list48 before the membership call2BAF820 at1AED7F5. Equal type/value text does not identify those distinct objects as one condition.

The guard now uses the actual condition-instance identity. Each independent instance retains its reported latch until its own child list finishes, then resets; the existing native priority and trigger-before-expiry order remain in place. A deliberately malformed shared condition object still stops atomically instead of pretending to implement shared tracker/group completion. Chance-condition reset variants remain unsupported. This does not admit every asynchronous trigger/module or claim whole-battle callback parity.

## Validation and remaining scope

253 related combat/healing tests passed, including eight new HoT/conversion/stack-identity tests. The code audit used the installed original GameAssembly SHA256 be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6. No new isolated native-execution comparison is claimed for the complete HoT graph or callback grouping; this release combines source inspection with offline integration tests.

No account resources were spent and no battle results or quest criteria were submitted. Full encounter readiness remains disabled. These tests do not establish every conversion branch in General Kenobi's graph, live quest-counter advancement, or complete automatic encounter support. Those remain part of the active overall mission/quest implementation goal.
