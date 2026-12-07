# Verified State30 callback adapter

`helper/journey_speed_stage.py` implements ProcessUnitSpeed's wrapper around
the existing evaluator and clock selector. It preserves their functional
boundaries and requires explicit native implementation identities; it does
not infer a no-op domain from a renderer being absent.

The source sequence and addresses are in
[the wrapper audit](journey-round-speed-wrapper.md). Source build0.41.1 SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

## API and admission

`process_unit_speed(profile, machine, player_main, turn_order, **callbacks)`:

- `machine` is the existing `journey_lifecycle.TurnMachine`.
- `player_main` contains explicit `SpeedStageUnit(id, health, fled, owner)`
  inputs. Native owners are player0/opponent1; membership in player-main is
  independent of that owner value.
- `turn_order` is `NativeTurnOrder(items, version)`. A missing list allocates
  a fresh list before clearing. Clear increments its signed32 version even
  when empty, matching source List.Clear.
- Required callbacks are `evaluate(machine)`, `process_speed(ordered_list)`,
  `set_turn_order(ordered_list)`, `send_game_event(id)`,
  `show_current_messaging(selected_unit)`, `notify_speed_processed()` and
  `request_state(machine, id)`.

The evaluator callback must execute the separately supported native
status/turn gates. The clock callback must execute the supported normal
selection, fill/cooldown and RNG path, populate the supplied list and return
an explicit SpeedStageUnit or None. Those functions keep their existing
guards; an arbitrary guessed actor is not an authentic selector. The state
request callback retains native continuation gates and does not immediately
claim the requested state handler ran. The caller owns transactional rollback.

The admitted profile explicitly names NoOpBattleView, NoOpGameEventDispatch,
BattleDomainSimulationController, BattleControllerCombatTypeCharacterModule,
BattleSpotlightNoOpController and GameObjectHeadless. It requires a timer
that has never started, no extra speed observers, an explicit feature75-lock
boolean and non-PvP mode. Unknown/missing implementations, registered timers,
non-fresh evaluator overrides and PvP are guarded.

ShowCurrentUnitMessaging is not an IBattleView method. Its character-module
body1856EC0 reads selected unit position and GalacticLegend/BigUnit flags,
then calls BattleSpotlightController.PlaceSpotlight through contextB8 slot1.
BattleSpotlightNoOpController.PlaceSpotlight is the shared native BBB6A0
no-op. This is why the spotlight/headless-GO profile is explicit in addition
to NoOpBattleView. The mandatory messaging callback remains visible.

Real BattleDomainController.NotifyUnitSpeedProcessed111FF50 invokes its
OnUnitSpeedProcessed48 observers. Simulation Notify is BBB6A0. The adapter
still invokes the post-selection domain callback on every normal path,
including null selection, before requesting State31.

## Observable behavior

The main-player alive/nonfled boolean is captured before evaluation. After
evaluation, no captured living player plus status IN_PROGRESS1 forces
PLAYER_DEFEAT3. The scan is not repeated if the evaluator later changes HP.
Status2/3/4 requests State42 and skips list clearing, selection, messaging and
domain notification. Other source statuses enter the normal path.

The normal path clears the ordered list, invokes selection and writes
CurrentUnit before the view/events/messaging/domain callbacks. Feature75 can
suppress SetTurnOrder. Player selection or null selection emits event10 and,
for admitted PvE,335; opponent selection emits11. A nonnull selected unit
gets messaging, then the domain callback always runs, then State31 is
requested. No death latch, unit action state or selected-unit meter reset is
invented in this wrapper.

## Validation and limits

`python -m unittest discover -s tests -p test_journey_speed_stage.py`:
6 tests, including callback-visible current-unit/list writes, no-player defeat,
no rescan after evaluator mutation, early resolution, opponent/null selection
and rejection of unverified implementation profiles.

`python tools/verify_journey_speed_stage_native.py`: 10,000 cases, zero
mismatches. It executes the complete original ProcessUnitSpeed19B0A10,
length648, after checking the source hash. Local dummy objects and controlled
evaluator/clock selector/interfaces are used; the actual shared native no-op
body is executed for admitted observer implementations.

Coverage: 4,275 normal paths,5,725 resolution paths,462 null selections,
661 forced defeats,4,970 missing initial lists and4,980 feature-lock cases.
The comparison checks list/current-unit/version writes, status gates,
presentation/domain calls and the final state request. It does not execute
the original complete ProcessUnitsSpeed or evaluator, actual renderer or
timer observers, subsequent states, whole encounters or live quest counters.
No game process or account resources were accessed.
