# Compact confirmed status transport

The existing helper bootstrap and idle feature loader install the response projection after operation-log stream enrichment. The existing account-roster poll uses the capability-aware policy. This wiring introduces no second poll loop, account request, raw-state compaction or listener/server instance. It takes effect when the owner next loads the helper/frontend normally; changing source does not reload a running helper.

## Backend owner hook

helper/server.py calls this at the existing bootstrap boundary after operation_log_stream.install(). helper/actions.py reloads/installs it after the same stream owner during the existing idle-only feature reload:

```python
import status_transport
status_transport.install()
```

Explicit install(Handler) is supported in tests. Install is idempotent. The outer GET wrapper recognizes exactly /api/status?view=compact-v1, temporarily routes it to the EXISTING /api/status handler and wraps that request's final enriched reply. Original host/origin/access checks still execute. It restores self.path and self.reply in finally, including errors. Unknown query versions/extra query parameters retain the existing endpoint response (normally404). No POST handler, job/state/session object or credential store is touched. No second raw status gathering occurs.

Legacy GET /api/status keeps every existing field/value plus statusTransport advertisement. The full snapshot is always available. Full/detail consumers and durable server logs do not receive or store a mutated compact state: projection copies changed outgoing branches only. A snapshot already containing unknown statusTransport metadata is returned unchanged rather than overwritten; the client can stay full.

Advertisement: statusTransport={schema:1,view:'full' or 'compact-v1',capabilities:{compactV1:true},fullPath:'/api/status',omittedHistoricalSnapshots:{field:count},detailCoverage:'full' or 'historical-detail-snapshots-omitted'}.

## Audited projection boundary

Only historical results with running EXACTLY false are candidates: multiRun.accounts[].result, accountRuns[account].accounts[].result and actionResults[action]. Missing/null/numeric/string false-like/ongoing result states remain untouched. Ongoing children within a finished result also remain untouched.

Within these histories, drop only collection-valued remaining/conditions, plus archived objective snapshot arrays inside details. The supplied cache proves details/.../objectives is a repeated historic metadata copy, not the live profile.objectives source. All detail hierarchy, results and scalar summaries remain, including scalar remaining counts. Each changed node has _statusOmittedV1={schema:1,fields:[...],historical:true,fullRequired:true,availableAt:'/api/status'}. Missing archived data is NOT zero, confirmed, completed, empty quest state or absence of an error. Unknown fields are retained conservatively. A proposed historical collection containing receipt/event IDs or explicit failure/diagnostic evidence stays whole, protecting future producer layouts; field classification is bounded-cache metadata only.

Protected profile/roster/resource/currency/energy/inventory/confirmed snapshot/delta/progress/toast/reward/receipt/claim/diagnostic/error/failure fields and subtrees are never projected. Reason/reasons are preserved. Stage LABELS inside details are not interpreted as field names, so a stage named Claims still retains its reward fields while its duplicate archived objectives can be marked omitted. Live top profile, accountBalances, multiRun account profiles/rosters/resources/questToasts/unlock history, saved accounts, operationLog, operationProgress, operationHistory, jobControl, liveControls, nonce, error/link/maintenance fields and every other top-level status key are unchanged. Account identity/scoping is unchanged. Existing result error/failureDiagnostic and unverified statuses are retained; no action is inferred successful.

## Existing consumer audit

- account-roster.js publishes Cantina roster, profiles/resources and invokes scopedAccountData; account-scope.js picks confirmed balance/batch fields. These sources stay unchanged.
- portrait-reward-gains.js consumes confirmed operationLog receipts and identity profiles, not historical objective copies. Operation log is bit-for-value preserved; first-baseline/replay semantics remain.
- operation-log.js ALSO walks result.details for result rows/rewards/claims; therefore deleting entire details would be unsafe. This projection preserves that hierarchy, all results/rewards/claim/receipt ancestry and diagnostic context.
- quest-toast-state.js uses confirmed profile/account questToasts or profile.objectives; these remain unchanged.
- statistics-ui.js records profile/accountBalances and operationLog; history remains the existing separate durable telemetry feed. No historical inventory gain is invented.
- cantina-run-status.js uses per-account current/error/ok/stage and operationProgress; those are unchanged.
- smart-ui.js, quests-ui.js, journey-ui.js and other Tasks/detail panels must request FULL. The Tasks views read completion details/remaining/conditions; do not render omitted lists as empty/confirmed while awaiting full.

## Client owner: same poll only

account-roster.js instantiates createStatusPollPolicy once and uses its request wrapper inside the existing pollFlight/generation/schedulePoll flow:

```js
const policy=createStatusPollPolicy();
const result=await policy.request(apiFetch, readStatusPollContext(document));
if(generation!==pollGeneration)return;
nonce=result.data.nonce;
show(result.data);
```

The existing one-poll concurrency guard, generation stale-response guard, cadence and all account operations remain. No previous full account snapshot is retained/merged into a new compact response. A dialog view/open attribute change invalidates a prior-view reply and schedules this same poll promptly.

First poll is FULL until explicit schema1 compactV1 advertisement. Then scene/overview/connection may use compact. Tasks/inspect/unknown views, detailsRequired:true or rawStatusRequired:true use FULL. readStatusPollContext reads only the existing #accountdialog open state and data-dashboard-view. Root can explicitly flag an Inspect/raw-detail requirement. Navigation to Tasks should invoke the SAME existing poll promptly and show a loading/incomplete-detail state while statusDetailsAvailable(lastStatus) is false; do not render omitted details as successful or zero. Existing full /api/accounts/inspect and server history feeds stay unchanged.

Compact404 produces exactly one sequential legacy fallback INSIDE that SAME poll; compact is disabled until policy reset. Other failures are surfaced to the existing error/cadence handler; no hidden network retry or game request. The module creates no timer/event listener/fetch on construction. policy.plan/observe are also exported for a manually integrated existing fetch; policy.request returns {data,response,view,detailsAvailable}. view denotes the requested transport. detailsAvailable is the explicit omission guard, not a completion flag.

## Offline benchmark and limits

The explicitly supplied quest-repair-current-status.json snapshot is an OLDER two-finished-account run, not the currently reported31.44MB payload. Default server json.dumps byte size:9,760,267 ->8,791,736;968,531 bytes saved(9.92%); projection about20-23ms with the conservative embedded-receipt/failure guard. It omits5 remaining,3 conditions and1 archived objectives collections. The remaining multiRun/accountBalances confirmed profile/roster copies dominate and are intentionally preserved. Aggregate field sizes/timing only are saved in work/status-transport/benchmark.json: no account identifiers/names/nonce/native payload values were copied. Current31MB all-completed history may shrink more, but that is unmeasured until the owner benchmarks the actual current status. No claim of faster game RPCs, Smart Complete protocol parallelism or measured hosted latency follows from this payload optimization.

Tests cover unchanged legacy/full/input state, null/missing/running results, queued commands and cancellation fields, account scopes, all confirmed source fields, unverified errors/diagnostics, receipt identity/first-baseline/replay, wrapper layering/auth/errors/finally restoration, explicit capabilities/view fallback and bounded404 fallback. Run Python unittest test_status_transport.py and node --test tests/status-poll-policy.test.js. Current validation:9Python tests and16Node tests (including existing account-scope regressions) pass. All fixtures are synthetic except the authorized offline benchmark, whose values remain private and unpersisted.

## Owner wiring verification

The newer offline historical-result audit reduced 30,764,412 to 1,370,923 bytes (95.54%), preserving protected branches. This is a result-branch size comparison, not the whole status response, live latency or renderer FPS.

The owner wiring tests execute actual bootstrap/reload install statements and the actual account-roster poll function with synthetic dependencies. They verify capability handshakes, view selection, one flight, stale replies and loading/full-detail transitions without a server or browser. Run `python -m unittest discover -s tests -p 'test_status_transport*.py'` and `node --test tests/account-status-owner.test.js tests/status-poll-policy.test.js`.
