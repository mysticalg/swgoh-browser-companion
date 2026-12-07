# Connected native turn opening

`journey_opening_runtime.advance_opening_state` now consumes actual pending
States31–34 over a transactional copy of `CombatRuntime`. It binds the existing
native-source helpers to current unit/action state, the actual battle RNG,
complete turn/category statistics, real START_OF_TURN effects, target selection,
move execution and turn evaluation. It has no transport or account side effects.

The required `OpeningStageProfile` admits ordinary characters, no-op view/game
events, disabled presentation deltas and an unstarted timer. An explicit
`BattleSpotlightNoOpController` is also required. Initial nullable targets and
empty move queues come from `configure_opening_runtime`; unknown resumed queues,
unit classes or current controllers remain guarded.

States31,32,33 preserve synchronous standard-character panning, the leader-phase
completion boundary and game event7 respectively. An empty leader phase is
allowed only with no active leader entries and no ignored/unverified leader
selection blocker. Nonempty contexts require a functional leader executor; this
adapter admits only exactly one synchronous completion, not an invented async
completion. Later turns still pass through the genuine phase.

State34 resets actual bonus counters, counts the actual actor's turn and native
category streak, writes READY/awaiting/empty queue before consuming even a
bound1 action RNG draw, executes START_OF_TURN and then calls the functional
target selector. It records that returned nullable target on the captured actor.
The FSM's `CounterAttacksPending` field is also the native damage counter gate:
it becomes true before START_OF_TURN and the adapter preserves any counters
queued during those effects for the real later State35. It does not discard a
start-of-turn queue when the normal move provider takes ownership of the frame.
The automatic opening path resets fill before overflow, hides/shows no-op view
boundaries and invokes a functional move provider. Paralysis/flee skips the
provider and reaches the real evaluator; a dead actor requests native State36
or37, with terminal status gates preserved. The wrapper does not automatically
declare State35 or a successful move.

The provider receives the shadow runtime and can call the split native opening
move API. A provider's transaction can replace runtime dictionaries, so the
adapter reconnects its references and refreshes health/targets afterward. This
preserves genuine move/death state rather than overwriting it with stale helper
copies. Late failures roll back RNG, statistics, effects, targets and requests.

Nine focused regressions cover native prelude order, leader guards and actual
completion, the real basic-damage graph through RNG/stats/target/evaluator,
paralysis, dead-opening routing, late rollback and nested provider replacement.
The real basic case uses `execute_seeded_native_opening_move`, including the
source onFinish callback and pending State35; its target comes from the genuine
supported native target-selection model over actual opposing controllers.
These are offline engine cases; they establish neither a full battle nor a live
Thermal Detonators quest-counter change.
