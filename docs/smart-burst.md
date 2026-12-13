# Smart Complete native SIM bursts

The native protocol core is opt-in. The reviewed durable caller is now
integrated into Smart source, with a capability-gated 1/2/3 UI control; see
`smart-burst-integration.md` for current behavior and validation. The original
audit and offline benchmark below remain evidence for the native request shape,
not a claim of live multi-node success. This worker made no game requests or
helper reloads and preserved the existing task order and budgets.

## Evidence and chosen improvement

A read-only `/api/status` inspection on 13 December 2026 found all seven
accounts already running on independent workers. `multi_account.run` uses
`ThreadPoolExecutor(max_workers=len(accounts))` and creates a separate native
`Session` per account. Increasing that count would not accelerate these seven.

One retained 400-row operation-log tail spanned 423.25 seconds. Parsed response
timings, summed across accounts, were:

| Method | Samples | Sum | Median | Maximum |
| --- | ---: | ---: | ---: | ---: |
| PlayerRpc.GetInitialData | 19 | 75.23 s | 3.93 s | 5.34 s |
| GuildRpc.GetExchangeDonationRequests | 9 | 18.79 s | 2.05 s | 2.92 s |
| BattleRpc.RedeemGrindTicketsMulti | 5 | 17.00 s | 2.57 s | 6.91 s |
| BattleRpc.BattleStart | 4 | 13.53 s | 2.805 s | 5.71 s |
| BattleRpc.BattleFinish | 3 | 9.29 s | 3.16 s | 3.29 s |

This bounded tail is incomplete and concurrent: these sums are **not** whole-run
wall time or a claimed end-to-end speedup. A later tail had no consecutive
GetInitialData requests for the same account without another request between.
No account IDs, credentials, nonce, raw status dump or RPC bodies were persisted.
Existing account-read caching is separately owned by the primary integration.

`Session.rpc` sends the previous response's `next_request_token` (envelope field
13) as request field 36. It also changes server time, dynamic previews and the
last BattleStart packet; `account()` replaces `_initial`. The original native
`RequestEnvelope`/`ResponseEnvelope` metadata names these exact fields. Same
Session raw concurrent calls have no demonstrated ordering/merge contract and
are **not** introduced, including for supposedly read-only endpoints. In
particular `GetExchangeDonationRequests` can carry an inventory delta, which
the existing donation path consumes; it is not treated as a harmless shared
read cache. This audit found no evidence establishing a larger safe host/IP
request rate, so it adds no transport threads, retries or aggressive pacing.

The supported alternative is one original `BattleRpc.RedeemGrindTicketsMulti`
request with several mission entries. Original installed declarations under
`../../work/analysis/signatures/DiffableCs` establish:

- `RedeemGrindTicketsMultiRequest.GrindTicketRequest`: repeated field 1,
  `List<RedeemGrindTicketsRequest>`; battle type field 2 defaults to PVE (1).
- Each target carries its exact `CampaignElementIdentifier` in field 1 and
  ticket count in field 2. Optional event/instance fields 3/4 exist but are
  deliberately excluded from this first implementation.
- `IBattleRpc.RedeemGrindTicketsMulti` returns one
  `RedeemGrindTicketsResponse`, with repeated aggregate inventory deltas in
  field 2, Player update in field 3 and optional War status in field 4.
- Native `BattleService.SendRedeemGrindTicketsMultiRequest` accepts
  `List<RedeemGrindTicketDO> redeemTargets`.

Source SHA-256 fingerprints:

| File (under the source directory above) | SHA-256 |
| --- | --- |
| ProtoOutput/Protos/RedeemGrindTicketsMultiRequest.cs | b9704b17236ae2924847ba177ea2b9995f072437dd862cec2836a856610ef44e |
| ProtoOutput/Protos/RedeemGrindTicketsRequest.cs | 098b2a09286fbfea179e6dc83ff1ac606bd80fd4e039a617db3b0e8c13c4a9b7 |
| ProtoOutput/Protos/RedeemGrindTicketsResponse.cs | 8d50093c5d9113c971e316ace3fd029cbe1a1a6de298868f2338c9384c8781d8 |
| ProtoOutput/Protos/IBattleRpc.cs | 0d8a2061d97d34d24b7de9f14b1fdad855d2b8656c81c4ef6083af9d0e6412ab |
| Assembly-CSharp/BattleService.cs | da6b3f803636949db3f2e424771c4024280ef5ef36bf1164e8ecec298e66706d |
| ProtoOutput/Protos/RequestEnvelope.cs | c4cfe92bcf7d936817c2bb53ed65fd4e810b9dbd411c18330542973c200331be |
| ProtoOutput/Protos/ResponseEnvelope.cs | 5827868681fe961a93797bcd42bb0919a2015bb6b28298044a80816c8a62718c |

These declarations prove the original payload shape and client multi-target
API, **not** server atomicity, an unlimited batch size, or a live successful
multi-node transaction. No gameplay request was made for this audit.

## Boundaries and confirmation

`NativeSimBurstRunner` defaults to **one** target. An owner can explicitly
choose limit 2 or 3; at most 20 total SIMs are permitted across the entire
request. Three is an application rollout limit, not a discovered native limit.
There is only one in-flight request for each Session, with immediate
backpressure for a second runner facade. Existing separate-account concurrency
continues outside this sidecar.

`prepare` is pure and reserves all tickets and every affected energy pool from
one confirmed snapshot before any request. Public identity, level, complete
wallet and derived native energy balances must agree with the held original
Player/Inventory. It admits only distinct, already three-star, grind-enabled,
ordinary campaign missions with one fixed known energy cost and no conditional
cost, daily cap or cooldown. No refill or crystal spending is included. A held
receipt-projected resource scope cannot be mixed with a burst. Any source
snapshot or Session request-token change between planning and sending forces
replanning before sending.

The sole transport call remains synchronous and goes through the normal
Session, cancellation, operation logging and account-update wrappers. A final
compact snapshot is mandatory. Existing account_updates invalidates its held
read cache on this mutating method, including uncertain failures. Alternate
injected snapshot adapters must likewise supply a post-request authoritative
read, not an optimistic/cached-before-write profile.

The exact total ticket debit, all receipt currency deltas, known granted item
quantities and all affected energy spends/bonuses are checked against that
snapshot. Ordinary energy regeneration has the existing time/rate tolerance;
unexpected losses, currency debits, missing items, unsupported nonzero fields,
wrong account, malformed receipts or incomplete reads leave the group
unconfirmed. No quest counter is projected and no individual mission receives
the entire group's loot. A successful resource check returns
`status='resource-confirmed'`, `rewardScope='whole-native-burst'` and
`questProgressConfirmed=False`. The owner must still check the exact relevant
daily/quest counters before calling those objectives complete.

A server rejection is distinct from an unknown transport result, and neither
is retried. Both hold subsequent bursts until the owner explicitly accepts the
held authoritative reconciliation snapshot after checking objectives. If no
read succeeded (including cancellation after send), an explicit
`read_reconciliation()` is available; it performs only the existing compact
read, never a replay. Accepted reconciliation does not erase attempted intent
IDs or turn a partial group into a completed one. Cancellation before send
makes no request; cancellation after send makes no automatic final read while
the job remains cancelled.

Intent deduplication and uncertainty are shared by runner facades on the same
Session. The in-memory ledger is capped at 128 intent IDs. It is not a new
durable account store: **before enabling this across job/process restarts, the
owner must persist stable per-account intent IDs/outcomes in its existing
durable telemetry/job store** and consult them before dispatch. A new intent ID
must not be generated to replay an unknown old action. No cross-process or
independent simultaneous Session ownership is added by this module.

## Owner integration contract (not installed by this change)

Keep Smart's existing order: verified preflight daily-refill quota, selected
dailies/claims, then other selected work. Native packing may only join already
authorized independent SIM goals from the same planning boundary. It must not
group future unlock prerequisites, a single energy daily's probe and its
dependent continuation, BattleStart/Finish, claims, donations, same-unit level
steps or refills. If fewer than two eligible independent goals exist, use the
existing path. Do not introduce extra work merely to fill a group.

```python
from smart_burst import NativeSimBurstRunner

# Owner chooses rollout setting 1..3, records/consults durable intent first,
# and has one exclusive job owner for this native Session.
burst = NativeSimBurstRunner(session, limit=configured_native_sim_burst_limit)
plan = burst.prepare(confirmed_profile, independent_authorized_targets)
result = burst.execute(plan, stable_account_run_intent_id)
confirmed_profile = result.get('profile', confirmed_profile)
if result['status'] == 'resource-confirmed':
    # Receive result['response'] exactly ONCE as a batch-scoped receipt,
    # carrying stable intent identity into the existing reward/telemetry flow.
    # Verify each exact quest/daily counter from this confirmed profile.
    pass
else:
    # Preserve this result, stop dependent spending; do not fall back to
    # replaying this batch as individual mission requests.
    pass
```

The primary owns planner/config/reward wiring and safe-idle loading. There is
no monkeypatch, live registration, new HTTP API, setting change or automatic
live check in this sidecar. Its result contains a private decoded receipt only
when resources matched; it must not be dumped wholesale into public logs.

## Validation and measured limits

`python -m unittest discover -s tests -p test_smart_burst.py -v` passes 23
focused offline tests: payload shape, combined resource reservation, native
eligibility exclusions, stale source/token/public balances, mixed energy,
regeneration, account isolation, duplicate intent/replay, bounded retention,
partial/unknown/rejected outcomes, missing final read, cancellation and shared
Session backpressure. A delayed two-account fixture deliberately completes the
second account first without reordering either Session's tokens.

The benchmark uses the **same three independently selected ordinary missions,
two SIMs each**, and compares identical final tickets, currencies, energy and
items. It sleeps using observed median SIM/read latencies scaled 1:200 and
reports actual wall time, three trials per arm. One measured run:

| Path | SIM requests | Final/check reads | Median wall time |
| --- | ---: | ---: | ---: |
| Each goal individually verified | 3 | 3 | 0.107083 s |
| Existing deferred-read pattern | 3 | 1 | 0.062292 s |
| Native three-target burst | 1 | 1 | 0.036595 s |

That fixture reduced calls 6 to 2 (65.83% elapsed reduction), or **4 to 2 and
41.25% elapsed reduction against the stronger existing deferred-read pattern**.
The latter matters because ordinary resource farming already shares final
reads. These are measured local fixture results, not production timing or a
whole Smart Complete promise. A single-node goal already packing 20 SIMs,
native battle simulation, discovery/eligibility gates and server waits gain
nothing from three-target packing. Actual production multi-node response
semantics, throughput and availability of independent goals remain unproved.
The machine is running real account work during these offline tests, so wall
times vary: the final 23-test run measured 0.505696/0.089004/0.042128 seconds for
the same three arms. Request counts and identical final resources are the
deterministic result; a live percentage speedup must not be extrapolated from
either small, scaled-latency sample. With the supplied medians and no local CPU
cost, the transport-only model is 11.64 to 6.50 seconds versus the shared-read
baseline (44.16%), also not a production measurement.

Existing transport tests (2), multi-account tests (9) and farming receipt tests
(10) also pass. No game mutations, cancellation, helper restart, runtime load,
browser changes or deployment were performed.
