# Galactic War prerequisite and first startup

`helper/galactic_war_unlock.py` handles the native level-40 prerequisite and the verified first-entry operation for an account whose entire native War list is empty. It confirms the resulting War before the existing daily runner can use it. It does not set a local unlocked flag, grant whole-war simulation eligibility from player level, purchase a reset, or send a battle request.

## Native evidence

The installed `GameConstants.FeatureUnlockLevelCharacterGalacticWar` field is at offset `0xE64`; native constructor instruction `0x125CCF2` writes `0x28` (40). The first bracket's zero minimum is not the feature unlock level.

The executable inspection in [galactic-war-startup-evidence.md](galactic-war-startup-evidence.md) resolves the previous missing-startup-call blocker. In `WarCampaignController.Initialize` (`0x1161520`), native `_warDOList.Count == 0` branches to `ResetWarCampaign` (`0x11644f0`), then `WarCampaignService.ResetWar` (`0x116a2a0`). The service appends the default `WarDefinitionDO.Id` once to `ResetWarRequest.war_id`, repeated string field 1. The held catalogue has exactly one default, `ship.NORMAL_DIFF`.

The helper sends exactly `BattleRpc.ResetWar`, payload `0a10736869702e4e4f524d414c5f44494646`, only after the checks below. The native success path applies inventory delta and translates/adds returned War records; the helper uses one full confirmation snapshot instead of approximating those inventory/cap updates. This source evidence is static; it is not a successful live startup transaction or a guarantee of server acceptance.

## First-start gate

The gate requires all of the following from the already-held state. It does not fetch an account merely to qualify an uncertain UI absence:

- Confirmed integer player level 40–85, matching the decoded native Player level.
- A complete native-shaped `session._initial`: nonempty native player ID at field 1; one valid Player at field 2; one valid Inventory at field 5; valid decoded field/list shapes; finite positive confirmed server time.
- Native Player ally code exactly matches the confirmed profile's nine-digit ally code. If the profile supplies `playerId`, it must also match the native ID. The captured native ID is checked again after confirmation.
- The native Inventory crystal balance agrees with the confirmed profile.
- The **entire** native War list is empty. An omitted repeated field 35 means empty only within that complete identity-matched native snapshot. An unknown, invalid, partial or foreign record in a nonempty list is not first startup.
- The native catalogue still has exactly the verified default definition, its reset cap has one free action and no purchase costs, and any held War reset cap is unambiguous and does not show an active consumed allowance.

Sparse legacy test/compact objects without the native ID, Player or Inventory are blocked with the precise missing-evidence reason. Existing valid War state continues to support legacy compact profiles as before; a known below-40 level always prevents War actions, even with stale War state.

## One send and one confirmation

`prepare(session, profile, *, allow_progress=False, crystal_limit=0, max_sims=1000, progress=...)` keeps its existing API. Below level 40 it may use already-selected quest/campaign XP within the caller's remaining selected allowance. It then reevaluates the held native state. A dailies-only selection does not enable an unselected XP grind. Existing energy refill policy, campaign receipt checks and SIM/crystal limits remain in force.

When the first-start gate passes, the helper records an account-scoped session guard **before** sending ResetWar. It sends at most once for that native account/session, including across later Smart preparation boundaries or new job tokens. It does not evict unknown attempts to make room for another send. The guard is bounded to eight account identities per session; reaching that bound fails closed.

A successful response must have the native ResetWarResponse field shapes. If it includes a War, that receipt must be the expected complete fresh War, with the exact catalogue node set, valid node identities/statuses, matching War level, valid flags and an initially unlocked battle. Wrong IDs, duplicates, completed/claimable nodes, malformed or incomplete War receipts remain unconfirmed. An empty response may use the confirmation snapshot; it is not itself treated as success.

There is at most one `account_snapshot(session)` confirmation read, followed by the existing `finish_snapshot(session, profile)` enrichment. Its native player ID, ally code, level and resource/profile agreement must be valid. It must contain one complete fresh `ship.NORMAL_DIFF` War. Only then is the gate `available`; native `sim_available` remains solely a server-provided flag. There is no refresh loop or receipt-only invented War projection.

No crystal spending is requested for first startup. An observed crystal debit is retained, reported once and treated as an error before continuation. A confirmed same-account refresh preserves its balances even if War confirmation fails. A foreign-account refresh is never returned as the original profile.

## Rejections and uncertainty

A native `RpcError` is reported as `startup-rejected`, retaining its response code without another request. Code 4 is specifically the native `SESSIONEXPIRED` value; it asks for the native session to be renewed/relinked, and is not described as an unknown network result.

A transport failure, cancelled send, malformed response, failed confirmation read, mismatched account, missing War or incomplete confirmation is `startup-unconfirmed`. The possibly accepted send is never replayed. Safe transport diagnostics retain type/phase classification without raw endpoint, payload or credential strings. These errors stop subsequent selected spending through the existing Smart error handling. A session guard with an unresolved attempt also prevents a later unrelated snapshot from silently authorizing battles. Reconciliation/recovery requires explicit review; creating a new authenticated Session is a new intent, not an automatic retry mechanism.

## Existing integration and offline validation

The existing Smart and daily hooks remain unchanged in this change set. Smart uses the same remaining per-account XP/crystal/SIM allowance, checks before the daily pass, and may recheck after later confirmed quest/level changes. Already available native Wars continue through the established node runner, claimed daily checks and free completed-war restart behavior.

`tests/test_galactic_war_unlock.py` retains its 13 prerequisite/integration tests and adds native-shaped first-start cases: level 39/40/43, exact request bytes, one read, nonempty/unknown Wars, missing/malformed identities, stale levels and balances, consumed/expired/malformed caps, unknown transport across job tokens, native code-4 and code-9 rejection, absent/bad/partial receipts, account/player-ID switches, failed confirmations, crystal debits, cancellation and replay guards.

All requests in this test suite are fake-session methods. No live helper call, account refresh, startup request, spending run, helper restart or publication was made by this implementation task. Only the owned helper, test and document were edited. The primary owner retains backend loading and any separately authorized eligible-account live check.

