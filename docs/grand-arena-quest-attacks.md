# Automatic Grand Arena quest attacks

Supported quest routes now include offense wins with a specifically named squad member (including Han Solo and Darth Traya), and `Gain Protection Up ... in Grand Arena`. Other Grand Arena criteria remain explicitly unmapped. The ordinary campaign runner never substitutes for these battles.

This uses the existing user-requested **client-reported outcome/criteria path**, extended to Grand Arena. It is not the completed turn-by-turn native combat engine. An accepted finish receipt alone is not reported as quest progress: a refreshed saved quest state must advance or show a claim. No live Grand Arena quest advance has yet been verified for this new route; the currently running helper has not been restarted to load it.

## Entry and eligibility

- A joined, unexpired attack phase and an available character-defense target are required.
- Squad size comes from the native map's `3v3`/`5v5` saved configuration, not its name.
- Only the locked tournament roster is eligible. Already deployed/used units and all returned friendly-defense cells are excluded. Missing roster evidence blocks entry.
- Exact character definitions are required. Stormtrooper Han and Young Han do not substitute for Han Solo; an unowned Traya is skipped.
- Protection Up selects an available owned locked-roster character whose native ability metadata maps to `featcounter_shield_buff`. Its client criteria share a battle with a named-character quest where compatible.
- Submitted units are reserved locally immediately after a returned finish. They cannot be reused in the same run even if a later status response is stale. Ten wins with one character therefore accumulate across eligible rounds; this does not loop that character through ten wins in one round.

The installed native `BattleStartRequest` declares tournament match ID field 11 as a **string**, although the status stores match ID as an integer. The prior helper encoded the request as a varint; it now sends text. Entry includes the native event, zone, opponent, returned defense-squad instance ID (field 6), Grand Arena battle type 9, and tournament-attack squad type 55. The instance-ID mapping still needs live validation. No campaign mission, energy refill or crystal purchase is submitted.

Native source: recovered `ProtoOutput/Protos/BattleStartRequest.cs`, `SquadType.cs`, `TerritoryTournamentEventStatus.cs`, `TerritoryTournamentPlayerStatus.cs`, `TerritoryPlayerUnitStatus.cs` and `UnitBattleStat.cs` in the workspace analysis tree. Wire-format evidence does not establish a successful account battle.

## Verification, claims and repeat bounds

The first attack is followed by a compact account confirmation. Only persisted quest counters establish gains. A no-progress objective is paused for that account/run; an unchanged unavailable squad or missing target is not retried through later Smart Complete passes. A closed phase is scanned at most once per run. Rejected entry code 9 sends no finish and allows independent work to continue. An ambiguous finish stops further spending and is not replayed.

Smart Complete's Grand Arena stage prioritizes eligible quest attacks over its earlier participation-retreat fallback. Complete-all-quests also invokes the same route, within its existing maximum battle allowance. The ordinary following completed-objective claim stage collects earned rewards. Defense repair, joining a closed/unjoined event, fleet attacks and other Grand Arena feats are not added by this change.

Focused mocked tests cover exact Han presence, Protection Up counter encoding, native match-ID/squad types, 3v3 roster limits, used-unit exclusion, missing roster/closed phase, saved progress, no-progress and rejected-entry handling, battle allowance and error propagation, and quest routing before campaign spending. These are offline regression tests, not proof of a live win or feat increment.
