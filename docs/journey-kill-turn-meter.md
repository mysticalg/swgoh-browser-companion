# Original Culling Blade kill and turn-meter integration

The original tier0 `specialability_vader01` graph now has connected offline regression coverage for its lethal path, extending the previously tested retained damage context. This increment adds verification and continuous-integration coverage; it does not enable a new live encounter runner.

The original `trigger_extra_turn_self_ENEMYKILLED` module listens for kill condition17 and executes `refill_speed_self`, whose SPEED_FILL multiplier1.0 gives100% turn meter (raw meter1000). Despite the module name, this is a meter grant, not evidence of an unconditional bonus-turn queue.

Five integration checks run the original graph with seeded evasion/chance/damage decisions, not supplied hit/kill outcomes:

- A lethal selected-target hit installs and fires the kill handler once, updates the actual kill statistic, and gives1000 meter before death animation completion. A surviving opponent keeps the encounter active.
- Controlled native death-wait profiles and real FSM view projections finish the death callbacks, continue counters/end-of-turn, expire the temporary handler, and preserve the earned meter.
- A repeated death request neither repeats the kill statistic nor grants meter again or consumes RNG.
- A nonlethal hit grants no meter; its handler expires at the turn end.
- A genuinely evaded seeded hit changes no health, kill statistic or meter. Missing death-driver input rolls back the lethal graph atomically.

The two documented seeds exercise distinct native random branches; they are offline test inputs, not chosen account battle seeds. WaitProfile(.15,.7,True,0), fresh blackboards and no-op presentation observers are explicitly controlled fixture inputs. They do not establish arbitrary enemy prefab timing, runtime observer availability or whole-encounter parity. No original instructions were newly executed for this verification increment; existing audited component implementations are being integrated.

Full encounter readiness remains disabled. No account requests, energy/material/crystal consumption, synthetic win submissions, or live quest-counter advancement occurred in these checks. Complete automatic mission/quest encounters remain part of the active goal.
