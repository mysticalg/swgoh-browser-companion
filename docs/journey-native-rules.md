# Native Journey rule implementation

The first executable component is `helper/journey_rules.py`: an offline event → unit query → conditional outcome interpreter. It has no account connection and cannot submit a battle result. Full encounter automation remains unavailable.

Implemented components:

- Per-owner trigger registration, native event/ability-value matching and encounter expiration.
- Self/all/selected target filtering with side, living/dead, deployed/reserve, single category and single active-buff predicates.
- Native `QUERYCOUNT` results, ordered result contexts and explicit reference indices.
- Contextual execute/skip gates and native victory/defeat/draw resolution.
- Graph validation that refuses missing/cyclic effects, unsupported effect types, numeric modifiers, compound predicates, random/resistible effects and unsupported persistent buff lifetimes before registering a handler.

The native catalogue has 625 handler occurrences across 287 tiers. **28 handler graphs** currently fit this component. This count is compile coverage, not 28 playable tiers or 28 live-verified mechanics. Even a tier with one supported survivor handler still needs its ordinary unit abilities, damage, protection, buffs, health limits, turn ordering and stage transitions. Entries without granted handlers also need the base combat engine; zero special handlers does not mean a playable encounter.

The tests execute the actual native Ahsoka Tier I graphs: Snips' death triggers defeat at the end of the round; the Commander Ahsoka/Rex check sums both indexed queries and detects either required ally's death. A dead enemy, an undeployed reserve or an unrelated turn event does not satisfy those checks. Constructed fixtures separately exercise required ability names, buff predicates and expiration. Those fixtures are not a claim that any specific ability-use Journey tier has been completed live.

Native evidence used for the interpreter:

| Native source | Relevant behavior |
|---|---|
| `Protos.ConditionType` | Serialized event numbers; these differ from internal `ConditionTypeEnum` and cannot be substituted directly. |
| `BattleEffectControllerModule.ApplyToValidTargets`, installed build 0.41.1 RVA `0x13DDF80` | Contextual skip tests a positive aggregate; contextual execute skips a zero aggregate. The current query results are integer counts. |
| `BattleEffectControllerModule.GetContextValue`, RVA `0x13DF8E0` | Uses the last result by default and sums explicitly selected result contexts. |
| `BattleEffectControllerQueryCountModule.ApplyToTargets`, RVA `0x13E4520` | Records one per ordinary selected unit; count-active-effects and conditional variants remain unsupported. |
| `BattleEffectControllerBattleResolutionModule.ApplyToTargets`, RVA `0x13D5A20` | Sets the outcome from native victory/defeat/draw parameters. |
| `BattleEffectDefinitionDO.Factory.Get`, RVA `0x10573B0` | Converts fixed-point effect amounts using `GameConstants.DecimalScale`; read-only native inspection confirmed effect scale 4 and stat scale 8. |

Direct death-trigger handlers are blocked until native death/target-filter timing is reproduced; end-of-round survivor queries are supported. A separate [offline ability component](journey-abilities.md) implements restricted health-limit clamps, damage, protection, recovery, immunity, stun and taunt with explicit decisions. It now has native counted conditions, triggered DOTs, linked daze expiration, strongest-per-line numeric effects and restricted atomic opening uniques. The older handler interpreter above retains its narrower checks; its28-handler count does not describe the new ability component. Complete passives, dispel/reactions, forced moves, full turn/stage scheduling and battle-record serialization remain incomplete. Component coverage does not make a full encounter executable.

The `journey_state.py` adapter decodes explicit `BattleStart` encounter cells, returned definitions, ability references, stat controls and resume records. A live Jedi Knight Revan Tier I inspection returned two player slots, one Rancor and nine explicit enemy stat entries; entry and retreat were accepted with no resource debits. Character progression and initial pools connect to those player slots. The native float32 stat-query component now matches 992 original-client values across ten owned characters and six event enemies, including relic5/6 units. It corrects rounding/compounding discrepancies missed by the separate reference-calculator comparison. Restricted event replacement stats and empty progression tables are supported; unknown scaling, equipment and progression stay guarded. Native mitigation and critical-damage scalars connect to the restricted offline ability runtime. See [stat evidence](journey-stats.md) and [ability scope](journey-abilities.md). Full enemy/passive logic, event sequencing, turn/stage execution and reconstructed-engine live clears remain incomplete; no reported win substitutes for those steps.

The latest account scan exposed no new free eligible tier and no eligible native Journey simulations, but fifty cleared zero-cost tiers were available for inspection. The entry probe uses an available zero-cost tier with no daily attempt cap and immediately retreats. Account locks prevent new-tier validation; they do not prevent further free input inspection or explain away the missing engine components. Development and offline tests can continue without account spending. The original 300-crystal allowance is not reset by this investigation.
