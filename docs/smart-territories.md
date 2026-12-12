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

Automatic defense repair remains unsupported and missing defenses are explicit
blocked rows. During an open attack phase, Smart Complete can now make one
guarded native participation attempt by selecting a saved arena squad (or an
owned fallback squad), sending `BattleStart` with battle type 9 and the native
event/match/opponent/zone identifiers, then submitting a real retreat through
`BattleFinish`. A fresh tournament-status read is required before the attempt
is reported. This records a server-side loss/participation attempt only; it
does not fabricate a win, feat counter, or banner result, and a server rejection
stops the account without retrying.

A separate automatic quest route now prioritizes supported named-character offense-win and Protection Up objectives over the participation fallback. It uses locked-roster eligibility and the existing user-requested client-reported result path, with persisted quest-counter verification and no repeated failed objectives. This is not a completed turn simulator, and no live GAC quest gain has been verified for that route. See [Grand Arena quest attacks](grand-arena-quest-attacks.md). Saved-defense repair and the remaining combat engine stay incomplete.

Native schema sources: installed 0.41.1 `GameEventType`,
`GetTerritoryMapStatusesResponse`, `TerritoryTournamentEventStatus`,
`TerritoryTournamentMatchStatus`, `TerritoryTournamentParticipantStatus`,
`TerritoryTournamentDuelZoneStatus`, `MatchState`, `TerritoryWarSquadStatus` and
`TerritoryZoneState` definitions in the workspace's recovered ProtoOutput tree.
The packaged map/config/zone lookup records version and SHA256 from the public
`swgoh-utils/gamedata` native definition export; no map ID substring heuristic
selects a 3v3 or 5v5 defense configuration.
