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

Direct death-trigger handlers are blocked until native death/target-filter timing is reproduced; end-of-round survivor queries are supported. Health-limit processing has been investigated but is **not implemented**: the native persistent modifier calculation and integer health clamp must be reproduced before generating health-minimum events. Damage, stat queries/modifiers, recovery, immunity, buff application/dispel/stacking, forced moves, scripts, RNG, full turn scheduling and native battle-record serialization remain missing. Unknown operations are exposed individually in the coverage export.

The `journey_state.py` adapter now decodes explicit `BattleStart` encounter cells, returned unit definitions, ability references and raw stat fields, while preserving missing health/stats as unknown. A live Jedi Knight Revan Tier I entry returned two player slots, one Rancor and nine explicit enemy stat entries. The retreat was accepted; currency, energy, material and gear debit checks were all empty. Both native stat encodings agree on the Rancor’s explicit 250,000 max health, 100 speed and 825 physical damage; the adapter now normalizes those fixed-point values and refuses conflicting encodings or unknown scalar overrides. This proves entry and input decoding, not combat execution. The next authentic combat step is to reconstruct derived player/enemy stats and initialized HP/protection, then implement verified damage/health-limit processing and its event sequence. The rule component can consume those real events. After that, compare a no-spend, available Journey encounter against the original client and verify server tier/reward advancement. No win submission is authorized as a substitute for that work.

The latest account scan exposed no new free eligible tier and no eligible native Journey simulations, but fifty cleared zero-cost tiers were available for inspection. The entry probe uses an available zero-cost tier with no daily attempt cap and immediately retreats. Account locks prevent new-tier validation; they do not prevent further free input inspection or explain away the missing engine components. Development and offline tests can continue without account spending. The original 300-crystal allowance is not reset by this investigation.
