# Connected native round and speed stages

`helper/journey_speed_runtime.py` connects the existing source-backed State29
and State30 rules to `CombatRuntime`. It does not call account RPCs, manufacture
quest criteria, submit wins or mark whole encounters ready.

State29 invokes the priority controller's actual STARTOFROUND graph dispatch
with seeded effect decisions, then requests State30. Admission requires the
explicit priority-only subscriber set, a never-started timer and no pending
death, previous turn or skipped-update frame. A stopped timer is insufficient:
its observer could remain registered.

State30 runs the actual encounter evaluator before normal clock selection,
advances current unit fills and speed cooldowns, uses the configured native
random stream for ties and writes the chosen controller into the FSM. It then
preserves the native no-op presentation/event/domain boundaries and requests
State31. The optional displayed turn-order forecast is not implemented, so its
feature must be explicitly locked. Priority queues retain the clock's guard.
Failure rolls back all changed units, random state, lists and evaluator state.

Sources: [State29/30 wrapper](journey-round-speed-wrapper.md),
[original observer audit](journey-round-start-observers.md), and
[native State30 comparison](journey-speed-stage-adapter.md). The latter's
10,000-case reference comparison predates this adapter and does not establish
an original-client full-turn comparison.

`test_journey_speed_runtime.py` has six offline tests. One test executes two
consecutive nonlethal turns through speed selection, States31–34, original
Zaalbar basic graphs, counter processing, cooldown/round callbacks and the
synchronous cinematic/camera boundary back to State29. It verifies that the
next faster enemy actually acts and damages the player. The fixture explicitly
uses no headless frame skip and no active leader; those facts are not inferred
for account battles. Other tests cover a real seeded tie, unsupported forecast,
priority-queue rollback, timer observers and pending frame-skip rejection.

This is not yet Smart Complete battle execution. Complete lethal/death
continuations, full encounter transitions, live input admission
and end-to-end battle result verification remain required. No live quest
counter advancement, reward claim or crystal spending is claimed here.

The subsequent [queued-update adapter](journey-update-runtime.md) now connects
this flow through the real headless frame-yield boundary. Its separate test
executes two headless turns; lethal/stage/result and live-account limitations
still apply.
