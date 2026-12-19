# Genuine ordinary PvE retreat after an ability

`journey_quit_runtime.py` connects the admitted source quit path to actual local
combat state. It never requests a win, fills a desired quest counter or supplies
an account transport. Thermal Detonator attempts come from the completed native
Zam graph; retreat preserves those local statistics. Whether this server quest
awards progress on retreat still requires one real finish/counter check.

| Source checkpoint, build0.41.1 | Reproduced behavior |
| --- | --- |
| `HandleBattleQuit` `0x19ACC30` | Set `_hasBeenQuit=true` first; if move-started call TweenManager.DespawnAll; hide pause screen; request fast transition; queue121 for PvE or78 for PvP |
| `TweenManager.DespawnAll` `0x253D1A0`, DOTween assembly | May run tween kill callbacks. This adapter requires actual zero active tweens and a functional empty-state teardown returning0; it does not discard nonempty tween callbacks |
| `NguiTransitionController.ShowFastTransition` `0x102BCF0` | Presentation request before state121; loading/animation completion is not awaited or falsely reported |
| `IsQuittingState` `0x19A9800` | Native enum name starts with the actual metadata literal `BattleEnd`; states59–136 match in this build |
| `SetBattleState` `0x19A98B0` | With EnableBattleFsmStateGuardOnRetreat, post-quit non-BattleEnd requests are ignored;121 is admitted |
| State121 jump-table entry `0x19AC612` | Invoke SendBattleFinishRequest, then request captured121+1 only on completion |
| `SendBattleFinishRequest` `0x19AD210` → PvE `OnBattleFinishRequest` `0x1854BB0` | Reach actual FinishBattle builder with submitResults=true, onFinished, onFailure=null, practiceMode=false |
| `get_BattleOutcome` `0x19A9780` | Existing actual encounter status1 and override0/1 derive native RETREAT2; protocol translation is RETREAT3 |

The quit handler does not change encounter status, override, core status, health,
effects, turn counters, action state, RNG or pending counters. It does not run
the encounter-end recovery/EndRound path first. The adapter additionally admits
only completed player-ability callbacks, no pending damage/death work and genuine
in-progress health-derived encounter state, so a terminal encounter cannot be
relabeled as retreat.

`advance_pve_quit` requires a functional actual current-state/statistics builder
and a send boundary. A non-null prepared request is sent once. Sender return
values are not success; only its observed completion callback requests122.
Pending/repeated calls do not rebuild or resend. Failure stays failure. A send
exception after possible transmission preserves the original pending request
identity and exposes an unknown outcome, avoiding an automatic duplicate finish.

Ten offline tests pass, including original Zam AoE attempts retained across a
derived retreat, native outcome mapping, request order, pending versus observed
completion, failed/unknown sends, duplicate suppression and tween guards. The
finish builder in these tests captures local evidence only; no real request was
sent and no server quest-counter advancement is claimed.

The earlier victory-path audit also found PvE OnEncounterFinish `0x1991E30`
does actual timer/view work only when time has not run out AND timer source is
ENCOUNTER2. Untimed/mission-source branches return. This does not complete the
separate State42–50 victory adapter.
