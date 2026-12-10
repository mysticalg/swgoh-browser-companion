# Smart Complete: Territory Battles and Grand Arena

These are separate selected Smart Complete activities and run before quest
energy use. Neither route buys attempts, spends crystals or changes Territory
War defenses.

## Territory Battles

Automatic TB deployment uses the existing native `TerritoryRpc.DeployUnits`
route. It reads current TB status, excludes already deployed units, respects
zone type/alignment and Avoid orders, and selects an officer-priority target.
With no officer priority, it only chooses a single unambiguous eligible target.
Multiple open targets for the same unit pool without orders are reported rather than choosing a guild
strategy arbitrarily.
A unique fleet target can still receive ships while character targets are ambiguous.

The selected roster and target are checked by the existing deployment planner.
One deployment is followed by a new TB status read, and every submitted unit
must be reported in the selected zone. Unverified or rejected actions stop
without retrying. Each target is attempted at most once per run. TB-only scans
do not request Territory War status, and the same preflight snapshot is reused
by planning instead of fetching it again.

Offline tests cover confirmed deployment, missing confirmation, Avoid orders,
closed phases and ambiguous targets. They do not establish a live deployment.

## Grand Arena

The current release inspects native tournament status (event type 10, response
field 4), finds the current match, identifies the player's side by player ID,
and checks native phase/deadline, missing defense slots and returned opponent
squads. During setup, field 76 saved layouts are matched using the native map's
`savedSquadConfigId` and `saveSquadZoneNumber`; empty match counts alone do not
trigger a repair warning when a saved defense already occupies the slot.
Deleted/empty saved squads do not occupy slots. Complete existing defenses are reported unchanged. Missing zone data
does not count as a complete defense.

**Automatic defense repair and attacks are not implemented in this release.**
Missing defenses and the native PvP execution gap are explicit blocked rows.
The route makes no SaveTerritoryDefense, DeployUnits, BattleStart or BattleFinish
calls. The next requirements are the original client's saved-defense update
semantics and opponent-map refresh, followed by validated squad selection and
native PvP battle execution. The shared combat engine remains incomplete;
client-reported wins are not a substitute for implementing it.

Native schema sources: installed 0.41.1 `GameEventType`,
`GetTerritoryMapStatusesResponse`, `TerritoryTournamentEventStatus`,
`TerritoryTournamentMatchStatus`, `TerritoryTournamentParticipantStatus`,
`TerritoryTournamentDuelZoneStatus`, `MatchState`, `TerritoryWarSquadStatus` and
`TerritoryZoneState` definitions in the workspace's recovered ProtoOutput tree.
The packaged map/config/zone lookup records version and SHA256 from the public
`swgoh-utils/gamedata` native definition export; no map ID substring heuristic
selects a 3v3 or 5v5 defense configuration.
