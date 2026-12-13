# Grand Arena quest entry repair

## What changed and what remains unverified

The previous helper populated three native entry identities incorrectly. The recovered native caller passes the defense **squad ID as opponent_id**, the tournament **event instance as instance_id**, and leaves event_id empty. The corrected request follows that call path. This is a source-proven defect; the retained code 3 response contains insufficient detail to prove it was the only reason for that rejection. No corrected live entry or saved quest advance has yet been verified by this implementation chat.

This retains the earlier explicitly requested **client-reported outcome/criteria route**. It is not a native turn-by-turn combat engine. A requested win, an ability metadata mapping or an accepted BattleFinish receipt is not evidence that an objective advanced. Only freshly saved exact quest counter/claim transitions establish progress. Synthetic offline fixtures below establish helper behavior, not actual game execution.

## Native request audit

Recovered source root: `C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/work/analysis/bonus-decomp/DiffableCs`. Native binary: installed `C:/Program Files/EA Games/SWGoH/GameAssembly.dll`, inspected read-only. SHA-256 and source hashes are retained in `work/grand-arena-quest-repair/provenance.json` in the immutable handoff.

| BattleStart field | Native type and actual provenance | Previous helper | Repair |
| --- | --- | --- | --- |
| 4 player_squad | Squad; selected locked tournament unit instances, squad type 55 | Existing locked selection | Preserve, verify identities/size/usage |
| 5 event_id | Optional string; native GAC transition leaves EventId empty | Tournament event instance | Omit |
| 6 instance_id | String; EventInstanceId, assigned from TournamentEventInstanceID | Defense squad ID | Tournament event instance |
| 7 type | Enum varint; native tournament battle 9 | 9 | Preserve |
| 8 opponent_id | String; native GAC caller passes TerritoryTournamentSquadID | Defender player ID | Defense squad ID |
| 9 zone_id | String; SelectedZoneID from DuelZoneDefinitionID | Returned zone ID | Preserve |
| 11 tournament_match_id | String; native integer MatchID converted to decimal text | Text after previous fix | Preserve text, reject missing/invalid native ID |

The defender player ID is still validated against the returned opponent participant for target admission; it is not field 8 in this native battle mode. Map definition ID selects the saved 3v3/5v5 configuration; it is not substituted for the tournament event instance.

The mapping is established by all of these sources together, not protobuf names alone:

- `TerritoryTournamentPreBattleController.EnterBattle`, RVA `0x1A46140`, length `0x32C`: transition SquadID at offset `0x60` goes to BattleGameState.TransitionData offset `0xC0`; TournamentEventInstanceID at `0x38` goes to EventInstanceId at `0x60`; DuelZoneDefinitionID at `0x58` goes to SelectedZoneID at `0x98`; MatchID at `0x40` goes to `0xD8`. EventId at `0x48` is not assigned.
- `BattleController.Initialize(TransitionData)`, RVA `0x184AF40`: instructions `0x184B03E-0x184B04D` copy transition EventId offset `0x48` to controller `0x100` and EventInstanceId `0x60` to controller `0x108`, confirming the values survive into the native caller.
- `BattleControllerTerritoryTournamentModule.SendBattleStartRequest`, RVA `0x199E8B0`, length `0x483`: metadata interface slot 34 is get_TerritoryTournamentSquadID, slot 19 get_EventId, slot 20 get_EventInstanceId, slot 31 get_SelectedZoneID and slot 36 get_TerritoryTournamentMatchID. The native argument setup passes these to the named StartBattle parameters shown in `IBattleDomainController`.
- `BattleService.CreateBattleStartRequest`, RVA `0xF91360`, length `0x67D`: copies opponentId, eventId, eventInstanceId, zoneID and tournamentMatchID into BattleStartRequest native offsets `0x40`, `0x28`, `0x30`, `0x48`, `0x58`. `ProtoOutput/Protos/BattleStartRequest.cs` maps those offsets to wire fields 8, 5, 6, 9 and 11 respectively.
- `IBattleController` native metadata method order, not alphabetical display order, supplies the interface slot names. `BattleGameState.cs` and `TerritoryTournamentPreBattleState.cs` supply the transition offsets. Extracted method addresses and disassembly are in the private work handoff.

No request variants were sent to discover this mapping. No auth record was changed.

## Freshness, roster and target admission

A fresh compact account snapshot precedes native map status. The status read is `TerritoryRpc.GetTerritoryMapStatuses`, GameEventType 10, with no cached roster identifiers. Admission requires joined status, the current match ID, ATTACK state 2, a started match, and unexpired round/event deadlines against the newer profile/RPC server time.

Only UnitBattleStat entries from PlayerStatus.tournament_roster are selectable (definition field 13, instance field 14). Mutable current inventory is never substituted. Deployment unit_status entries with a deployed zone and **all** returned friendly-defense cells are excluded. Missing friendly defense evidence, missing frozen roster, duplicate frozen identities or unknown native 3v3/5v5 map configuration prevents quest entry. Selected locked ability skills must be present for a Protection Up provider; a current-roster ability alone does not establish frozen ownership.

An eligible target is an available status-1 squad with a nonempty native squad ID, belonging to the returned opponent participant, in reachable ACTIVE/OPEN zone state 2/3. Locked squads, lock names, completed zone attempts, fleets and absent squad cells are excluded. No fleet route, join or defense repair is added. Native zone_attempt_completed is respected; no additional attempt allowance is invented.

The native prebattle controller caches selected units before starting (`UpdateCachedUsedRoster`, RVA `0x1A46470`). The helper separately persists an admission ledger before any write, because process/session reloads must not lose uncertainty. This conservative reservation is released only into definitive rejection or verified consumption/progress states; it does not pretend an uncertain start consumed units.

## Native returned data, finish and authoritative progress

`BattleStartResponse` field 1 is **BattleData**, not a battle-ID string. BattleData field 1 is an integer battle_seed; field 4 is repeated BattleEncounter; field 10 is encounter_index. Neither BattleStartResponse nor BattleData declares a standalone battle ID. Code 3 is SERVERERROR, distinct from session-expired 4, auth-failed 5 and invalid-data 9.

Entry is admitted only with typed native seed/index and returned encounter/squad data. A returned tournament match status, when present, must match the selected match/map. Empty, malformed or conflicting data sends no finish and remains unresolved. The returned battle-data hash and encounter identifiers are retained for an admitted entry; no invented ID is added.

The existing client-result builder supplies BattleFinish.battle_state (field 2), battle_outcome (3), type 9 (7), submit_results (13), and BattleCriteriaStats (10). PvE campaign progress/stars field 11 is removed. BattleCriteriaStats.effect_stat is field 3, unit_stat field 6, squad_size field 9 and max_squad_size field 10; the last now uses the actual 3v3/5v5 configuration. `featcounter_shield_buff` is selected from native ability metadata with a locked basic/special skill. Its requested counter amount remains the existing client-reported policy (up to remaining count/10), not an observed native effect execution count. The outcome and effect amounts are therefore not represented as verified combat simulation.

A finish receipt is followed by a saved quest refresh. Verification compares an exact saved before/after counter or a false-to-true claim transition, not a previously claimed flag. Missing quest state and unchanged counters never become gains. The normal caller owns subsequent reward claims; this module does not invent claim history or attribute unrelated rewards. Consumed units remain excluded even if the next map response is stale.

## Durable bounds, cancellation and reconciliation

The private ledger lives below `runtime_config.data_directory()/gac-quest-attempts`, outside served assets. Its filename and round key hash the account identity; records contain only account-scoped unit/target IDs, run/attempt IDs, timestamps, response codes, returned-data hashes and exact quest transitions. It holds no endpoint URL, auth envelope or credential. Atomic writes happen before start and before finish. The owning account queue retains exclusive Session access.

An uncertain start, uncertain finish, cancellation after a possibly applied request, or a returned receipt whose quest refresh failed blocks replay across module/process reloads and stops dependent quest spending. A rejected entry is not repeated in the same round. No-progress pauses the round. Definitively consumed units remain excluded across runs. Keys include native event, match, round and deadline, so another account or later round is independent. Maximum battle allowance is checked before reads and bounded again in the ledger per account/run. Corrupt ledger data fails closed.

`gac_quest_reconcile.inspect(session, fresh_profile, quest_ids)` is a read-only owner inspection. It reads native map status, reports exact saved quest state and any native used-unit evidence against retained attempts. It never clears uncertainty, resets the ledger or sends a start/finish. Absence of a quest increment or absence of a deployed-unit marker does not prove that an ambiguous write was never applied. No guessed finish or schema probe is permitted.

Failures retain the exact logical RPC endpoint (service.method), operation phase, native code or safe transport classification, account/run/attempt identity, timestamp, event/match/zone/target context, locked squad context and a payload hash/type map. Exception text, raw requests, URLs and auth data are not logged.

## Retained incident evidence

Primary provided `quest-repair-context-redacted.json`, captured **2026-12-13 14:00:51.601963 UTC**, from existing hosted status with no game refresh. Its operationLog is empty; the host was busy with an existing group run. Its Shahnit Sleemo result retains:

- BattleStart code 3, battleEntryConfirmed=false, no finish submitted.
- Match ID 2; target `Auto-4zone_phase01_conflict02_duel01_squad0`.
- Quest `Achievement_TacticalGenius_10` (Protection Up).
- Units IDENVERSIOEMPIRE, FIRSTORDERTROOPER, CADBANE, FIRSTORDEREXECUTIONER, JEDIKNIGHTCONSULAR.
- Han Solo, General Kenobi and Darth Traya were separately skipped as unowned in the retained result.

The snapshot has no GAC request timestamp/run ID, raw request, returned event/zone/phase/frozen roster status or response packet. Its profile sync is 2026-12-13 13:48:23 UTC; that is not an attack timestamp. Its accountRuns entry is a different refresh failure and cannot date the attack. The card cannot prove a new attack after the independent 13:35 session renewal. Authentication renewal is not GAC protocol verification; no re-link/deletion is performed here.

## Supported route families and remaining prerequisites

The mapped routes are exact named-character offense wins (the resolved native definition, including HANSOLO, GENERALKENOBI and DARTHTRAYA) and Gain Protection Up in Grand Arena. Stormtrooper Han/Young Han never substitute for Han Solo. Protection Up requires an eligible locked native basic/special provider skill. Other criteria (debuffs, assists/bonus moves, banners, undersized wins and other feats) remain unmapped. Ten wins with one hero require multiple eligible rounds, not ten reuses of that hero in one round.

Offline regressions cover corrected identity/types, actual max squad size, locked ability ownership, used units, target lock/fleet/zone eligibility, server-time freshness, missing/malformed/mismatched entry, code3/no-finish, native rejection, cancellation, ambiguous start/finish, reload deduplication, per-account/round/run allowance isolation, prior-claim/no-progress handling and read-only reconciliation. No live native win or objective increment is claimed from these tests.

At the primary owner's next safe queue boundary, load the scoped modules together and preserve its pending source. Ensure the private ledger directory is durable and writable; do not add it to web assets or account migration exports. A one-case owner-controlled verification must obtain fresh same-account saved quests, phase/deadlines, frozen roster/deployment/friendly-defense evidence and a reachable character target; resolve any prior ambiguity first. Execute at most one normal eligible GAC quest battle (maximum=1, no spending/refill/join/defense repair), retain redacted entry/finish evidence, refresh saved quest state and report the exact delta or honest no-progress/rejection. If there is no eligible current round/provider/target, record that specific prerequisite and send no attack. Do not rerun an arbitrary all-account Smart job.

Primary must include the new modules in its idle loading mechanism. No orchestration/server/deployment files were edited. The shared `_attack_payload` correction also affects the existing participation-retreat caller; its separate UI/manual combat work remains paused and was not live-tested here.

## Isolation and immutable provenance

Branch starts at `0f6230b1ec5cd2b30cf830855604af03cc9ffdcf`. Before editing, the supplied 5,693-byte pending patch passed SHA-256 `c07a255dc915a0e8665940fd8f63b53aff6c3e22d118a3b7f714efa809c67f4d`, `git apply --check` and apply in this isolated worktree only. Applied helper SHA-256 was `2403bf69d4467da8452ebcb3b65833c4ce027b0c32275105719cd9dd84e770e8`, tests `e7031e1b588f474746a2963772f1cbd3595cae8ba3c5e41ae2d5ef6a049cf8e9`. The pending diagnostics are included in the scoped repair commit. Primary checkout, credentials and installed game/cache were not modified.

## Read-only eligibility queue inspection

The existing `grandArena.run` action now accepts `{"inspectOnly":true}` with an optional exact `questId`. This mode permits no battle allowance, loss or spending options. It refreshes the saved compact profile and native tournament map, then returns `readOnly=true`, `battles=0`, `questPlans` and `targetEligibility`, without starting/finishing a battle or updating the attempt ledger. Every target is checked with the same admission function as execution; diagnostics never relax identity/cell/lock/reachability checks.

`targetEligibility` preserves native zone state, zone-attempt completion, reported squad count, returned squad counts by native status and each returned available target's eligibility/reason codes. Missing cells, mismatched ownership, locked squads, non-character squads and unreachable/completed zones remain distinguishable. `questPlans` reports the exact quest, saved counter and whether its frozen unused squad/provider can be selected. The existing `matches` and `questState` fields retain the read-only native status and selected saved quest state. A closed phase returns its current matches and an explicit no-active-phase reason.

The execution owner can use `POST /api/accounts/action` with `{"allyCode":"CHOSEN_SAVED_ACCOUNT","path":"/api/action/grandArena.run","payload":{"inspectOnly":true}}` sequentially for saved accounts, preserving the exclusive existing queue. This does not create a second Session caller outside that queue, fan out mutations or use currency. Retain only the redacted result/identity/timestamps; no nonce or auth envelope. Use its evidence to choose a supported eligible route before a bounded live completion case. The earlier Shahnit waiting result alone cannot identify which admission condition failed.

## Native admission index audit (next release)

Further native inspection confirms `BattleDataDO.Factory.Get`, RVA `0x1D8F6B0`, directly indexes the returned BattleEncounter list using BattleData.encounter_index: instructions `0x1D90FF4-0x1D90FFB` compare that index to the returned list count, then `0x1D91001-0x1D91018` dereference the corresponding encounter. A missing list or index outside `[0,count)` cannot satisfy this native parse path. The GAC module's NumberOfEncounters getter at `0xC08530` returns one. The helper now enforces the same returned-list bound before any finish, and offline fixtures use native zero-based index 0 for their single encounter. This strengthens admission; no sparse seed-only outcome or invented encounter is submitted.

## Native target cell representations (next release)

`SquadCell` declares both inline unit_def_id at field 2 and UnitBattleStat at field 6; `UnitBattleStat` declares unit_def_id at field 13. Character/fleet classification now accepts the returned definition from either declared location. If both are present, they must agree. Unknown, missing or conflicting definitions still fail admission, as do fleet definitions. The selected event/match/zone/squad identities and all other target/roster guards remain required. Source hashes are in `work/grand-arena-quest-repair/native-target-definition-audit.json`. The frozen live inspection already reports both identity locations, so its result can establish whether this representation issue affected the prior account; this source change alone does not establish that historical cause.
