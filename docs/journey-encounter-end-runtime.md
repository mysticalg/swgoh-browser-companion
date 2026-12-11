# Connected character encounter cleanup

`journey_encounter_end_runtime.py` binds original character round-end behavior
to actual `CombatRuntime` state at both normal State39 and terminal State44.
State44 does not require the normal turn tail's `pending_owner`: a lethal
opening move reaches it through the death callbacks and immediate State42.

The original EndRound implementation increments round/player/opponent counts,
conditionally records the current native UnitDO identity, advances record index
even with recording disabled, dispatches grouped ENDOFROUND2 then ROUNDCOUNT1,
and performs native cleanup checks. The adapter uses the configured native
statistics identity rather than assuming the runtime key is UnitDO.Id. Record
callbacks receive the transactional runtime so a later failure does not leave
an external partial round record. Unknown removal/unload operations still fail.

Only terminal State44 calls PvE OnEncounterFinish before requesting45. Normal
State39 requests40 and does not invoke an encounter-finish callback. The queued
update regression now uses this binding on each normal turn and verifies the
record index reaches2 after two actual turns.

## Verified PvE module behavior

Original `BattleControllerPveModule.OnEncounterFinish` at `1991E30` reads
`_timeRanOut` at48 hex and `_timerSource` at4C hex. Unless timeout is true or
the source differs from ENCOUNTER2, it calls `ICountDownTimer.StopTimer` (slot3)
and `IBattleView.HideTimerLabel` (slot89). Mission1 and undefined0 return.
Both the enum values and interface method ordering were read from original
loaded type metadata. `NoOpBattleView.HideTimerLabel` resolves to the actual
empty routine `BBB6A0`. This is not an assumed empty generic module callback.

The timer-stop callback must operate on the transactional runtime. Missing
actual stop behavior is rejected before round processing. An enabled round
record filter likewise requires actual timestamps and record storage.

State45 uses the original no-op cinematic controller's synchronous branch of
ResolvePendingEffectCutscenes19B2C80 and requests46. State46 uses the synchronous
BattleLayout.ResetCameraPan branch when the pivot is absent/not alive or the
camera was not panned, then requests47. A real panned camera requires its actual
asynchronous completion. Unlike State41, State46 does not set a headless frame
skip or request29.

## Evidence and remaining work

Five offline tests cover the original lethal ability graph through actual
death waits, terminal status, State42, round-end44 and presentation45/46 to47;
source timer behavior; actual native record identity/timing; record/counter
rollback after a late timer failure; and an unsupported real camera callback.
The queued update tests separately exercise the shared normal State39 path.

These are controlled local battle fixtures, not live quest progress. Native
State47 common cleanup, recovery, encounter routing/loading, final-state and
statistics capture, result submission and server-counter verification remain
required before Smart Complete can run these Journey combat quests. No battle
finish, invented win, quest count or account spending is produced by this module.


## Runtime-bound State47 routing

journey_encounter_route_runtime.advance_encounter_route now binds the source
routing primitives to CombatRuntime and the shared queued dispatcher. It requires
actual mode encounter ID/count and complete contiguous bucket metadata, current
encounter-over observation, terminal runtime state, no pending death work, and
an explicit PvE finish profile. It never treats the length of a partial battle
packet as the campaign encounter count.

The source common order is preserved: mark EncounterOver, reset time scale,
turn off manual targeting, shut down pause, hide messaging, and invoke the
actual modeled PvE OnEncounterFinish again (independently of State44). Common
controller callbacks must be supplied as real synchronous transactional model
operations. Effective status/override is read afterward. Recovery executes the
existing native seeded recovery/reaction implementation; it is never an empty
success hook. The mode ID/count are read again after recovery, while retaining
the previously selected terminal status, before increment/continue selection.

Continuing victory binds clean_player_carryover to actual player controllers,
action states, bonus dictionaries and captured queues/recently-summoned flags.
Ordinary players reset action counts/state/bonus counts; recently summoned
players preserve them; every player's queue clears. Health, protection, meter
and cooldowns are preserved except for the separately executed recovery.
The runtime retains the native effective route status for record callbacks.
Record/audio/EncounterEnded/event operations remain explicit required callbacks,
not defaults that claim implementation by returning done. The diagnostic tests
exercise those callback contracts; they do not prove native audio/event/record
implementations or live capture of the common controller operations.

The shared dispatcher accepts post_encounter_observer for these actual inputs.
It can execute47 and stop before the selected51 (another encounter),50 (final
victory),49 (defeat) or48 (draw) inspection boundary. The native final ID increments
even beyond the last encounter; core victory is not set by47. Next-wave loading
and terminal BattleEnd/result transport remain unsupported.

Validation: 52 focused route, shared-update, recovery, stage, cleanup and reload
checks passed; the six route tests passed again after final observation cleanup.
Controlled native-graph fixtures verify real healing, unchanged cooldown/meter,
carryover and recently-summoned exceptions, final/continuing routes, repeated
module finish, post-common override precedence, missing-hook/metadata guards and
rollback after a late record failure. These are offline model integrations,
not live quest-counter advances, final wins, rewards or native-client parity.
No account resources were spent.


## Native terminal outcome stages

The runtime router and shared dispatcher now execute native queued48/49/50.
They require the outcome route already selected by State47, reject a missing or
mismatched route, and refuse pending death work. State50 additionally requires
the actual incremented mode ID to be beyond the recorded encounter count. There
is no desired-win/status parameter. Continuing encounters cannot enter this path.

Source ProcessState jump handlers19AB263/19AB27F write core DRAW3/DEFEAT2 and
queue134. The victory handler writes core VICTORY1 at19AB29F, then calls actual
ProcessEncounterRecovery1D84720 at19AB2BE, and queues134 at19AB2CE. The binding
preserves that order and performs recovery a second time after State47. It does
not increment the encounter ID again, deduplicate recovery, send a result or
mark full_encounter_ready. Stage134 remains an explicit unsupported result-lifecycle
inspection boundary, including final-state/statistics capture and transport.

Validation: 66 focused route/update/stage/recovery/retreat/reload checks passed.
A source-backed local lethal fixture passed through47/50 to queued134, healing
5000 to6000 to7000 with two actual modeled recovery passes. Recovery conditions
observed core status1 during the second pass. Defeat/draw neither heal nor use
the victory path. A missing recovery implementation rolls back the core write
and queued state. A missing route, mismatched route or continuing encounter
cannot request this as a fabricated victory. These are offline model tests;
no live battle result, quest-counter advance, reward or account spending occurred.
