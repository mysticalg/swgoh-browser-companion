# Original counterattack phases

Source build0.41.1 SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
This source audit/comparison does not execute counter abilities or submit
battle outcomes.

## Damage-path counter creation

Original ApplyAttackDamage `1C497D6`–`1C499DD` has this sequence:

1. Read BattleFsm.CounterAttacksPending fieldA1.
2. Query source effect type TAUNT(native62, protocol59) and evaluate IsStealthValue,
   even when a later gate will reject the counter.
3. With the window open, require defender HP>0, no native stun effect and
   HasFled=false. Combine with the caller's canCounter argument, non-stealth
   source, and source identity equal to BattleContext.CurrentUnit.
4. Consume BattleRandom.nextInt100 **before** querying defender
   stat COUNTER_ATTACK_RATING(native42, protocol58). Rating0 still consumes it.
5. Compare float32(rating*100)>integer roll strictly.
6. On success, call defender.TargetingController.GetValidTargets with source
   as the preferred target. No candidate-index draw occurs for an empty list.
7. For a nonempty qualified list, consume native nextInt(list.Count),
   including a real draw for Count1, then append that selected pointer to
   defender.counterAttackTargets field150. The existing queue is preserved.

Stat getter side effects are not replaced by speculative combat reactions;
the comparison controls getter values while retaining the original call and
RNG ordering. GetValidTargets' complete tactic/taunt-preference logic is a
separate source path; this verifier supplies the already-qualified list.

## Counter FSM and queue consumption

Full BattleFsm.ProcessCounterAttacks `19B1F70`:

1. Clears CounterAttacksPending before invoking ResetTrackedUnitForTimer(false).
2. Iterates BattleUnits.AllUnitControllers in native list order. For each unit
   except IsRecentlySummoned, clear actions138, maximum13C and moveState250,
   **then reset its bonus-move dictionary through1C49DC0**. The dictionary
   reset also increments its native version, even when already empty.
3. Fetches CurrentUnit.EnemyUnits through module slot9, then invokes
   Unit.ProcessCounterAttacks1C49E60 for every entry in that list order. The
   FSM itself adds no alive/stun/flee filter to this iteration.
4. Calls EvaluateTurnConditions19B8340 after every enemy's queue is processed.

Native PrepareForCounterAttacks1C49D50 uses the same non-recently-summoned
reset, including ResetBonusMovesCounter. The earlier start-of-turn reset
does not replace this additional counter-phase reset.

Unit.ProcessCounterAttacks1C49E60 copies its counterAttackTargets list first.
For each pointer in that snapshot, it calls the view's validated-attack
boundary, then PerformBonusMove(owner, selectedEnemy, owner.SelectedAlly260).
After the snapshot completes, it increments the original list version,
sets its Count=0 and clears its pointer entries. Reentrant additions to the
original list are not visited by that snapshot and are also cleared at the
end. PerformBonusMove's health/stun/flee gates, maximum-action increment,
move queue and actual ability graph remain separate functional work.

## Independent original-code comparison

Run `python tools/verify_journey_counter_phases_native.py` on Windows x64.
The tool checks the full original source hash, copies fixed source ranges
into a local Python process and uses dummy objects. No game process is read
or modified and there are no account calls.

- 20,000 eligibility/RNG/target-append cases execute the complete original
  damage-path counter subsection, its inline JavaRandom nextInt100 and the
  original nextInt(bound) function for selection. Call observations and final
  seed are compared against the Python model. Inputs mix unconstrained gate
  fuzzing with deliberately admitted paths, rating0, empty pools and Count1.
- 3,000 counter FSM cases execute the original full FSM, actual native
  bonus-dictionary reset and actual per-unit snapshot/iteration/clear code.
  They vary main/enemy list order, recently summoned flags, action states,
  dictionary sizes/versions, empty and repeated queued targets, and reentrant
  additions during the controlled bonus-move observer.
- Stats, stealth/stun predicates, qualified target lists, collection allocation
  and view/timer/evaluator/bonus-move observers are controlled. Native queue,
  action, dictionary and RNG mutations are checked; actual abilities and
  server-side quest progress are not proven by this comparison.

The verifier is not a runtime battle engine, and passing it does not make
unimplemented counter abilities, death reactions or automatic phases ready.
