# Operation log SSE sidecars

The owner installs `helper/operation_log_stream.py` at the existing safe-idle
feature-load boundary using `operation_log_stream.install()` (or
`install(server_module)` with its existing `Handler`). It returns true on first
installation and false if already installed or no handler exists. It does not
restart a listener, bind server state, create a worker, read credentials, call
the game, or cancel account jobs. Existing files are not edited by this package.

Successful `/api/status` replies gain:

```js
operationLogStream: {
  schema: 1, supported: true, path: '/api/operation-log/stream',
  generation: '32-lowercase-hex-process-generation'
}
```

The existing status transport wrapper composes in either order, including its
compact status route. Other endpoints/errors remain delegated unchanged.

## Wire contract

`GET /api/operation-log/stream?after=123` accepts optional
`generation=<32hex>`. Host and any supplied Origin must pass the existing
`Handler.allowed()`/`web_origin.trusted()` helpers. No new authentication or
account action is introduced. The private prefix is added by the existing
frontend endpoint; Nginx strips that prefix as for the other helper endpoints.
The SSE reply sends `text/event-stream`, `Cache-Control: no-store` and
`X-Accel-Buffering: no`. Deployment must preserve streaming/flush semantics.

* `event: rows`, `id: <last-row-ID>`: `{schema, generation, rows,
  afterSequence, latestSequence, hasMore}`. Each frame has at most 40 public log
  rows. IDs/times, account names, categories, reward quantity/**bonus**,
  direction/balance and loggedClaims quantity/**bonus** are preserved. Unknown
  trees/raw data are omitted; obvious credential assignments/URLs are redacted.
* `event: reset`, `id: <availableFrom-1>`: `{schema, generation, reason,
  afterSequence, availableFrom, latestSequence}`. Reasons are `history-missed`,
  `sequence-reset`, `generation-changed`. Reset precedes retained rows. It is
  an honest continuity gap, not recovered missing history. Fresh cursor 0 reads
  the currently retained history silently without claiming earlier coverage.
* `event: progress`: `{schema, generation, operationProgress}` (object or null).
  Does not change the log reconnect ID. Compact progress is sampled every 400ms
  and sent on substantive changes; sampled/elapsed/ETA-only changes do not cause
  repeated UI paints. The parent's existing display clock can continue.
* `event: unavailable`: `{schema:1, reason}` followed by close if a source fails.
* Comment heartbeat every 10 seconds while quiet.

The browser's reconnect `Last-Event-ID` overrides the original query cursor.
IDs are nonnegative browser-safe integers. Optional generation distinguishes a
new process even if sequence IDs have already caught up. The generation survives
idle reload of this sidecar, not a helper process restart.

Only `operation_log.snapshot()` (already bounded to 400) is sampled every 100ms.
Backlogs drain in small frames without waiting 100ms between each frame. No
server state/full-status/roster render is read. All source locks are released
before writes or waits. Disconnected sockets are noticed during quiet periods;
slow socket writes have a 2-second timeout. One HTTP handler thread serves each
connected stream and exits without touching the worker/listener lifecycle.

## Client contract

```js
import {createOperationLogStream} from './operation-log-stream-client.js';

const stream = createOperationLogStream({
  apiBase: companionEndpoint().apiBase,
  onRows(rows, {afterSequence, generation}) { /* ingest + paint only */ },
  onProgress(operationProgress, {generation}) { /* compact UI update */ },
  onReset(metadata) { /* optional continuity notice; no fetch required */ },
  onState({state, reason}) { /* connecting/streaming/polling/stopped */ },
  onFallback({reason}) { /* leave existing status polling running */ },
});
stream.start();
// Inside the existing status callback; absent/unsupported capability is safe.
stream.observe(status);
// stream.stop(); stream.destroy(); stream.retry(); stream.snapshot();
```

Construction is inert. `start()` and an explicit supported capability are both
required. One owner per page prevents duplicate EventSources. Only the exact
advertised route on the current origin is permitted; private apiBase prefixes
are supported. Cross-origin legacy frontends retain their existing status path.
No credentials are added, and no fetch/status/account poll runs inside this
client. Inject `EventSource`, `scheduler:{request,cancel}`, `lifecycleTarget`,
`location` and optional `afterSequence` for offline tests.

Rows/progress coalesce into one animation-frame callback. Dedup is bounded to
800 keys and pending rows to 400. A suspended/overloaded UI fails back instead
of growing indefinitely. Parent callbacks retain scroll-follow thresholds,
filters, account-name/privacy mapping and reconciliation with status rows.
The same server ID/time must dedup across both transports. A status response
must not retroactively replace a richer SSE reward row; this package retains
the existing numeric bonus and claim-proof inputs for that reason.

`pagehide` closes the socket and discards undelivered work without advancing the
delivered cursor; `pageshow` resumes at that cursor. Late callbacks from old
sockets are ignored. The first EventSource error closes and latches fallback,
so routine capability observations cannot repeatedly probe a missing route.
Explicit `retry()` (or page refresh) allows another attempt. Routine
stop/start preserves cursor and the error latch; destroy releases page ownership
and lifecycle listeners. Existing status polling remains available throughout.

## Verification

```powershell
python -m unittest discover -s tests -p test_operation_log_stream.py -v
node --test tests/operation-log-stream-client.test.js
node --test tests/operation-log-stream.browser.test.js
```

The Python suite runs a real ephemeral standalone HTTP/SSE listener; it never
imports `helper.server`, touches 5185, opens account storage or performs game
requests. It tests host/origin/cursor denial, batches, reconnect headers,
history/process gaps, status wrapper composition, compact progress, safe data
projection, released locks, keepalive/disconnect and logs arriving while the
synthetic full-status request holds a separate state lock.

The browser test builds only a scoped fixture under
`work/operation-log-stream-browser/`, starts the NEW synthetic
`tools/operation_log_stream_fixture.py` on port 0 and uses actual Edge
EventSource plus the parent's current operation-log ingest/paint. A fixture-only
endpoint adapter points that production port convention to this ephemeral
origin. Native/account assets are not required; icon images are placeholders.
It verifies delivery during a four-second blocked full status, automatic bottom
follow, retained scroll when reading older rows, resumed follow, exactly one
stream, and signed reward/bonus/claim-proof parity when SSE wins before status.
`report.json` and `auto-follow.png` contain the measured local results. This is
transport/UI proof with synthetic events, not a live install, game event rate,
network SLA, or physical real-time guarantee. No dist/live build is installed.
