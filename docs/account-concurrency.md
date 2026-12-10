# All-account job concurrency

All alts starts one worker thread per saved account. The previous four-account
cap has been removed, so a fifth or later account does not wait for an earlier
account's entire Smart Complete job to finish. Refresh all balances likewise
reads all stale saved accounts concurrently.

Each worker owns its own saved Session, verifies its Ally Code before starting
an activity, and receives its share of the existing whole-run crystal limit.
The number of threads does not multiply the spending allowance. Cancellation
is broadcast to all workers before their next native request.

Jobs are already background work, so the browser remains usable. Within one
account, server-changing steps remain ordered: the native session's request
token changes after responses, while actions also share currency, energy and
inventory state. Parallel purchases or battle starts on that same session are
not enabled by this change. All accounts can perform their ordered jobs in
parallel with one another.

Startup progress now says Loading saved session and Loading account snapshot,
instead of leaving an active worker labelled Waiting during its first request.

Regression checks use six independent accounts and a barrier that requires all
six workers to enter before any can finish. They cover activities and balance
refreshes; the activity test also verifies the shared 300-crystal total.
A six-account cancellation test verifies that no worker sends its next request
after cancellation. These are controlled tests, not a new live spending run.

An already-running pool retains its original size. The companion must load
the feature update while idle before a new run uses the new concurrency. Active
account actions are not restarted or replayed to change that pool.
