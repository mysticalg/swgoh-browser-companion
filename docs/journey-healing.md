# Generic native health and protection healing

`helper/journey_encounter_recovery.py` now also supplies generic noUI
`apply_heal_no_ui`, distinct from the earlier self/null/track=false encounter
path. This is an offline native combat operation, with no RPC or result
submission. Build0.41.1 original GameAssembly SHA-256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

## Explicit profile and inputs

`HealMode` requires native HEADLESS factory flags with game events disabled,
character combat, the verified PvE player/opponent unit modules, NoOpBattleView
and the actual recent-recovery blackboard key. `HealSource` preserves an actual
source-effect identity/descriptive-tag sequence, or None for the native null
effect. `HealHooks` binds current stat/health-limit/unit-state queries,
synchronous conditions, blackboard writes and genuine healing statistics.

Positive-HP native DEAD-latch revival handling, bonus shields, child-prefab callbacks,
copied shield-controller owners, unknown module/view profiles and VFX callbacks
remain guarded. The original PvE OnHealthUpdated and no-op view updates really
are no-ops atBBB6A0; an empty bonus-shield/child collection has no functional
callback to remove. The caller owns transaction rollback for unsupported
reactions.

Those target health-update guards do not apply to the healer. The original
only reads the healer's current owner for statistics and retains its identity
for directed conditions. A dead healer's death-triggered ally healing is
therefore admitted even if the healer itself has bonus shields/children. A
target with raw HP<=0 returns after its initial HP/protection snapshots, before
the DEAD-latch check or any owner/healing callback (1C4A3C4–1C4A3FB). Its death
flags and raw negative pools remain unchanged.

Unit.ApplyHeal does not perform immunity, resistance or MODIFY_RECOVER
processing. Those checks/calculations belong to its caller. The generic helper
therefore does not silently bypass an unsupported active modifier: module
amounts must come from a verified calculation/absence of those effects.

## Normal recovery amount

`recovery_value` implements the admitted empty-bonus health/shield amount
arithmetic from RecoveryModule.ApplyToTarget13E6FA0:

1. Truncate current maximum stat to signed int32, convert back to float32.
2. Multiply graph context by definition context multiplier; optionally scale
   that contribution by the truncated maximum.
3. Add context to definition additive, then add maximum*definition multiplier,
   with float32 rounding at each operation.
4. Multiply by the actual recovery-modifier result. The modifier argument is
   required; unknown modifier trackers are not treated as multiplier1.

`recovery_request` implements the following conversion boundary. NativeC9A0
rounds float32-as-double to nearest/even, then CVTTSD2SI converts to requested
int32. Health's negative converted result with nonnegative definition
multiplier logs an error and uses INT32_MAX (**13E8012–13E8068**). Shield has no
such fallback. Context/target source overrides and recovery-modifier
aggregation must be implemented or rejected by the caller separately.

Health steal has a different boundary: CVTTSS2SI truncation of the computed
positive float at13DA8C2, not nearest/even conversion. Encounter recovery has
its separately verified per-term truncation rules.

The RECOVER module returns its **pre-round calculated float**, XMM6, after
ApplyHeal/logging (13E81AF→13E721D). It does not return the requested integer
or the actual HP/protection gain. Result-context plumbing must preserve this
distinction, including capped and zero-actual-gain healing.

## ApplyHeal operation and callback order

The implemented path executes the functional behavior of
**BattleUnitController.ApplyHeal1C4A300** with showUIMessaging=false and
showHealVfx=false:

1. Capture initial clamped current HP and lower-clamped permanent protection.
   Nonpositive raw HP returns without revival, statistics or heal conditions.
2. Update health/protection using the actual requested signed integers,
   native clamps/HEALTH_LIMIT aggregation and synchronous health-change
   conditions26/27. Generic healing accepts player/opponent targets under
   explicit module admission.
3. Capture immediately-after-update HP and protection. Requery the current
   maximum health limit; dispatch HEALTHMAXLIMITREACHED62 when its native
   crossing predicate holds. This is a fresh boundary after health reactions.
4. Capture final HP/protection after cap reactions. Save actual deltas from
   initial snapshots; later intended-heal reactions do not change them.
5. Query the current target owner and dispatch actual no-op game event108
   (player healed) or107 (opponent healed), amount1, including zero gain.
6. Only for a **player target and player healer**, trackHealingStat=true and
   positive lower-clamped combined final HP/permanent-protection gain, update
   healing statistics. The opponent-target branch1C4A85D→1C4AA59 bypasses this
   entire block. Actual current healer ownership is queried after reactions.
7. Requested shield>0 dispatches intended protection-heal64. If its saved
   immediate shield snapshot exceeded initial protection, write saved final
   protection delta to the recent-recovery blackboard with actual source
   effect, then dispatch actual protection-heal67.
8. With resolveHealTriggers=true and nonnull healer, requested HP>0 dispatches
   intended health-heal14. If saved immediate HP exceeded initial HP, write
   saved final HP delta with the actual source effect, then dispatch actual
   health-heal70.

Protection conditions are outside resolveHealTriggers in the original source.
A missing healer suppresses health conditions but does not suppress protection
conditions. Conditions are directed to the actual healer, with native source
tags only when the actual effect has descriptive tags. Health-limit62 is a
simple condition, without source tags or an inferred healer.

Snapshots deliberately differ. A max-limit reaction can remove healing before
the final snapshot, making the actual-heal blackboard zero or negative even
when the immediate-gain condition still causes actual-heal dispatch. Intended
protection/health reactions may later change state without rewriting the saved
values. The helper preserves this original order.

## Caller flags and health-steal identity

Normal health/shield RECOVER both call ApplyHeal at13E80AA with
trackHealingStat=true/resolveHealTriggers=true. Health steal at13DA8F6 and
encounter recovery at1D848BB explicitly use trackHealingStat=false and
resolveHealTriggers=true. A generic wrapper must not count every positive
healing change in cumulative healing statistics.

Health steal uses the actual damage effect as ApplyHeal source at13DA8EC;
the resulting heal conditions and blackboard attribution retain that damage
effect's descriptive tags. A synthetic `health_steal_recovery` source tag is
incorrect. Before calling ApplyHeal, native health steal separately checks
`GameConstants.HealthRecoveryImmunityTag+1180` on the recovering source unit
(**13DA8AC–13DA8BE**).

That constant is now proven without opening the game:

```
125D349 mov rax,[rip+45FAED0]  ; metadata slot5858220
125D350 mov [rdi+1180],rax     ; HealthRecoveryImmunityTag
```

Slot5858220 contains encoded referenceA000C851. Original metadata version39
literal index25640 decodes exactly **`health_recovery`**. This is exposed as
BUILD_0411_HEALTH_RECOVERY_IMMUNITY_TAG and bound to HealMode; no live capture
or guessed string is required. The native constructor-to-field assignment and
metadata literal are checked by the verifier.

## Validation

- Fourteen unit tests cover health+shield conditions, actual/null source tags,
  flag differences, owner gates, cap reactions/saved snapshots, current owner
  changes, depleted/nonpositive states, native DEAD target no-op and dead
  healer owner-only admission, amount math and native rounding.
- `python tools/verify_journey_heal_native.py`: **3,500 generic-heal fixtures,
  zero mismatches** against complete original ApplyHeal/UpdateHealth and
  source-tag dispatch wrapper1C52FB0, including original inlined healing-stat
  writes and complete ordered callbacks/game events/blackboards. Includes
  target/healer player/opponent ownership, self/null healers, actual/null
  effects, tags, both resources, track/resolve flags, limits and reactions.
- **6,000 originalC9A0 rounding fixtures**, zero mismatches across both
  resource kinds and health fallback branches. Source C9A0 executes with
  controlled independent modf/floor/ceil leaves.
- The original health-recovery immunity constructor assignment and metadata
  string are verified in the same tool. Existing 2,500 encounter-recovery
  source comparisons remain passing after extending the shared helper.

The comparisons use controlled stat/limit queries, admitted empty collections
and actual no-op view/module profiles. Raw recovery-module immunity/modifier
execution, VFX, bonus shields, complete battle state/lifecycle and live server
progress are not established by them. No game-process access or account
operation occurs.

These native comparison results were obtained before the later restriction on
executable-memory comparisons. The two admission corrections above were
checked by static original-source inspection and ordinary Python regressions;
no additional copied-machine-code execution was performed for them.
