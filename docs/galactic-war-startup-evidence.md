# Native Galactic War first startup

The installed native client **does call `BattleRpc.ResetWar` when entering Galactic War with an empty native War list**. This is established from executable bodies and their held method-address map, rather than the request schema alone. No game request was sent during this inspection, and no helper/runtime behavior was changed.

## Source and reproducibility

- Read-only executable: `C:\Program Files\EA Games\SWGoH\GameAssembly.dll`, 100,144,512 bytes; SHA-256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`; image base `0x180000000`.
- Held address maps: parent workspace `work/analysis/addressed/Assembly-CSharp.dll` and `ProtoOutput.dll`. Addresses/lengths were extracted using the existing parent `work/method_addresses.ps1`.
- Held field/signature evidence: parent `work/analysis/signatures/DiffableCs/Assembly-CSharp/{WarCampaignState,WarCampaignController,WarCampaignDomainController,WarCampaignService,GameDataDomainController,WarDefinitionDO,WarCampaignTranslator}.cs` and `ProtoOutput/Protos/{ResetWarRequest,ResetWarResponse}.cs`.
- Held data: parent `work/analysis/warDefinition.json`, version `0.41.1:e3_sd4ruRxmH3SwIiNsItA`, SHA-256 `42a02ec8a33dac3b9229a570d26c58b70bc860361346b668124c99a318ba75c7`.
- Extraction, disassembly, selected maps, source hash and deterministic checks are under ignored `work/galactic-war-startup-evidence/`. Run `python work/galactic-war-startup-evidence/disassemble.py` and `python work/galactic-war-startup-evidence/verify.py` from this repository. The latter passed 15 exact instruction/call assertions with zero network requests.

Addresses below are RVAs. Add the image base above for virtual addresses, e.g. `Initialize` VA `0x181161520`.

## Verified control flow

| Native method / branch | RVA | Observed behavior |
| --- | --- | --- |
| `WarCampaignState.SC_Enter` | `0x1168340` | Calls `WarCampaignController.Initialize` at `0x11683c5`. |
| `WarCampaignController.Initialize` | `0x1161520` | Fetches the default War definition via `0x1cc2a50` and stores it in `_warDefinitionDO` (`+0x148`). |
| Empty-list test | `0x11616ce`–`0x11616df` | Reads domain `_warDOList` (`+0x28`), compares `List<WarDO>.Count` (`+0x18`) to zero, and jumps to `0x116179d` only when empty. A null domain/list takes the exception path, not first startup. |
| Nonempty branch | `0x11616e5`–`0x1161783` | Gets the War using the default definition ID, assigns controller `_warDO` (`+0x140`), and continues UI dispatch. It does not call reset here. |
| First-start branch | `0x116179d`–`0x11617ec` | Constructs the success delegate and calls `ResetWarCampaign` at `0x11617ec`. |
| `WarCampaignController.ResetWarCampaign` | `0x11644f0` | Obtains domain `_warCampaignService` (`+0x10`) and calls `WarCampaignService.ResetWar` at `0x11645e2`; this is the domain forwarding operation inlined into the controller. |
| `WarCampaignDomainController.ResetWar` | `0x1169e90` | Independently confirms the forwarding chain: `_warCampaignService.ResetWar(success, null, null)` at `0x1169eac`. |
| `WarCampaignService.ResetWar` | `0x116a2a0` | Creates request, obtains its WarId list, appends the default definition ID, and dispatches through the existing service request path. Metadata declares service `BattleRpc` and method `ResetWar`. |

The first-start branch tests **the entire War list being empty**, not “one requested ID was absent from a nonempty list.” This evidence does not justify resetting for malformed/incomplete account responses, unknown War IDs, or failed authentication/status loads. It also does not equate every absent UI quote with an authoritative empty native list.

## Exact request construction

`GameDataDomainController.GetWarDefinition()` is RVA `0x1cc2a50`, length `0x68`. It reads `_warDefinitions` at `+0x108`, checks its count, and returns element zero (`0x1cc2a9b`). The other overload `GetWarDefinition(string)` is `0x1cc2970` and is **not** the service call here.

Inside `WarCampaignService.ResetWar`:

1. `0x116a378` calls `ResetWarRequest.get_WarId` (`0x3dffb40`).
2. `0x116a38f` calls default `GetWarDefinition()` (`0x1cc2a50`).
3. `0x116a3a6` reads `WarDefinitionDO.Id` at `+0x18`.
4. `0x116a3b1`–`0x116a3f4` performs a single `List<string>.Add` (including its grow-array branch) with that ID.
5. The request is passed into service dispatch at `0x116a4c7` / `0x116a4d1`.

The held `warDefinition.json` contains one definition, `ship.NORMAL_DIFF`, with cap key `WAR_DAILY_ACTION_CAP`. Therefore this held client/data combination constructs **one** `ResetWarRequest.war_id` entry: `['ship.NORMAL_DIFF']`. It does not send an empty ID, all possible IDs, a node ID, or an account/roster ID. Despite its historical `ship` prefix, the exact native definition ID must remain unchanged.

The protobuf schema declares `war_id` as repeated string **field 1**. The representative encoded payload for the held definition is `0a10736869702e4e4f524d414c5f44494646`. This is an offline schema/ID check; it was never submitted.

## Confirmation path

`WarCampaignService.ResetWarSucceeded` (`0x116a510`, length `0x228`) applies response inventory delta, obtains `ResetWarResponse.War` via `0x3dffbd0` at `0x116a5e2`, translates each returned War using `WarCampaignTranslator.Translate(War)` (`0x116b070`), then calls `WarCampaignDomainController.AddOrUpdateWar` (`0x1169430`) at `0x116a69e`.

The controller success closure `<ResetWarCampaign>b__0` (`0x11682a0`) then fetches the War by the stored definition ID and stores `_warDO` before continuing. The native first-entry success does not manufacture local nodes or treat the send alone as success.

An implementation should retain authoritative confirmation of the expected returned/refreshed War and known nodes before continuing battles. A transport failure or absent/malformed confirmation must remain unconfirmed, without automatically replaying a potentially accepted reset.

## Remaining limits

- This is static native evidence for the held executable/data version, not an observed successful first-start server transaction. Server eligibility, level gating, cooldown/cap enforcement and failures still require the existing confirmed account feed and result handling.
- The inspected empty-list branch and service contain no separate first-start RPC and no local daily-cap check. This does not prove that server-side first startup is free, bypasses a cap, or is accepted for every account.
- Missing a default War inside a **nonempty** list is a different case; the inspected startup branch does not prove a safe repair for it.
- No automatic retry, spending change, battle start, account refresh, helper restart or publication occurred in this task. Only this document and new ignored evidence files were written; no commit was made.
