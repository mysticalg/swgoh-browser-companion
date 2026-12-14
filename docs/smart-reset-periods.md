# Smart Complete across a native daily reset

Smart retains the future `InitialDataResponse.challenge_reset_time` (field 22)
from its initial account snapshot. Server reply times and elapsed monotonic time
stop the run before another dispatch or local plan read reaches that boundary.
This is an informational finish with the existing final snapshot, so a run still
uses two complete account reads. It does not resume against the new day's goals.
Accepted receipts remain in the local projection and are checked against that
final snapshot. Completed stage reports and reward totals are retained; the
current task's confirmed partial summary is reported separately.

Reconciliation recognizes a renewed challenge only if its own native
`ChallengeProgress.expire_time` changes from the pinned initial daily reset to
the advanced final native reset, and the corresponding server times cross that
boundary. Names and local clock hours grant no exception. This covers native
returning-user daily tasks without incorrectly assuming every challenge has
catalogue type Daily. Missing, unchanged, or unrelated expiry fields retain the
ordinary progress/claim checks.

Refill counts are compared at the same final server time. Local predictions
preserve a known native expiring cap's timestamp and flag. A confirmed new
expiring cap at the advanced daily boundary can replace an old counter; an
unconfirmed or nonexpiring cap cannot establish that renewal. Currency,
inventory, energy, roster, permanent quests and all other existing reconciliation
checks remain in force. The final native snapshot supplies the current incomplete
daily objectives; previous-day claims are never replayed.

`result.dailyReset` carries bounded period timestamps, renewed record summaries
(at most 20 challenge IDs), and a notice. Failed challenge/refill comparisons
include native expiry and period fields to distinguish a later real rollover
from an unexplained loss. No extra account request, timer, or server action is
used to obtain these diagnostics.

The current Shahnit incident has public metadata showing an initial reset at
2026-12-14 22:00 UTC and a final snapshot at 22:00:06 with the reset advanced one
day. That establishes the crossed account boundary. Its old raw per-record
expiries were not recorded, so this patch is validated by clearly synthetic native
fixtures, not claimed to replay those unavailable records.
