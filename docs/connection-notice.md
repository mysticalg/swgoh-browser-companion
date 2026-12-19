# Transient connection notices

`connection-notice.js` exports `createConnectionNotice({now=Date.now,
ttlMs=8000})`. It returns `{read, reset}`. The existing status renderer owns
calling `read` on each status update; this module creates no DOM, timer, event,
storage entry, polling loop or request.

```js
import {createConnectionNotice} from './connection-notice.js';

// Mount once with the account UI, not once per status render.
const connectionNotice=createConnectionNotice();

// In the existing status rendering/poll callback:
const linkNotice=connectionNotice.read(raw.linkStatus,{
  accountCode:all?'':viewCode,
  runActive:Boolean(raw.busy),
});
status.textContent=raw.error||linkNotice?.message||normalConnectionMessage;
```

Keep the caller's existing privacy formatter and text rendering. A notice is
`{kind, message, name?, allyCode?, queued?, error?}`; names, messages and errors
are returned exactly as provided. No account-name matching or rewriting occurs.
Successful notices require a structurally valid nine-digit native ally code.
`accountCode` scopes notices when their account is known; a mismatched/invalid
scope never displays another account's success. Global running/error states
without a known account remain actionable connection UI, rather than being
assigned to an arbitrary account. Each mounted UI/window has independent local
observation; a new window cannot replay a timestamp-less retained success.

## Lifecycle

- Legacy running shape: `{running:true, queued:true, message}`. This is visible
  while running and arms a possible completion edge. Repeated running status
  does not invent additional starts.
- Legacy success shape: `{running:false, ok:true, queued:true, name, allyCode,
  message}`. It is silent on the first baseline/reload. A locally observed
  running-to-success edge displays it for eight seconds from observation. A
  known running account cannot authorize a different account's completion.
- Repeated completed snapshots never extend that deadline. A later observed
  link start can authorize a fresh success, even when its legacy payload is
  otherwise identical. Expiry is applied on the next existing status read.
- An explicit idle/null/cancelled status clears the notice and pending edge.
  For a queued completion, `runActive:false` also removes stale current-run
  queue copy immediately. Starting another account run cannot resurrect it.
- Error shape: `{running:false, ok:false, error}`. Errors have no TTL and remain
  actionable until the status changes to idle, cancelled or a new link start.
  They do not inherit or extend a success deadline.

Future confirmed status producers may supply `completedAtMs` in epoch
milliseconds, or `completedAt` in epoch seconds. A previously unseen, nonfuture
completion timestamp younger than the TTL can qualify without a locally
observed start. Its deadline is the original completion timestamp plus the TTL,
not the time of a later poll. A bounded 32-entry timestamp cache deduplicates
these notices. Current legacy producers have no such field and use only the
observed edge. A clock rollback cannot extend or resurrect an expired notice.

`reset()` clears local observation when the entire account connection UI is
unmounted/rebound to another source. It should not be called for every render,
tab change, account selection or ordinary poll.

Run `node --test tests/connection-notice.test.js` for deterministic baseline,
edge, expiry/replay, next-link, idle/end-run, scope/window, error/cancel,
timestamp, malformed-shape and zero-scheduling checks. No integration files or
backend were changed by this isolated task; the primary owner wires the call.
