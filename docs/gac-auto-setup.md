# Grand Arena enrollment and defense setup

The `grandArena.run` action accepts one explicit mutation shape:

```json
{"autoSetup": true}
```

The selected-account owner queue is responsible for dispatching that action. It
must not be combined with `maxLosses`, quest options, Smart, refills, claims, or
another account action. The implementation is intentionally bounded to one
fresh enrollment check and at most one native defense save per missing
configuration.

## Native request path

The implementation follows the recovered native `TerritoryService` and Proto
types rather than constructing a guessed endpoint:

1. `BattleRpc.GetEvents` is read and filtered to `GameEventType`
   `TERRITORYTOURNAMENTEVENT` (wire value `10`). The active event instance ID,
   timing, save deadline, defensive squad size, and map identity come from the
   returned `EventInstance`/`GameEvent` fields.
2. `TerritoryRpc.GetTerritoryMapStatuses` is refreshed and matched by the
   event-instance ID. Enrollment is allowed only when a native tournament
   status exists and its current match is still in setup/created state. A stale,
   missing, attack, or completed status is a truthful prerequisite failure.
3. If the fresh status is not already joined, the exact native request is
   `JoinTerritoryEventRequest`: field 1 is the event-instance/map ID and field 5
   is `PlayerEventType.TERRITORY_TOURNAMENT_EVENT` (wire value `9`). A successful
   RPC is not accepted as proof by itself; a second status refresh must return
   `joined=true`.
4. The locked tournament roster is read from the fresh tournament player status
   (`UnitBattleStat` rows). Both the native unit base/definition and instance ID
   are retained. Duplicate base or instance identities, deployed/used units,
   and a missing locked roster stop planning.
5. Existing `InitialData` field 76 layouts are decoded for the native saved
   squad configuration IDs (`3v3` and `5v5`), zone numbers, capacities, squads,
   unit base IDs, datacrons, and action values. Unknown configuration or zone
   capacity is never synthesized.
6. For a configuration with empty confirmed slots, the full native
   `SaveTerritoryDefenseRequest` is encoded: field 1 contains `TerritoryDefense`,
   which carries the saved-squad config ID and `ZoneDefenses`. Each new
   `ZoneDefenseUnitSquad` uses native `DefenseUnit` base IDs, leader/default
   squad-unit types, cell indexes, and `DefenseAction.NEW`. Existing squads are
   preserved byte-for-byte where possible.
7. `PlayerRpc.GetInitialData` is refreshed after every save. The operation is
   marked verified only when the planned native base IDs are present in the
   persisted layout. An RPC rejection, transport ambiguity, or failed refresh
   is journaled and no save is replayed automatically.

## Planning policy

The planner uses only the locked roster and the checked-in unit catalogue. It
scores quality from native level/tier/relic/star fields, prefers a viable leader,
and rewards shared native `affiliation_`, `profession_`, and `teamup_` category
tags plus role diversity. It reserves the strongest small slice (at least three
units when possible) for offense and excludes units already deployed or used in
the event. This is a transparent heuristic, not a claim to reproduce the
game's hidden kit simulation or to rank teams by raw GP.

An existing complete layout is left untouched. Any duplicate/out-of-roster
unit, over-capacity zone, insufficient unused locked roster, unknown capacity,
or missing native map data produces a blocked result rather than a fabricated
defense.

## Journal and owner-queue contract

Per-account journal entries are keyed by a hash of the event-instance ID and
operation (`join`, `3v3`, or `5v5`); no account identifier or credential is
written. `starting`, `accepted`, and `uncertain` entries require reconciliation
before another mutation. The action does not restart helpers, switch sessions,
spend currency, or run battles. Live execution and persisted verification must
therefore be performed by the normal selected-account owner queue while it is
idle, with the redacted result retained by that owner.

The source and offline harness do not constitute live proof for Wonky or any
other account. A live result must include the native event/status timestamps,
the redacted enrollment response, and a fresh persisted `InitialData` layout
check for each configuration that was changed.
