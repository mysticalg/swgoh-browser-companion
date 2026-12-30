# Episode Points in Smart Complete reward receipts

Sebulbah's successful Smart Complete run reported inventory credit field 33
as an unparsed reward during Quest-first completion. The native
`Protos.InventoryDeltaSegment.EpisodeXp` definition identifies protobuf field
33 as `episode_xp`, a repeated signed int32 list. This is Episode Points,
separate from Episode currency (wallet currency 48) and Episode keycards.

The shared `RewardTotals.receive` now decodes both packed and unpacked values,
reports positive credits as `Episode progress / episode_points / Episode Points`,
and leaves debits out of earned-reward totals. It rejects truncated values,
negative credits, invalid int32 encodings and totals beyond the int32 range.
Zero credits add no reward row. Other unrecognized fields remain disclosed.

The existing local-state handler already applies this credit once to
`EpisodeStatus.pointsEarned` (InitialDataResponse field 83, status field 2).
Reward reporting does not apply that balance change again. No inventory or
account-state reconciliation checks were relaxed. Existing consumed receipts
are not claimed again or rewritten using an inferred reward quantity.

This is the shared receipt path used by Smart Complete, nested quest claims
and free-reward claims for any selected account. No account or event toggle is
required. `Episode Points` resolves to the existing native Episode XP icon.

Source: the local native signature export at
`E:/codex/2026-12-06/get-the-user-s-swgoh-browser/work/swgoh-signatures/DiffableCs/ProtoOutput/Protos/InventoryDeltaSegment.cs`
(`ProtoMember(33, Name = "episode_xp")`) and
`Assembly-CSharp/InventoryDeltaHelper.cs` (`ProcessEpisodeXp`).

`tests/test_episode_point_rewards.py` covers the wire forms, debits, malformed
data, persistence, reporting without a second balance change, and 22 actual
Smart invocations against synthetic server fixtures (11 arbitrary accounts,
two successive runs each). Those fixtures are distinct from live verification.
