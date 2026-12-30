# Headless Coliseum combat progress

Status on 15 December 2026: proper combat is the central default (`properCombat: true`). All eight saved accounts have now completed their current supported free attempts: seven in the earlier group audit, then Shahnit in a separate selected-account run after relinking. Every normal run used exactly two full account snapshots per signed-in account with zero fallbacks. Shahnit's follow-up submitted seven verified results, including two victories, and confirmed a current best of 30,431. The callback fix, native defeat override and adaptive earned-resource upgrades are integrated on main with 530 checks passing.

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

The preserved safe report `coliseum-first-all-account-batch.json` and operation log `coliseum-all-live-safe-operations.json` establish the following batch totals:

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

Doughpot Slimo, HandoCumriseian and Wonky Greaseburger each executed and submitted a 14,000-point Tier 1 victory, then received server code 9 when the next request incorrectly selected Tier 1 again. The later corrected read-only lookup confirmed all three saved accounts at Tier 2, native index 1. The old error report also replaced those accepted rows with the later entry failure; report preservation is now covered by regression tests.

HandSolo was blocked before entry because the selected settings projection did not yet include the active Overcharge setting. Shahnit performed no account snapshots or battles because his saved session was inactive. No successful all-account completion or live fifteen-attempt run is established by this batch.

The source fixes now preserve the native zero-based `CurrentTier`, select displayed/request tier `index + 1`, and look up boss status using the full native key such as `ERA:COLISEUM:NORMAL_DIFF:TERENTATEK`. The former bare-node lookup silently missed real records: the read-only diagnostic at 21:58 UTC found Brill's actual current record with native index 0 and best score 3,027. Status now exposes explicit record presence; a missing record cannot prove a saved zero score. The guarded history route requires matching source-owned accepted-result evidence and two unchanged fresh snapshots before settling a known closed batch.

State 36 execution, consumed-retreat accounting, accepted-prefix preservation and private per-entry input archives now have focused regression coverage. The subsequent retry is recorded below. Unknown journal shapes, uncertain transport outcomes and unsupported combat branches continue to block another entry.

## Verified read-only history reconciliation

The completed `coliseum-history-reconciled.json` artifact contains six successful account results with no errors. Each action used exactly two full account snapshots, zero local action updates, zero fallbacks, zero battle requests and zero crystal spending: twelve full reads in total. It did not replay a battle or submit another result.

| Account | Explicit native boss state | Accepted results recovered | Retreats confirmed |
| --- | --- | ---: | ---: |
| Doughpot Slimo | Tier 2 / index 1 | Already settled | `0` |
| HandoCumriseian | Tier 2 / index 1 | Already settled | `0` |
| Wonky Greaseburger | Tier 2 / index 1 | Already settled | `0` |
| Brill Adrien | Tier 1 / index 0; used 6; best 3,027 | `3` | `1` |
| C3pee0 | Tier 1 / index 0; used 4; best 981 | `3` | `1` |
| Sebulbah | Tier 1 / index 0; used 10; best 1,534 | `9` | `1` |

All six matched the explicit compound boss-status record. The three Tier 2 accounts had no pending journal entries; their current tier has a ten-attempt cap and no active usage counter (`counterKnown: false`, rendered usage zero). This verifies saved tier advancement without claiming an explicit zero-use receipt. The three Tier 1 accounts completed `accepted-prefix-and-retreat` proof, set `savedAccountConfirmed: true`, and settled fifteen accepted score results plus three already accepted retreats. Unsubmitted retreat points remained excluded.

This live check verifies the guarded history repair and corrected native status lookup. It does not prove that the next Tier 2 encounter executes, that all remaining attempts complete, or that HandSolo and Shahnit's separate blockers are resolved.

## Second all-account batch

The completed `coliseum-second-all-account-batch.json` report independently records 45 `BattleStart` requests, 45 `BattleFinish` requests, fourteen full account snapshots and no log gaps. Its battle rows contain 43 accepted earned-score results (five victories and 38 defeats) plus two supported retreats. Every entered row has `savedAccountConfirmed: true`; no close remained uncertain. All seven signed-in accounts used exactly two full snapshots and zero fallbacks. Crystals spent: zero.

| Account | Scored results / retreats | Saved result and terminal status |
| --- | ---: | --- |
| Brill Adrien | `9` / `0` | Finished Tier 1 free attempts; best remained 3,027 |
| C3pee0 | `11` / `0` | Finished Tier 1 free attempts; best improved to 1,192 |
| Doughpot Slimo | `6` / `0` | Tier 2 victory at 27,000; five Tier 3 defeats; best 37,103; finished |
| HandoCumriseian | `4` / `1` | Tier 2 victory at 27,000; three Tier 3 defeats; best 24,467; record-order stop |
| HandSolo | `7` / `0` | Tier 1 and Tier 2 victories at 14,000 and 27,000; five Tier 3 defeats; best 29,531; finished |
| Sebulbah | `5` / `0` | Finished Tier 1 free attempts; best remained 1,534 |
| Shahnit Sleemo | `0` / `0` | Inactive saved session; zero account snapshots |
| Wonky Greaseburger | `1` / `1` | Tier 2 victory at 27,000; Tier 3 record-order stop; no submitted Tier 3 score |

This verifies five completed account runs and real Tier 2 victories, including HandSolo after the Overcharge projection repair. Hando and Wonky's accepted prefixes and final retreats were confirmed by the existing second snapshot, so these stops did not create another journal quarantine. Their retreat-only partial scores, 22,548 and 36,902, were not submitted. Wonky's new-tier displayed score of zero does not erase his verified Tier 2 victory; the current-tier score reset on advancement.

The two Tier 3 stops came from identical completed gameplay and RNG with different counts of suppressed native condition-log calls. The repaired comparison now validates every candidate's actual recorder, requires the exact native recorder and fresh domain without record listeners, and compares complete gameplay and RNG independently of record output. It retains the first executed legal schedule's exact records, timestamps and shared index. The global final-state and prepared-finish seals remain unchanged. Both private archived encounters now complete offline and prepare native results; that is offline repair evidence, not a submitted replay of those consumed retreats. Source details and sanitized regressions are in `docs/coliseum-callback-record-confluence.md` and `test_coliseum_death_confluence.py`.

Main also contains the source-executed native battle-resolution leaf. An admitted defeat effect must execute its actual common qualification and chance processing, bind the exact effect and immutable execution record, and reach a later real terminal evaluation before finish preparation. This supports the proved defeat path; it does not admit the Terentatek ENDLESS constructor or assign an outcome from an automation policy.

Owned Era upgrades now recheck the locally applied currency/material fingerprint after accepted battle receipts, then rebuild the next plan when an affordable upgrade changes the owned unit. Unchanged resources do not repeat the upgrade check; newly earned resources can fund another upgrade within the same run. The final earned-resource checkpoint also runs before the shared final account snapshot when the requested entry ceiling is reached. Existing receipt, account-owner, journal and two-snapshot requirements still apply; no additional account refresh or paid attempt is introduced.

The integrated release at `c1053e6` passed 530 combined checks. Its idle feature reload succeeded with zero account downloads and the existing helper process retained. The third all-account Smart Coliseum run started at 22:42 UTC with those fixes; its completed results follow.

## Third all-account batch: remaining attempts completed

The terminal third-run artifact reports fourteen full account snapshots, five `BattleStart` requests, five `BattleFinish` requests and no log gaps. All seven signed-in accounts finished with `availability: exhausted`; the five with no remaining attempts entered no new battle. Hando and Wonky completed their remaining Tier 3 entries. Every new result has both saved-account and score-entry confirmation. All seven accounts used two full snapshots, zero fallbacks and zero crystals. No retreat, rejected entry or combat guard occurred in this run. Shahnit failed the saved-session check before any account read or battle.

| Account | New completed Tier 3 scores | Confirmed current best |
| --- | --- | ---: |
| HandoCumriseian | `21,145` defeat | `24,467` |
| Wonky Greaseburger | `16,992`, `34,230`, `18,020`, `31,394` defeats | `34,230` |

The other five signed-in accounts—Brill Adrien, C3pee0, Doughpot Slimo, HandSolo and Sebulbah—confirmed exhausted free attempts and entered zero additional battles. At this observation the first three batches had completed seven accounts; Shahnit's separate later follow-up is recorded below.

The ordered Wonky report also verifies adaptive owned upgrades in one live two-snapshot scope: Moroff upgraded from Era 15 to 19, two accepted battles ran, Moroff upgraded again from 19 to 21, then the final two battles ran. Hando upgraded Moroff from Era 15 to 21 before his last entry. Both reports reconcile their costs and final account state. Wonky's submitted total for these four battles was 100,636 points; 34,230 is his saved current best, not that sum.

The preserved terminal artifact is `coliseum-third-all-account-batch.json`. The fixed callback path completed new live battles; the earlier consumed retreats were neither replayed nor resubmitted. These results do not extend admission to ENDLESS, another boss, another party or an expired session.

## Selected Shahnit follow-up after relinking

After the user relinked Shahnit, the selected-account Smart Coliseum run completed successfully. The terminal `coliseum-proper-live-227215368.json` report contains exactly one account row, Shahnit Sleemo, and was independently verified at `2026-12-15T23:04:03Z`. It records seven `BattleStart` and seven `BattleFinish` requests, two full account snapshots, fifteen local updates, zero fallbacks, zero log gaps and zero crystals. All seven played rows are verified; the account report confirms both saved state and score entry, with `availability: exhausted`. No other account was run and no upgrade was performed.

| Tier | Executed results |
| --- | --- |
| 1 | Victory: `14,000` |
| 2 | Victory: `27,000` |
| 3 | Defeats: `27,555`, `30,431`, `26,342`, `28,872`, `27,738` |

Shahnit's confirmed Tier 3 best is 30,431 at rank 249; the seven submitted scores sum to 181,938. His free attempts are exhausted. The final audit, `coliseum-final-verification.json`, now records eight completed accounts and zero blocked accounts, retaining each account's score-proof report and verification time. It preserves the historical third-group counts of fourteen snapshots and five battles, and separately attributes Shahnit's later two snapshots and seven battles. This establishes completion across the earlier seven-account audit and selected follow-up, not a new eight-account group run or verification of unrelated Smart Complete activities.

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

These offline results are separate from the individual live result, the first all-account batch and its later read-only history reconciliation. They do not establish successful remaining-attempt completion.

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

The native normal-headless constructor wraps the real prefab FSM while replacing visual components. The helper executes the audited renderer-free transitions and functional death callbacks locally. Unity does not guarantee update order between those FSM instances. Simultaneous finish callbacks are admitted only when executed candidate schedules agree on all gameplay, score and RNG. Each exact native recorder must independently validate; its actual configuration and clock still agree, while output records and suppressed-call indices may legitimately vary in the fresh domain without listeners. A selected legal schedule keeps its complete actual record order and indices, and the unchanged final seal binds them. Independent wait frames without a finish callback use the same source-ported per-actor wait transition without copying unrelated gameplay.

## Completed execution and result components

- `coliseum_combat_runtime` connects the constructor, opening order, normal turn clock, actual NPC decision tree, selected enemy/ally targets, assists, counters, damage, limits, recovery and terminal encounter evaluation. Unsupported work stops with a concrete blocker.
- `coliseum_settings`, `coliseum_configuration`, `coliseum_data_qualification` and `coliseum_combat_environment` bind current metadata plus held account overrides, mission settings, Era state, source-damage tables, targeting and query data before entry. Native health, protection, inventory stats and Era levels are not substituted with ordinary roster estimates.
- `coliseum_live_clock` provides a real monotonic clock anchored to the accepted entry's synchronized server seconds. Runtime samples drive death waits, record timestamps, duration and event-window checks. The fixed `1/60` second clock remains explicitly offline; marker strings alone cannot authorize a live finish.
- `coliseum_records` captures enabled native records at their actual callbacks and advances the shared native index even for suppressed record types. `coliseum_combat_capture` retains executed statistics and final state.
- `coliseum_finish` runs terminal cleanup, native outcome routing and encounter recovery, then prepares the result from bound state, criteria, records and earned score field `12`. Its mutation seal covers gameplay, selected targets, actions, RNG and exact records while excluding immutable diagnostic trace. A payload still requires a matching quarantined entry and the actual executed clock before submission is allowed.
- `coliseum_combat_driver` orchestrates the default proper-combat route using available native free attempts, held account updates and final reconciliation. It journals an entry before mutation, retains acknowledged attempts until confirmation, and stops on uncertain replies without retrying a potentially accepted finish. A pending attempt from another job or event blocks new entry for that account. It does not buy attempts.

The driver can continue a daily-stage call requesting one battle into a later call requesting fifteen within the identical live Smart snapshot owner, revision and job. Fifteen is the total entered-battle ceiling for that run, not fifteen additional battles after the daily entry. Each entry still respects the current mission's native free cap, known usage, cooldown and event window; upgrades and previously reported receipts are not counted twice. Continuation cannot transfer to another job or use a changed held account/event state. Accepted siblings remain durably acknowledged until the shared final account snapshot verifies them.

Smart's daily stage and manual Dailies now call the same central one-battle route only if the Coliseum daily remains outstanding. Other selected dailies finish before the optional remaining-attempt stage. The dedicated Coliseum control and Smart labels describe supported free battles and owned-material upgrades; unsupported bosses or rosters report their reason rather than silently falling back to minimal scoring. Explicit legacy minimal-entry requests remain separate from the default.

The production UI build passed, and the original rollout suite passed with one skip (433 tests reported). The first individual result, failed first batch, guarded history reconciliation, completed second and third batches, and selected Shahnit follow-up establish their separate live evidence above. The current integrated callback, resolution and adaptive-upgrade release passed 530 combined checks. All eight saved accounts now have independently verified completion of their current supported free attempts.

## Two account snapshots: tests versus live evidence

`test_coliseum_proper_snapshot_integration.py` exercises the real Smart snapshot owner with mocked combat and transport replies. Its multi-attempt route asserts this dispatch sequence:

`GetInitialData → BattleStart → BattleFinish → BattleStart → BattleFinish → GetInitialData`

It checks two full account snapshots, four local action updates, zero snapshot fallbacks and one final reconciliation. Lost replies and final-state mismatches remain quarantined after the existing final snapshot. These tests establish request accounting and orchestration, not live combat success. The separate runtime/finish tests execute actual local combat graphs and result construction without sending them.

The same-Smart continuation test in `test_coliseum_combat_driver.py` runs the one-battle daily call followed by the fifteen-battle score call with real local receipt adapters and mocked combat/finish. It asserts exactly `GetInitialData → (BattleStart → BattleFinish) × 15 → GetInitialData`, one upgrade pass, thirty local action updates, zero fallbacks and final verification of all acknowledged tokens. It does not establish live played-battle success.

The first proper live battle used two full snapshots, three local updates and zero fallbacks, with saved-account and score-entry confirmation. Each of the first, second and third all-account batches used exactly fourteen full snapshots across seven signed-in accounts, two each, with zero fallbacks; Shahnit's then-inactive session caused no account read. The second batch closed all 45 entries or retreats within its fourteen reads; the third closed five entries within its own fourteen. Shahnit's later selected-account follow-up separately closed seven entries within two full snapshots, with zero fallbacks. The intervening history reconciliation used twelve additional full snapshots across its six independent read-only actions, two each, with zero battle requests or fallbacks. Those repair reads are separate from the normal batches. The read-only settings and input-capture diagnostics also used two snapshots. All eight accounts exhausted their current supported native free caps across these runs; no single live fifteen-entry run is established here. Smart Complete's existing final account snapshot supplies confirmation without per-attempt account refreshes.

## Existing live input evidence

The active schedule moved from Dryax to Terentatek at `2026-12-15T18:55Z`. On 15 December, the current Terentatek Tier 1 diagnostic on Brill Adrien entered once, captured the native inputs, submitted a supported retreat and verified usage `0 → 1`. It used two full snapshots, two local updates, zero fallbacks and zero crystals. This was an input capture and retreat, not a played score or victory.

The private Terentatek capture digest is `4c3aa0c91270bbb50f0e2b8460dbcd17bc5d13a3c304dd7312dc63b2e1b3e372`. The account packet stays outside the served application. `tests/fixtures/coliseum-terentatek-tier1.json` retains sanitized enemy-only inputs: the single native definition, its exact prefab `unit.char_terentatek_col_pre`, five ability references, supplied replacement stats and native Era level 10. No player identity, login data or raw account packet is included. Terentatek Tier 1's source score cap is 14,000 points per attempt. Brill's later individual battle verified 2,576 points. Three 14,000-point victories were subsequently executed and submitted in the all-account batch; the later read-only lookup confirmed those accounts' saved Tier 2 progression.

Earlier on 15 December, a Brill Adrien free-entry diagnostic captured Dryax Tier 1, retreated, and verified usage `2 → 3` in the second snapshot. At that observation twelve of fifteen free attempts remained. This is historical evidence from the prior boss window, not the current attempt balance.

Private capture digest: `53d08a00e2c35e53f4e87f3336320cc3640e90c99bab618a02d6f581c199acde`. The capture is outside the served application in the companion data directory. The sanitized enemy fixture is `tests/fixtures/coliseum-dryax-tier1.json`.

The returned enemies were `PVE_DRYAX:COLISEUM_A_NORMAL_T1_T4` and `PVE_DRYAX:COLISEUM_B_NORMAL_T1_T4`. Both contain the normal Dryax abilities, `uniqueability_coliseumboss01` and `uniqueability_coliseumboss_heroability01_era10_t1tot4`, explicit replacement stats and native Era level 10. Tier 1 caps an attempt at 21,000 points. The ordinary mission duration is zero, but native `OnEncounterStart` can start a countdown near the boss schedule's **ReviewTime**. The current runner admits only the source-qualified branch where that timer has not started and still checks the actual event cutoff during execution.

## Source provenance

The native source is installed build `0.41.1`, GameAssembly SHA-256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`, with metadata SHA-256 `9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb`. The compiled catalogue remains `0.41.1:e3_sd4ruRxmH3SwIiNsItA`; narrow data comparison binds current public metadata `0.41.1:u2jN6QwBRbOQ6pG9gTnhpg` and its audited segments. There is no global version alias.

Opening order is sourced from player uniques at `19AEAE0`, opponent uniques at `19B2E40` and StartEncounter at `19B0080`. Coliseum points use `1855180` and `1855570`; source damage uses `13DAB60`. Native GameData fields `19` and `35` supply weight sets and preferred targeting criteria. The 62 query mappings are independently checked against the current native/protocol enum constants. Source hashes and exact row checks are retained in `helper/coliseum-combat-qualification.json.gz` and the narrow `helper/coliseum-terentatek-qualification.json.gz` extension. Both bind the audited segments `gvS4reOhRP-BYwt2wV0Izg` and `ZFUcTlojRiCT6tJj6d2c8w`; the observed live segment is the latter.

The sealed identity-domain optimization preserves executed gameplay, records and RNG; its counterfactual weak benchmark improved from 22.32 to 13.01 seconds. The central default and daily routing are enabled. All eight saved accounts have now completed their current supported free attempts with two full snapshots per normal run, including Shahnit's separately verified follow-up after relinking. ENDLESS and other unqualified encounters remain outside admission. No new eight-account group run or single live fifteen-entry completion is claimed.
# Public-source continuity for metadata N32WzQ2rR-SxG6R2F-5lrA

The current 0.41.1 revision is independently compared with the prior qualified
HdwLXnhHTQe6QiaNjrzxkA source, on segment TqF5zd6mRBOD1rFvJr17ZQ. The source
builder checks all 16 shared combat tables, each boss's required effect rows,
14 complete owned/loaned unit definitions, 129 equipped-gear definitions and
the full supported native missions (Dryax 4, Terentatek 11, Pirate AT-ST 11).
All consumed inputs match. Changes in unrelated material/salvage definitions,
an unrelated datacron effect, additional PvE units and unsupported preview
lists do not enter this proof. Required rows, exact metadata/segment, typed
live settings, prior source proof hashes and tier limits remain mandatory.

The generated `helper/coliseum-current-source-continuity.json.gz` retains the
new source digests and comparison coverage. Older qualifications remain
separate. `tools/build_coliseum_source_continuity.py` reproduces the comparison
from the four retained current public GameData replies and prior cache files.
