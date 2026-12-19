# Shahnit battle-entry rejection and caller labels

The retained 22:55 `BattleRpc.BattleStart` rejection (server code 9) occurred in the combined daily stage after a successful arena entry/finish. Earlier rows show repeated rejected **Coliseum** entries in successive quest passes. The available log cannot independently prove the exact 22:55 subroutine because its caller label was obscured.

`questcombat.capture` was the shared `_install_battle_start_capture.<locals>.capture` RPC wrapper, not proof that the internal quest-input diagnostic was running. The caller formatter selected that wrapper before the true caller, so even Auth/arena and Coliseum requests acquired the same label. The formatter now skips only that known wrapper and recognizes Grand Arena and actual `quest_battle_inputs` callers.

Coliseum and its daily wrapper now share a per-account, per-job cache for a definitively rejected code-9 **entry** and identical serialized request. Later passes skip the unchanged entry. No finish is sent and no additional account read is required solely for that rejected start. A new job or changed request may be reconsidered. This does not assume a universal human-readable meaning for response code 9.

A finish rejection remains unconfirmed and preserves the stop/reconcile behavior. Tests distinguish start from finish, prevent cross-account/run suppression, and verify that the real caller survives the capture wrapper. These backend changes require a safe feature reload/restart; the active run is left intact.
