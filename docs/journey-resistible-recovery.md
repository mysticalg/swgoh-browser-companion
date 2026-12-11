# Resistible turn-meter recovery

The offline combat engine now executes resistible SPEED_FILL recovery (application types2/3), including enemy turn-meter removal. This removes the old blanket validation block for those modules. Health/shield and cooldown resistance paths are not changed.

## Native branch evidence

RecoveryModule.ApplyToTarget13E7964 checks the module's cached unavoidable flag at effect+10; definition+22 is the recovery-type enum and must remain SPEED_FILL1 in the isolated fixture. The flag40 test at13E7977 bypasses resistance for UNRESISTABLE. Otherwise13E7996 calls the target's ProcessResistance with the source. A passed resistance result emits native RESISTED34 to the target, then WAS_RESISTED35 to the source, and returns0 before recovery/view/blackboard/stat changes. The condition calls use the effect's descriptive tags when present, and associate the opposing controller. These map to protocol conditions33/34.

The runtime now preserves those gates, uses the existing native resistance chance/draw implementation and actual configured ally pools, emits the two ordered conditions on resistance, and returns zero in result context. Recovery has no persistent IsBuff bypass: even positive recovery directed at an enemy can be resisted. Ally membership and disabled chance mechanics bypass the resistance draw. Failed effect-chance rolls also skip resistance. Successful removals still use actual meter change and the initialized player statistics observer.

## Verification

Eight integration cases cover the complete original Clone Sergeant special tier0 (damage and resistible meter removal), a guaranteed-resistance controlled tenacity input, zero-chance rejection, the original Ackbar self-quicken module, positive hostile recovery, UNRESISTABLE, missing-statistics rollback and admission of the original Reaper unresistable module. The Reaper check is validation only; it does not establish a full ship encounter or unique. Native evasion can legitimately prevent damage to some targets.

The hash-checked isolated verifier tools/verify_journey_recovery_native.py passed20,000 original recovery arithmetic/callback cases and16 concrete branch combinations (unavoidable, unresistable, controlled resistance true/false, gain/removal). The real native resistance function is not executed by these16 cases: its return is a controlled hook; its arithmetic has separate existing verification. Condition/UI/blackboard/modifier/clamp callees remain explicit fixture hooks. The initial fixture revision incorrectly changed the recovery-type enum when trying to vary unavoidable; it exited without producing evidence and was corrected before successful comparison. No running game process was accessed.

This increment adds engine support, not a claim of live quest progress or complete encounter readiness. Fresh native targeting, owner/category/statistics, chance configuration and blackboard inputs are supplied explicitly in tests. No account requests or energy/crystal/material spending occurred. Full automatic mission/quest encounter support remains unfinished.
