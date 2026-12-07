# Confirmed balances during account actions

Each successful account snapshot now publishes currencies and energy to the
local status state before expensive profile planning finishes. The page shows
the new balances on its next local poll (normally within one second while an
action runs), rather than waiting for Smart Complete or quests to finish.
These are server-confirmed snapshots, not predicted deductions. Changes made
elsewhere appear at the next account snapshot or manual Refresh; there is no
new background game-server balance poll.

The existing Session class is upgraded in place, so an idle helper feature
reload preserves its linked account and RPC permissions. A different session
or account cannot publish into the displayed wallet. Resource updates preserve
the last full quest/activity profile until its normal replacement arrives.

## Reduced work

- Adjacent compact account reads in the same tracked operation may reuse a
  copied snapshot for less than 1.5 seconds. Every intervening RPC attempt,
  including a failed one, invalidates it. Reads outside a tracked operation,
  different operations and explicit full Refresh always request fresh data.
- Purchase/refill/craft/claim/battle verification still fetches fresh data after
  the write. There is no speculative retry of a failed write.
- Unchanged roster cards, portraits and activity panels stay mounted across
  local status polls. Resource-only changes rebuild balance tiles; operation
  log/timing changes do not rebuild roster or quest lists.
- The page has one status poll in flight and one timer. Action requests reuse
  the known nonce; only a definite pre-execution403 rejection obtains a new
  nonce and retries once. An uncertain network error never retries a POST.
- The daily shipment watcher and crystal spending checks retain their existing
  behavior. Local status polls do not themselves make game-server RPCs.

## Verification

Six backend regressions cover early publication, account/session isolation,
short same-operation reuse, copied data, fresh full reads, idempotent class
upgrades and invalidation after successful/uncertain writes. Three JavaScript
tests cover render dependencies, log-only polls and older-helper fallback.
`node tools/check-account-updates.mjs` checks the built page with every request
intercepted: balances change while busy, roster/filter DOM survives, polling
does not overlap, nonce reuse and definite403 recovery work, and uncertain
writes are not retried. This browser fixture spends no account resources and
does not prove an end-to-end live purchase or Journey clear.
