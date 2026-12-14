# Grand Arena enrollment wire audit

Read-only audit of installed `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
No game process, session, credentials, or live request was used.

The addressed Assembly-CSharp metadata identifies these original methods:

| Native method / instruction | Evidence and implication |
| --- | --- |
| `ChampionshipHomeView.HandleJoinTerritoryTournamentClicked`, `0x1B573A0` | Loads render data at view offset `0x358`, then its `0x70` field (`TerritoryTournamentEventStatusDO`). It checks `PlayerJoined` at `0x50`, then passes the string at status offset `0x10` (`EventInstanceID`) into the join callback at `0x1B573E3`. |
| `ChampionshipHomeController.OnJoinTerritoryTournament`, `0x1B51690` | Preserves the incoming string and passes it unchanged to service `0x1E4A1A0`, with player-event argument `9`. |
| `TerritoryDomainController.JoinTerritoryTournamentEvent`, `0x1E3FA30` | Also passes player-event argument `9` into the same service. |
| `TerritoryService.JoinTerritoryEvent`, `0x1E4A1A0` | Stores the supplied identity into request offset `0x10` at `0x1E4A2B6`. Calls enum converter `0x1680610` at `0x1E4A2BE`, then stores its returned value into request offset `0x18` at `0x1E4A2CC`. |
| Converter table at `0x16807A4`, entry `9` | Points to `0x16806CB`: `mov eax, 0xA`. Thus the serialized event type is `10`, not service parameter `9`. |
| `EventsDomainController.GenerateTerritoryMapStatusInstanceID`, `0x167C0D0` | Reads parent `EventDO.Id` plus child `EventInstanceDO.Id` and formats a status ID. Existing territory scan and returned native statuses use `eventId:instanceId`. |

ProtoOutput independently declares JoinTerritoryEventRequest field 1 as
`territory_map_id` and field 5 as **GameEventType**, whose tournament value is
10. `PlayerEventType` has a different numbering; it is an input to the service,
not the wire type.

The repaired builder requires the canonical parent/child identity and serializes
field 1 as that status ID and field 5 as integer 10. Omitted native event status
uses the declared locked default. Journal keys now include both identities;
unresolved legacy keys still block replay. Offline byte checks are reproducible
with `tools/audit_gac_enrollment_native.py`. This proves the request mapping;
only a later owner-queue join followed by authoritative joined-state refresh
can establish live enrollment.
