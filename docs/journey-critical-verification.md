# Critical-hit calculation verification

`python tools/verify_journey_critical_native.py --cases 100000` completed with
zero mismatches against the original `ProcessCritChance` function at
RVA `13DAE10`, length `3FB`, from GameAssembly build 0.41.1, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

The verifier copies the hash-checked function into isolated process memory.
It supplies controlled stat values, levels, constants and initial RNG state.
One observation hook records the calculated chance before the original RNG
loop and executes the displaced instruction. Original arithmetic, branches,
constant-family selection, RNG arithmetic and final comparison remain intact.
No game process is opened and no account requests or mutations occur.

The 100,000 cases cover 33,333 physical, 33,333 special and 33,334 unmitigable
decisions. All 66,666 calculated chances matched float32 bits exactly; every
critical result and final RNG seed matched. Captured native constant families,
distinct randomized constant families, differing levels, negative and large
rating/percentage inputs, and integer-percent boundaries were exercised.

The current `critical_chance`, `critical_roll` and `unit_critical_chance`
functions matched these inputs. In particular, the native formula caps the
rating/percentage term before level/base additions; it does not finally clamp
the result to [0,1]. The draw is `nextInt(100)` and the comparison is strictly
`chance * 100 > roll`. Unmitigable damage returns false before a draw.

This checks selection of internal stats 14/15, 22/23, 28/29 and 40/41 against
their protocol mappings. `GetStatValue` itself is replaced by a controlled
fixture query, so this does not independently verify stat aggregation or
persistent modifiers. It also does not establish battle-stream RNG call
order, damage scheduling, Thermal Detonator lifecycle, automatic encounter
completion, or live quest-counter advancement.
