# Smart task failures

An observed read-only `PlayerRpc.GetInitialData` server-code-3 or transport
failure is retained with its endpoint, phase and sanitized cause. Later
independent selected tasks continue; the failed task is not retried in that run.
Confirmed rewards and expenses are retained. Authentication failures, unknown
mutations and unreconciled spending keep their existing account stop boundary.

`smart_task_failures.registry_planning` owns the outer API planning boundary so
it cannot silently add another read after an inner task was quarantined. It
also follows the current `protocol.RpcError` class after an idle feature reload.
The temporary observer is scoped to the exact Session and removed on exit.

Results expose `stageFailures`, `warnings`, `completedWithErrors`,
`accountUnavailable`, `reconciliationNeeded`, `spendingUncertain` and
`blockedTasks`. Group completion and the mission rewards presentation distinguish
a run with task errors from a clean success.

Validation: 38 focused offline failure tests, including the real registry
boundary, nested receipts, read errors, unknown writes, cancellation and eight
account isolation; the existing account-planning tests also pass. No game calls
are made by these tests. The local helper loaded the tested changes only after
the active group became idle; all eight saved accounts were preserved and no
new game RPC was issued by loading.
