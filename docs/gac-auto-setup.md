# Grand Arena enrollment and defense setup

The `grandArena.run` action accepts one explicit mutation shape:

```json
{"autoSetup": true}
```

The selected-account owner queue can dispatch that action. The selected Smart
`gac` step invokes the same setup-only action; it no longer submits default
participation losses. The explicit setup payload cannot include `maxLosses`,
quest options, refills or claims. The implementation is bounded to one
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
   canonical `eventId:instanceId` status identity. An active unlocked unjoined
   event may have no status yet; admission checks its authoritative criteria
   and deadline. A present status supplies joined/current-match state.
3. If the fresh status is not already joined, the exact native request is
   `JoinTerritoryEventRequest`: field 1 is the canonical status/map ID and field 5
   is `GameEventType.TERRITORYTOURNAMENTEVENT` (wire value `10`). The native service
   converts its player-event parameter `9` before serializing. A successful
   RPC is not accepted as proof by itself; a second status refresh must return
   `joined=true`.
4. The locked tournament roster is read from the fresh tournament player status
   (`UnitBattleStat` rows). Both the native unit base/definition and instance ID
   are retained. Duplicate base or instance identities, deployed/used units,
   and a missing locked roster stop planning.
5. Existing `InitialData` field 76 layouts are decoded for the native saved
   squad configuration IDs (`3v3` and `5v5`), zone numbers, capacities, squads,
   unit base IDs, datacrons, and action values. Unknown configuration or zone
   capacity is never synthesized. The recovered client keeps these as separate
   saved-squad configuration presets (`TerritoryTournamentMapDefensesDO` is
   keyed by config ID and the UI exposes config tabs), so a unit may appear in
   both the 3v3 and 5v5 alternatives; uniqueness is enforced inside each
   preset and against the event's deployed/used identities.
6. For a configuration with empty confirmed slots, the full native
   `SaveTerritoryDefenseRequest` is encoded: field 1 contains `TerritoryDefense`,
   which carries the saved-squad config ID and `ZoneDefenses`. Each new
   `ZoneDefenseUnitSquad` uses native `DefenseUnit` base IDs, leader/default
   squad-unit types, cell indexes, and `DefenseAction.NEW`. Existing squads are
   preserved byte-for-byte where possible.
7. `PlayerRpc.GetInitialData` is refreshed after every save. The operation is
   marked verified only when every planned zone is present with the expected
   capacity, every existing and newly planned squad is present in order, and
   every unit's native base ID, cell index, leader/default type, and datacron
   identity match. A missing zone or changed existing squad is unverified. An
   RPC rejection, transport ambiguity, or failed refresh is journaled and no
   save is replayed automatically.

## Planning policy

The planner uses only the locked roster and the checked-in unit catalogue. It
scores quality from native level/tier/relic/star fields, prefers a viable leader,
and rewards shared native `affiliation_`, `profession_`, and `teamup_` category
tags plus role diversity. It first reserves one complete same-size,
tag-cohesive offense squad when roster slack allows; when the roster cannot
support a complete reserve, every remaining unit is reported as reserve rather
than being described as a usable squad. It excludes units already deployed or
used in the event. This is a transparent heuristic, not a claim to reproduce
the game's hidden kit simulation or to rank teams by raw GP.

An existing complete layout is left untouched. Any duplicate/out-of-roster
unit, over-capacity zone, insufficient unused locked roster, unknown capacity,
or missing native map data produces a blocked result rather than a fabricated
defense.

## Journal and owner-queue contract

Per-account journal entries are keyed by a hash of the canonical parent/child event ID and
operation (`join`, `3v3`, or `5v5`); no account identifier or credential is
written. `starting`, `accepted`, and `uncertain` entries require reconciliation
before another mutation. The action does not restart helpers, switch sessions,
spend currency, or run battles. Live execution and persisted verification must
therefore be performed by the normal selected-account owner queue while it is
idle, with the redacted result retained by that owner.

Unresolved entries from the earlier child-only journal key are also checked.
Correcting the request format cannot authorize a replay of an uncertain write.

The source and offline harness do not constitute live proof for Wonky or any
other account. A live result must include the native event/status timestamps,
the redacted enrollment response, and a fresh persisted `InitialData` layout
check for each configuration that was changed.

## Parent admission and current limits

The source-pinned catalogue also preserves conflict-zone combat types and
original defense-entry constraints. The linked conflict determines whether a
saved zone is for characters or fleets; a preset name alone cannot do so.
Only original rules which agree across maps using the same native saved config
are admitted. Unknown rules block a save. Character selection excludes ships,
checks native minimum level/tier/rarity/relic limits and legend/big-unit limits,
and blocks additional unsupported category/era/ability restrictions.

Fleet squads are preserved byte-for-byte. Missing fleet slots remain explicitly
unsupported; this implementation does not fabricate a fleet composition or
report those slots complete. Native player identity and durable journal storage
are required before a real-account write. Closed setup phases/deadlines preserve
all defenses. The exact entire persisted configuration is verified after saves.

The parent integration is locally loaded. Its first bounded Wonky queue check
stopped at inactive-session validation, before any enrollment/defense/battle
request. The already-running native game then supplied the exact matching active
Wonky session; only that saved credential was renewed, the other seven unchanged.
The next selected-account check confirmed authentication and the fresh profile,
then received an active tournament event with no matching status under the
current identifier comparison. It sent zero join/save/battle/refill requests.
Enrollment remains unverified. The separate native admission follow-up is
checking the canonical parent-event/child-instance identity and pre-join status
sequencing before another mutation can be admitted.
