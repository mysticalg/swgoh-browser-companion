# Native unit-value queries

The offline combat engine now supports QUERY_UNIT_VALUE protocol26 (native25) for HEALTH, SHIELD and SPEED_FILL with CURRENT_NUMERICAL, CURRENT_PERCENTAGE, MISSING_NUMERICAL and MISSING_PERCENTAGE. Exactly one pool and one mode are required. Relic and Era selectors are now implemented with explicit native inputs as described in [journey-level-queries.md](journey-level-queries.md). Ability ranks, ultimate charge and stamina retain their guards.

## Original rules

QueryUnitValue.ApplyToTargets13E56E0..13E69BC checks per-target chance failures before reading values. Failed targets contribute zero to the result dictionary. Successful queries retain their values for later effect contexts; they do not mutate pools or emit recovery conditions.

The original health branch13E5A08..13E5BAA reads nonnegative current HP, truncates the modified maximum-HP float to signed32, and clamps current HP to that integer maximum. Numeric results use CVTDQ2PS. Percentage results divide float32 current by float32 integer maximum; they are fractions (0.5), not display percentages (50). Missing percentage subtracts that float32 ratio from1; missing numerical subtracts converted current from converted maximum.

The meter branch13E5E98..13E5F8A reads raw stored fill and divides by the captured build's UnitSpeedFillMax1000 for percentage mode. It does not clamp to1000. Therefore1250 fill queries as1.25 current fraction and-.25 missing fraction.

The shield branch13E5F8F..13E6244 includes generated bonus pools by default. CurrentShield1C3DBE0 sums nonnegative permanent protection with current bonus balances using signed32 arithmetic and clamps to nonnegative total maximum. MaxShield1C3DD70 truncates base maximum protection to signed32 and adds original bonus maxima. Queries reuse only executed/provenance-checked generated pools; restored arbitrary shield entries remain unsupported. SKIP_BONUS_SHIELD is not admitted by this increment.

Zero percentage denominators would produce a nonfinite native value; these are explicitly guarded and the whole move rolls back. Numerical zero-max queries are allowed. Missing maximum-stat inputs and unsupported query modes also stop atomically.

## Original graphs and verification

Eight tests cover original health/protection query modules; real Wampa bonus-protection generation; a full original First Order Raider special whose query fraction feeds contextual AoE damage; raw and fraction meter values; missing-HP float32 order; zero-denominator rollback; guarded selectors/ambiguous modes; and chance-failure zero results before a missing-stat read.

The hash-checked Windows-only tools/verify_journey_unit_values_native.py copies the original health query family13E5A08..13E5BAA into its own process. Controlled structures provide actual integer HP, finite modified maxHP and mode flags; GetStatValue is an explicit stand-in. Nonvolatile Win64 state is preserved and unknown relative control flow fails validation.20,000 comparisons across all four health modes, fractional maxima, negative HP and over-max HP had zero differences. This does not verify the real stat getter, module targeting, shield/meter original execution or whole encounters; those paths have source-backed/component checks instead. No running game process is accessed.

Full Vane special support is not claimed: a separate application-triggered profit module remains guarded. Ability-rank/stamina/ultimate queries, live Era-field capture, complete encounter execution and live quest-counter advancement remain unfinished. No account requests, spending or synthetic win submissions occurred.
