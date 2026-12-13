# Smart Complete account reads

The task registry and Smart Complete share a nested planning boundary. During
planning, `Session.account()` returns compact native state. The outer task builds
the full roster, quest and farming previews once, through the existing revision
cache. Standalone registry actions use the same boundary.

Account reads remain scoped to the current operation and are invalidated by
mutations, including uncertain writes. A resource-only refill receipt cannot
stand in for a complete saved quest/mission snapshot. Its balance revision stays
distinct until a complete read is actually needed.

- Automatic quest, campaign, farming, player-level and Conquest refills use the
  native response energy and currency deltas. An unsupported response gets one
  compact verification read. Automatic budgets, price ceilings and daily limits
  remain enforced; the manual refill policy is unchanged.
- Conquest and raid rewards batch at most 20 independently ready claims, then
  verify every saved claim flag in the exact event/raid instance. An uncertain
  response stops unsent claims and reconciles the sent prefix without replay.
- Quest shops batch at most ten quoted purchases within the remaining counter,
  currency allowance and purchase limit. Only saved counters verify progress;
  an incomplete receipt reconciles before continuing.
- Arena reuses its confirmed post-battle team/rank for the next attempt. GAC
  known same-run skips return before a redundant account read; real admission,
  post-battle and explicit inspection checks retain fresh-state requirements.

Native task results expose `accountCalls`: full account reads, cache hits,
preview builds/hits/deferred finalizers, and read/build durations. These describe
account work only, not every RPC in a task.

## Validation on the local companion

On 2026-12-13, the same Brill Adrien shop-only Smart Complete plan was run before
and after the idle-only feature update. Both used `crystalLimit: 0`, empty
`shopLimits`, and disabled automatic resources, upgrades, farming and refills.
Neither run submitted a purchase or spent crystals. All eight accounts remained.

| Measurement | Before | After |
| --- | ---: | ---: |
| Actual task duration | 8.5443 s | 5.3392 s |
| GetInitialData requests | 1 | 1 |
| Shop stage duration | 3.2 s | 0.3 s |
| Candidate full preview builds | — | 1 |
| Candidate deferred finalizers | — | 1 |

This is a 37.5% improvement for this zero-spend planning case, not a measured
full-run speedup. Candidate counters report 1.3675 s in the account read and
2.9024 s building the final display. Operation-log IDs are 569–579 (before) and
580–590 (after). There were no Auth or spending requests in either case.

Offline native-shaped tests additionally demonstrate 20 ready claims needing
one verification instead of 20; 25 exact shop purchases taking four account
reads including the initial read instead of 26; three known GAC skips taking
zero reads; and complete automatic refill responses requiring zero confirmation
reads. Failure, identity, counter, budget, partial-receipt, mutation and nested
task cases are covered. The combined targeted suites passed 297 tests.

The checkout's separate opt-in burst-intent tests also expose older missing
dependencies (`RewardTotals.mark_logged` and `galactic_war_unlock`). Those
unchanged paths are not enabled or relied on by this optimization.

## Repeated manual refill publication

Four retained Sebulbah refill traces showed 0.3308–0.4842 seconds between the
game response and the verified UI log, in addition to 0.7937–1.0547 seconds of
game RPC latency. Resource-only publication now preserves the already confirmed
roster power, quest toast and unlock evidence instead of rebuilding it. It still
records telemetry, updates cached inspection/native state and prices, publishes
the exact balances, retains the owner Session and emits the normal gain/spend
and success logs. Complete account reads keep their normal evidence builders.

The change passes 94 focused refill/cache/planning tests, including four new
publication regressions. A running group job deferred live loading; the owned
one-shot `work/apply-refill-fastpath-when-idle.py` uses the existing atomic idle
gate, checks its source fingerprint and preserves the saved account set. It
does not cancel/restart the helper or start any game action. Its application
receipt is `work/refill-fastpath-idle-update.json`. No new live speedup is
claimed until the updated path is measured after loading.
