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
