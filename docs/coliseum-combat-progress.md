# Headless Coliseum combat progress

Status on 15 December 2026: proper combat is the central default (`properCombat: true`), and the first all-account batch has run. It submitted 18 earned-score results, including three locally executed victories, but all-account completion failed. Three later entry requests were rejected, three unsupported local continuations were closed by supported retreats, HandSolo stopped before entry, and Shahnit's saved session was inactive. Repairs described below are on disk; their live reconciliation and a successful retry remain unverified.

Smart and manual Dailies use proper combat for one battle only when the daily is outstanding; the later selected Coliseum stage can continue the same Smart run up to fifteen total free attempts. The first individual live battle verified Brill's saved 2,576-point score. That result and the failed batch are separate observations.

## First proper live result

Brill Adrien played Terentatek Tier 1 to a genuine defeat with partial earned points. This was executed combat and a native result submission, not the earlier input-capture retreat or minimal one-point entry.

| Observed result | Value |
| --- | ---: |
| Earned score / saved leaderboard score | `2576` / `2576` |
| Leaderboard rank | `174` |
| Completed turns / ability executions | `12` / `26` |
| Full account snapshots | `2` |
| Local updates / snapshot fallbacks | `3` / `0` |
| `BattleStart` / `BattleFinish` calls | `1` / `1` |
| Crystals spent | `0` |

Both `savedAccountConfirmed` and `scoreEntryVerified` were true. The account-scoped evidence is retained in chat output `coliseum-proper-live-129887768.json`. This establishes one accepted played result and its final reconciliation; it does not establish every account, later tier or remaining attempt.

## First all-account batch

The retained safe report `coliseum-proper-live-all.json` and operation log `coliseum-all-live-safe-operations.json` establish the following batch totals:

| Observed activity | Count |
| --- | ---: |
| Signed-in accounts / full account snapshots | `7` / `14` |
| Account snapshots per signed-in account / snapshot fallbacks | `2` / `0` |
| Accepted earned-score results / locally executed victories | `18` / `3` |
| Supported retreats, with partial score not submitted | `3` |
| Rejected `BattleStart` requests | `3` |
| Total `BattleStart` requests / accepted `BattleFinish` requests | `24` / `21` |
| Crystals spent | `0` |

Brill submitted three defeats with best earned score 3,027; C3pee0 submitted three with best 981; Sebulbah submitted nine with best 1,534. Each then encountered native queued State 36 and completed a supported retreat. Their retreat-only partial points are excluded from submitted earned-score totals. The old final-cap comparison omitted that last consumed entry and left the earlier accepted results uncertain in the journal.

Doughpot Slimo, HandoCumriseian and Wonky Greaseburger each executed and submitted a 14,000-point Tier 1 victory, then received server code 9 when the next request incorrectly selected Tier 1 again. Native RPC acceptance establishes that those results were submitted; authoritative saved tier advancement still requires the corrected status lookup and fresh reconciliation. The old error report also replaced those accepted rows with the later entry failure; report preservation is now covered by regression tests.

HandSolo was blocked before entry because the selected settings projection did not yet include the active Overcharge setting. Shahnit performed no account snapshots or battles because his saved session was inactive. No successful all-account completion or live fifteen-attempt run is established by this batch.

The source fixes now preserve the native zero-based `CurrentTier`, select displayed/request tier `index + 1`, and look up boss status using the full native key such as `ERA:COLISEUM:NORMAL_DIFF:TERENTATEK`. The former bare-node lookup silently missed real records: the read-only diagnostic at 21:58 UTC found Brill's actual current record with native index 0 and best score 3,027. Status now exposes explicit record presence; a missing record cannot prove a saved zero score. The guarded history route requires matching source-owned accepted-result evidence and two unchanged fresh snapshots before settling a known closed batch. Live history repair has not yet been demonstrated.

State 36 execution, consumed-retreat accounting, accepted-prefix preservation and private per-entry input archives now have focused regression coverage. A complete live retry after these repairs remains outstanding. Unknown journal shapes, uncertain transport outcomes and unsupported combat branches continue to block another entry.

## Completed offline encounters

The completed fixtures construct five player actors plus two Dryax enemies or one Terentatek enemy, run opening uniques and battle/encounter conditions, execute the native turn pipeline, and reach terminal State 42 after completing death callbacks. Scores come from executed effects and squad blackboards. The fixtures do not assign damage results, victory, defeat or a desired score.

| Synthetic held party inputs | Executed outcome | Earned score | Completed turns | Ability executions |
| --- | --- | ---: | ---: | ---: |
| Owned Moroff Era 100; four loans Era 100 | Victory | 21,000 | 3 | 19 |
| Owned Moroff Era 12; four loans Era 18 | Defeat | 5,003 | 24 | 45 |

These are counterfactual offline encounters against the captured Tier 1 Dryax inputs. No account battle or result submission occurs in these tests. A full loss with partial earned points is a supported result; the driver does not replace it with a win or the attempt cap.

The completed Terentatek Tier 1 counterfactual fixtures also pass full native result construction and final capture:

| Executed outcome | Earned score | Completed turns | Ability executions | Frames |
| --- | ---: | ---: | ---: | ---: |
| Victory | 14,000 | 1 | 15 | 53 |
| Defeat | 3,286 | 14 | 29 | 118 |

These offline results are separate from the individual live result and the first all-account batch. They do not prove saved tier progression or successful recovery of that batch.

## Observed settings

The coherent schema7 settings diagnostic at `2026-12-15T21:54:33Z` resolved all 58 selected combat fields from one metadata projection plus held account overrides. It used two full account snapshots, zero battles and no crystal spending. The current fixture records observed provenance rather than the earlier offline assumptions.

| Required native setting | Observed resolved value |
| --- | ---: |
| `DecimalScale` / `StatDecimalScale` | `4` / `8` |
| `UseUniqueAbilityStackingLine` | `false` |
| `OpponentPveAbilityAINodeChance` / `OpponentColiseumAbilityAINodeChance` | `70` / `100` |
| `ConditionPriorityDefaultExpirationValue` / `ConditionPriorityDefaultTriggerValue` | `100000` / `100000` |
| `EraOverchargeEnabled` | `true` |

These are resolved live values, not constructor defaults: the two native decimal exponents default to zero. Preflight and runtime guards reject incompatible values before playing combat. Older selected caches are refetched once. All settings families share the same retained metadata/segment and post-lookup account state. Source provenance is retained in `tests/fixtures/coliseum-current-combat-settings.json`; the schema7 diagnostic SHA-256 is `cb147f30f758d0a3b08ffc6310e1d8a9ced21a2f9d2882971c0bf0e8e1fe8ed9`.

## Admitted scope

The proper-combat party is owned Moroff in the leader slot plus loaned Pao, Saw Gerrera, K-2SO and Baze Malbus. Moroff has no active leader ability in this path. Owned Era progression, the actual shared loan level, native skill tiers, fresh pools and returned NPC replacement stats are resolved separately.

The qualification is limited to `ERA11_ROGUEONE`, this party, exact captured enemy definitions and the current audited metadata/segments:

- Dryax mission inputs `DIFF01`–`DIFF04`: 29 ability definitions at all ranks and 630 recursive effects. Complete offline encounters demonstrate Tier 1 with the two captured Dryax variants.
- Terentatek mission inputs `DIFF01`–`DIFF12`: a 33-ability, 702-effect proof superset, including the four Terentatek Coliseum abilities and the shared boss graph. The captured Tier 1 enemy is the single `PVE_TERENTATEK:COLISEUM_NORMAL`, giving six actors with this party.

`qualified_missions(node)` exposes the exact static source rows. Mission/data qualification does not assert that every higher-tier encounter or branch can execute. Returned enemy membership and active ability IDs must independently match the supported constructor and graph scope. Unsupported variants, inheritance, unqualified Overcharge metadata, resumed state, extra actors, active leaders and other unimplemented continuations retain their guards.

Planning, construction, final capture and result validation use `playable_missions(node)`, which further limits Terentatek to `DIFF01`–`DIFF11`. The public `DIFF12` encounter advertises `PVE_TERENTATEK:COLISEUM_ENDLESS`, which has no constructor admission. Its static mission data remains qualified, but proper planning rejects it before an entry request; the ordinary captured Terentatek cannot stand in for that enemy.

Current Terentatek data adds the gameplay tag `featcounter_bleed_debuff` to `generic_bleed_part1of3_single_physical_unresistable_CE`. This is executed through an exact metadata/segment/boss-bound effect overlay on a copied catalogue. It is not waived as cosmetic drift, and it does not change the global compiled catalogue or other modes. Environment qualification and the runtime receive the same overlaid data. The only cosmetic exception remains the two exact display keys on the disabled Moroff special.

Actual targeting inputs must also qualify. Both the configured player weight set and the returned enemy squad's weight-set ID are bound to the audited `default_pve` payload. The captured enemy uses weighted switch tactic `4` with `default_pve`. Different or unknown enemy weights cannot borrow the player's weights. The external preferred rule `target_lowest_tank_enemy`, inline effect criteria and all 62 named stat-query mappings are checked against their current native sources.

The native normal-headless constructor wraps the real prefab FSM while replacing visual components. The helper executes the audited renderer-free transitions and functional death callbacks locally. Unity does not guarantee update order between those FSM instances. Simultaneous finish callbacks are admitted only when executed candidate schedules agree on gameplay, score, RNG, final record index and record content. A selected legal schedule keeps its actual record order and indices; outgoing records are not canonicalized. Independent wait frames without a finish callback use the same source-ported per-actor wait transition without copying unrelated gameplay.

## Completed execution and result components

- `coliseum_combat_runtime` connects the constructor, opening order, normal turn clock, actual NPC decision tree, selected enemy/ally targets, assists, counters, damage, limits, recovery and terminal encounter evaluation. Unsupported work stops with a concrete blocker.
- `coliseum_settings`, `coliseum_configuration`, `coliseum_data_qualification` and `coliseum_combat_environment` bind current metadata plus held account overrides, mission settings, Era state, source-damage tables, targeting and query data before entry. Native health, protection, inventory stats and Era levels are not substituted with ordinary roster estimates.
- `coliseum_live_clock` provides a real monotonic clock anchored to the accepted entry's synchronized server seconds. Runtime samples drive death waits, record timestamps, duration and event-window checks. The fixed `1/60` second clock remains explicitly offline; marker strings alone cannot authorize a live finish.
- `coliseum_records` captures enabled native records at their actual callbacks and advances the shared native index even for suppressed record types. `coliseum_combat_capture` retains executed statistics and final state.
- `coliseum_finish` runs terminal cleanup, native outcome routing and encounter recovery, then prepares the result from bound state, criteria, records and earned score field `12`. Its mutation seal covers gameplay, selected targets, actions, RNG and exact records while excluding immutable diagnostic trace. A payload still requires a matching quarantined entry and the actual executed clock before submission is allowed.
- `coliseum_combat_driver` orchestrates the default proper-combat route using available native free attempts, held account updates and final reconciliation. It journals an entry before mutation, retains acknowledged attempts until confirmation, and stops on uncertain replies without retrying a potentially accepted finish. A pending attempt from another job or event blocks new entry for that account. It does not buy attempts.

The driver can continue a daily-stage call requesting one battle into a later call requesting fifteen within the identical live Smart snapshot owner, revision and job. Fifteen is the total entered-battle ceiling for that run, not fifteen additional battles after the daily entry. Each entry still respects the current mission's native free cap, known usage, cooldown and event window; upgrades and previously reported receipts are not counted twice. Continuation cannot transfer to another job or use a changed held account/event state. Accepted siblings remain durably acknowledged until the shared final account snapshot verifies them.

Smart's daily stage and manual Dailies now call the same central one-battle route only if the Coliseum daily remains outstanding. Other selected dailies finish before the optional remaining-attempt stage. The dedicated Coliseum control and Smart labels describe supported free battles and owned-material upgrades; unsupported bosses or rosters report their reason rather than silently falling back to minimal scoring. Explicit legacy minimal-entry requests remain separate from the default.

The production UI build passed, and the rollout suite passed with one skip (433 tests reported). The first individual live result establishes server acceptance, saved-account reconciliation and a positive leaderboard entry for its observed encounter. The subsequent batch establishes executed combat across six accounts, multi-attempt continuation on three, and two snapshots per signed-in account, together with the failures above; it does not establish successful completion or repaired journals.

## Two account snapshots: tests versus live evidence

`test_coliseum_proper_snapshot_integration.py` exercises the real Smart snapshot owner with mocked combat and transport replies. Its multi-attempt route asserts this dispatch sequence:

`GetInitialData → BattleStart → BattleFinish → BattleStart → BattleFinish → GetInitialData`

It checks two full account snapshots, four local action updates, zero snapshot fallbacks and one final reconciliation. Lost replies and final-state mismatches remain quarantined after the existing final snapshot. These tests establish request accounting and orchestration, not live combat success. The separate runtime/finish tests execute actual local combat graphs and result construction without sending them.

The same-Smart continuation test in `test_coliseum_combat_driver.py` runs the one-battle daily call followed by the fifteen-battle score call with real local receipt adapters and mocked combat/finish. It asserts exactly `GetInitialData → (BattleStart → BattleFinish) × 15 → GetInitialData`, one upgrade pass, thirty local action updates, zero fallbacks and final verification of all acknowledged tokens. It does not establish live played-battle success.

The first proper live battle used two full snapshots, three local updates and zero fallbacks, with saved-account and score-entry confirmation. The first all-account batch used exactly fourteen full snapshots across seven signed-in accounts, two each, with zero fallbacks; Shahnit's inactive session caused no account read. The read-only settings and input-capture diagnostics also used two snapshots. No live fifteen-attempt completion has been established. Smart Complete's existing final account snapshot supplies confirmation without per-attempt account refreshes.

## Existing live input evidence

The active schedule moved from Dryax to Terentatek at `2026-12-15T18:55Z`. On 15 December, the current Terentatek Tier 1 diagnostic on Brill Adrien entered once, captured the native inputs, submitted a supported retreat and verified usage `0 → 1`. It used two full snapshots, two local updates, zero fallbacks and zero crystals. This was an input capture and retreat, not a played score or victory.

The private Terentatek capture digest is `4c3aa0c91270bbb50f0e2b8460dbcd17bc5d13a3c304dd7312dc63b2e1b3e372`. The account packet stays outside the served application. `tests/fixtures/coliseum-terentatek-tier1.json` retains sanitized enemy-only inputs: the single native definition, its exact prefab `unit.char_terentatek_col_pre`, five ability references, supplied replacement stats and native Era level 10. No player identity, login data or raw account packet is included. Terentatek Tier 1's source score cap is 14,000 points per attempt. Brill's later individual battle verified 2,576 points. Three 14,000-point victories were subsequently executed and submitted in the all-account batch, while corrected authoritative tier verification remains outstanding.

Earlier on 15 December, a Brill Adrien free-entry diagnostic captured Dryax Tier 1, retreated, and verified usage `2 → 3` in the second snapshot. At that observation twelve of fifteen free attempts remained. This is historical evidence from the prior boss window, not the current attempt balance.

Private capture digest: `53d08a00e2c35e53f4e87f3336320cc3640e90c99bab618a02d6f581c199acde`. The capture is outside the served application in the companion data directory. The sanitized enemy fixture is `tests/fixtures/coliseum-dryax-tier1.json`.

The returned enemies were `PVE_DRYAX:COLISEUM_A_NORMAL_T1_T4` and `PVE_DRYAX:COLISEUM_B_NORMAL_T1_T4`. Both contain the normal Dryax abilities, `uniqueability_coliseumboss01` and `uniqueability_coliseumboss_heroability01_era10_t1tot4`, explicit replacement stats and native Era level 10. Tier 1 caps an attempt at 21,000 points. The ordinary mission duration is zero, but native `OnEncounterStart` can start a countdown near the boss schedule's **ReviewTime**. The current runner admits only the source-qualified branch where that timer has not started and still checks the actual event cutoff during execution.

## Source provenance

The native source is installed build `0.41.1`, GameAssembly SHA-256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`, with metadata SHA-256 `9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb`. The compiled catalogue remains `0.41.1:e3_sd4ruRxmH3SwIiNsItA`; narrow data comparison binds current public metadata `0.41.1:u2jN6QwBRbOQ6pG9gTnhpg` and its audited segments. There is no global version alias.

Opening order is sourced from player uniques at `19AEAE0`, opponent uniques at `19B2E40` and StartEncounter at `19B0080`. Coliseum points use `1855180` and `1855570`; source damage uses `13DAB60`. Native GameData fields `19` and `35` supply weight sets and preferred targeting criteria. The 62 query mappings are independently checked against the current native/protocol enum constants. Source hashes and exact row checks are retained in `helper/coliseum-combat-qualification.json.gz` and the narrow `helper/coliseum-terentatek-qualification.json.gz` extension. Both bind the audited segments `gvS4reOhRP-BYwt2wV0Izg` and `ZFUcTlojRiCT6tJj6d2c8w`; the observed live segment is the latter.

The sealed identity-domain optimization preserves executed gameplay, records and RNG; its counterfactual weak benchmark improved from 22.32 to 13.01 seconds. The next evidence to append is live verification of the corrected boss records, guarded history repairs and remaining-attempt retry. The central default and daily routing are enabled. The first batch's accepted results and two-snapshot counts are recorded above, alongside its unresolved failures; no successful all-account run or live fifteen-attempt completion is claimed.
