# Confirmed account statistics and telemetry

## Collection and provenance

`helper/telemetry_history.py` records sanitized confirmed snapshots, resource/item balance changes, task-counter changes, claim transitions and verified reward grants in `%LOCALAPPDATA%/SWGoHBrowserCompanion/telemetry.sqlite3`. The source hooks are `account_updates.publish`, `account_updates.enriched_snapshot` and the verified branch of `free_rewards.claim_all_free`. No game RPC, account switch or refresh is added. Compact snapshots collect level, GP and resources. Inventory and task details collect when existing flows produce enriched snapshots. Verified free-reward receipts carry a stable batch/receipt identity and causal snapshot revision. Other item flows currently contribute observed inventory increases rather than complete gross receipt telemetry.

Snapshots are deduplicated by account, source revision and compact/detail phase. Grant and battle events require stable identities. The archive retains up to 1,000 events per account and 6,000 globally, with cursor-gap reporting; deduplication is bounded by retained identities. It uses one locked SQLite connection, WAL, NORMAL synchronization and atomic snapshot/event-state updates. A bounded local fixture with 500 item balances measured approximately 27 ms per snapshot, down from 64 ms before reducing connection/transaction overhead; this is local storage timing, not a game/network benchmark. SQLite NORMAL may lose the most recent transaction after an operating-system/power failure; it does not promise synchronous durability against power loss.

Only allowlisted public fields persist. Raw RPC packets, credentials, session records and nonces are excluded. Schema/malformed-value, account filtering, replay and retention behavior have focused tests. The existing local helper host/origin checks also protect `GET /api/telemetry-history?after=…&limit=…&account=…`.

## Chart semantics

- Credits, crystals and ship materials gained are cumulative observed increases since each account's own baseline. Starting balances are never earnings. Structured confirmed balance deltas preserve separate gains and spending when available; otherwise positive net snapshot changes are a lower bound because activity between observations can cancel out.
- Total energy is the observed balance. Energy gained and spent/lost accumulate separately by energy type so a refill in one pool does not mask spending in another. Natural regeneration or unobserved activity can still hide gross flows between snapshots.
- Quest progress accumulates positive changes of stable task IDs. Claiming/removing a task does not subtract progress. Counter resets establish the next starting value; existing progress of a newly observed task is not invented as historical gain. The unit is task-counter increments, not a count of completed quests.
- Player level is clamped to 85 and remains flat at that cap. Account histories and baselines are independent. Multi-account level summaries show a range rather than adding levels.
- Items collected are positive inventory changes and verified grants. Causal receipt revisions and unmatched snapshot credits reconcile a receipt with its resulting inventory increase. Negative inventory changes do not reduce lifetime collected counts. Missing metadata displays the item ID. Per-item history and category filters show at most 50 rows at once.
- Collection rate is observed item units divided by five minutes, grouped into five-minute UTC bins. The current bin is partial. It is not an estimate of an unobserved historical rate.

Browser caches persist across reloads. Existing snapshot-only browser history migrates without inventing initial gains; historical quest increments without stable task IDs remain unavailable. The helper archive is preferred per account when available; other accounts retain their browser-only history. Clearing the browser cache leaves the helper archive intact, so it can be restored. Neither action resets game counters. Offline/missing/expired intervals are labeled incomplete. Graphs use actual timestamps, step changes, gaps over 15 minutes and at most 180 plotted points per account/metric. Unchanged hidden or visible charts are not rebuilt.

The browser fetches only local history while Statistics is visible, at most once per five seconds and three bounded pages per pass, using a persisted cursor. This does not call the game. A helper without the new endpoint falls back to browser snapshots and labels that limitation.

## Combat audit

The current public account snapshots expose some Galactic War/Conquest battle counters. Those remain labeled **Tracked battles**, not a comprehensive lifetime mission count. Existing `BattleStart`/`BattleFinish` request/response log messages do not prove kills, damage, healing or debuffs. Some battle code constructs result payloads, and `journey_statistics_capture` reconstructs local runtime counters; `journey_finish_request.preview_terminal_finish` is explicitly offline/non-submittable. None is an authoritative confirmed public combat-event feed.

Consequently kills, confirmed battles/wins/losses, damage dealt/taken, healing, debuffs, buffs, assists, revives, critical hits and turns display **No confirmed data** until an authoritative producer supplies identified `confirmed-battle-result` events. The extensible Python/JS schema validates and deduplicates those events but does not manufacture a producer or zero-fill missing metrics. No faction/unit combat breakdown is currently claimed.

## Verification and activation

Deterministic tests cover separate baselines, gains/spending, energy pools, task disappearance, stale snapshots, account switching, receipt/inventory reconciliation, late/replayed receipts, unknown items, malformed combat data, archive replay and retention gaps. The staged browser fixture verified 30 credits gained, 2 quest increments, 10 items collected once despite a matching receipt, unknown combat state and separate second-account history, with zero game requests or mutations.

The current companion is busy. Its running Python process must safely load the new hooks before durable collection begins; the newly added route requires a companion restart. Do not interrupt an active account job just to activate these changes. The staged statistics build is separate from the running audio test build and has not been published or deployed.
