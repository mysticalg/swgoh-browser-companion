# Journey ability and clock components

The helper has an offline ability executor connected to decoded native starting inputs. It does **not** enable Journey first clears. `fullCombatReady` remains false, and there is no result-submission method in these modules. The current investigation makes no battle entries and spends no account resources.

`journey_combat.from_native_inputs` joins the verified stat/pool derivation to owned skill tiers, native categories and returned NPC ability references. `journeys.scan` includes an `abilityComponentPreview` for retained input samples: initialization, supported or rejected active graphs, and opening-effect blockers. That preview executes zero abilities. Unknown skills, unavailable active tiers, incomplete enemy queries, unverified scaling and cooldown/flee/turn-overflow resume state are rejected.

## Implemented scope

| Component | Implemented behavior | Evidence and limits |
| --- | --- | --- |
| Ability selection | Baseline graph represented by−1 and explicit native tier-array indices; availability and cooldown checks; basic/special move signals | Native `AbilityDO.GetTier`/`GetLevelForTier` and `AbilityContext` constructor inspected. NPCs without a matching skill use the native context default0 when tiers exist, otherwise the baseline. A retained BB-8 NPC had an empty skill dictionary. References retain `requiredSkillTier`; display level is not the array index. Native move start and finish order comes from `PerformMove` and `AttackFinished`. Passive, reinforcement, ultimate-charge and speed-based cooldown activation are blocked. |
| Damage | Float32 source coefficient, critical scalar, mitigation, integer variance offset, permanent protection, shield penetration, HP loss, `NO_KILL`, health steal | Native damage module and `ApplyAttackDamage` instruction paths. Hit/critical/chance/resistance/variance decisions must be supplied explicitly from observations or tests. Bonus protection, reaction queues, encounter modifiers and damage-result contexts are not implemented. |
| Recovery | Maximum-health/protection percentage plus additive recovery; recovery immunity; native health-limit crossing | Native recovery and `ApplyHeal`/`UpdateHealth` paths. Permanent protection only. Full recovery/reaction event routing still needs comparison. |
| Persistent effects | Restricted immunity, paralysis, potency, taunt/counter modifiers and HP limits; registered ApplyEffect triggers; independent instances; tag-linked cleanup | Native condition counts, full-turn start/end latch and stable descending priorities. Numeric buffs/debuffs select the strongest per stacking line, retain independent expirations, and use snapshot amounts. Taunt uses its native separate reducer. Dispel and complete effect lifecycles remain incomplete. |
| Scripts | Combat handler registration uses typed condition states with counted events, tag/category checks, move targets and health crossings; queries/resolution consume the updated unit state | Native graph component tests include damage→health-floor→query→resolution, DOT ticks and daze cleanup. A resolution signal is offline. Legacy `journey_rules.py` remains a narrower diagnostic/test component; its coverage count is not full engine support. Death-reaction timing and complete grouped/leader dispatch remain guarded. |
| Opening uniques | Atomic preflight and application of available unique graphs; already-applied uniques are not installed twice | Mission Vao's first unique at raw tier3 is covered as a whole native graph: potency and move-triggered DOT. If another unique is unsupported or its native tier is missing, the opening pass fails without applying earlier uniques. This is not enabled as a live Journey first-clear path. |
| Per-unit blackboards | Missing values query as zero; float32 increment/override, computed-delta addition, numeric query results and most-recent modifying effect | Native Zaalbar reset/increment/query graphs and incoming-hit/reset handlers have offline tests. Contextual arithmetic, comparisons/limits, squad blackboards and blackboard-condition callbacks remain guarded. This does not yet enable Zaalbar's complete defense passive. |
| Random generator | Pure Python native JavaRandom arithmetic, bounded draws and rejection overflow | **10,175 cases**, including internal state, matched an isolated native leaf harness with zero mismatches. It never opened or called the game process. Published generic vectors cover175 draws. Native battle stream initialization and consumption order remain unverified. |
| Clock | Float32 ticks to fill, projected overflow, speed comparisons, explicit tie decisions and unclamped fill advance | Native `BattleUnitsController` paths and original-client `UnitSpeedFillMax=1000`. No priority/bonus queue, automatic start/end-turn callbacks, meter reset, turn cooldown progression or stage transition. This predicts/advances the clock only. |

The whole ability graph is validated before execution. Each action uses a private copy of mutable unit/script state and commits only after success. Unsupported later effects or missing decisions leave health, buffs, cooldowns and traces unchanged. Immutable catalogue tables are shared, avoiding a large per-action copy.

## Representative native graphs

- Captured Revan-player Zaalbar basic raw tier5: coefficient1.6 damage, then10% maximum-health self recovery. Tests include separate20% health steal, protection overflow, critical bonus,50% protection bypass and `NO_KILL`.
- Zaalbar special raw tier4: native three-turn taunt and coefficient2.063 area damage. The taunt is visible to subsequent target predicates; an incomplete later damage decision rolls the taunt back.
- Revan Rancor basic:50% healing immunity,50% stun at health≥50% or guaranteed stun below50%, followed by coefficient1.0 damage to non-taunting targets or0.7 to taunting targets. Tests use the unmodified native graph with explicit decisions and verify both threshold branches, expiry and blocked recovery.
- Mission Vao's daze graph now applies its linked counter modifier and removes it only when the final daze instance expires. The native DOT graph ticks twice, including its final start-turn tick before expiry. Raid-boss and percent-health-resistant coefficients use the actual native branches. These paths use controlled component inputs, not live quest-counter evidence.

These are component tests with controlled inputs. They are not original-client full-turn trace comparisons, live quest-counter advancement or a Revan encounter clear. Complete opening sets and Rancor scripts are not ready for automatic account battles.

The earlier95b878b read-only check initialized all three retained native samples (Revan TierI, Grand Master's TrainingI and BB-8 TierI), with active-graph support3/7,1/17 and1/27. Those historical counts predate the new trigger/unique diagnostics and are not current coverage totals. Previews execute zero abilities and keep `fullCombatReady=false`. That check ended idle without error, crystals896, and no new battle entry/completion.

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
| `ConditionStatus` constructor / match / met / reset | `0x1847B00`, `0x1847B70`, `0x1848290`, `0x18482C0` |
| `BattleConditionTracker.ConditionTypeMet` | `0x1847830` |
| `BattleConditionPriorityController.RunInsertionSort` | `0x17306D0` (descending; equal priorities retain order) |
| `BattlePersistentEffectsController.Initialize` | `0x1AE8510` (registers trigger tracker before expiration) |
| Persistent trigger callback / completion reset | `0x1AED510`, `0x1AF1FB0` |
| Native category ANY / required ALL checks | `0x105A120`, `0x105A340` |
| Native stat effect collection and stacking-line inspection | `0x1AEBD30`, `0x1AF1D90`, `0x1AEF760`, `0x1AEF860` |
| Numeric amount / buff classification / taunt reducer | `0x10566B0`, `0x1057150`, `0x10572D0`, `0x1AEC1C0` |
| Per-unit blackboard modify / query modules | `0x13D7610`, `0x13D7D20` |
| Blackboard missing lookup / set and add | `0x171E190`, `0x171DF10`, `0x1C4F520` |

The lazy catalogue contains6,922 abilities,65,131 effects,1,990 skills and2,933 unit reference/category records from the matching [public game-data tables](https://github.com/swgoh-utils/gamedata). Source hashes and exact version are stored inside `ability-catalogue.json.gz`; rebuild with `tools/build_journey_ability_catalogue.py`. Catalogue size is not supported encounter coverage.

Reproduce the isolated RNG comparison with `python tools/verify_journey_rng_native.py` on Windows with `pefile` installed. It checks the DLL hash before using fixed offsets, never opens the game process and is not loaded by the companion. The ordinary unit suite uses the published generic vectors and executes no native code.

`python tools/verify_journey_conditions_native.py` independently matched20,128 native threshold/chance-flag/count-increment cases, including signed overflow. It executes only verified leaf paths in a separate local process on dummy objects. This establishes those scalar branches; it does not establish full dispatch, tag ordering, native combat traces or completed Journeys. The default trigger and expiration priorities were both read as100000 from `GameConstants` (`0x5B4`/`0x5B0`).

`python tools/verify_journey_persistent_native.py` matched50,000 numeric-amount and forced/taunt buff-classification cases against the native leaf branches on dummy objects. It does not establish dictionary reduction or full event behavior. Regression tests separately cover strongest-effect fallback after expiry, independent buff/debuff groups, distinct lines, taunt/stealth priority and the unmodified Mission potency graph. Only potency, counter rating and taunt are accepted numeric query stats; aliases, percent/core dependencies and broader battle stat rounding still need implementation.

Native metadata resolves `ability-stacking-line`, `unique-stacking-line` and the case-insensitive `distinct-stacking-line` GUID sentinel. A read-only original-client check found `UseUniqueAbilityStackingLine=false` (`GameConstants+0x25D9`) in this0.41.1 snapshot, so active and unique effects share the default line. This is a build/configuration-specific offline reference, not evidence for a future changed flag. Leaders remain guarded. Distinct lines use independent local identities without consuming the battle decision stream.

The next engine work includes broader battle stat contributions, blackboards, dispels, remaining opening passives and the turn/death/encounter FSM, followed by complete native trace comparisons. Tier-specific forced moves, targeting, AI, supplied/loaned units, fleet mechanics and battle-record serialization also remain. The full goal and its remaining gates are tracked in [engine status](journey-engine-status.md). Account locks are separate from missing mechanics. First-clear guards remain until those paths are validated; no synthetic win substitutes for them.

Blackboard component tests exercise Zaalbar's unmodified reset/increment/query effects, two incoming-hit increments and a start-turn reset; they do not install the complete unique. A later unsupported effect rolls back the blackboard and its source record along with other action state. The full unique remains blocked on tagged dispel and contextual defense modifiers. The latter requires native factory stat mapping plus the persistent module's `CONTEXT_MAX_MULTIPLIER` path (`0x13E2CC2`–`0x13E2E29`), not a generic `0.09*count` patch. Native blackboard limit defaults are ±float32 max, but limit operations and callbacks are still unsupported. These tests are source-backed offline components, not an original-client counter comparison or account clear.
