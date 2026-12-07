# Original round-start observers

Build0.41.1 GameAssembly SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

RoundStarted is a BattleFsmController Action at fieldE0. Its add/remove
methods are19A9280/19A9320. A direct-call scan over executable sections
finds two add callers:

| Subscriber | Registration site | Native behavior |
|---|---|---|
| BattleConditionPriorityController.OnRoundStarted | Initialize172E550 | OnRoundStarted172F5C0 tailcalls172F670 with native START_OF_ROUND2, protocol STARTOFROUND3, and null associated unit. No other prework. |
| CountDownHeadlessTimer closure OnRoundStarted | StartTimerWithEndTime11DE19D | Closure11DE7A0 updates decimal currentRound field10 using increment3BEBB20, then returns. It does not itself test timeout or finish the battle. |

The checked native add uses Delegate.Combine3BD4570, a type check and an
atomic update of fieldE0. Candidate inline atomic updates to fieldE0 were
also mapped to owning source methods. The battle-FSM candidates were its
own add/remove accessors; other identified candidates belong to unrelated
view/domain events with the same numeric field offset. This is source
inspection, not capture of an actual runtime invocation list.

Initialization order is not equivalent to a fixed list for every mode.
Priority registers during InitializeBattleControllers through
Priority.Initialize at19AE0E6. The timer registers when its StartTimer path
runs; PvE.OnBattleStart1991730 calls the supplied timer only for a positive
resolved limit (1991892..1991968). Simulation.OnBattleStart1996A40 delegates
to the wrapped battle type's slot48. Actual timer admission and registration
order must follow the configured native initialization path.

The timer's TestForTimeout closure11DEB90 is separate game-loop work. It
compares currentRound with maxRounds; if currentRound>maxRounds it stops
the timer and invokes its finished callback. Its scheduled update/token
ordering and complete deadline arithmetic are not implemented by merely
incrementing currentRound from ROUND_START.

CountDownHeadlessTimer.StopTimer11DE660 removes only its game-loop tokens
and clears fields18/20. It does not unsubscribe RoundStarted. Consequently
IsActive=false alone does not establish an absent observer. A priority-only
round-start implementation needs explicit evidence that no timer observer
has been registered, or must retain the stopped observer's counter updates.
Do not silently omit a timed battle's headless timer callbacks.

Private source evidence: round-PriorityStarted.asm.txt,
round-HeadlessTimerStarted.asm.txt, round-HeadlessTimerStart.asm.txt,
round-HeadlessTimerTimeout.asm.txt, round-HeadlessTimerStop.asm.txt,
round-PveOnBattleStart.asm.txt, round-SimulationOnBattleStart.asm.txt,
round-start-subscription-sites.json and round-inline-E0-owners.json under
work/analysis. No game-process or account actions were used.
