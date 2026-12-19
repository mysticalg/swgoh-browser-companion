# Territory War signup

The existing Smart Guild deployment option checks Territory War signup before
daily and quest work so a short opt-in window is handled first. The standalone
`territory.tw-enroll` action uses the same runner. It sends no defense, roster,
battle, leave, purchase or retry request.

The native player gate is level65 and a non-starter Guild, followed by the
server's event availability. Already joined requires this player's exact
`TerritoryWarStatus` participant11 or legacy member-ID10. Generic event-instance
joined14 alone is insufficient. The server's participant eligibility flag is
returned separately and is never inferred from level or membership.

Native `TerritoryWarStatusDO.Factory.Get` (RVA0xFEBE40) treats the event-instance
start time as **attack start**. Its opt-in deadline is attack start minus the
map definition's setup duration and matchmaking duration. Native
`GetCurrentPhase` (RVA0xFEBA60) permits OPT_IN when currentRound0, AwayGuild is
absent, and the status clock is at or before that deadline. The generic map's
round-end field is not used as the signup deadline. The six pinned duration
pairs come from `territoryWarDefinition.json`, version
`0.41.1:e3_sd4ruRxmH3SwIiNsItA`, SHA256
`b282f1a7a1218aa31ed0f39c8a25345202caa26e300afeac35cb93dda498d766`.
Unknown definitions and closed phases are skipped without a mutation.

The native feature gate is `FeatureUnlockLevelTerritoryWars` (GameConstants
offset0xE94, constructor write RVA0x125CD6A=65). The enum38 dispatch in
`GetFeatureUnlockLevel` (RVA0x12558B4) and
`TerritoryFeatureRequirementsNotMet` (RVA0x12E0B00) confirm the level and
nonempty starter-Guild type checks. There is no invented level85 restriction.

Signup calls `TerritoryRpc.JoinTerritoryEvent` with canonical map instance
`eventId:instanceId` in request1 and explicit game-event type8 in request5.
The response2 contains Territory War status; fresh `GetTerritoryMapStatuses`
(request1=8, response3) then verifies this player's participation. These native
schemas are in ProtoOutput0.41.1 `JoinTerritoryEventRequest/Response`,
`GameEventInstance`, `TerritoryWarStatus`, and `TerritoryWarParticipant`.

Smart's existing state-only join adapter applies the reply. Fresh read statuses
atomically update held map/Guild records and the same local profile, without a
GetInitialData request. The run retains its initial and final account snapshots.
A definite native code9 rejection of this exact free TW request is nonfatal and
is not replayed; all other failed mutations retain their existing stop policy.
Transport failures and an unconfirmed accepted join stop further mutations.

Focused tests use an independent raw-protobuf server fixture. They verify
deadline boundaries, level65/starter Guild admission, own participation and
eligibility, no replay, narrow rejection handling, local projection consistency,
signup order, disabled options, and exactly two Smart account snapshots.

## Future-event shortcut

A fresh starting snapshot may contain both the current joined war and a future
event whose personal map has not been created. The latter no longer forces
`GetEvents` and `GetTerritoryMapStatuses` when its native display window is
positively in the future. Missing or ambiguous timing still uses fresh reads.

Native0.41.1 `GameEventInstance.display_start_time` is wire field4. Original
`EventInstanceDO.CanBeDisplayed` (RVA`0x16767B0`, length170) subtracts60 seconds
from `DisplayStartTime` before its `TimeIsPast` check. The getter at
RVA`0x1676960` is `48 8b 41 50 48 83 e8 3c c3`. The inspected DLL SHA256 is
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`;
the display method body SHA256 is
`068a258353af7e3d49d00a6d8f20f7da53208722ee4bf02699f12e2f83c276a2`.
Source schemas are in the workspace's recovered
`bonus-decomp/DiffableCs/ProtoOutput/Protos` and
`bonus-decomp/DiffableCs/Assembly-CSharp/EventInstanceDO.cs`.

The shortcut uses the larger of the last confirmed server time and snapshot
server time plus snapshot age. At `display_start_time−60`, it falls through to
fresh checks. Attack start being in the future is never sufficient evidence.
An exact own participant record proves already joined even for a map definition
not yet in the helper's duration table. Ambiguous identity or disagreeing held
Guild/personal records still require a fresh lookup.

This avoids the two TW lookups inside Smart without adding an account snapshot.
The standalone action's final full display-preview build remains separate;
this shortcut does not claim to eliminate that CPU cost.
