# Dead opening-turn continuation

`journey_death_turns.continue_dead_opening` executes the admitted dead-current-
unit branch of native state37 through its call to the existing turn evaluator.
It does not merely record that state37 was requested.

`CombatRuntime.continue_death_finished_turn` now consumes the requested37,
executes this helper and calls the existing runtime turn evaluator atomically.
It records the native UI notification boundaries through its headless adapter.
Four integration regressions cover actual continuation38, terminal42, view
readiness waiting, duplicate prevention and rollback of failed evaluation.
This is a connected handler, while automatic full death completion and the
downstream state scheduler remain unfinished.

The original ProcessState jump table19ACA10 maps state37 to19AAF68, which
calls ResetSpeedForCurrentUnit19BAB10. That method sets current unit fill0
through SetSpeedFill (including its view-status notification), then resets
overflow0 and tail-calls StartPlayerUnitMove19B1B60.

The continued handler performs these writes/callbacks in original order:

1. Set unit speed_fill0 and notify status while old overflow is still visible.
2. Set unit speed_overflow0.
3. Set the machine move-started latch (RoundState.move_started).
4. Call CombatTypeModule.HideCurrentUnitMessaging, interface slot18.
5. Call IBattleView.StartAbilityExecution, interface slot40.
6. Set machine last unit to the native current unit.
7. For nonpositive HP, clear AwaitingOpeningMove and immediately invoke
   EvaluateTurnConditions19B8340.

The helper requires a matching dead current unit and an unconsumed opening-
move latch. The caller owns death completion and the pending-state scheduler,
and must wrap this operation in its normal transactional boundary. UI and
evaluator callbacks are explicit synchronous inputs. A living revived unit's
restart path remains outside this helper.

`tools/verify_journey_death_turn_native.py --cases 10000` matched all10,000
cases against copied original reset/start methods, including callback-visible
fill/overflow, move-started/last-unit ordering, awaiting-opening clear and turn
evaluator invocation. It also checks the actual state37 jump-table branch.
Allocation, messaging, views and evaluator are controlled observation hooks;
the fixture uses the real native dead branch. Source hash is
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.

The real evaluator selects the next state; this helper does not assume38 or
manufacture END_OF_TURN. When the evaluator selects38, the original subsequent
chain is:

- State38: ProcessCooldowns19B2430, then closure1ADAFE0 schedules39.
- State39: EndRound19B2700, then that closure schedules40.
- State40: ResolvePendingEffectCutscenes19B2C80, with a continuation callback.
- State41: ResetCameraPan19B9730, with a continuation callback selected by
  core state.

Those downstream handlers must be connected by the automatic driver. Neither
this comparison nor the focused regressions establish the complete FSM,
stage transitions, callback scheduler or live Journey completion. No game
process, account resources or server battle results are accessed by the tool.

## Round cleanup does not delete ordinary completed deaths

EndRound19B2700 increments counters and calls RoundEnded subscribers before
clearing the move-started latch. Its cleanup section at19B29F0..19B2B9A has
no generic HP/dead/killedBy test and does not clear death attribution:

- Native SHIP1 (protocol2) loops AllUnitControllers in native order and calls
  UnloadUnit1D7F6B0 only for controllers with UnloadOnTurnEnd22E=true.
- Native CHARACTER0 (protocol1) skips that entire asset-unload loop.
- Afterward, either combat type removes only the current unit, and only when
  its RemoveOnTurnEnd22F flag is true, through RemoveUnitFromBattle1D81970.

Thus ordinary dead main characters with completed death callbacks remain in
the lists when no applicable cleanup flag is set. Presence of a completed
death latch is not itself a reason to reject EndRound or to delete the latch.
New deaths/revives triggered during RoundEnded still need their lifecycle.

`round_cleanup_operations` reproduces these candidate predicates and order;
it does not perform asset unloading, list removal or pretend their callbacks
ran. Callers can admit the empty-operation case while guarding nonempty
operations until those paths are implemented. The dedicated tests cover dead
character retention, noncurrent removal flags and ship unload/current removal.
