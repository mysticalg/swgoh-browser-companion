# Native evasion phase and cache verification

`python tools/verify_journey_evasion_phases_native.py --cases 20000` ran the
original RollTargetEvasion18D3060 method against controlled targeting results,
module lists, collections, notifications and the evasion predicate. All20,000
phase/cache comparisons passed, including51,428 ordered RNG draws.

The original outer target loop, inner three-apply-type loop, chance-mechanics
gate, passed masks, per-apply-type evading cache and once-per-target
DODGEDPOSTEVASIONEVAL reporting execute as copied native instructions. Cases
include0..6 targets,1..6 modules, repeated module types, overlapping typed
target lists, allies that bypass draws, enabled/disabled chance mechanics,
and deterministic0/50/100-percent controlled evasion predicates.

The comparison checks callback/check ordering, cache contents, passed masks,
ordered draw records and final RNG state. It independently supports the phase
ordering in journey_evasion.evasion_prepass, rather than only checking the
isolated CheckTargetEvasion arithmetic. Source GameAssembly is hash-checked
against build0.41.1 SHA256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.

Collection implementations and notification/predicate callees are explicit
fixture hooks. The predicate consumes a controlled local JavaRandom stream;
the original probability arithmetic has separate native verification. This
run does not verify native GetStatValue, original collection internals,
ability target qualification, full damage/trigger scheduling, or live quests.
It opens no game process and makes no account requests.
