# Journey ability and clock components

The helper has an offline ability executor connected to decoded native starting inputs. It does **not** enable Journey first clears. `fullCombatReady` remains false, and there is no result-submission method in these modules. The current investigation makes no battle entries and spends no account resources.

`journey_combat.from_native_inputs` joins the verified stat/pool derivation to owned skill tiers, native categories and returned NPC ability references. `journeys.scan` includes an `abilityComponentPreview` for retained input samples: initialization, supported or rejected active graphs, and opening-effect blockers. That preview executes zero abilities. Unknown skills, unavailable active tiers, incomplete enemy queries, unverified scaling and cooldown/flee/turn-overflow resume state are rejected.

## Implemented scope

| Component | Implemented behavior | Evidence and limits |
| --- | --- | --- |
| Ability selection | Baseline graph represented by−1 and explicit native tier-array indices; availability and cooldown checks; basic/special move signals | Native `AbilityDO.GetTier`/`GetLevelForTier` and `AbilityContext` constructor inspected. NPCs without a matching skill use the native context default0 when tiers exist, otherwise the baseline. A retained BB-8 NPC had an empty skill dictionary. References retain `requiredSkillTier`; display level is not the array index. Native move start and finish order comes from `PerformMove` and `AttackFinished`. Passive, reinforcement, ultimate-charge and speed-based cooldown activation are blocked. |
| Damage | Float32 source coefficient, critical scalar, mitigation, integer variance offset, permanent protection, shield penetration, HP loss, `NO_KILL`, health steal | Native damage module and `ApplyAttackDamage` instruction paths. Hit/critical/chance/resistance/variance decisions must be supplied explicitly from observations or tests. Bonus protection, reaction queues, encounter modifiers and damage-result contexts are not implemented. |
| Recovery | Maximum-health/protection percentage plus additive recovery; recovery immunity; native health-limit crossing | Native recovery and `ApplyHeal`/`UpdateHealth` paths. Permanent protection only. Full recovery/reaction event routing still needs comparison. |
| Persistent effects | Restricted immunity, paralysis, potency, taunt/counter/defense modifiers and HP limits; registered ApplyEffect triggers; independent instances; tag-linked cleanup; single-tag dispel | Native condition counts, full-turn latch and stable priorities. Strongest-per-line numeric reduction, snapshot contextual amounts and taunt's separate reducer. Instance/first-tag add and infliction signals; instance/final-tag remove and dispel signals. Resistible/multitag/cross-type dispel and full grouped lifecycles remain guarded. |
| Scripts | Combat handler registration uses typed condition states with counted events, tag/category checks, move targets and health crossings; queries/resolution consume the updated unit state | Native graph component tests include damage→health-floor→query→resolution, DOT ticks and daze cleanup. A resolution signal is offline. Legacy `journey_rules.py` remains a narrower diagnostic/test component; its coverage count is not full engine support. Death-reaction timing and complete grouped/leader dispatch remain guarded. |
| Opening uniques | Atomic preflight/application and idempotence | Whole native graphs for Mission Vao's first unique at raw tier3 and Zaalbar's first unique at raw tier4 have controlled offline tests. Unsupported companion uniques or missing tiers still block the opening set. This is not a live Journey first-clear path. |
| Per-unit blackboards | Missing query=zero; float32 increment/override, computed-delta addition, numeric queries and most-recent modifying effect | Zaalbar's whole first unique connects the incoming-hit counter to tagged defense replacement and full-turn expiration. Contextual blackboard arithmetic, comparisons/limits, squad blackboards and blackboard-condition callbacks remain guarded. |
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
| Tagged dispel module / native effect selection | `0x13DBC30`, `0x1AEA0F0` |
| Persistent removal and add notifications | `0x1AEE910`, `0x1AE9C32` |

The lazy catalogue contains6,922 abilities,65,131 effects,1,990 skills and2,933 unit reference/category records from the matching [public game-data tables](https://github.com/swgoh-utils/gamedata). Source hashes and exact version are stored inside `ability-catalogue.json.gz`; rebuild with `tools/build_journey_ability_catalogue.py`. Catalogue size is not supported encounter coverage.

Reproduce the isolated RNG comparison with `python tools/verify_journey_rng_native.py` on Windows with `pefile` installed. It checks the DLL hash before using fixed offsets, never opens the game process and is not loaded by the companion. The ordinary unit suite uses the published generic vectors and executes no native code.

`python tools/verify_journey_conditions_native.py` independently matched20,128 native threshold/chance-flag/count-increment cases, including signed overflow. It executes only verified leaf paths in a separate local process on dummy objects. This establishes those scalar branches; it does not establish full dispatch, tag ordering, native combat traces or completed Journeys. The default trigger and expiration priorities were both read as100000 from `GameConstants` (`0x5B4`/`0x5B0`).

`python tools/verify_journey_persistent_native.py` matched110,000 numeric-amount and coefficient/forced/taunt classification cases against the native routines on dummy objects. It relocates the classifier and original `Approximately` routine with isolated initialized metadata/epsilon fixtures; coefficients are zero or quantized to1e-4. It does not establish dictionary reduction, complete contextual calculation or full event behavior. Regressions separately cover strongest-effect fallback, buff/debuff groups, distinct lines, taunt/stealth and unmodified Mission/Zaalbar graphs. Accepted numeric query stats are potency, counter rating, taunt, offense-percent-additive and defense-percent-additive. The percentage modifiers feed active physical/special offense and armor/suppression aliases and native truncation, without applying initial roster percentages again. Core/mastery, maximum-pool changes and other modifier paths remain blocked.

Native metadata resolves `ability-stacking-line`, `unique-stacking-line` and the case-insensitive `distinct-stacking-line` GUID sentinel. A read-only original-client check found `UseUniqueAbilityStackingLine=false` (`GameConstants+0x25D9`) in this0.41.1 snapshot, so active and unique effects share the default line. This is a build/configuration-specific offline reference, not evidence for a future changed flag. Leader ability activation remains guarded. Distinct lines use independent local identities without consuming the battle decision stream.

The next engine work includes broader battle stat contributions, blackboards, dispels, remaining opening passives and the turn/death/encounter FSM, followed by complete native trace comparisons. Tier-specific forced moves, targeting, AI, supplied/loaned units, fleet mechanics and battle-record serialization also remain. The full goal and its remaining gates are tracked in [engine status](journey-engine-status.md). Account locks are separate from missing mechanics. First-clear guards remain until those paths are validated; no synthetic win substitutes for them.

The original client's existing definition objects confirmed Zaalbar's raw-tier4 defense effect as internal type4/stat54, context coefficient0.09 and parameter bit1. Its complete unique now preflights and executes offline. `CONTEXT_MAX_MULTIPLIER` (`0x13E2CC2`–`0x13E2E29`) scales the counter-derived contribution by the target's initial query for that stat; it is not an assumed flat `0.09*count`. The effect is replaced after each hit and expires after a completed owner turn. Tests cover changed damage on successive hits, initial-zero behavior, reset/expiry, initial percentage alias preservation, and rollback after a later failure. These are source-derived expectations, not an original-client combat trace comparison. Other Revan passives/scripts and the full encounter remain unimplemented.

Tagged dispel tests cover an integer quota, native per-instance/final-tag notifications, and reentrant reapplication. Native removal snapshots the last-tag count before callbacks; later reapplication does not cancel that original removal signal. Native blackboard limit defaults are ±float32 max, but limit operations and callbacks remain unsupported. No account battle entry, clear, quest credit or resource debit is claimed for these components.

Directed conditional queries now follow `SortAndFireConditions` (`0x1730598`–`0x17305BE`), `TriggerConditionMet` (`0x1AED510`) and `ApplyToValidTargets` (`0x13DE744`–`0x13DE7D6`). The event associate travels separately from the UI-selected target, through nested effect references. `CONDITIONAL_FILTER` intersects ordinary eligible targets with that associate; a null associate matches nothing. Acceptance is restricted to QueryCount effects. The unmodified `generic_query_whodunit_enemy` and Mission's pre-damage Zaalbar-heal handler pass source-derived offline cases for enemy, ally, null, dead and undeployed associates, including another living enemy that must not substitute for the associate. These query-specific cases alone do not validate a complete passive, native draw order, automatic encounters or any account quest progress.

The current implementation covers Mission's **entire raw-tier3 second-unique graph** in offline tests: initial40% offense for Mission/Zaalbar, independently stacking10% offense on incoming hits to Zaalbar, two completed owner-turn expiry, pre-damage10% Zaalbar recovery, and cleanup/reapply graphs under explicit native notifications. The damage test executes unmodified native basic-ability graphs; it does not assert native seeded draw order. Source-derived fixture cases also verify the marked-ally branches: offense and incoming-hit handler selection require a stored leader role and both markers, while the heal definition uses SELECT_ALL plus both markers. Their different target definitions are preserved. No TW markers are invented for ordinary Journey inputs, and mode/leader ability initialization remains guarded.

Protocol squad roles are now preserved from each battle cell. Native metadata maps leader/support to internal0/1 and protocol2/4; `EvaluatePotentialTarget` (`0x1C34D8D`, `0x1C34DA7`) compares the controller's stored role at`+0x148`. `python tools/verify_journey_target_roles_native.py` matches512 isolated native role-predicate cases without game-process access. This does not verify leader ability activation or the entire native target-pool routine.

`OFFENSE_PERCENT_ADDITIVE` maps protocol48 to internal53 and feeds physical/special percentage aliases. The cached pre-effect stat query is not compounded with its initial modifiers again. Native `GetCalculatedStatValue` (`0x103DD1E`–`0x103DD90`) clamps health/physical/special offense to1 and protection to0 before final rounding. Regressions cover positive and below-minimum offense, integer truncation, simultaneous modifiers and expiry. The expanded numeric/classification native verifier now matches110,000 cases, including offense coefficients; this establishes that leaf classification/arithmetic scope, not complete active-stat trace parity. The full encounter/quest-completion guards remain unchanged.
