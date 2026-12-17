# Smart order: energy quota, dailies, then other work

`smart.ORDER_VERSION = 1` identifies the revised backend ordering. The UI can
publish/compare this marker to distinguish a loaded backend from source awaiting
a safe reload. Editing the file does not change an already-running job.

After its initial account read and local planning, Smart runs these phases:

1. **Daily energy purchase quota.** Buy the remaining configured, eligible native
   refill allowance before any other game mutation. Having energy above capacity
   does not suppress this quota.
2. **Selected daily objectives and claims.** Run daily resource objectives;
   prepare Galactic War when its strict prerequisite can be met; run the daily
   challenge, Arena, Coliseum and Galactic War paths; claim ready daily rewards.
3. **Other selected work.** Stored mods, free/inbox rewards, quests, campaign
   clears, farming, upgrades, optional events and other existing steps follow.

An explicit selection that excludes `dailies` skips the second phase. The refill
setting is independent: enabled quota purchases still precede other selected
steps. Default Smart selections include dailies. Existing quest-priority and
optional farming/upgrades settings still control the later work; they cannot
move it ahead of the preflight.

## Native prices, server quota and account budget

`helper/smart_preflight.py::energy_quota` uses the existing
`farming.refill_quote` and inherited `energy_refills` policy. Neither module's
pricing/policy implementation was changed. Existing quotes already work above
capacity, so there is no capacity check to bypass.

The order is regular, fleet, mod, Cantina, then Conquest when verified. With all
four ordinary energy types eligible, no prior purchases and sufficient crystals
and selected per-account budget, the current native catalogue supplies:

| Energy | Remaining daily purchases | Native price | Total |
| --- | ---: | ---: | ---: |
| Regular | 3 | 50 | 150 |
| Fleet | 3 | 50 | 150 |
| Mod | 3 | 50 | 150 |
| Cantina | 3 | 100 | 300 |
| **Ordinary total** | **12** | | **750 crystals** |

Every purchase gets a fresh quote from the held confirmed snapshot. The native
daily cap's purchase count, expiry and active flag determine how much of the
three-per-type allowance remains. A new job/policy does not reset the count.
Higher 100/150/200 per-refill price ceilings do not increase the three-purchase
limit. The remaining **total crystal budget per account** and its actual wallet
must both cover each quoted purchase. The helper reports price-ceiling,
exhausted-count, unavailable-quote, missing-energy, locked-level and insufficient
wallet/budget reasons instead of forcing the 750 total.

Availability requires the energy to exist in the confirmed profile and its
native catalogue level requirements to pass. Conquest additionally requires a
matching held joined definition/difficulty and an active native event window.
The preflight sends no GetEvents, Conquest entry or other discovery request to
establish purchase eligibility. Missing Conquest window evidence is an explicit
skip, even if a stale joined record exists.

The configured `conquestShare` remains authoritative as well as the overall
budget. Share zero prevents Conquest quota purchases. The quota reports its
confirmed `conquestCrystalsSpent`, which is deducted from the share allowance
passed to the later Conquest stage; the two phases cannot spend that share twice.

An explicit `autoEnergyRefills=False` always disables purchases. Omitted legacy
API policy keys inherit an enclosing policy; without one, no new upfront
spending is silently enabled. The current UI passes its enabled default and
price ceilings explicitly.

## Confirmation and uncertainty

Before purchases, the module binds the held native player ID, Player ally code,
level, Inventory and crystal balance to the confirmed profile. Missing native
evidence blocks the purchase phase without fabricating a snapshot; a provided
identity/balance mismatch stops subsequent work. Each `StoreRpc.RefreshEnergy`
is followed by one existing compact account snapshot. It must confirm:

- the same native player and ally code;
- exactly the quoted crystal debit;
- a positive actual energy gain;
- the native daily purchase count increasing by exactly one.

Only these confirmed quantities are logged as energy gained/crystals spent.
One success message per purchase retains the existing `refill verified` phrase,
so the native refill cue observer still recognizes it without frontend changes.
The helper does not project a 120-energy grant or increment a local cap to make
another purchase. At most fifteen purchases are possible across the five types.
Known native rejections skip that type, while session/auth/rate/version failures
stop the run. Unknown transport, failed/mismatched confirmation or cancellation
after sending retains a per-account Session guard and stops without retrying,
including at a later Smart boundary/job. Guard storage is bounded and does not
evict unresolved sends to admit more purchases.

Queued manual live controls are deferred until the quota phase has completed.
Afterward the existing manual-crystal counter remains excluded from Smart's
automatic allowance accounting; the actual remaining wallet still constrains
automatic actions. No running helper/job is restarted by this change.

## Daily-only work and claims

The early phase reuses the existing bounded resource, challenge, Arena,
Coliseum and War runners. Galactic War may use its existing strict, selected
level-40 prerequisite path; it does not run a general campaign-to-85 phase
ahead of dailies. A dailies-only selection does not enable unselected XP grinding.

The challenge runner historically also pursued optional challenge quest tiers
after its daily was done. The new per-call daily view removes non-daily
ChallengeProgress rows from that runner's planning input so it stops at its
daily work. The real Session retains the complete native snapshot and existing
status/logging feeds throughout.

Ready daily rewards use **the existing `free_rewards.claim_all_free` native
claim, receipt, inventory fallback and claimed-state verifier**. A per-call
Session view exposes only native `type == 1` daily ChallengeProgress rows and
allows only singular `ChallengeRpc.ClaimChallenge` requests for those IDs.
Unrelated ready quests, calendars, inbox, free packs, episode and raid rewards
cannot be claimed in this phase. No global planner patch or native snapshot
overwrite is used; separate account workers retain independent views.

Newly available all-dailies rewards can be claimed by the existing bounded claim
loop. An unknown daily claim is guarded against replay, and only verified
claimed results clear its guard. Unknown outcomes stop subsequent selected work.
Known unavailable or incomplete dailies retain their precise runner reasons;
they do not cause an endless loop or prevent independent selected work merely
because completion is unavailable.

The former late full resource/daily pass was moved, rather than duplicated.
Later confirmed level/War changes can trigger the existing Galactic-War-only
recheck. A changed confirmed daily signature with a newly ready reward may cause
one daily-only claim pass; unchanged state does not replay daily battles or
resource actions.

## Offline validation and ownership

New `tests/test_smart_preflight.py` covers the 750-crystal native quota above
capacity, server counts across runs/reset boundaries, per-account budgets,
wallets, disabled/legacy settings, locked/missing energy, held Conquest windows,
malformed caps, transport/rejection/cancellation behavior, confirmation
mismatches, daily-only claim verification, optional challenge exclusion,
ordering, explicit daily opt-out, live manual exclusions and changed-state-only
claim rechecks. Tests use fake sessions; no live API/game calls are made.

The changed runtime files are `helper/smart.py` and new
`helper/smart_preflight.py`. The previously verified Galactic War helper,
`farming.py`, `energy_refills.py`, frontend and other account/feed files are
untouched. One old Galactic War integration test was renamed and updated only
for the explicitly superseded quest-first ordering/budget expectation.

No live call, reload/restart, commit, deployment or publication was performed by
this implementation task. The primary owner must preserve the active jobs and
load the tested source only at its separately authorized safe boundary.
