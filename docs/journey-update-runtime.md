# Native headless queued-state updates

`journey_update_runtime.advance_update` connects the admitted state handlers to
the original queued-update loop at `0x19A9B30`. This is local battle execution;
it does not send a battle finish or claim account quest progress.

The source is build0.41.1 `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

| Source checkpoint | Implemented behavior |
| --- | --- |
| `19A9B40`–`19A9B59` | Stop on queued-state sentinel1, loop-suspension byte80, or state0. Re-read the live suspension gate between callbacks. |
| `19A9B5B`–`19A9B77` | Copy queued state100 into current state104, write WAIT1 into queued state, then invoke the actual state handler. |
| `19A9B7C`–`19A9B85` | After the handler returns, inspect byte108. If set, clear it and end this update, preserving the queued continuation. |
| `19A9B96` → `19B7440` | Diagnostic tail. Admission requires its context configuration byte1CD disabled; the enabled diagnostic path remains unsupported. |
| `1ADB5D6`–`1ADB600` | The synchronous headless camera completion sets byte108 before requesting State29. The queued update yields after that handler, rather than discarding State29. |

`TurnMachine.processing_state` is Python callback scope, not a new native field.
It lets the existing transactional component APIs distinguish a queued direct
call from an actual handler invoked after the native WAIT1 write. Callback
scope is cleared after each completed handler. Failed handlers roll back the
whole update. A configurable dispatch limit prevents an unbounded bad-state
loop; reaching it fails without committing state.

The update adapter admits functional state dispatchers. A missing handler,
immediate encounter-end request, asynchronous callback or unimplemented death
path does not become a fabricated successful continuation. This still needs
the complete battle input/configuration and encounter/result executors.

## Validation

`python tools/verify_journey_update_native.py` copies and executes the original
107-byte update-loop body after checking the installed binary hash. Only its
ChangeState callback and disabled diagnostic tail are controlled hooks. Across
2,000 cases there were zero differences: 657 state dispatches, 256 frame yields
and 979 initially suspended updates. Cases compare current/queued state,
callback-visible WAIT1, live suspension changes and skip-flag clearing. This
does not validate the hooked battle state handlers or enabled diagnostic tail.

Six runtime tests include two consecutive headless updates running native
States29,30,31,32,33,34,35,38,39,40,41. Actual seeded Zaalbar graphs damage both
sides on their respective turns, real counter/cooldown/round callbacks run,
and each update yields with State29 queued and byte108 cleared. Additional
tests cover asynchronous WAIT1, suspended updates, callback-triggered
suspension, late-failure rollback and dispatch limits. The controlled fixture
has no active leader and no lethal result; these are not live battle proofs.

## Objective-directed player input

The shared loop now accepts a native-tag objective provider and binds the
[player choice policy](journey-player-policy.md) to its actual opening auto
setting. It selects current-rank ready graphs and executes them through the
existing native opening pipeline, with observed local counter deltas and
whole-update rollback. This replaces the need for a hard-coded player move in
admitted offline runs; it does not enable account submission or prove live
quest completion.
