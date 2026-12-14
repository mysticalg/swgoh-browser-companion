# Official-game Grand Arena attack verification

`grandArena.attack-status` checks the fresh account and native tournament type
10 within the existing exclusive helper queue. It records an in-memory baseline
for the account, event, match, round, deadline and opponent. It reports reachable
targets, locked quest squads and exact saved Grand Arena objective states.

Play combat in the official client. After the client accepts Submit,
`grandArena.attack-status` with `{"verify":true}` checks fresh native data. An
increase in a defense squad's successful_defends proves a loss; an increase in a
zone's defeated_squad_count proves a cleared squad. Missing targets, unchanged
target counts, receipts alone and quest gains alone never prove a battle. Saved
quest deltas are independent evidence and already-claimed flags do not count.

The browser's Activities panel exposes both checks. This feature does not
automate official-client controls, simulate turns, submit synthetic wins, or
claim rewards. Existing client-reported quest and participation actions remain
separate. The legacy participation path now also requires changed tournament
battle evidence and no longer counts a rejected request as a completed attempt.

Live check on 2026-12-14: Shahnit Sleemo, match 3 (displayed Round 3), against
Dark SebiRouxe. A real official-client attack on the 118,198-power bounty-hunter
defense ended in defeat and was submitted. The client returned 10 First Attack
banners; its target showed Battles: 1 and the account score became 10–0. A fresh
helper status independently confirmed successful_defends +1 on
`4zone_phase01_conflict02_duel01`. Gain Unique buffs in Grand Arena advanced
1/20 → 2/20. No Grand Arena objective was ready to claim. Protection Up and
Retribution did not advance. No native win, cleared territory or reward claim is
asserted. Combat was operated through the installed official client's UI;
the helper sent read requests only for this verification.

The user-started eight-account Smart run was cooperatively cancelled before
combat. The helper was neither killed nor restarted; eight saved accounts were
still present after verification. The protected unfinished worktree was unused.

Territory War signup can now skip its two lookup RPCs when its fresh initial
snapshot positively establishes every returned current event is already joined
or closed. It matches exact native event-instance/map IDs, own participant
records, phase and deadlines. Missing, old, ambiguous, conflicting or potentially
open evidence still uses fresh lookups. Absence of events is never a cached skip.
