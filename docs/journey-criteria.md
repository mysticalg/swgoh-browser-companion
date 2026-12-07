# Execution-derived feat and quest counters

The request includes all ability, buff, debuff and kill conditions across quests and Conquest feats. This remains incomplete. The new local tracker supplies authentic execution-derived counts for supported offline combat paths; it neither completes account quests nor constructs a victory/statistics submission.

## Verified native paths

| Source | Counter semantics |
| --- | --- |
| `BattleUnitAbilityController.ApplyEffects` `18D1F20`, call `18D20E3`; `BattleStatController.BattleAbilityExecuted` `1C2FAE0` | Before the ability's effect applications, each descriptive ability tag adds one for a player-owned ability. Opponent ability executions do not inflate these player counters. |
| `BattleEffectControllerModule.ApplyToValidTargets` `13DDF80`, call `13DF028`; `BattleStatController.BattleEffectExecuted` `1C2F770` | Each descriptive effect tag adds the qualified target-list count. The common module has already made the chance-failure flags, but records this count before invoking `ApplyToTargets` at `13DF08E`. Chance/resistance outcomes therefore must not be reinterpreted as confirmed buff applications. |
| Effect stat ownership override at `1C2F847`–`1C2F865` | `SOURCE_OVERRIDE_CREATOR`, flag35, can replace the supplied owner with the effect creator. Current supported graph paths block that parameter rather than guessing attribution. The separate `STAT_OVERRIDE_CREATOR` flag is not substituted for it. |
| Player owner check via `IBattleUnitControllerModule.get_Owner`, interface slot12 | Native player owner is0, opponent1. The local runtime's explicit side maps to this check. |
| Dictionary additions `1C2F9E7` / `1C2FD27` | Signed32-bit native count arithmetic is preserved, including overflow. |
| `BattleStatController.UnitKilled` `1C30AC0` | The supported damage path now records player per-unit kill credit at the native inline `OnUnitKilled` callback, after KILL conditions. Other kill paths and category aggregation remain incomplete. No count is inferred from an ordinary win. See [death ordering](journey-deaths.md). |

## Implementation limits

`CombatRuntime.criteria` records basic/special move descriptive tags, qualified effect attempts and damage-path per-unit kill callbacks while executing supported native graphs. The enclosing move/counter transaction commits these counts with combat state or rolls back all of them on missing decisions or unsupported mechanics. Opponent actions cannot inflate player totals. These metrics are local diagnostics with `complete=false` and `killCreditsReady=false`.

They do not replace native opening ability-use accounting, successful gain/application tracking, complete damage/healing/kill category totals, death/revive lifecycle, automatic ability selection, seeded draw scheduling or battle-stat serialization. No quest description or desired remaining amount is used to manufacture a count. The older client-reported quest-criteria path is separate and is not evidence that this engine actually executed a condition.

Regression tests execute unmodified Zaalbar basic graphs, opponent counters, missed damage, chance-failed multi-target debuffs and resisted debuffs; they verify committed counts, absence of unearned applications/kill credits, attribution guards and atomic failure. Additional lethal-hit and death-condition cases exercise original on-kill recovery and Sidious healing graphs. These are offline component tests, not live quest-counter advancement.
