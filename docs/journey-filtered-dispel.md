# Native filtered dispels

The engine now admits the shared CONTEXTUAL_FILTER and CONDITIONAL_FILTER parameters on dispel modules. Execution uses the existing audited base-module filters before chance/resistance/removal. This enables the original Emperor Palpatine first-special graph, whose Shock removal was previously rejected during ability validation.

## Rule and original graph

Base ApplyToValidTargets13DE638..13DE741 sums retained context by controller identity and removes targets absent from the context or with an approximately zero sum (absolute float32 threshold.000001). The separate CONDITIONAL_FILTER13DE744..13DE7D6 intersects with the directed condition associate; a null associate yields no targets. Neither filter replaces native side/alive/deployment/active-tag criteria.

Palpatine tier0 special damages enemies, attempts ordinary stun on unshocked targets, attempts its guaranteed-chance stun on shocked targets, and dispels Shock only from targets represented by a successful nonzero result of that last stun module. A failed chance or actual resisted stun must preserve Shock. The dispel still uses the native quota and sorted persistent groups, with existing removal callbacks. It is not a blanket Shock clear.

Seven regression cases exercise:

- Original Palpatine basic applies Shock to one target, then the complete original first special stuns that target and clears its Shock.
- Without Shock, the dispel qualifies no targets even if the ordinary stun path runs.
- A controlled zero-chance stun fixture preserves Shock.
- The original graph with controlled high-tenacity inputs and native seeded resistance (not a supplied resisted result) preserves Shock when the stun resists.
- The original generic conditional dispel module, through a controlled triggered-child fixture, clears only the associated enemy's actual Anakin buffs while leaving another enemy's buffs.
- A missing associate yields no removals.
- An unavailable retained context index rolls back preceding damage, stun, trace and RNG.

The engine's read-only player-policy forecast already applies these same shared filter flags; no separate optimistic target shortcut was added. No new original machine-code execution was needed for this admission: it connects existing source-audited filters and removal machinery. These are offline controlled graph/component checks, not whole-native combat trace parity or proof of account quest-counter advancement.

## Scope

An initial investigation proposed resistible dispels, but the current catalogue contains no resistible dispel definitions without UNRESISTABLE. B2's dispel already has that flag and was already admitted. The unused experimental resistance-path edit was removed; this release implements the actual catalogue blocker instead. Resistible dispel without the flag, new creator/source overrides and contextual/fractional quota calculation retain their guards.

No account requests, energy, crystals or materials were used. Complete automatic encounters and live quest-condition advancement remain unfinished under the overall mission/quest goal.
