# Native encounter records and result statistics

Build0.41.1 GameAssembly SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
New `helper/journey_results.py` provides actual local encounter records,
observed statistics bookkeeping, category aggregation, ordinary criteria
serialization and frozen observations of simulated final units. It contains no
transport, reward claim or battle-win submission path.

## Encounter record boundary

Stage47 calls `BattleRecordController.LogEncounterEndedRecord1C2B3F0`. It
accepts the mode's **current** EncounterId and the source's result string. For
victory, native EndEncounter has already incremented CurrentEncounterId before
this call; do not silently substitute the previous encounter identifier.

When native ShouldLogRecordType accepts the CLR type, the method reads raw
`TimeInfo._currentTimestamp+30` (seconds), subtracts the controller's battle
start timestamp, and constructs BattleEncounterEndedRecordDO with that signed
64-bit relative timestamp, current signed32 RecordIndex, and FromCheat=false.
`AddRecord1C2BD20` then calls domain slot32 RecordBattleRecord before invoking
RecordAdded subscribers. Those callbacks see the old RecordIndex. Only after
they return does LogEncounterEndedRecord increment RecordIndex. If logging is
disabled, no clock or record callbacks occur, but RecordIndex still increments.

`RecordController.encounter_ended` implements that operation. Its supplied
domain callback must represent actual local storage; the helper never sends
that callback to a remote service.

These are diagnostic records. `Protos.BattleRecord` has no EncounterId or
result fields. `BattleService.CreateBattleFinishRequestF91D30` separately
filters record CLR types against a service whitelist before converting them.
Recording an encounter end does not itself advance a server quest or submit a
battle outcome.

## Source statistics checkpoints

The new BattleStatistics helper implements these native operations. Unit
identity is split explicitly into the runtime controller key and actual
UnitDO.Id; a base character ID or a fabricated battlefield key cannot stand in
for UnitDO.Id used by per-unit turn serialization.

| Checkpoint | Native behavior | Helper operation |
| --- | --- | --- |
| DamageApplied1C302A0 | Source must be player0; add amount to source damage-dealt and target damage-received; increment source crit count if critical; update most-damage-per-hit only against opponent1 | damage_applied |
| HealingApplied1C305A0 | Player healer only; add float32(max(health,0)+max(shield,0)) only when positive | healing_applied |
| TurnStarted1C30760 | Player only: increment battle turn count and native UnitDO.Id counter; then invoke separate tracking controller | turn_started, followed by actual tracking |
| UnitKilled1C30AC0 | Player killer only: increment its native UnitStats kill count | unit_killed |
| UnitDied1C30900 | Opponent victim only: increment tracking current-enemy-deaths and its UnitStats death count | unit_died |
| FinalizeStats1C31B80 | MostEnemyDeathsPerTurn=max(previous,current), then current=0 | finalize_enemy_deaths |

Counters wrap as native signed32 integers. Damage/healing totals accumulate
with float32 arithmetic. No kill, death or effect amount is manufactured from
the requested objective or terminal outcome.

### Exact damage amount and ordering

The module calls target.ApplyAttackDamage at **13DA767**. After that returns,
it logs the damage record **13DA7FA**, invokes DamageApplied **13DA838**, then
evaluates health steal.

DamageApplied receives **XMM8**, the final floating damage after source damage
modifiers, mitigation, variance and the minimum-one clamp
(**13DA4A4–13DA575**). It is not actual health/protection removed. Shield-bypass
splitting, NO_KILL adjustment, integer truncation, health-limit clamps and
overkill do not replace XMM8. The module's health-steal calculation also uses
that same XMM8 (**13DA884**).

ApplyAttackDamage's health/death/reaction path happens before this statistics
call. This includes its inline KILL/OnUnitKilled/death-start path, RECEIVE_CRIT,
victim recent-damage write and RECEIVE_DAMAGE. A runtime must therefore not
record DamageApplied early merely because requested damage is already known.

### Exact healing flags and ordering

| Caller | Native ApplyHeal | trackHealingStat | resolveHealTriggers |
| --- | --- | --- | --- |
| Normal RECOVER health | 13E806C–13E80AA | true | true |
| Normal RECOVER shield | 13E73CC–13E7402, jumps to13E80A4 | true | true |
| Damage health steal | 13DA8C6–13DA8F6 | **false** | true |
| Between-encounter recovery | 1D84879–1D848BB | **false** | true |

Normal health and shield recovery round the requested amount through native
double nearest-even helper **C9A0**, then CVTTSD2SI. They do not simply truncate
the original float. Health steal truncates its computed positive float through
CVTTSS2SI at13DA8C2; encounter arithmetic has its separately verified truncation
rules.

ApplyHeal inlines HealingApplied's functional bookkeeping at
**1C4A883–1C4AA57**. This occurs after UpdateHealth, max-health-limit reactions,
optional VFX and the final HP/permanent-protection snapshots, and after native
game-event108/107. The opponent-target branch **1C4A85D→1C4AA59** skips this
bookkeeping entirely: ApplyHeal tracks only a player target and player healer,
even though standalone HealingApplied only checks the healer. It uses actual
final deltas, lower-clamped separately to zero, attributed to the actual player
healer. It precedes intended/actual
protection conditions64/67 and then intended/actual health conditions14/70 and
their recent-recovery blackboard writes.

A generic recovery wrapper must not increment healing statistics for every
heal: health steal and encounter recovery explicitly disable that bookkeeping.
Resisted/immune recovery modules that never call ApplyHeal must not create a
healing statistic either.

### Turn/death-max order

StartUnitTurn inlines player turn-count updates at **19B159B** and per-unit
turn count through **19B1644**, then calls tracking TurnStarted at **19B1669**.
Tracking's pending-enemy-death max/reset occurs **1C315B1–1C315C2**, before its
owner/category streak handling. Unit move-state, readiness and queue resets
then begin **19B16A9**. These statistics therefore precede START_OF_TURN
conditions. Do not count a death twice through both this statistics helper and
another death-statistics object representing the same native tracker.

## Category aggregation and protocol fields

`aggregate_categories` implements **1D8B990–1D8BE35**. It first visits native
UnitStats in first-insertion controller order, then current native category
sets, accumulating damage/healing with float32 and integer counters with
signed32 wrapping. It separately counts categories in the actual original
player squad, including units without combat statistics. Unit-count fields
are not survivor counts and are not inferred from current opponent deaths.

`serialize_statistics` maps actual data to native ordinary
BattleCriteriaStats fields from **1D8CA00**:

- Effect/ability execution counters become descriptive-tag rows with signed32
  counters widened to protocol int64. Effect executions include actual attempts
  captured before resistance/chance outcomes; they are not only landed debuffs.
- Each category emits damage-from, damage-to, healing-from, critical, kill,
  death and unit-count rows, including actual zero rows. Floating category
  amounts use native CVTTSS2SI64 truncation; integer counts are sign-extended.
- Actual per-unit turn counts and the two supplied category-streak tables are
  copied under their actual native identifiers.
- Scalar fields follow **1D8E3F0–1D8E454**. Turn-meter removal and most-damage-hit
  rounding occur in the preceding DO factory **1D8C50A–1D8C5BB**, using native
  nearest-away rounding. Native overflow behavior is preserved.

ScalarStatistics requires every actual scalar explicitly. Unknown values are
not replaced by zeros. Nonempty `missing_operations` blocks serialization;
nonempty ultimate-charge trackers remain guarded. This serializer is a data
component, not proof the runtime has supplied every native checkpoint.

Duration uses adjusted native seconds
`max(0,currentTimestamp+serverDrift+debugOffset-startTimestamp)` with native
integer arithmetic (**1D8C2CE–1D8C302**). It is distinct from diagnostic record
timestamps and cannot be derived from a fabricated short battle duration.

## Final unit observations and unimplemented finish paths

`capture_final_units` preserves actual simulated HP, permanent protection,
modified maximums, turn-meter/overflow, cooldowns, fled/death-required flags and
the genuine unscathed damage latch. It snapshots those values; later healing
cannot rewrite the captured state. It does not substitute full health after a
win, assume every enemy died, or infer unscathed from restored health.

This is deliberately a raw local observation, not Protos.BattleUnitState.
The complete native final-state path still requires implementation/validation:

| Native path | Current boundary |
| --- | --- |
| BattleStateFactory.BuildCurrentBattleStateF972A0 | Must reproduce original-player/opponent/summon/swapped/squad list selection and native unit-state capture |
| BattleUnitStateDO.Factory.GetF9AA90 / UpdateStateF9A6A0 | Need full modified/calculated stats, effect/shield/blackboard and cooldown representation; HP percent uses native decimal arithmetic |
| BattleService.TranslateBattleUnitStateDOF93460 | Complete wire conversion/string formatting is not provided by raw observations |
| TranslateBattleStateDOF93AA0 | Encounter sequence depends on native battle type and actual outcome; do not copy a packet-list index |
| State134 | Only advances135 through1ADAFE0; it is not a finish/submit operation |
| State135 EvaluateOutcome19ACE30 | Routes actual core status into native outcome-specific result/UI callbacks |
| State136 BattleEndCommon19B5330 | Runs functional cleanup/module/domain callbacks, then requests state0 |
| FinishBattle19AD280 | Builds actual state/stats and invokes domain finish lifecycle; statistics at19AD9F9 |
| BattleDomainController.FinishBattle1D925B0 | Calls request factory and then service; no invocation is made by this helper |
| CreateBattleFinishRequestF91D30 | Actual outcome/type translation, record whitelist, final state/stats, timeout/recovery flags and optional native progress override |

There is no finish-request transport in these new files. An implementable next
step is to wire the genuine counter checkpoints and local records into the
runtime transaction, then implement and compare full final-unit/state
translation before admitting a finish result.

For a genuine Thermal Detonator quest result, the effect counter must come
from actual admitted native graph applications, while full battle/turn/stage,
death/passive/reaction and native state/stat paths must finish correctly. The
local effect counter alone is not proof of server advancement. Missing
critical/category streak, special/out-of-turn/evasion/turn-meter checkpoints,
damage-latch state or final-state conversion must remain explicit blockers.

## Validation

- `python -m unittest discover -s tests -p test_journey_results.py`:13 tests.
- `python tools/verify_journey_results_native.py`: zero mismatches across
  **1,200 local-record fixtures**, **1,500 statistics sequences of15 actual
  method calls**, **1,500 original category-add leaves** and **36 outcome
  mappings**. Complete original LogEncounterEndedRecord/AddRecord,
  DamageApplied/HealingApplied/TurnStarted/UnitDied/UnitKilled/FinalizeStats and
  get_BattleOutcome methods execute in isolated memory.

The verifier controls owner queries and pre-existing dictionary rows, and
isolates the separate tracking callback during TurnStarted. It excludes
dictionary insertion, full category traversal, streak logic, complete wire
serialization, Unity execution and live server outcomes. No game-process
access, network request, account mutation or resource spending occurs.


## Bound ordinary PvE outcome lifecycle

journey_battle_end_runtime now executes native134 (captured-state+1 to135),
135 (EvaluateOutcome) and the ordinary PvE outcome-start states90/108/114.
It requires matching terminal core/State47 route fields, complete death work,
the verified build and an explicit BattleControllerPveModule IsPvP=false /
controller HeadlessMode profile. It does not infer those flags from the page.
Invalid core status keeps the separate native fallback/OnBattleFinish path
unimplemented rather than manufacturing a draw or a finish.

The full EvaluateOutcome19ACE30 source confirms core1/2/3 select PvE90/114/108
through IsPvP interface slot24. The original ProcessState jump table confirms
134 at19AAF81 and135 at19AC9D9. Outcome-start90/108/114 query actual controller
HeadlessMode through IBattleController slot27. True requests93/110/116 directly;
false advances to91/109/115 for the actual presentation callbacks. These are
send-request boundaries, not completed requests. Source audit files in the
parent workspace: result-evaluate-outcome-complete.asm.txt and
native-pve-outcome-jumps.asm.txt. Interface ordinals were checked against the
addressed original managed metadata, not property-name ordering guesses.

The shared dispatcher can execute a final47/50/134/135/90 sequence and inspect
pending93. It sends nothing, creates no finish completion and leaves full
encounter readiness false. Actual native finish metadata, final unit/statistics
capture, lifecycle/record operations, transport admission and server verification
remain required. Presentation paths outside the admitted headless branch remain
explicit boundaries; PvP routing is not silently treated as PvE.

Validation: 53 focused outcome, shared-update, route, cleanup, queued-pump,
retreat/state-capture and reload checks passed. Controlled lethal fixtures cover
all three terminal outcomes, exact headless and nonheadless branches, no third
recovery/ID increment, wrong/missing core/route/module flags and refusal to consume
the send stage as a completed result. No live battle result, quest count, reward
claim or account spending occurred for this increment.

## Typed native record filtering and first translations

journey_record_translation now handles eight concrete native record forms:

| Native record | Wire type | Retained payload beyond timestamp/index |
| --- | --- | --- |
| BattleAbilityRecordDO | 1 | Actual source UnitDO.Id and AbilityDefinition.Id |
| BattleConditionRecordDO | 2 | None |
| BattlePlayerAutoToggleRecordDO | 7 | Actual AutoBattleOn boolean |
| BattlePlayerManualAbilityRecordDO | 8 | Actual selected UnitDO.Id and ability ID |
| BattlePlayerManualSelectRecordDO | 9 | Nullable selected UnitDO.Id |
| BattleEncounterStartedRecordDO | 11 | Native parsed encounter index |
| BattleEncounterEndedRecordDO | 12 | Native parsed encounter index |
| BattleRoundIncrementedRecordDO | 16 | None |

The service calls GameConstants.ShouldLogRecordToServer1251300 on the concrete
CLR type before BattleTranslator.TranslateF98500. Logging flags are explicit
current native observations, separate from local diagnostic logging. Disabled
known types skip without reading/validating their payload. Unknown flags never
default false; enabled unsupported types fail. The implementation preserves
source list order and signed64 timestamp/signed32 record-index values, including
wrap values; it never sorts or renumbers records. Diagnostic encounter result
text, round unit/owner/count, FromCheat and ability evasion dictionaries are not
invented protobuf fields. Null manual selection leaves SourceUnitId absent.

Source review used the original complete Translate/ShouldLogRecordToServer
methods plus read-only loaded class/type metadata identity comparisons, with no
account RPCs or writes. Verified simple input flag cases include1343 auto-toggle,
1344 manual ability,1345 manual select,1322 encounter end,1324 encounter start
and1326 round increment. The full original service and translator disassembly,
loaded type-reference observations and whitelist type-handle matches are retained
under parent work/analysis/record-*. Loaded type verification does not capture
current flag values; a live flag-capture adapter is still required. Two other
native type-handle cases remain unbound; they are not silently filtered as known.

Terminal preview metadata can now contain these actual typed records. A separate
capture_record_logging_flags provider is mandatory for a nonempty list; the
filtered translated records go into BattleFinishRequest field8. Native round
increment diagnostics do not become field1 BattleRound data. Nonempty BattleRound
translation remains guarded. The preview still has can_submit=false and no sender.

Validation: 50 focused translator/preview/retreat/outcome/round/reload checks
passed. An actual local EndRound-produced RoundIncrementRecord encoded as type16,
timestamp1 in field8 when enabled and was omitted when disabled. Tests cover all
eight simple forms, nullable selection, source order, disabled invalid payloads,
signed-width guards, missing/nonboolean flags, enabled unsupported records and
unmapped concrete subclasses. These are source-backed offline model/encoding
checks, not original native translator execution parity or live quest/reward
progress. No account spending or battle-finish submission occurred.
