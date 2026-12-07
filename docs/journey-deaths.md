# Damage kills and death condition checkpoints

This is local combat-engine work, with no account battle entry, resource use or battle-result submission. Full Journey automation remains incomplete. Automatic lethal attack phases still fail and roll back; the new condition checkpoint is explicitly supplied by an offline caller.

## Native source and ordering

Source is the installed0.41.1 `GameAssembly.dll`, SHA256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`. Addresses are RVAs. These findings come from metadata and disassembly, not a captured complete encounter execution.

| Native source | Behavior reproduced |
| --- | --- |
| `BattleUnitController.ApplyAttackDamage` `1C49340`; `1C499DD`–`1C49A09` | After health changes, deal-damage/minimum-health callbacks and counter eligibility/queue handling, a positive previous HP and nonpositive current HP latch the attacker, source effect and DEAD state. The runtime retains this information separately from current HP. |
| Same method, `1C49A4E`–`1C49AE0`; separate `NotifyKilledUnit` `1C49C90` | For nonpositive current HP, the attacker receives KILL (internal15/protocol17), associated with the victim and optional effect descriptive tags; `OnUnitKilled` then runs. This happens during the hit, before death completion. The damage branch does not add a second positive-previous-HP test around this notification; the implementation does not invent deduplication. The separate notification method is documented here but is not yet called by other effect paths. |
| `BattleStatController.UnitKilled` `1C30AC0` | Player-owned killer's per-unit kill count increments with signed32-bit arithmetic. Opponent kills still fire their conditions but do not add to player counts. Complete category aggregation and serialization are separate, unsupported paths. |
| `BattleTargetingRuleEvaluator.PassesHealthCheck` `1C36EE0` | ALIVE tests stored integer HP greater than zero; DEAD tests HP at most zero; ANY accepts either. This predicate does not read the latched DEAD flag or visual GameObject state. Healing HP does not clear the death latch or implement revive; an owner with such a latch remains unavailable to execute a move. |
| `IBattleUnitStateController.UnitDeathFinished` implementation `1C50310`, condition portion `1C5042F`–`1C50467` | The victim's own DEATH (internal19/protocol21) receives the original killer and source-effect tags. This precedes the `OnUnitDeathFinished` delegate; grouped death conditions already ran at death start. |
| `BattleUnitsController.AssignSquad` `1D7F02B`/`1D7F046` | Bind Units.OnUnitDied to **OnUnitDeathStarted**, adder1C3D020/backing field20. The earlier assumption that grouped death conditions ran at death finish was wrong. |
| `BattleConditionPriorityController.OnUnitDied` `172F630` → `ProcessDirectedGroupedCondition` `172FBC0` | At death START, exclude the victim; each other tracker gets ALLY_KILLED (internal18/protocol20) or ENEMY_KILLED (internal17/protocol19), associated with the victim. Do not broadcast lethal-effect tags as grouped-event tags. Gather matches before one descending-priority sort, preserving tracker order on ties. No extra alive/deployed test is added. |
| `BattleUnitsController.IsAlliedUnits` `1D7FED0` | Compare membership booleans in the current player main-controller list, not owner-side labels. With a known layout this also describes reserves; missing reinforcement membership remains guarded. Reserve activation/list mutation is still unimplemented. |
| `SquadDO` sorted cells and `AssignSquad` | The live-input adapter preserves cell/stat correspondence, then orders controllers by native cell index within each initial side. Reserve cells remain in creation order and are excluded from main target lists. Ambiguous duplicate indices remain unsupported. Full registration/order changes during stage transitions are not inferred. |

## Connected implementation and limits

`CombatRuntime._damage` now runs KILL conditions and `criteria.kill` at the inline native checkpoint. Supported on-kill handlers therefore execute without waiting for a caller to fabricate a death event. `runtime.deaths` retains killer/effect information. `criteria.snapshot().unitKills` is diagnostic; `complete=false`, `killCreditsReady=false` and `full_encounter_ready=false` remain in force.

`replay_death_started_checkpoint` now replays the grouped condition portion of an observed death START. `replay_death_finished_checkpoint` later replays the victim's own DEATH, with original killer/effect tags. The compatibility `replay_death_condition_checkpoint` accepts an observed pair in that order, or the finish after an already committed start. These are potentially separated by animation; the earlier own-DEATH-then-grouped ordering was incorrect. Phase flags prevent duplicates and premature finish. Failure rolls back the affected call; a failed finish preserves a previously committed start, while failure in a combined pair rolls back both.

These APIs do **not** implement the entire module/view/GameEventDispatch callbacks, GameObject deactivation, marker removal, death-assist windows, summon unloading, automatic animation timing or turn/stage transitions. The native turn evaluator is a separate connected component. The automatic attack-phase guard remains unchanged.

The original started callback dispatches BATTLE_PLAYER_UNIT_DEATH147 or BATTLE_OPPONENT_UNIT_DEATH148 before its field20 subscriber. Finished dispatches module OnDie, view/marker handling, own DEATH and then its field18 subscriber. Player/opponent load callbacks bind Fsm.UnitDeathFinished to the latter event at1ADCDC1/1AD9021; it is distinct from Units.OnUnitDied at death start.

The native `UnitFSMHeadlessController.OnDeathFinished` `1048BD0` and real `UnitFSMController` callback `1047E30` invoke UnitDeathFinished, UnitSetToIdleState and UnloadSummonIfApplicable in that order. UnitSetToIdleState calls **`BattleFsmController.EvaluateTurnConditions` `19B8340`, length `7E8`**; it is not merely an idle flag or a method named UnitReady. Its complete state evaluation is required before automatic lethal phases can continue. The PvE OnDie module callbacks access the battle view; they have not been silently treated as empty implementations.

The [encounter predicate continuation](journey-encounters.md) now retains native required-for-progress flags and connects the status/readiness leaves without removing this guard. Native ApplyAttackDamage calls FSM PlayDeath at `1C49B3E`, after kill callbacks but before received-damage/health-steal processing. The scheduler must preserve that checkpoint, including the suppressed-sequence branch; an end-of-ability death sweep has not been asserted equivalent.

The [turn evaluator continuation](journey-turn-evaluation.md) now implements the non-quit EvaluateTurnConditions branches against committed state and explicit view/module inputs, including atomic end conditions and status/counter/state requests. This supplies the evaluator component needed by UnitSetToIdleState; the actual original CharacterFsm callbacks, complete subscriber order and state handlers remain to be connected. The automatic lethal-phase guard stays in force.

## Recovered original character state machine

The installed `resources.assets` (SHA256 `83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2`) contains the original `CharacterFsm` template, pathID21123, Unity6000.3.27f2. Its13100-byte object has SHA256 `8e2f280b0c196de7340a08c948bf2c6d71e79f936cc7e217bbb90febee3ec0b5`. A read-only decoder consumed the complete object, verified its MonoScript header and17 unique states, and checked every transition destination. This establishes an asset decode, not an executed encounter.

- Global PlayDeath enters Start Death, whose UnitFsmAction actionType0 calls death-started before FINISHED enters Check Play Death.
- Check Play Death tests PlayDeathSequence. False transitions directly to Dead Idle; true transitions to Play Death, then Play Death Fade, then Dead Idle.
- Dead Idle's UnitFsmAction actionType1 calls death-finished. `UnitFsmAction.OnEnter` `1390860` dispatches these enum actions and then calls Finish.
- `UnitFSMController.Initialize(context, unitState, suppressDeathSequence)` `1047530` writes PlayDeathSequence to the inverse of its suppress argument. The template's normal sequence defaults use DeathDissolveWait approximately0.15 and DeathDissolveTime approximately0.7; per-unit overrides and asynchronous completion have not been assumed to match those defaults.
- The surrounding view calls include clearing the unit keyboard badge/message reticle and updating selected-opponent paralysis state. Character versus ship marker behavior differs: native UnitDefinitionDO.CombatType is the byte at121; the marker-removal branch at1C50403 tests the ship value, while UnitClass atC4 identifies capital ships. Summon/transformation guards are separate.

The decoder used locally generated type metadata. TypeTreeGeneratorAPI0.0.10 required correcting its root enabled-byte alignment and List<String> node labels, and the bounded Python reader was used for complete-consumption checks. These corrections are confined to the read-only decoder; no installed assets were modified. Automatic scheduling still needs the complete turn-condition callback and verified input/configuration handling, including other unit templates.

## Validation

Seventeen offline regressions cover lethal/nonlethal/no-kill/missed damage, kill ownership, original Boba on-kill recovery, original Sidious healing at death start, grouped-before-own-death priorities, category/effect-tag associations, separate-phase and combined-pair rollback, duplicate/premature phases, implicit-revive prevention, native reserve membership, tracker dispatch without extra alive/deployed filters and guarded lethal counter phases. Native handlers are isolated graph components, not proof of complete Boba, Sidious or Journey support.

`tools/verify_journey_death_dispatch_native.py` checks three native subscription sites and their method references/event backing fields. It executes the original started field20 and finished own-DEATH/field18 callback tails in local dummy objects with controlled subscribers: eight cases matched. This confirms the phase split and dispatch order, not the complete native death lifecycle or scheduler.

No new live quest counter, feat keycard, tier unlock or reward was claimed as evidence for these tests.

The recovered CharacterFsm death event path is now connected offline through
`replay_character_death_event`. PlayDeath runs start conditions; a suppressed
sequence enters Dead Idle and runs finish conditions in that dispatch. An
animated sequence waits for FINISHED, enters Play Death Fade, then waits for
MaterializeFinished before entering Dead Idle. Events/configuration are explicit
and transactional. This does not infer elapsed animation time, execute the full
native callback/view lifecycle, advance turns/stages or establish live clears.

NativeWait now reproduces PlayMaker Wait OnEnter E33790 and OnUpdate E33850: scaled float32 delta accumulation versus real-time subtraction, current-duration queries, and the distinct event/Finish ordering at entry versus update. Three focused regressions passed. Clock inputs remain explicit; this timer is not yet connected to automatic CharacterFsm updates or native tween completion.

MaterializeCompletion now reproduces MaterializeTweenAction.OnFinished1394100: signed32 renderer-count decrement, restoration of VFX before the configured event when the count is nonpositive, and native overflow behavior. Three focused regressions cover this reducer. Renderer discovery, tween timing and real callback delivery remain unconnected; it is not a full fade or automatic death scheduler.

Materialize entry1392DA7 restores prior VFX before resetting the renderer counter. Successful launch results from1209040 alone increment that counter at1393259. Entry/registration are now represented by begin/registered; zero successful renderers do not invent a completion event. The separate original Wait fallback still needs scheduler integration. Five focused reducer/registration tests pass.

Materialize OnStopped13940E0 differs from OnFinished: decrement the signed renderer count and restore VFX when nonpositive, but do not emit the finish event. The reducer now preserves that distinction, including mixed finished/stopped callbacks. Seven focused renderer tests pass; the original wait fallback and complete callback scheduler remain to be connected.

CharacterDeathWaits connects the two recovered scaled Wait actions to CharacterDeathState. Explicit per-unit durations and caller frame inputs drive FINISHED then MaterializeFinished; a newly entered wait starts from zero instead of inheriting the previous wait overshoot. Three component tests cover normal, overshoot and zero-duration paths. This updates one active wait per call: original same-frame PlayMaker scheduling, tween callbacks, full native callbacks and runtime/account battle integration remain unverified and unconnected.

CombatRuntime.advance_character_death_wait now attaches those waits to the committed character state and invokes death-finish conditions transactionally from frame updates. Per-unit durations and frame clock inputs remain explicit; manually supplied completion events cannot race an attached wait. Two integration tests cover completion, shared state identity, rollback and mixed-driver guards. This remains a fallback component, without full callbacks, tween races, original same-frame scheduling or automatic turn/stage/account execution.

The explicit death-finish turn subscriber checkpoint now applies native19BAB80 guards: only the current unit awaiting its opening move is considered; status/override2..4 block it, while RETREAT5 is not that guard. Dead HP requests state37; a positive-HP turn restart remains unsupported. Three tests cover these decisions and committed runtime state. State37 is still requested rather than executed, and the complete callback chain/live completion remains unfinished.
