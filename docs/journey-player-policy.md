# Objective-directed player moves

`helper/journey_player_policy.py` chooses an available native player ability
for an ordered set of native effect/ability counter tags. This is the helper's
automation policy, not a reconstruction of the game's default automatic AI.
It consumes no selection RNG and never writes a quest count or account result.

## Inputs and eligibility

The shared update accepts `player_move_provider=None` plus an actual
`player_objective_provider`, an explicit `allow_player_basic_fallback` boolean,
and optional `player_context_provider`. It binds the policy to the same actual
`opening_options.auto_status` used by the native opening stage. A separate
player move callback cannot be supplied simultaneously.

Contexts come from the retained validated native input adapter or explicit
complete primary/special captures. Membership, rank and current cooldown must
match the runtime. Missing cooldowns, stale captures, unknown grant flags and
ambiguous contexts do not default to ready. The actual current player, opening
latch, character ownership, living current enemy, action budget and installed
effect identities are required.

Eligibility follows the ordinary-character subset of `CanPerformMove1C46E60`
(build0.41.1): raw health, paralysis, fled and action budget at
`1C46EAB..1C46F04`; regular special readiness/grant at `1C46FA9..1C46FC4`;
curse/ultimate distinction at `1C46FDA..1C47010`; blocking-effect query at
`1C47010..1C47046`; the player BASIC_ONLY2 gate at `1C4704B..1C47062`.
Ultimate, selected-ally, live forced/granted context mutation and unsupported
graph operations remain explicit guards. The source is retained in
`work/analysis/npc-eligibility.asm.txt` outside the published repository.

## Choosing and executing

Each `ObjectiveCounter` specifies `effects` or `abilities`, the game's actual
descriptive tag and a nonnegative remaining count. Objective order is priority
order. Completed counters contribute zero. Duplicate counters are rejected.

The policy validates each actual active ability at its current rank. It counts
potential qualifying targets of directly executed effect roots using current
native target/category/stat/immunity rules. A persistent handler root itself is
attempted at initial application even when it also registers future triggers;
its future children are not traversed to advertise additional coverage. Ability
objectives use actual ability descriptive tags. Contextual skips, chance rolls,
evasion, damage and later triggers can change actual execution, so potential
coverage is explicitly not reported as achieved progress.

Lexicographic priority chooses the best useful ready graph, retaining captured
context order on ties. If no useful graph exists, a supported primary may be
used only when basic fallback was explicitly enabled. Otherwise the turn stops
with diagnostics. The actual upstream enemy target is retained; this does not
bypass taunt or add unverified manual retargeting.

The chosen graph runs through `execute_seeded_native_opening_move`, then emits
the native move notification. The trace records actual local counter deltas
separately from predicted potential. Pending counter/death/round stages remain
real subsequent states. The enclosing shared update rolls back late failures.

## Verification and remaining work

Offline original-graph checks exercise Zam's Thermal Detonators, Anakin's
Offense Up on six actual allied controllers, and Cal's rank-specific Overhead
Slash changing both Armor and Resistance while counting one Defense Down
attempt. Checks also cover cooldowns, BASIC_ONLY, grant flags, stale/incomplete
captures, completed goals, explicit fallback, objective priorities and shared
update rollback. These are controlled component/runtime tests, not original
client trace parity or server-confirmed quest progression.

This closes the shared loop's hard-coded player-move gap for admitted graphs.
It does not complete the remaining native initialization, full encounter
mechanics, record capture or live transport/claim integration. Full encounter
readiness and terminal submission remain disabled. No account resources were
spent and no new live quest-counter increase is established by this work.

Additional [effect-objective graph checks](journey-effect-objectives.md) cover
Target Lock, Daze, Ability Block, Expose, Tenacity Down and Protection Up,
including chance failures and later Expose damage. They extend offline native
execution coverage and do not establish new account quest progress.
