# Journey ability and clock components

The helper has an offline ability executor connected to decoded native starting inputs. It does **not** enable Journey first clears. `fullCombatReady` remains false, and there is no result-submission method in these modules. The current investigation makes no battle entries and spends no account resources.

`journey_combat.from_native_inputs` joins the verified stat/pool derivation to owned skill tiers, native categories and returned NPC ability references. `journeys.scan` includes an `abilityComponentPreview` for retained input samples: initialization, supported or rejected active graphs, and opening-effect blockers. That preview executes zero abilities. Unknown skills, unavailable active tiers, incomplete enemy queries, unverified scaling and cooldown/flee/turn-overflow resume state are rejected.

## Implemented scope

| Component | Implemented behavior | Evidence and limits |
| --- | --- | --- |
| Ability selection | Baseline graph represented by−1 and explicit native tier-array indices; availability and cooldown checks; basic/special move signals | Native `AbilityDO.GetTier`/`GetLevelForTier` and `AbilityContext` constructor inspected. NPCs without a matching skill use the native context default0 when tiers exist, otherwise the baseline. A retained BB-8 NPC had an empty skill dictionary. References retain `requiredSkillTier`; display level is not the array index. Native move start and finish order comes from `PerformMove` and `AttackFinished`. Passive, reinforcement, ultimate-charge and speed-based cooldown activation are blocked. |
| Damage | Float32 source coefficient, critical scalar, mitigation, integer variance offset, permanent protection, shield penetration, HP loss, `NO_KILL`, health steal | Native damage module and `ApplyAttackDamage` instruction paths. Hit/critical/chance/resistance/variance decisions must be supplied explicitly from observations or tests. Bonus protection, reaction queues, encounter modifiers and damage-result contexts are not implemented. |
| Recovery | Maximum-health/protection percentage plus additive recovery; recovery immunity; native health-limit crossing | Native recovery and `ApplyHeal`/`UpdateHealth` paths. Permanent protection only. Full recovery/reaction event routing still needs comparison. |
| Persistent effects | Restricted immunity, paralysis, taunt/counter stat modifiers, minimum/maximum HP limits; explicitly driven full-turn/encounter expiry | Native effect definitions and health-limit routines. Refresh, stacking, dispel/tag-linked expiry and other stat modifiers remain blocked. Lifetime dispatch does not supply an automatic turn FSM. |
| Scripts | Existing strict event/query/resolution interpreter observes updated unit state, move identifiers and health-minimum events | Constructed damage→health-floor→query→resolution regression. A script outcome is an offline signal, not a reported server win. Numeric event occurrence counters and death-reaction timing are guarded. |
| Random generator | Pure Python native JavaRandom arithmetic, bounded draws and rejection overflow | **10,175 cases**, including internal state, matched an isolated native leaf harness with zero mismatches. It never opened or called the game process. Published generic vectors cover175 draws. Native battle stream initialization and consumption order remain unverified. |
| Clock | Float32 ticks to fill, projected overflow, speed comparisons, explicit tie decisions and unclamped fill advance | Native `BattleUnitsController` paths and original-client `UnitSpeedFillMax=1000`. No priority/bonus queue, automatic start/end-turn callbacks, meter reset, turn cooldown progression or stage transition. This predicts/advances the clock only. |

The whole ability graph is validated before execution. Each action uses a private copy of mutable unit/script state and commits only after success. Unsupported later effects or missing decisions leave health, buffs, cooldowns and traces unchanged. Immutable catalogue tables are shared, avoiding a large per-action copy.

## Representative native graphs

- Captured Revan-player Zaalbar basic raw tier5: coefficient1.6 damage, then10% maximum-health self recovery. Tests include separate20% health steal, protection overflow, critical bonus,50% protection bypass and `NO_KILL`.
- Zaalbar special raw tier4: native three-turn taunt and coefficient2.063 area damage. The taunt is visible to subsequent target predicates; an incomplete later damage decision rolls the taunt back.
- Revan Rancor basic:50% healing immunity,50% stun at health≥50% or guaranteed stun below50%, followed by coefficient1.0 damage to non-taunting targets or0.7 to taunting targets. Tests use the unmodified native graph with explicit decisions and verify both threshold branches, expiry and blocked recovery.
- Mission Vao's basic remains rejected because `generic_daze_part2` needs verified tag-removal expiry. Zaalbar's highest basic tier adds persistent triggered damage and remains rejected. Neither is silently replaced with a simpler tier.

These are component tests with controlled inputs. They are not original-client full-turn trace comparisons, live quest-counter advancement or a Revan encounter clear. Opening uniques and Rancor scripts are not executed automatically.

A read-only check against the running companion initialized all three retained native samples (Revan TierI, Grand Master's TrainingI and BB-8 TierI). Their active graphs had component support3/7,1/17 and1/27 respectively; the remaining graphs expose individual rejection reasons. All previews executed zero abilities and kept `fullCombatReady=false`. The helper finished idle without error; crystals remained896. No new battle entry or completion was made for this check.

## Native sources

Build0.41.1 installed `GameAssembly.dll`, SHA256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`:

| Native routine | RVA |
| --- | --- |
| `BattleEffectControllerDamageModule.ApplyToTargets` | `0x13D9F30` |
| `ProcessSourceDamage`, `ProcessCritDamage`, `ProcessMitigation` | `0x13DAB60`, `0x13DB210`, `0x13DB330` |
| `BattleUnitController.ApplyAttackDamage`, `UpdateHealth`, `ApplyHeal` | `0x1C49340`, `0x1C4ABB0`, `0x1C4A300` |
| Persistent minimum/maximum stat limits | `0x1AEFD20`, `0x1AF0180` |
| `BattleUnitController.PerformMove`, `AttackFinished` | `0x1C481B0`, `0x1C491E0` |
| `AbilityContext` constructor, skill selection / graph selection | `0x1717450`, branches `0x171787E` / `0x1717947` |
| `JavaRandom.SetSeed`, `nextInt` | `0xCAF320`, `0xCAF340` |
| `BattleUnitsController.ProcessUnitsSpeed`, `DetermineTicksToNextAttack` | `0x1D82620`, `0x1D831C0` |
| `PopulateNextUnitCandidateList`, `AdvanceUnitSpeedFill` | `0x1D839B0`, `0x1D83E90` |
| `BattleUnitController.SetSpeedFill`, `Mathf.Approximately` | `0x1C51FF0`, `0xC78270` |

The lazy catalogue contains6,922 abilities,65,131 effects,1,990 skills and2,933 unit reference/category records from the matching [public game-data tables](https://github.com/swgoh-utils/gamedata). Source hashes and exact version are stored inside `ability-catalogue.json.gz`; rebuild with `tools/build_journey_ability_catalogue.py`. Catalogue size is not supported encounter coverage.

Reproduce the isolated RNG comparison with `python tools/verify_journey_rng_native.py` on Windows with `pefile` installed. It checks the DLL hash before using fixed offsets, never opens the game process and is not loaded by the companion. The ordinary unit suite uses the published generic vectors and executes no native code.

The next authentic engine work is persistent trigger/refresh/dispel handling, opening passives and the turn/death/encounter FSM, followed by complete native trace comparisons. Tier-specific forced moves, targeting, AI, supplied/loaned units, fleet mechanics and battle-record serialization also remain. Account locks are separate from these missing mechanics. Until those paths are validated, the existing first-clear guards remain in place; no synthetic win substitutes for them.
