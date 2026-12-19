# Native turn-meter recovery

`journey_recovery.speed_fill` implements the numeric SPEED_FILL branch of
`BattleEffectControllerRecoveryModule.ApplyToTarget` at13E6FA0, specifically
13E7AEE..13E7D59 in original build0.41.1.

The recovery amount uses float32 operations in this order:

1. `contextTerm = contextSum * contextMultiplier`.
2. With CONTEXT_MAX_MULTIPLIER, multiply contextTerm by UnitSpeedFillMax1000.
3. `requested = recoveryModifier * ((additive + contextTerm) + maximum * multiplier)`.
4. `newFill = Clamp(oldFill + requested, 0, maximum)`.
5. Assign newFill and notify `IBattleView.UpdateUnitStatus(unit, null, false)`.
6. If newFill is below maximum, overflow becomes newFill. Otherwise overflow
   becomes oldOverflow plus positive requested recovery; negative/zero
   recovery adds nothing to full-meter overflow.
7. Intended positive/negative recovery emits protocol condition65/66 on the
   target, associated with the source and directed by descriptive effect tags.
8. `actual = newFill - oldFill`. Nonzero actual overwrites the target blackboard
   `RECENT_RECOVER_VALUE` with actual, then emits actual condition68/69.

The blackboard key was read without mutation from a verified GameConstants
instance at field280. Its setter1C4F470 delegates to
`BattleBlackboardController.SetBlackboardValue`171DF10, then updates the view.
The speed-fill view notification is shared interface trampoline36640, slot62
of IBattleView in native metadata method order, `UpdateUnitStatus`.

The returned effect result-context value is actual, not requested. A full
meter may gain overflow with actual0. An overfull meter from clock advancement
can produce intended gain and actual removal because recovery clamps it.

Nine regressions include current unmodified Zam quicken catalogue definitions
and the overflow/sign edge cases. `python tools/verify_journey_recovery_native.py
--cases 100000` produced zero mismatches across 42,784 positive, 42,930
negative and14,286 zero recovery cases, including38,458 full and24,945 empty
meter results.

The verifier runs original hash-checked ApplyToTarget code in isolated memory
with controlled modifier, finite clamp, UI, blackboard and condition hooks.
It verifies the original arithmetic, overflow branch, result, blackboard value
and callback order. Source hash is
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
It does not open the game process or access an account.

Integration still needs source-backed resistance/immunity and recovery-modifier
handling. PRIORITY queue insertion and hostile PvE turn-meter-removal aggregate
tracking are outside this helper. Neither these tests nor the verifier prove
complete combat scheduling, Thermal Detonator quest completion or live progress.
