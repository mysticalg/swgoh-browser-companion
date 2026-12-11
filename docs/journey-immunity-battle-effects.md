# Immunity flags and battle-effect interactions

The fixed persistent buff classifier now admits protocol immunity6/native6. Native IsPersistentBuff1057150 takes its true branch at10571CF..10571D2 for this type, after FORCE_BUFF and FORCE_DEBUFF precedence. It therefore bypasses resistance when unforced, even for a visually neutral marker. This buff flag is distinct from a claimed debuff flag or a quest's descriptive counter tags.

The original basicability_finn_marker_legendary_event now applies through the seeded original-module phase without an unsupported-classification error or an invented resistance draw. This isolated module test does not establish support for Finn's complete basic ability: its separate contextual damage remains guarded.

## Verified original-graph interactions

Eight new regression cases cover:

- Original Sidious basic applies Healing Immunity after an existing Visas Health Steal buff. A subsequent original Zaalbar basic produces damage but neither its normal recovery nor its stat-derived Health Steal heals the holder. The existing Health Steal rate remains0.5, proving the suppression is immunity rather than removal of the rate.
- Anakin's original basic can apply both Healing and Buff Immunity. Visas's original full move continues its attack while its clearable Health Steal buff and ordinary heal are excluded on that holder.
- With two player allies, Buff Immunity on one excludes only that ally from Anakin's original Offense Up application. The clean ally gains the modifier and the player's counter records one application.
- After the original two-full-turn expiration, a later Zaalbar basic recovers normally again.
- The objective player provider executes Sidious's original basic, applies the immunity and records its actual local featcounter_health_recovery_immunity attempt.
- Corrupting an installed original immunity's affected-tag provenance still causes atomic failure of the next graph rather than guessing away the protection.
- The neutral Finn marker and forced flag precedence are checked separately.

The seeded qualification path already performs tag-indexed immunity filtering before native target rules. The separate legacy quest-parser special case for Healing Immunity remains unchanged. This release does not change quest counter identifiers or reinterpret unrelated immunity tags.

## Validation and remaining work

282 related combat/healing tests passed. The installed hash-guarded native amount/classifier verifier passed244,096 comparisons, including4,096 fixed persistent buff cases over admitted kinds and forced/unrelated flags, with zero mismatches. That verifier establishes its isolated leaf scope, not complete effect/encounter parity.

No account energy, crystals or materials were spent and no battle results or client criteria were submitted. Full encounter readiness remains disabled. These original-graph tests strengthen the existing healing/buff immunity path; they are not a server-confirmed quest completion. Live counter advancement, complete native encounters and remaining condition/script mechanics remain within the active overall mission/quest goal.
