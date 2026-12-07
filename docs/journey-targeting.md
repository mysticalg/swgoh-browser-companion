# Native Journey target pools

The full Journey and feat/quest combat goal remains incomplete. This component removes the need to supply manually assembled counter target lists and enemy iteration order for verified PvE inputs. It does not implement automatic AI ability choices, full weighted targeting, seeded draw scheduling, death/revive or encounter transitions, and it does not send battle results or claim account progress.

## Source evidence

Build0.41.1, `GameAssembly.dll` SHA256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`; catalogue `0.41.1:e3_sd4ruRxmH3SwIiNsItA`.

| Native source | Implemented rule |
| --- | --- |
| `BattleDataDO.Factory.Get` `1D8F6B0`, inline switch `1D90282`; translators `1066570` / `1D914A0` | Preserve encounter squad tactic and weight-set fields. Known protocol values1/2/3/4 become native0/1/0/4. In particular protocol OVERKILL3 becomes RANDOM0 in this build. Unknown enum values remain guarded despite the native fallback. |
| `SquadDO.AddSquadCell` `10688D0`, comparator `1068BB0`, battle-data insertion `1D90B35` | Native cells are sorted by signed stored cell index. Packet order, squad role and power do not replace this order. Duplicate indices are guarded because native sort stability for ties is not established. |
| `BattleUnitsController.AssignSquad` `1D7EB00`, branch `1D7F07D` | Internal reinforcement role4 (protocol5) enters the reinforcement list; other cells enter the owner's main unit list in sorted order. |
| `SetTargetsForTargetingControllers` `1D80B50`, `BattleTargetingController.SetTargets` `1C320E0`; PvE enemy getters `1D7AD20` / `1D7A940` | Targeting and deferred counter iteration use the opposite side's native main list, preserving its order. |
| Shared `IsTargetValid` `19A8EB0` | Random, random-switch, fixed-slot and weighted-switch validity requires non-null target, positive stored integer HP and not fled. It does not independently test selectable/deployed flags. The ability effect's own deployment/health predicates still apply separately. |
| `GetValidTargets` `1C32BF0` | Fresh valid pool feeds the existing highest-taunt/approximately-equal priority reducer; prefer the original attacker only when it remains in that highest group. |
| `BattleContext.Factory.Get` dispatch table `184A208`, PvE case `1849CC5`; PvE tactic getter `18530F0`; player targeting-module construction `1D87E10` | Ordinary PvE selects its module provider. Its auto tactic comes from GameConstants16D8 and manual tactic from1728, separately from player squad protocol fields. |

The read-only GameConstants snapshot on2026-12-07 confirmed auto `TARGET_RANDOM_WEIGHTED_SWITCH`, manual `TARGET_FIXED_SLOT`, both weight sets `default_pve`. Automatic adapter configuration is restricted to the exact catalogue version and known PvE battle type. Other battle types, old retained snapshots missing encounter targeting, and unknown configurations do not inherit guessed defaults. An explicit native tactic can be supplied to offline component replay for comparisons.

Internal OVERKILL2 is different from the protocol conversion above: its predicate `1C289A0` depends on unit FSM/view/death state, with `get_IsDead` `1C40060` consulting the GameObject proxy. That state is not modeled, so this tactic remains blocked.

## Execution and validation

`replay_native_attack_phase` derives order once from squad membership and filters current HP/flee state at each counter-triggering hit. It applies current taunt/stealth contributions, then consumes explicit observed/test counter draws. Damage, buff/debuff changes and the existing deferred basic queue use the same transactional runtime. Missing decisions, unsupported mechanics, death or unresolved outcomes roll back the entire phase.

`tools/verify_journey_targeting_native.py` executes source-checked native leaf bytes against dummy memory in a separate Python process. It never opens the game. Results:11,281 HP/flee/null cases,10,025 non-null signed slot comparisons and8 known protocol translations, zero mismatches. This does not validate native sorting with duplicate slots, AI weights, complete RNG order or a full native encounter.

Regression tests cover packet-versus-slot order, role handling, reinforcement exclusion, dynamic HP/flee/taunt state, the distinction between tactic validity and effect deployment predicates, connected multi-defender counter order, atomic failure, protocol metadata preservation and automatic version-bound PvE adapter configuration. No live Journey clear or new ability/buff/debuff/kill quest/feat advancement is established by these offline checks.
