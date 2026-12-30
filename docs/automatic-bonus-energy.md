Automatic free bonus energy claims
=================================

Companion's existing background minute worker now checks every saved account at
the native bonus-energy deadlines. Newly saved accounts get an initial schedule
check automatically. Companion must remain running and the saved game session
must be active. A successful fresh account read or relink updates the schedule.

The schedule comes from the extracted game definitions and Player timezone,
owned energy pools and EnergyBonusTime records. With the current definitions:

| Account-local window | Eligible energy rewards |
| --- | --- |
| 12:00–14:00 | 45 regular, 45 Cantina from level 8, 45 mod from levels 50–85 |
| 18:00–20:00 | 45 regular, 45 Fleet from level 60 |
| 21:00–23:00 | 45 regular |

The planner previously skipped every energy definition containing an unlock
requirement, including requirements the player already met. Smart Complete and
manual free-reward claims now evaluate the native level requirements too.

Only the native PlayerRpc.ClaimEnergyReward endpoint is used by the automatic
energy activity. It accepts no purchase options. No crystals, refills, store
refreshes, farming or unrelated activities are part of this check. Existing
account work, linking and maintenance retain the busy lock. A late idle slot
can collect an active window; a closed window is never submitted from its old
deadline. Only local deadline checks occur between windows, without repeated
game account reads every minute.

Schedules and per-account/window claim receipts persist privately in
`%LOCALAPPDATA%\SWGoHBrowserCompanion\bonus-energy-v1.json`. The sole free-energy
claim caller shares the same guard for automatic, manual and Smart claims. The
attempt is recorded before submission. A transport error, cancellation or lost
reply cannot authorize another submission for that window. Full native account
reads reconcile claim timestamps; projected reward replies cannot clear the
guard. Inactive sessions and interrupted dispatches pause until a fresh account
read or relink. Unconfirmed grants are reported as needing attention.

Validation on 30 December 2026: 181 focused offline checks passed across 12
suites, including 32 bonus-energy cases, native receipt shapes, Smart snapshots
and existing shipment, Coliseum and Conquest continuation behavior. This is a
focused result; unrelated broad-suite failures recorded in
`publication-validation-2026-12-30.md` were not reclassified.

The live idle reload preserved helper process 40408. The normal background
worker initialized all 11 saved accounts: 10 received schedules and Shahnit
Sleemo initially paused because its saved session was inactive. After the user
relinked Shahnit, its saved-account check succeeded too: all 11 accounts are
scheduled, with none paused. No account had a currently unclaimed bonus, so
this activation made zero claim requests and spent zero crystals. Their next
midday windows were verified from fresh native account reads: 10:00 UTC for
Doughpot, Sebulbah, Shahnit and Wonky, 11:00 UTC for Hando, and 12:00 UTC for the
other six alts on 31 December. Future timed claims have not yet been observed
in this activation check. New schedules will continue to follow each player's
native timezone and current eligibility.
