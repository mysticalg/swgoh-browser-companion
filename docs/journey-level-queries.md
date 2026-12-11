# Native relic and Era-level queries

QUERY_UNIT_VALUE now supports the original RELIC_LEVEL and ERA_LEVEL selectors. These are single selectors without a current/missing pool mode. Query chance failures and contextual gates retain the existing native scheduling; no default rank is invented when a value is unavailable.

## Original semantics

QueryUnitValue13E6664..13E66A4 reads UnitDO.Relic atC8, uses native tier0 if the object is null, then calls RelicTierEnumHelper1064C00. The full leaf function and52-entry jump table map locked0 to-1, unlocked1 to0, tiers2..51 to1..50, and other byte values to-1. Protocol relic IDs are one greater than the native enum and cannot be used directly. The native integer result is converted to float32.

The runtime retains native_relic_tier separately from player/unit level, unit stats and displayed relic level. from_native_inputs now saves the same verified protocol-to-native enum conversion it already uses for ability unlocks, including owned characters whose absent relic object is locked. Event inputs lacking a proven tier remain unknown. This is not a new promotion or stat-scaling path.

Era query13E6641..13E6664 reads UnitDO.CurrentEraLevel atD4 as a signed32 field, then CVTDQ2PS at13E66A1. The runtime's native_era_level must be supplied explicitly. The ordinary current input adapter does not yet retain that native field and leaves it None. Neither player level nor an unverified event stat-control value substitutes for it. Read-only input summaries expose how many controllers have each value captured.

## Evidence

Eight tests cover every relic byte; original single/allied relic query modules; original Era modules with signed and float32-rounding boundaries; contextual gate skipping before an unavailable read; actual owned-input protobuf adaptation and retained locked tier; unknown-ally transactional rollback; and conflicting selector/mode rejection.

The Windows-only tools/verify_journey_level_queries_native.py hash-checks the installed build, copies the unmodified complete relic conversion leaf plus its jump table into isolated memory, and compares all256 inputs. It separately copies the actual Era field-read and conversion instructions with controlled nonnull unit structures and a Win64 state-preserving adapter.20,000 Era-field cases and all256 relic cases matched. This verifies those arithmetic/field-read fragments, not native factory input acquisition, selector-flag translation, targeting, callbacks or whole encounters. An initial verifier layout placed its trap byte outside the local allocation and exited before execution; the layout was corrected before obtaining the successful evidence. No running game process is accessed.

Relic/Era-dependent whole abilities are not automatically established by their query modules. Some still require mastery, grants, assist/bonus queues, charge activation or other missing effects. Era live-field capture, ability-rank/stamina/ultimate queries, complete native encounters and live quest-counter advancement remain unfinished. No account requests, crystals, energy or other resources were used for this increment.
