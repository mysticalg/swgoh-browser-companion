# Ordinary PvE special-move completion

`helper/journey_move_finish.py` now owns a source-backed special-registration
list, rather than treating the player's special-finished module callback as a
no-op. This is ordinary Python under an explicit `NoOpAudioSystem` profile;
there is no executable-memory/native invocation or live battle claim.

| Build0.41.1 source | Behavior |
| --- | --- |
| PvE player `OnLimitBreak` `0x1D7AC10` | Forward the actual controller, targets and AbilityContext to UnitsController registration |
| `RegisterPlayerUnitPerformingLimitBreak` `0x1D80500` | Increment list version and append, including duplicate controllers; after append post audio only when count is1. Targets/ability are unused by this body |
| PvE player `OnLimitBreakFinished` `0x1D7AC50` | Return if module context is null; otherwise deregister the actual controller |
| `DeregisterPlayerUnitPerformingLimitBreak` `0x1D80610` | Remove the first matching controller using native `List.Remove` `0x37B0E60`; ignore its boolean result; post audio whenever resulting count is0 |
| PvE opponent start/finish `0xBBB6A0` | No-op module bodies |
| Both `NoOpAudioSystem.PostEvent` overloads `0xC092F0` | `xor eax,eax; ret`: return0 without modifying combat |
| Immediate move-finish closure `0x1D7A260` | Write moveState2, run special-finished module callback for a special, then continue actual queue/additional-action/turn evaluation |

The count-zero audio rule includes a missing deregistration against an already
empty list. The model preserves this detail rather than treating audio as only
a nonempty-to-empty transition. Missing removal against a nonempty list leaves
both list version and audio calls unchanged.

An optional observer records the no-op audio boundary after list mutation.
It is not an invented `OnAbilityFinished` subscriber. Fresh empty ability
observers remain an explicit supported configuration; real subscribers,
queued moves and additional-action selection retain their existing guards.
The admitted finish helper calls the real module callback before evaluating
turn conditions, so evaluation sees the updated registration list.

Nine registration regressions and five existing finish regressions pass,
covering duplicates, removal order, missing removals, owner/module behavior,
context teardown and state-write/deregistration/evaluator order. Whole battle
execution and live quest-counter advancement remain separate requirements.
