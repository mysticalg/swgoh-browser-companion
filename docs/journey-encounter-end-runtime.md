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
