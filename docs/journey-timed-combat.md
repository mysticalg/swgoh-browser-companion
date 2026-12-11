# Timed combat helper steps

CombatRuntime.advance_timed_combat now coordinates the existing seeded combat update dispatcher and timed character-death drivers. Previously callers had to advance every death scheduler separately before resuming combat. The helper can now carry a controlled ordinary PvE encounter from live runtime HP and normal turns through its real lethal/death/end-state path, stopping at the existing send boundary without submitting anything.

This is bounded helper orchestration. It does not establish Unity's component update order, a complete native frame, an automatic clock source or a production Smart Complete encounter runner.

## Explicit inputs and behavior

Each call requires a strictly increasing helper frame index, finite nonnegative captured time/scaled delta, an explicit phase order (characters then combat, or combat then characters), a complete unique observed character-controller order, and the shared combat configuration with a fresh runtime evaluator. Controller membership is checked again between phases. Time cannot move backwards; duplicate frames cannot repeat a turn, RNG draw or death callback.

The current frame time is supplied to native death-start handling before executing either phase. The character phase advances only actually pending native schedulers using their already-configured per-unit wait/tween profiles. Finished schedulers are skipped. The combat phase preserves the current queued/immediate state while death callbacks remain pending, returning a waiting receipt instead of inventing a finish event. Once callbacks complete it runs the existing dispatcher. No exception is swallowed to bypass unrelated unsupported work.

The whole step operates on a runtime copy and commits only after both phases complete. A late unsupported combat observer rolls back earlier death frames, callback state, time/frame bookkeeping, HP/effects, statistics, trace and RNG in that step. Callback implementations must operate on the supplied shadow runtime; this is not a transaction for external I/O.

Receipts show processed character updates, pending deaths, shared-combat receipt and queued state. Pending death waits remain visible as waits. No fixed sleep, hidden retry, chosen victory result or server request is added.

## Verification

Eight tests use the original Zaalbar basic and real seeded player/opponent turn machinery, explicit no-op presentation profiles and controlled WaitProfile(.15,.7,True,0):

- Normal turns progress through lethal damage, death waits, real finished callbacks and encounter cleanup without test code calling the death driver separately.
- A final single-encounter route reaches the headless State93 send boundary with its core outcome derived from actual HP/death callbacks. No sender runs.
- Both explicitly supplied phase orders work.
- Nonlethal steps keep native round/frame yields and opponent move selection without unnecessary character updates.
- Duplicate frames and backwards time are rejected atomically.
- Incomplete/duplicate controller orders, invalid phase order, bool frame IDs, nonfinite/negative/out-of-range times are rejected.
- A late malformed round-record observation rolls back a previously advanced death frame and callbacks.

An initial test fixture's player provider used a separate no-FSM evaluator, allowing its terminal HP state before its configured death animation ended. The fixture now uses the same actual FSM projection for player, NPC, death and shared update callbacks. The helper additionally retains pending combat work until native death callbacks finish. No new machine-code-execution claim is made for this scheduling wrapper; its component mechanics have their separate source/native verifiers.

## Remaining goal scope

Actual current client profile/timing/order acquisition, next-wave State51 loading, other unsupported effects/queues, native finish-sender admission and server-confirmed quest-counter/reward advancement remain unfinished. A simulated first-encounter send boundary does not prove those requirements. Full encounter readiness stays false, Smart Complete's unsupported guards stay active, and no account resources or synthetic wins were submitted for this increment.
