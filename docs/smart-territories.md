# Smart Complete: Territory Battles and Grand Arena

These are separate selected Smart Complete activities. TB deployment runs before long daily/quest work; Grand Arena runs after the first daily pass and before optional combat and quest loops. Neither route buys attempts, spends crystals or changes Territory
War defenses.

## Territory Battles

Automatic TB deployment uses the existing native `TerritoryRpc.DeployUnits`
route. It reads current TB status, excludes already deployed units, respects
zone type/alignment and Avoid orders, and selects an officer-priority target.
With no officer priority, it selects an available zone with the highest saved score, breaking ties by native zone ID. This fallback concentrates deployments instead of leaving all units unused when several zones accept the same pool. Officer priorities and Avoid orders remain authoritative. It re-reads current target and unit assignments after each deployment.

The selected roster and target are checked by the existing deployment planner.
One deployment is followed by a new TB status read, and every submitted unit
must be reported in the selected zone. Unverified or rejected actions stop
without retrying. Each target is attempted at most once per run. TB-only scans
do not request Territory War status, and the same preflight snapshot is reused
by planning instead of fetching it again.

Checks cover confirmed assignments, no confirmation, Avoid orders, closed phases, overlapping no-order targets, independent fleet targets and priority precedence. On 22 December 2026, eight saved accounts deployed 438 eligible units to phase-two Ion Cannon. Every unit assignment was verified by fresh native status; three lower-level accounts were skipped. All normal jobs used two full account snapshots and zero fallbacks.

## Grand Arena

The current release inspects native tournament status (event type 10, response
field 4), finds the current match, identifies the player's side by player ID,
and checks native phase/deadline, missing defense slots and returned opponent
squads. During setup, field 76 saved layouts are matched using the native map's
`savedSquadConfigId` and `saveSquadZoneNumber`; empty match counts alone do not
trigger a repair warning when a saved defense already occupies the slot.
Deleted/empty saved squads do not occupy slots. Complete existing defenses are reported unchanged. Missing zone data
does not count as a complete defense.

Setup-phase behavior is documented in [Grand Arena setup](gac-auto-setup.md). During an open attack phase, Smart Complete prioritizes eligible quest attacks, with one entry per account per run. If no supported quest can run, it selects an unused owned character squad for one scoring attack instead of recording only a participation retreat. Explicit participation controls remain separate.

The existing client-reported victory route now includes final opponent states bound to the actual entered enemy identities and the selected defense's definitions. It preserves the native encounter index, omits campaign stars, and does not invent unknown player health. This is a declared client result, not a complete turn simulator. Saved native defeated-squad states, player-zone score changes and quest claim flags supply the verification.

The opponent participant's `zoneAttemptCompleted` flag does not block an available defense squad: it records their attack. Reachable zone state, available target status, locks, owner identity, current attack deadline and unused locked-roster attackers still gate admission. No uncertain start/finish is replayed or journal erased.

“Remove Turn Meter N times” uses a native `delay` effect provider, requiring a locked-tier enemy-facing `SPEED_FILL` reduction. The scalar amount statistic does not establish this count-of-applications quest. This new route can run after a paused older scalar plan using different unused attackers; the previous attempt and consumed units remain recorded.

Live checks on 22 December confirmed score gains for all four level-85 saved accounts. Doughpot, Sebulbah and Wonky completed and claimed the Turn Meter objective. Lower-level accounts remain gated at 85; missing quest characters remain unavailable. Exact evidence is retained in the chat workspace under `work/tb-auto-deployment/`.

Native schema sources: installed 0.41.1 `GameEventType`,
`GetTerritoryMapStatusesResponse`, `TerritoryTournamentEventStatus`,
`TerritoryTournamentMatchStatus`, `TerritoryTournamentParticipantStatus`,
`TerritoryTournamentDuelZoneStatus`, `MatchState`, `TerritoryWarSquadStatus` and
`TerritoryZoneState` definitions in the workspace's recovered ProtoOutput tree.
The packaged map/config/zone lookup records version and SHA256 from the public
`swgoh-utils/gamedata` native definition export; no map ID substring heuristic
selects a 3v3 or 5v5 defense configuration.
