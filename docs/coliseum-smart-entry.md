# Coliseum roster and daily entry

Smart Complete's selected Coliseum activity runs on every account in its submitted scope using saved sessions. The official game is not required to stay open.

The activity chooses the current boss and native tier, validates the mission's free entry requirements, and selects an eligible saved squad or a new squad from released owned Era units and unexpired loaned allies. It uses Era levels when comparing units. Saw Gerrera requires a full Rebel Fighter team.

When Apply upgrades is enabled, owned Era units are leveled with held Era currency and materials. Named affordable Era lessons take priority, then remaining resources are balanced between the selected owned units. Each unit uses one level-up request. Loaned units are not directly leveled through that RPC.

The helper submits a **minimal client-reported loss with one point**, using the returned battle data and encounter identities. It does not run a turn-by-turn combat simulator or claim boss damage, a victory or an optimized score. Today’s exact native shard leaderboard provides the numerical score and rank. The closing account snapshot separately confirms participation and relevant quest changes.

One baseline report is sent per invocation. Identical minimal reports cannot improve a score, so the remaining attempts are preserved. The native catalogue supplies the free limit for the boss and tier. Current Rogue One bosses allow 15 at tier one, 10 at tier two, and five at higher tiers. Paid attempt resets are not purchased.

Smart keeps its two full account snapshots. Squad upgrades and attempt counters use accepted receipts and native updates between them. The leaderboard lookup adds a small read request. It does not download the account snapshot. Direct grouped Coliseum actions reuse the group's opening snapshot as well.

Dailies stay first. A selected Coliseum daily uses this entry owner, and later quest passes share its pending result. An unselected optional Coliseum activity is not reintroduced by nested quest passes.

A private credential-free journal records attempts before entry and before result submission. Lost replies or cancellation block replay for that account, boss and day. Final verification never substitutes historical boss best scores for today’s leaderboard. Already-ranked accounts can still prepare their roster without spending another attempt.

Offline coverage includes native receipts, failed and lost replies, identity and day changes, exact caps, loan eligibility, duplicate prevention, owned resource budgets and eight simulated accounts with two account reads each.

Live verification is recorded separately in the chat workspace under outputs/coliseum-live-*.json.

## Live verification on 15 December 2026

A Coliseum-only Smart Complete check used saved sessions while the official game was closed. Seven accounts have a positive daily leaderboard score of one. The helper also confirmed the permitted Era upgrades from server receipts and the closing account snapshot. No crystals were spent.

| Account | Daily score | Rank at check | Full snapshots in group run |
| --- | --- | --- | --- |
| Brill Adrien | 1 | 557 | 2 |
| C3pee0 | 1 | 567 | 2 |
| Doughpot Slimo | 1 | 563 | 2 |
| HandoCumriseian | 1 | 588 | 2 |
| HandSolo | 1 | 599 | 2 |
| Sebulbah | 1 | 541 | 2 |
| Wonky Greaseburger | 1 | 538 | 2 |
| Shahnit Sleemo | Not checked | Saved login expired | 0 |

Brill's initial single-account check posted his entry, then the group check retained it with no additional attempt. The other six successful group accounts each posted one entry. The group operation log has fourteen GetInitialData requests, no gaps, and zero fallback reads. All seven completed account reports independently record two full account reads.

Shahnit failed the session validity check before any account snapshot, upgrade or battle. His account remains saved. A fresh login and relink are required before his verification can continue.

The current feature provides minimal client-reported score entries and roster preparation. It does not optimize boss damage. This scoped check does not establish completion of unrelated Smart activities.

The frontend production build passed. The focused offline suite passed 131 checks. The implementation is committed on local main.

Finalization also settles confirmed Coliseum entries and quarantines pending GAC defense saves when the closing snapshot reveals a separate resource or defense mismatch. The original failure remains visible, and this failure branch sends no reward mutations.

