# Native recovery between encounters

Build 0.41.1, GameAssembly SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
`helper/journey_encounter_recovery.py` implements the functional recovery
operation used by the stage-end controller. It performs no RPCs, battle entry,
reward grants or server result submissions. This component is not proof of a
completed Journey battle or completed Thermal Detonator quest.

## Connected runtime

`CombatRuntime.configure_native_encounter_recovery` and
`process_native_encounter_recovery` now connect the operation to committed unit
stats, health/protection, conditions and blackboard storage transactionally.
Every native player requires explicit current lifecycle/bonus-shield/child-prefab
fields and recent-value bounds. Unsupported reactions roll back earlier players
and RNG as well as the failing unit. Depleted protection remains depleted;
opponents and fled/dead players are skipped.

Native noncontext HEALTH_LIMIT trackers are encoded and reduced by
`journey_health_limits.py` once the applicable Mathf.Epsilon/FTZ profile is
configured. This replaces the earlier recovery-only cap guard for admitted
trackers; unknown context resolution stays guarded. Runtime tests include the
unchanged `web_of_descent_health_limiter_50pct` graph and actual cap/heal event
ordering. Neither this operation nor its tests establish a complete battle.

## Native operation and arithmetic

`BattleUnitsController.ProcessEncounterRecovery` **1D84720–1D8499E** iterates
`_playerUnitControllers+88` in its current list order. Count and the current
list are reloaded between entries, so synchronous reactions can change later
entries. Fled (`unit+1E8`) and nonpositive-current-HP (`unit+C0`) entries are
skipped. Opponent and reserve lists are not traversed.

For each remaining unit:

1. Query max health, truncate float32 to signed int32, multiply its float32
   representation by mode health recovery, and truncate again
   (**1D8480F–1D8485C**).
2. Query max health again, truncate it, query native `HEALTH_REGEN35`
   (protocol stat30), and multiply/truncate separately
   (**1D84860–1D848B1**). Add the two integer amounts with native int32 wrapping.
3. Call **ApplyHeal1C4A300** at **1D848BB** with healer=self, sourceEffect=null,
   `UnitMoveType.NONE8`, that amount, shieldAmount0, showUIMessaging=false,
   showHealVfx=false, trackHealingStat=false, resolveHealTriggers=true.
4. After all healing reactions, inspect the shield controller's current
   **permanent** protection (`shield+20`). If its lower-clamped value is zero,
   do not recover protection. Otherwise query max permanent protection on
   that controller's owner, truncate, multiply by mode shield recovery and
   truncate (**1D848C0–1D8494A**). Call **UpdateHealth1C4ABB0** with healthDelta0,
   that shield delta, showUIMessaging=false, skipBonusShieldOnLoss=false,
   PointBurstType0 (**1D8494F**).

The getters are source-backed, not assumed universal percentages:

| Mode getter | Health | Protection |
| --- | --- | --- |
| PvE | 1853780, `BattleContext.GameConstants+2508` | 18537B0, `+2558` |
| Conquest | 18588B0, same `+2508` | 18588E0, same `+2558` |

The helper requires explicit current mode values and the actual
`GameConstants.BlackboardRecentRecoverContextValue` key (`+280`). It does not
invent defaults or treat unverified constants as live input.

## Restricted self/null ApplyHeal and callback order

There is **no immunity query, resistance draw, recovery modifier aggregation or
RNG draw** in this direct ApplyHeal path. Those checks exist in effect modules,
which ProcessEncounterRecovery does not call. Sending this operation through
the generic RECOVER effect implementation would change native behavior.

The implemented admitted path is:

1. Capture lower/upper-clamped initial health.
2. Execute UpdateHealth, including signed integer arithmetic, current maximum
   health/permanent protection clamps, and current HEALTH_LIMIT queries. Health
   change reactions dispatch protocol26/27 before returning from UpdateHealth
   (**1C4AEAC–1C4AECE**, `ConditionTriggered_BattleUnitHealthChange1C51C90`).
3. Capture immediately-after-update health. Query the current maximum health
   limit separately. If initial health was below that limit and current health
   equals it, dispatch `HEALTHMAXLIMITREACHED62` (**1C4A5C6–1C4A65B**).
4. Capture final health after those reactions. Native records
   `BATTLE_PLAYER_UNIT_HEALED108` with amount1, including zero healing
   (**1C4A86C–1C4A87E**). Under the admitted native factory profile the dispatch
   object is NoOpGameEventDispatch; the helper records this exact boundary.
5. If requested health amount>0, dispatch intended `RECEIVEHEAL14`, directed
   from self to self with no source-effect tags (**1C4AB21–1C4AB3B**).
6. If immediately-after-update health>initial health, write the native recent
   recovery blackboard with float32(final health − initial health), using null
   source effect, then dispatch `RECEIVEHEALACTUAL70` (**1C4AB40–1C4AB93**).

The two health snapshots are intentionally different. A limit reaction can
reduce health after positive recovery, so the saved actual blackboard amount
can be zero or negative even though the actual-heal condition is dispatched.
The intended-heal reaction occurs after the final snapshot; it cannot change
the saved amount.

The blackboard setter does **not** emit change/limit conditions.
`Unit.SetBlackboardValue1C4F470` calls
`BattleBlackboardController.SetBlackboardValue171DF10`, which creates/stores
the key or clamps an existing entry to its registered min/max storage limits,
then stores the amount and null `MostRecentlyModifyingEffect`. It invokes no
condition/change callbacks. The unit wrapper then calls `IBattleView` slot62,
`UpdateUnitStatus`, through36640; `NoOpBattleView.UpdateUnitStatus` is the
verified no-op **BBB6A0**. A direct key/value/source-null write is therefore
correct for an explicitly admitted recent-recovery key with no native limits.
Resumed keys with registered limits require those storage clamps, not invented
change callbacks.

Protection recovery uses UpdateHealth directly. It does **not** dispatch
ApplyHeal's protection-heal intended/actual conditions. The fully depleted
permanent shield remains depleted through this operation unless an earlier
healing reaction restores some protection.

## Explicit supported profile and remaining guards

`RecoveryMode` admits only explicit native HEADLESS factory flags with game
events disabled, character combat, `BattleUnitControllerPvePlayerModule` and
`NoOpBattleView`. These factory facts must come from actual initialization,
not from the browser lacking a renderer. The module `OnHealthUpdated` and view
`SetUnitCurrentHealth` are actual no-op methods at **BBB6A0**.

`UnitAdmission` requires current native owner0/player, ALIVE health-state latch,
no bonus shields, no child prefabs and the original unit as shield-controller
owner. Native UpdateHealth passes overflow/loss to UpdateBonusShields; an empty
bonus list leaves it unused (**1D7BE60–1D7BF08**). Native UpdateChildPrefabs
**1C4AF00** has no callbacks for an empty collection. Nonempty collections,
copied shield owners, ships, extra views/modules and revival/inconsistent DEAD
latches are explicitly unsupported; this helper does not silently replace
them with no-ops.

`RecoveryHooks.limit` supplies the current native HEALTH_LIMIT aggregation.
Its source query is `TryGetMinStatLimit1AEFD20` or
`TryGetMaxStatLimit1AF0180`, native stat1/effect19/parameter24 or25. The helper
queries it at the correct boundary and guards missing callbacks.
`helper/journey_health_limits.py` now implements that separate aggregation and
its tracker amount encoding; see [the source-backed health-limit details](journey-health-limits.md).
The integrator must provide actual initialized tracker amounts and the native
Mathf.Epsilon profile, reject unsupported active limit effects, and
transactionally roll back unsupported synchronous reactions.

Both mode percentages zero is **not a no-op**: HEALTH_REGEN can heal, ApplyHeal
still calls UpdateHealth with amount0, max-health-limit queries still occur,
and native game-event108 still reaches its dispatch object. If permanent
protection remains positive, UpdateHealth(0,0) is also called. It is unsafe to
skip the operation merely because the mode recovery constants are zero.

## Validation

- `python -m unittest discover -s tests -p test_journey_encounter_recovery.py`:
  12 tests covering live-list changes, state changes from reactions, snapshot
  semantics, zero recovery, limits, depleted protection, native rounding and
  unsupported-profile guards.
- `python tools/verify_journey_encounter_recovery_native.py`: executes the
  **three complete original method bodies** ProcessEncounterRecovery,
  ApplyHeal and UpdateHealth in isolated executable memory. **2,500 randomized
  fixtures, zero mismatches** in final health/protection and the complete
  ordered condition/game-event/blackboard stream. Includes fractional maximum
  stats, positive/zero/negative rates, minimum/maximum health limits and
  synchronous reaction changes.

The comparison replaces stat/HEALTH_LIMIT queries and reaction handlers with
controlled fixtures, and removes only explicitly admitted no-op/empty-list
callbacks. It verifies the actual original arithmetic and control flow, not
native limit aggregation, a Unity encounter, live account progress or server
acceptance. No game-process access, account requests or resource spending
occurs in the verifier.
