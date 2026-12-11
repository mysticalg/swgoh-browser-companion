# Native finish integration checkpoint

Ordinary PvE retreat composition now connects local runtime statistics and
final-unit factory capture. No account transport is installed. Automatic battle
phases and live capture-provider provenance remain required before account use.

Recovered `ProtoOutput/Protos/BattleFinishRequest.cs` establishes these fields:

| Field | Native member |
| --- | --- |
| 1 | ordered battle rounds |
| 2 | BattleState |
| 3 | BattleOutcome (default LOSS = 2) |
| 5 | is_editor |
| 6 | battle_timed_out |
| 7 | BattleType (default PVEBATTLE = 1) |
| 8 | battle records |
| 9 | app_crash_recovery |
| 10 | BattleCriteriaStats |
| 11 | CampaignElementProgress (default HIDDEN = 1) |
| 12 | raid scores |
| 13 | submit_results (default true) |

`NativeBattleState.proto` already produces nested BattleState wire bytes.
`serialize_statistics` produces structured values, now accepted by the strict
`journey_wire.encode('BattleCriteriaStats', values)` encoder. An integration test
checks actual builder output, literal native effect/scalar field numbers and
signed counter overflow without substituting desired quest counts.
The ordinary retreat adapter composes these nested messages with the genuine
retreat outcome/callback controller. It still requires actual ordered round and
record captures, progress, timeout and battle-type inputs. No empty list or
default may be substituted merely because a request field is optional.

Statistics serialization already rejects missing checkpoints and unsupported
ultimate-charge state. Final state capture rejects pending work and unsupported
summon, transformation, replacement and fleet factories. Preserve those guards
when wiring the request; a matching protobuf shape does not establish complete
combat execution.

Validation at this checkpoint: 36 final-state/result/retreat tests passed
offline. No finish request was sent, and no live quest progress was verified.


## Full runtime-statistics consistency

The ordinary retreat builder now requires the exact CaptureInputs used for its
statistics snapshot. Before encoding, prepare_retreat rebuilds the complete
BattleCriteriaStats from runtime observers and compares every field with the
outgoing capture. The prior guard compared only effect and ability tags; kill,
death, damage, healing, critical, squad-size, turn and streak statistics now have
the same consistency check. Incomplete callbacks and stale captures are rejected.
The callback builder retains one capture-input object for both checks.

Regression tests use an executed seeded Zam graph and real quit-controller
transition. They reject altered category/scalar counts and verify that later
native kill/death bookkeeping invalidates an older capture. An opponent without
category tags does not acquire a fabricated faction death credit. Callback-only
bookkeeping tests do not establish a fully simulated death lifecycle or a live
quest-counter increase. Final-unit factory provenance, automatic battle phases,
NPC behavior and actual account transport remain separate required work.

Enemy-defeat task reporting now recognizes the native Dark/Light enemy labels,
Jedi profession and Droid species, preserving each child task's navigation.
These are victim-category requirements, distinct from kills credited to a
specified attacker. They remain unavailable for automatic execution until a
verified combat executor can play the battle; no kill criteria or win packet
was submitted for this change.


Validation for this increment: 40 focused finish, capture, quit, native-statistics,
enemy-condition, effect-alias, speed and reload checks passed. The separate ten
older Journey-reporting checks still have three failures and one error. Loading
the pre-change e0ba1c2 questcombat source reproduced the identical four cases
(thermal availability/word order, screenshot ordering and a missing blocked
mod-slicing target field). They remain outstanding; this is not a passing full
Python suite. Baseline receipt:
work/validation/quest-reporting-prechange-baseline-20261211.json.

A live zero-crystal Brill inspection through quests.combat recognized
Combat_Elites_Bosses_1_1 as victim alignment_dark and preserved its native Light
Side navigation. It reported the real 16/25 counter and the missing verified
executor, with no battle submitted or progress claimed. Other active victim
requirements now appear as well, including gated Moroff Empire/Trooper tasks.
Receipt: work/validation/brill-enemy-defeat-reporting-live-20261211.json.


## Runtime-bound final-unit capture

The retreat adapter now accepts capture_state_inputs instead of a prebuilt state
callback. It passes those complete explicit factory inputs through
journey_runtime_state.capture_runtime_state. Before encoding, prepare_retreat
rebuilds the final state from the same actual runtime controllers and compares
it with the outgoing snapshot, alongside the complete statistics consistency
check. Empty/stale unit snapshots cannot bypass real runtime membership.

The runtime query binding reads live modified maxima and cooldown counters.
UnitDO health/protection maxima are retained separately from current battle
modifiers, and special/unique context order must be explicitly supplied. Missing
cooldowns do not default to zero. Context additions/removals invalidate the
binding; base maxima are copied so caller dictionary mutations cannot alter a
retained observation. This does not establish the original client's context
construction order; a live provider must capture that order accurately.

Factory entries must use the current controller identity, ordered main-list
membership, native unit ID, combat type/class, lifecycle flags and tracked
unscathed latch. Runtime temporary ownership, reinforcements and cross-controller
protection ownership remain guarded. The lower-level generic character factory
retains its independently tested explicit metadata behavior; the runtime adapter
does not infer unsupported ownership from list position or living/dead flags.

Validation: 53 focused finish, retreat, runtime-query, quit, factory, statistics,
final-state and reload checks passed. A seeded native basic-ability prefix
produced actual damage and the captured wire state retained reduced opponent
health and an unscathed=false latch. Other checks reject stale health/cooldowns,
empty lists, wrong identities/classes/lifecycle, unknown context membership and
missing native inputs. These are local component/pipeline tests, not a full
encounter, native-client comparison for this new binding or a live quest clear.
No battle entry/finish or resource write was sent for this increment. The
ordinary retreat sender still requires an actual admitted transport/provider;
this change does not enable unsupported automatic quest battles.


## Retained native input binding

The actual BattleStart input adapter now retains separate UnitDO health and
protection maxima and per-controller source metadata. `queries_from_native_inputs`
binds those values to current runtime queries, while still requiring explicit
special/unique ability context order and the native speed-fill maximum. Modified
battle stats cannot silently replace the retained baseline.

Native BattleUnitState decoding retains commander/unscathed flags, flag presence,
and signed ability cooldowns (BattleUnitAbilityState tags 1/2). Missing unscathed
in a present protobuf state uses its native false default. Older cached dictionaries
without that decoded flag remain unknown; they are never reset to fresh/true.
Fresh initialization creates the native unscathed latch; a resumed capture restores
its saved value. Nonempty resumed ability state remains rejected because restoring
cooldowns and effects is not yet implemented.

Input previews report baseline/latch coverage separately from readiness. Lifecycle
flags and original ability-context order are still unavailable, and fullCombatReady
remains false. Validation: 71 focused decoder, actual-input, runtime query, finish,
retreat, factory, statistics and reload checks passed. No live encounter clear,
quest-counter advance or resource spending was performed for this increment.


## Native constructor context order

Fresh ordinary modless controllers now retain native special/unique context
order after the actual unlock filter. The UnitDO limit-break/unique iterators
preserve definition reference order; no ID sorting or AI eligibility sorting is
used. The adapter admits this only with proven empty ordinary grants, an explicit
empty mission-additional list, no equipped mods, no inheritance and no resume.
The retained order binds directly through queries_from_native_inputs; missing
controllers or current context membership changes still fail validation.

Source audit: Unit.Initialize 1C4127B..1C418E4 builds the special list, and
1C41B34..1C41BA5 appends ordinary unique contexts. StatModEquipmentSetDO
GetLimitBreakAbilities 1D01220 returns a static collection without reading the
receiver. GetUniqueAbilities 1D01280 enumerates GetActiveSets 1D014F0 and appends
set abilities at 1D01419..1D01449. Equipped-mod sets therefore require their
actual additional unique construction; they are not presumed empty. Retained
source disassemblies: work/analysis/mod-context-order.asm.txt and
work/analysis/mod-context-active-sets.asm.txt in the parent workspace.

Validation: 78 focused native-input, grant, context, final-state, retreat and
reload checks passed, including Zam's actual special/unique order, locked
reference filtering, reversed dictionary order, unknown addition membership and
duplicate/unlisted contexts. These are offline source-backed component tests.
FullCombatReady remains false; this increment does not establish full encounter
execution or live quest-counter advancement. No account resources were spent.


## Non-submittable terminal capture previews

journey_finish_request.preview_terminal_finish now rebuilds a candidate terminal
payload at actual headless PvE send boundaries93/110/116. It checks the matched
core/State47 route and native get_BattleOutcome, then maps genuine native
win0/loss1/draw3 to protocol1/2/4. Conflicting or ongoing outcomes are rejected;
there is no desired-outcome parameter. The actual input adapter retains the
original battle seed and battle-data encounter ID independently of the mode's
post-route current encounter ID. Terminal factory captures must match all three.

On a copied runtime, the native statistics finalization leaves update outstanding
enemy-death maxima, and all statistics/state are recaptured and independently
validated through the same consistency checks used for retreat preparation.
Typed metadata, explicit empty pending operations/raid scores and complete
statistics observers are mandatory. Nonempty terminal round/record whitelist
translation remains guarded rather than encoding unverified diagnostic records.
Existing retreat preparation retains its outcome-specific admission guard.

The result is TerminalFinishPreview, with payload hidden from its representation,
can_submit=false fixed outside its initializer, retained engine blockers and an
explicit missing transport/full-encounter-admission blocker. It is not installed
as a sender, API action or terminal completion callback. Payload encoding alone
does not establish that a full captured encounter has been validated. Native
clock/progress/provider fidelity, initialization/passive completeness, final-state
membership/lifecycle coverage, record translation and live submission admission
still require their actual implementations/evidence. All engine previews remain
non-submittable, even when controlled component captures encode successfully.

Validation: 55 focused terminal preview, retreat/capture, outcome, lethal route,
input metadata and reload checks passed. Controlled fixtures initialize the
unscathed and move/stat observers before executing the lethal graph. The encoded
candidate preserves surviving player HP7000, opponent HP0, the actual finalized
one-enemy maximum and native victory encounter offset; it never substitutes full
health or requested quest totals. Preview construction leaves the original
runtime unchanged. Tests also cover all terminal outcome mappings, stale seed/
encounter data, incomplete statistics, unknown blockers, pending callbacks and
nonempty unverified records. These are offline model/encoding tests, not native
client parity, real account progress, reward claims or submitted battle results.
No account resources were spent.
