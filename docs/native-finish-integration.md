# Native finish integration checkpoint

The retreat runtime is not yet connected to an account transport. The next
implementation must assemble the original request from actual runtime state,
not from a desired quest result.

Recovered `ProtoOutput/Protos/BattleFinishRequest.cs` establishes these fields:

| Field | Native member |
| --- | --- |
| 1 | ordered battle rounds |
| 2 | BattleState |
| 3 | BattleOutcome (default LOSS = 2) |
| 5 | is_editor |
| 6 | battle_timed_out |
| 7 | BattleType (default PVEBATTLE = 1) |
| 8 | battle records |
| 9 | app_crash_recovery |
| 10 | BattleCriteriaStats |
| 11 | CampaignElementProgress (default HIDDEN = 1) |
| 12 | raid scores |
| 13 | submit_results (default true) |

`NativeBattleState.proto` already produces nested BattleState wire bytes.
`serialize_statistics` produces structured values, now accepted by the strict
`journey_wire.encode('BattleCriteriaStats', values)` encoder. An integration test
checks actual builder output, literal native effect/scalar field numbers and
signed counter overflow without substituting desired quest counts.
These are not a complete wire request. They are separate from the genuine retreat
outcome/callback controller. A valid next adapter therefore needs the native
composition of the two nested messages and actual round,
record, progress, timeout and battle-type inputs. No empty list or default may
be substituted merely because a request field is optional.

Statistics serialization already rejects missing checkpoints and unsupported
ultimate-charge state. Final state capture rejects pending work and unsupported
summon, transformation, replacement and fleet factories. Preserve those guards
when wiring the request; a matching protobuf shape does not establish complete
combat execution.

Validation at this checkpoint: 36 final-state/result/retreat tests passed
offline. No finish request was sent, and no live quest progress was verified.
