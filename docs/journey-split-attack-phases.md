# Split opening and counter execution

`CombatRuntime.execute_seeded_native_opening_move` connects an actual current
actor's opening ability to its original effects, post-effect callbacks,
AttackFinished conditions, move-state completion, PvE special deregistration
and turn evaluator. The normal counter frame survives until genuine State35.
An existing current-actor frame from START_OF_TURN is preserved, including
its queued counters. StartUnitTurn sets the counter-pending flag before SOT;
ApplyAttackDamage reads that same native FSM byteA1.

`continue_seeded_native_counter_phase` closes that window before preparing
actions, then executes the queued original basic abilities in native enemy
order. Each owner's copied queue is cleared after enumeration. Counter moves
cannot chain more counters. The evaluator decides the subsequent state;
the code does not supply a desired win or force a particular next turn.

Lethal attacks commit only with configured functional death scheduling.
Their actual wait/fade frames and death-finish callbacks remain necessary
before idle evaluation can produce a terminal encounter status. The five
integration regressions cover a real counter graph, Zam's original Thermal
Detonator special and attempt count, special registration completion, lethal
waits followed by evaluator-generated status2/state42, duplicate opening
rejection, and rollback on a late evaluator failure.

Fresh PvE special registration uses an explicit NoOpAudioSystem profile.
The original registration list appends duplicates and removes its first
matching entry. Count-based audio callbacks are retained, including a
deregister against an already empty list. The actor's original basic ability
ID determines special statistics at the native admission checkpoint.

This is local execution evidence. Full account BattleFinish integration,
opening passive coverage, encounter/result completion and live quest-counter
advancement remain required. These APIs do not enable the quest automatically
or submit a fabricated completion.
