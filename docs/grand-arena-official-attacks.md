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

## Automatic Smart phase dispatch

Smart's selected Grand Arena stage now calls `grandArena.automatic`, also exposed
as `grandArena.auto`. Setup retains the existing enrollment/defense path. A
current joined, started and unexpired Attack phase invokes the existing
client-reported quest path with a maximum of one entry. Its squad comes from
unused frozen tournament units, type 55, with exact target-owner and native
event/match/zone/squad identities. Missing supported pending quests sends no
invented outcome. This route is explicitly **client-reported**, not turn-by-turn
combat; it is separate from the official-client battle documented above.

The native BattleStart tournament match (field 7) and BattleFinish match/event
(fields 22/23) are now handled by Smart's receipt projection. The returned event,
current match, map and both participant identities must agree with the admitted
battle. Missing or conflicting context stops subsequent work.

Within Smart, accepted quest outcomes remain pending until its existing final
full account snapshot proves exact saved counter or claim transitions. This
uses two full snapshots per completed run, including the first planning read.
No-progress, rejection, ambiguity and cancellation retain the durable replay
guards. Ready Grand Arena objective rewards alone are selected for pickup;
unrelated ready objectives are excluded from this stage.

If a GAC objective becomes ready only in snapshot two (without an intermediate
challenge push), the finalizer checks the exact player/event/match/round before
reconciling its durable attempt. It then claims that newly ready objective once.
A positive native inventory grant confirms pickup; an empty/unknown/lost grant
remains unverified and is not retried. The resulting profile explicitly combines
the final account snapshot with accepted GAC claim receipts, rather than claiming
another full snapshot. Wrong-player/round tests preserve durable uncertainty.
Known failed defense reconciliation blocks these final claims. A known daily
reset or a typed reset boundary reached immediately before dispatch defers ready
rewards to the next safe pickup, without bypassing the reset guard or escaping
normal two-snapshot finalization.

## Optional native PvP encounter identity and one retained entry

The first bounded automatic live entry on 2026-12-15 returned 6,499 bytes of
typed BattleData: integer seed/index, one encounter, five native enemy squad
cells and five unit states. Its optional BattleEncounter.encounter_id (wire3,
native DefaultValue null) was omitted. The previous PvE-style nonempty-ID guard
stopped before any BattleFinish. It was corrected to accept the native omission
without inventing an encounter ID; the returned encounter_index is retained.

That accepted entry is not replayed. The owner-only `grandArena.resume-entry`
recovery requires the same Session's retained RuntimeError guard diagnostic,
exact attempt/request/receipt hashes, unchanged native account/event/match/round,
every recorded attacker positively consumed, the exact enemy squad locked, and
identical retained/native enemy unit identities. Only a `starting` ledger record
is admitted; `finishing` or later can never resend an outcome. The original
frozen squad must reconstruct the exact start-request hash. A finish remains
client-reported and its saved quests/claims use the same final-snapshot proof.

That retained entry later returned unlocked with successful-defends increasing
from one to two and all five original attackers consumed. It was recorded as
`native-finalized` loss. Recovery sent no new entry and no late finish.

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

Live automatic follow-up on 2026-12-15 completed Gain Retribution, Unique Buffs
and Protection Up. One ordinary Smart GAC invocation used unused frozen Chirpa,
Ackbar, Iden, Hera and Chopper, with one accepted BattleStart/Finish pair and
three accepted native challenge claims. Final saved objective records confirmed
all three claimed; native grants included three Zetas, three Omegas, nine ship
Omegas and 100,000 credits. The full observed operation-log range 40982–41024
had no gaps and exactly two GetInitialData requests, with zero fallbacks.
Independent read verification confirmed the exact enemy target's successful
defends rose from three to four. This verifies an attack/defeat and completed
buff quests, not a native victory or simulated turns.

Subsequent bounded Smart invocations completed and claimed Debuffs, Bonus Moves,
Stun and Dispel Allies, followed by Daze after correcting its description
classifier. All eight newly completed combat objectives were saved claimed.
Their native grants totaled eight Zetas, eight Omegas and twenty-four ship
Omegas. Three quest-completing runs each made one BattleStart/Finish pair,
exactly two actual GetInitialData requests, zero log gaps and zero fallbacks.
An additional scoped Smart pass collected the ready Prestigious Tactical Genius
reward with zero battles, one challenge claim and two account reads. Its final
saved objective was claimed; cosmetic grant fields19/20 remain unitemized by
the generic reward renderer, so no cosmetic quantities are invented.

Only three missing-hero challenges and the territory-conquest objective remain.
Conquest is at three of ten across the achievement, not three wins this round.
Seven more territories are needed and the current map has at most four, so it
cannot complete within this round. No GAC reward remained ready after the
prestigious claim. Native live work is complete; final frontend build/browser
verification and additional latency profiling remain with the parent owner.

## Native frozen ability and participation admission

Native `UnitDO.GetAbilityLevel` RVA `1074f80..1075035` uses a recorded skill
rank minus the ability reference's `requiredSkillTier`, plus one. With no
recorded skill, it instead returns base level one if `IsAbilityUnlocked`
(`1075730..1075881`) accepts the reference. A missing skill record is therefore
not an invented upgrade or automatic evidence the base ability is locked.
The helper binds the exact frozen definition, gear, rarity, ability reference,
skill ownership and required rank; it rejects paid/unknown unlock references.
Effective catalogue indices and recorded skill ranks are reported separately.
Current mutable inventory upgrades are never substituted into the locked roster.

Shield/Retribution criteria use the exact provider/tier common tags. Direct
friendly grants are preferred over older conditional client-reported plans.
Unique Buffs has a separate pinned Ackbar/Vader provider path with actual rare
buff classifications. No synthetic unique-buff tag or blanket buff alias is
introduced. The client-reported count policy is capped at twenty per objective,
so the shared ten-count cap cannot strand an eighteen-count remaining goal.
The remaining Debuffs objective has a separate client-reported cap of one
hundred, matching its displayed target. Other effect objectives retain twenty.
Only final saved quest deltas and accepted claim grants establish completion.

Debuffs, bonus moves/assists, stun, friendly dispels and daze now use exact
reachable native grants from the chosen ability's frozen catalogue tier.
The tracker emits all actual descriptive tags, including `countable_debuff`,
`paralysis_debuff`, `daze_debuff`, `dispel_ally` and `bonus_move` only when those
tags are present on the selected grant. Friendly targets use native wire side2;
enemy targets use wire side3. Unknown references, missing ownership/ranks,
positive status-marker requirements and unsupported target filters fail closed.
Recorded context conditions remain explicit client-reported permitted casts,
not observed native turns. Bonus moves also use native criteria field21,
`player_out_of_turn_moves`. Only actual saved server changes establish which
achievement aggregates these native counters.

Conditional buff fallback providers now use their exact co-reported native tags
and an explicit conditional-execution qualification. Replay fingerprints include
the actual tag set so ordinary/special variants differ, while a percentage
change alone cannot bypass a no-progress pause.

A saved no-progress result pauses that objective and criteria revision, preserving
every consumed unit and the durable attempt. A different quest or corrected
native tag route can be admitted once in a new invocation. Uncertain writes and
rejected entries retain their conservative round guard; no history is deleted.

Native `IsFirstAttackByPlayer` RVA `1ea7700..1ea79d8` checks the HOME duel
attempt-completed flag or an AWAY squad in locked/defeated status. Automatic
Smart uses this current-round evidence to avoid extra participation attacks.
If no quest attack is admitted and the complete native state positively shows
no participation, it enters one unused frozen character with squad type55 and
retreats. This path submits no quest effect counters. Final snapshot two must
show changed native battle results before its durable attempt is verified;
unchanged/mismatched final data preserves uncertainty and blocks replay.

The user-started eight-account Smart run was cooperatively cancelled before
combat. The helper was neither killed nor restarted; eight saved accounts were
still present after verification. The protected unfinished worktree was unused.

Territory War signup can now skip its two lookup RPCs when its fresh initial
snapshot positively establishes every returned current event is already joined
or closed. It matches exact native event-instance/map IDs, own participant
records, phase and deadlines. Missing, old, ambiguous, conflicting or potentially
open evidence still uses fresh lookups. Absence of events is never a cached skip.
