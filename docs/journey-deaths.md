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
| `IBattleUnitStateController.UnitDeathFinished` implementation `1C50310`, condition portion `1C5042F`–`1C50467` | The victim's own DEATH (internal19/protocol21) receives the original killer and source-effect tags. This precedes the `OnUnitDeathFinished` delegate and grouped death conditions. |
| `BattleConditionPriorityController.OnUnitDied` `172F630` → `ProcessDirectedGroupedCondition` `172FBC0` | Exclude the victim; each other tracker gets ALLY_KILLED (internal18/protocol20) or ENEMY_KILLED (internal17/protocol19), associated with the victim. Do not broadcast the lethal effect's tags as grouped-event tags. Gather matching conditions across recipients before one descending-priority sort, preserving tracker order on ties. No extra alive/deployed test is added to tracker collection. |
| `BattleUnitsController.IsAlliedUnits` `1D7FED0` | Compare membership in the current player main-controller list. The checkpoint currently guards all reserve/reinforcement inputs because activation and list mutation are not implemented; it does not assume a reserve's owner is proof of main-list membership. |
| `SquadDO` sorted cells and `AssignSquad` | The live-input adapter preserves cell/stat correspondence, then orders controllers by native cell index within each initial side. Reserve cells remain in creation order and are excluded from main target lists. Ambiguous duplicate indices remain unsupported. Full registration/order changes during stage transitions are not inferred. |

## Connected implementation and limits

`CombatRuntime._damage` now runs KILL conditions and `criteria.kill` at the inline native checkpoint. Supported on-kill handlers therefore execute without waiting for a caller to fabricate a death event. `runtime.deaths` retains killer/effect information. `criteria.snapshot().unitKills` is diagnostic; `complete=false`, `killCreditsReady=false` and `full_encounter_ready=false` remain in force.

`replay_death_condition_checkpoint` transactionally replays only the condition portion of an observed death-finished checkpoint. It dispatches own DEATH first, then a single grouped priority batch. Duplicate replay and unknown reinforcement/revive state are rejected. It does **not** implement module/view callbacks, GameObject deactivation, marker removal, death-assist windows, summon unloading, UnitReady, automatic animation timing or turn/stage transitions. It is not a substitute for the complete native callback, and the automatic attack-phase guard remains unchanged.

The native `UnitFSMHeadlessController.OnDeathFinished` `1048BD0` and real `UnitFSMController` callback `1047E30` invoke UnitDeathFinished, UnitSetToIdleState and UnloadSummonIfApplicable in that order. Their complete scheduling and downstream effects are still being traced. The PvE OnDie module callbacks access the battle view; they have not been silently treated as empty implementations.

## Validation

Eleven offline regressions cover lethal/nonlethal/no-kill/missed damage, kill ownership and ordering, original Boba on-kill protection recovery, original Sidious ally/enemy-death healing, own-death versus grouped priorities, category and effect-tag associations, checkpoint rollback, duplicate replay, implicit-revive prevention, reinforcement guards and atomic rejection of lethal counter phases. Native handlers are installed as isolated graph components in fixtures; this does not establish complete Boba, Sidious or Journey encounter support.

No new live quest counter, feat keycard, tier unlock or reward was claimed as evidence for these tests.
