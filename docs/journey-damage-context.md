# Damage from retained effect results

Damage modules now receive the actual selected prior result context rather than substituting zero. The module retains the float32 result sum before PRE_DAMAGE callbacks, matching GetContextValue's return captured at13DA04F. Explicit reference/definition indices and the default previous result retain their existing selection rules.

Ordinary damage scales the source factor by1 + contextMultiplier * contextValue. Percentage damage replaces that ordinary source factor with (multiplier + contextMultiplier * contextValue) * int32(maximumHealth). The existing float32 source-factor helper is reused for queriedStat * multiplier + additive. Damage trace entries retain the context value, coefficient and source factor so this input can be inspected.

## Original graphs now exercised

- Finn basic, context tier0: queries its selected target's existing marker count, deals marker-scaled damage, stores the original count in the native blackboard, then applies another marker only while below the original ten-marker limit. Repeated full-graph tests verify counts0/1/2 and the ten-marker limit through eleven calls. The fixtures explicitly configure known fresh empty blackboard limits and the captured epsilon; missing live blackboard inputs are not guessed.
- Vader Culling Blade, context tier0, nonlethal path: queries countable debuffs, dispels clearable debuffs, then uses the saved query at index1 for damage. A controlled original Morgan Elsbeth suppression-companion module adds a clearable but non-countable instance, making the count query differ from the later dispel result. The full original Vader graph uses the former, while leaving other opponents' debuffs intact. This module setup does not establish Morgan's entire unique ability.
- A controlled native-shape percentage-damage graph verifies context scaling, maximum-health truncation and replacement of a deliberately large source factor. It is labelled a fixture, not an original ability clear.

A malformed result index rolls back preceding query/dispel changes, trace and RNG. CONTEXT_MAX_MULTIPLIER damage flags and other unsupported parameters remain guarded. The separate kill-turn-meter integration checks described in [journey-kill-turn-meter.md](journey-kill-turn-meter.md) now exercise the lethal path with controlled death observers; the nonlethal damage test alone does not establish it. Full encounter readiness remains disabled.

## Native arithmetic evidence

The Windows-only tools/verify_journey_damage_context_native.py checks GameAssembly SHA256 be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6, then relocates original instruction spans13DAC07..13DAC19 and13DA35F..13DA3C6 into its own process. Controlled structures supply queried-stat/context inputs and a maximum-health getter. It preserves nonvolatile registers and checks the percentage-only getter invocation.

20,000 source-factor comparisons and20,000 context arithmetic comparisons had zero differences, including ordinary/percentage branches, zero/negative contexts and coefficients, and fractional maximum health. This verifies the isolated arithmetic spans. It does not verify real GetContextValue/GetStatValue, separate mode/squad source modifiers, callbacks, complete damage or whole-encounter trace parity, and accesses no running game process.

## Regression and live scope

289 related combat/healing tests and24 selected thermal regressions passed, including seven new damage-context integration cases. No account energy/crystals/materials were spent and no battle results or client quest criteria were submitted. Live quest-counter/reward advancement and complete automatic encounters remain outstanding under the active overall mission/quest goal.
