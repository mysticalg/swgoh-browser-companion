# Full Journey engine status

Goal: **Full Journey completion: passives, reactions and automatic turn/stage handling and combat rules/conditions automatically done.** The goal is active and is not complete. Coverage includes all53 native Journey Guide entries and287 tiers, including Galactic Legends, Starkiller, fleet and other Journeys. Passing a representative fixture does not establish that broader coverage.

| Requirement | Current authoritative implementation | Still required for completion |
| --- | --- | --- |
| Native battle inputs and initialized stats | Owned character inputs, restricted NPC replacement stats, explicit resume guards;992 original-client pre-effect query comparisons from the previous stat work | Scaled/progression overrides, loaned units, complete resume state, fleet crew derivation and comparisons for all used input shapes |
| Passives | Atomic unique-graph initialization; Mission Vao's first unique whole-graph component test; unsupported graphs/tier gaps block initialization | Remaining native graph operations, leader selection/order, grouped dispatch, complete opening sets for every supported encounter |
| Persistent conditions | Numeric occurrence counts; one report per reset; full-turn latch; typed tag/category and strict health crossings; stable priority; DOT instances and linked daze cleanup; strongest-per-line numeric reduction for potency/counter/taunt | Broader numeric stats, full buff/debuff classification, leader/configuration variants, dispel, copy/replace and remaining lifecycle operations |
| Reactions | Trigger dispatch observes changed health/tags and selected targets; directed damage events carry effect tags and associated units | Native counter/assist/bonus-action queues; death/revive/flee ordering; complete pre/post effect, damage, critical and recovery callbacks |
| Automatic turns | Native clock math and explicit tie input; lifecycle dispatch exists as an offline transactional primitive | Verified battle RNG initialization/draw order; automatic owner selection, AI/actions, cooldown progression, start/end sequencing and meter resets |
| Stages | Native encounter cells decoded; unsupported resume/transition inputs guarded | Complete encounter transition FSM, recovery/carryover, stage-specific initialization and scripts |
| Special combat rules | Native target predicates, restricted event/query/resolution graphs, damage/recovery/HP limits and source-backed component cases | Per-tier forced moves, buffs/debuffs, survival/kill/ability-use rules and other remaining mechanics; full native trace comparisons |
| Automatic account clears and quests | Native first-clear guards remain; eligible official simulations are separate | Only execute a tier when its complete mechanics are validated; verify genuine server tier/quest advancement and rewards, never report a fabricated win |

The current phase makes no account purchases, upgrades, resource debits or battle entries. It does not reset or enlarge the earlier crystal allowance. Tests and local native leaf comparisons are separate from live completion evidence.

## Immediate source-backed work remaining

- Numeric effects now use `BattlePersistentEffectsController.GetAffectedAmount` (`0x1AEBD30`), callback `0x1AF1D90` and taunt's separate reducer (`0x1AEC1C0`) for the three supported direct decimal stats. Effects continue to exist independently for duration/tag accounting. Broader stats remain blocked until their aliases/core/percent dependencies and rounding are supported.
- `GetStackingLine` (`0x1AEF760`) uses explicit overrides, leader source identity, or the unique-line mode controlled by `GameConstants.UseUniqueAbilityStackingLine` (`0x25D9`). The0.41.1 client snapshot read false. Metadata strings and the distinct GUID sentinel are resolved and implemented for this snapshot; other flag modes and leaders still need input/configuration handling.
- `BattleEffectDO.Factory.Get` (`0x1056D60`) sets persistent-buff/debuff flags. Buff classification (`0x1057150`) is implemented for accepted noncontextual numeric modifiers; forced flags take precedence. The remaining effect kinds and contextual/override classification still need expansion.
- Battle `IStatSource.GetCompoundableStatContribution` (`0x1C52F10`) delegates to persistent contributions; the noncompoundable contribution (`0xFE78A0`) is zero. `StatCalculator.GetCalculatedStatValue` (`0x103D310`) receives the cached initial query plus those contributions, aliases/core dependencies and percent modifiers. Reproduce its float32 order rather than reverse-engineering already-rounded UI values.
- Zaalbar's first unique needs native blackboard modify/query (`0x13D7610`/`0x13D7D20`), dispel and contextual defense modifiers. The modifier path is `GetPersistentEffectAmount` (`0x13E0A00`). Revan still has other unsupported Zaalbar/Mission/Rancor operations; no single-passive result makes that encounter ready.

See [ability evidence](journey-abilities.md) for implemented paths and precise validation limits. Current full encounter readiness remains false.
