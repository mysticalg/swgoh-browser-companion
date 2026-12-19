# Native round-start and speed-stage wrapper

Source build0.41.1, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
This note describes original wrapper calls around the separately verified speed
arithmetic. It does not claim the wrapper or a whole battle has been executed.

## State29

ProcessState's State29 table entry is the absolute RVA19AADC8. It invokes the
RoundStarted delegate at machineE0, then closure1ADAFE0 requests State30. It does
not itself select an actor, change actions, reset the timer, or advance meters.

RoundStarted's priority and headless-timer observers are covered in
[the observer audit](journey-round-start-observers.md). A plain protocol3 emit
does not stand in for all subscribers when the timer observer was registered.

## State30: ProcessUnitSpeed19B0A10

| Source | Behavior |
|---|---|
| `19B0B12`–`19B0BFF` | Inspect player-main list88 for HP>0 and HasFled=false. On finding one, call EvaluateTurnConditions19B8340; otherwise call it after enumeration. |
| `19B0C8D`–`19B0C96` | If no such player unit exists and encounterStatus84 remains IN_PROGRESS1, set PLAYER_DEFEAT3. |
| `19B0CA0`–`19B0CC1` | Status2 PLAYER_VICTORY,3 PLAYER_DEFEAT or4 DRAW takes the resolution branch. Other values enter normal speed processing. This is encounterStatus84, not core battleStatus90. |
| `19B0CC7`–`19B0D1E` | Create or clear the machine's ordered turn-listC8. |
| `19B0D23`–`19B0D4F` | Call Units.ProcessUnitsSpeed1D82620 with that list, then write the returned pointer to context.CurrentUnit248. This is the actual source-backed speed selector, not a new ability/action. |
| `19B0D56`–`19B0DFC` | Depending on feature lock75, call view.SetTurnOrder with the populated list. The explicit NoOpBattleView case has no functional mutation. |
| `19B0E0B`–`19B0F48` | Inspect selected unit's native owner and send the original player/opponent turn game events. A no-op game-event dispatcher must be explicitly admitted if these observers are omitted. |
| `19B0F4D`–`19B0F80` | When CurrentUnit is nonnull, call combat module ShowCurrentUnitMessaging(slot17). This is a view boundary, distinct from logical turn initialization. |
| `19B0F85`–`19B0FAE` | Always call IBattleDomainController.NotifyUnitSpeedProcessed(slot36). This functional observer boundary must be preserved. |
| `19B0FB3`–`19B0FBE` | Request State31. |
| `19B0FCF`–`19B101A` | Resolution branch queries battleType.IsPvP(slot24); requests State43 for PvP, otherwise42. It does not run normal selection or request31. |

BattleDomainSimulationController.NotifyUnitSpeedProcessed is native BBB6A0,
a no-op. Real BattleDomainController111FF50 invokes its OnUnitSpeedProcessed
delegate48. NoOpBattleView alone is not evidence that the domain is the
simulation implementation or that no speed observers exist.

The normal speed primitives are documented in [journey-speed.md](journey-speed.md).
The wrapper additionally requires authentic evaluator, view, domain and state
continuation handling. Its initial player-alive scan does not remove dead units,
clear killedBy/DEAD, finish death animations or manufacture an encounter victory.
