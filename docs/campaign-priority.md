# Campaign priority and repeat SIMs

When Campaign three-star clears is enabled in Smart Complete, its per-account
queue now runs after free pickups/owned Lightspeed tokens and before quest
battles, material farming, mod farming and Conquest. Disabling the campaign
activity still disables this work.

- Native campaign progress 7 excludes a node from battle execution. Repeat XP
  runs select only grind-enabled, three-starred eligible nodes for native SIMs.
- Mode, map, difficulty and node parent locks are respected even when the
  mission's own saved progress is unlocked. Squad requirements, energy,
  attempts and cooldown checks remain in force.
- Below level 85, the SIM loop targets the next level, then scans the clear
  queue again. Each batch is at most 20; the loop yields after the batch that
  reaches the level. A no-level-progress guard prevents endless rescans.
- One crystal allowance, refill price policy, 1,000-battle ceiling and
  1,000-SIM ceiling cover all passes. A declined entry is not retried in a later
  pass. Unconfirmed outcomes/costs stop the run.
- Newly ready free/quest rewards are checked after campaign activity actually
  changes the account. An already-complete scan adds no extra reward call.
- The native "Finish a Dark Side Battle" lesson is recognized by the counted
  mission quest parser. It can use an eligible Dark Side SIM after a three-star
  clear; its server quest counter must increase. If a SIM does not count, the
  quest is paused rather than repeatedly spending energy.

## Evidence and limits

Read-only Brill scan on 10 December 2026 showed four Light Side Normal and
eight Mod Battle three-star missions; no Dark Side, Light Side Hard, Dark Side
Hard, Cantina or Fleet three-star missions. Five free claims were confirmed in
the separate native reward run, including both ready calendars. A later scan
can differ as the account changes.

Regression fixtures cover native star filtering, account isolation, parent
locks, clear/quest/farming order, next-level rescanning, aggregate crystal and
action limits, no-progress termination, unverified outcome stops and singular
Dark Side quest routing. These are scheduling/protocol fixtures, not authentic
combat evidence. This change retains the existing client-reported campaign
clear executor; it does not finish the native battle simulator. No new Brill
campaign battle, first-clear star award or refill was used to validate this
release. `campaigns.scan` is a read-only diagnostic and never enters battles.
