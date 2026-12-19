# Native health-limit tracker encoding and reduction

Build0.41.1, GameAssembly SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
`helper/journey_health_limits.py` implements actual finite native
HEALTH_LIMIT arithmetic for recovery and health-change integration. It performs
no game/account operations and does not establish a completed encounter.

## Amount captured on application

`BattleEffectControllerPersistentEffectModule.ApplyToTargets13E2200` routes
native HEALTH_LIMIT19 through the numeric persistent branch
**13E2846→13E2C93**. The final numeric amount is obtained from
`BattleEffectControllerModule.GetPersistentEffectAmount13E0A00`, stored in
`BattlePersistentEffectData._amount+14`, and retained with that effect instance.

For native MIN_HEALTH_LIMIT24/MAX_HEALTH_LIMIT25, the amount path is
**13E0B21–13E0BB5**:

1. Start from definition multiplier float32.
2. Unless `STAT_LIMIT_CONTEXT_ADDITIVE41` is set, add the already resolved
   context contribution with float32 arithmetic.
3. If this combined multiplier is **>=1**, replace it by native Mathf.Epsilon
   (**13E0B4A–13E0B79**).
4. Add definition additive float32.
5. With STAT_LIMIT_CONTEXT_ADDITIVE, add float32(CVTTSS2SI(context)).

The helper's `encode_amount(additive,multiplier,context,...)` implements this
method, with `context` explicitly meaning the contribution already resolved by
the preceding persistent module. Context graph selection, context-max scaling
and target-stat queries before this method are not inferred by the helper.
An integration must implement or reject those earlier paths.

## Querying current limits

`TryGetMinStatLimit1AEFD20` and `TryGetMaxStatLimit1AF0180` collect actual native
type19/stat1 trackers through `BattleEffectTypeDictionary19A53A0`. Recovery is
unrestricted for this query. Each tracker is then filtered by parameter bit24
(minimum) or25 (maximum). Presence is true if any tracker matches, even if it
does not change the resulting value.

For each matching tracker:

```
whole = floor(float32(tracker.Amount))
fraction = float32(tracker.Amount - whole)
if Mathf.Approximately(fraction, Mathf.Epsilon):
    fraction = 1.0
candidate = float32(float32(fraction * currentMaximum) + whole)
```

The replacement is **one**, not zero. The original constant at **53652EC** is
1.0; min **1AEFEF2** and max **1AF033B** both load it. Native float rounding can
lose an encoded epsilon when it is added to an integer additive amount; the
query must decode the stored amount rather than reconstruct the original
coefficients as `additive + multiplier*maximum`.

The upper reduction starts at currentMaximum and takes the minimum of each
candidate (**1AF0431–1AF0448**). The lower starts at
float32(INT32_MIN), then takes the maximum (**1AEFFE7–1AF0026**). With no match,
both return false and currentMaximum. On native shutdown, both return false
before collection; the lower out value remains float32(INT32_MIN).

The caller's currentMaximum is the value supplied by the actual native query.
Encounter recovery passes float32(truncated current max-health stat), not its
untruncated UI or base value. Convert the resulting float to integer only at
the caller's CVTTSS2SI boundary.

`query` returns both native presence and output value. `health_limit` supplies
the convenient RecoveryHooks.limit adapter, returning None when absent.
`LimitTracker` contains actual native amount, parameter bitset, type and stat;
protocol effect20 and an engine's min/max discriminator are not native type19
and stat1 without an explicit conversion.

## Explicit epsilon profile

The original **Mathf initializer454A750** selects either FloatMinNormal or
FloatMinDenormal depending on `MathfInternal.IsFlushToZeroEnabled`.
**MathfInternal initializer44F99A0** sets their bit patterns to00800000 and
00000001, corresponding to2^-126 and2^-149. The helper requires the native
profile explicitly; both are supported and compared to the original code.

Mathf.Approximately **C78270** uses the exact float32 inequality
`abs(a-b) < max(1e-6*max(abs(a),abs(b)), 8*epsilon)`. The helper uses this
profile when decoding near-zero fractions. An absent native epsilon must not
be replaced by an arbitrary tolerance.

## Validation and limits

- Eight unit tests cover encoding, context mode, integer/fraction decoding,
  upper/lower bounds, presence, metadata filtering and explicit-profile guards.
- `python tools/verify_journey_health_limits_native.py` executes the complete
  original GetPersistentEffectAmount method (admitted HEALTH_LIMIT branch),
  complete original min/max query methods, original floor SSE leafB94D40 and
  original Mathf.Approximately body. **4,000 encoding fixtures and8,000 reduction
  fixtures, zero mismatches**, covering both epsilon profiles, negative values,
  fractional/integer boundaries, zero/multiple trackers and shutdown.

The verifier provides a controlled already-collected type19/stat1 tracker
list and no-op pooled allocation/disposal. Original native parameter filtering,
encoding, rounding, comparisons and reduction execute. Full effect-dictionary
enumeration, tracker creation/lifetimes, unrelated stat limits, Unity encounter
execution and live server outcomes are outside this comparison. No game-process
access or account/resource actions occur.
