# Ordinary PvE targeting and NPC input adapter

Build0.41.1; matched data `0.41.1:e3_sd4ruRxmH3SwIiNsItA`. Static original
source inspection and ordinary Python tests only. No account battle or live
quest-counter advancement is established by these helpers.

`journey_target_selection.py` implements CalculateAndSetCurrentTarget1C33020
for RANDOM0, FIXED_SLOT3 and RANDOM_WEIGHTED_SWITCH4. It uses actual current
native main pools and functional target-module callbacks. GetValidTargets
1C32BF0 excludes raw HP<=0/fled units, then keeps the highest TAUNT priority
using strict absolute float32 epsilon1e-6 (CB0ED0). Equal-priority items append
without moving the anchor; this handles negative priorities and higher-but-
approximately-equal entries exactly. Supplied target intersection preserves
supplied order and replaces the valid pool only if nonempty. Empty pools can
retain an existing raw-living/nonfled current target without setting a new
one. The controller singleton path sets that target without a random draw.

Native direct RANDOM1C28A80 retains a valid existing target; otherwise it
draws NextInt(count), including count1 outside the controller shortcut.
FIXED_SLOT19A8DC0 retains current or chooses the first actual eligible slot.
Weighted4 (1C28BA0) ignores current/preferred, applies category exclusions,
adds category and below-health-threshold weights in native float32, truncates
positive weights, consumes a uniform fallback draw before the weighted draw,
and uses the original inclusive roll<=weight boundary. Missing weights or
functional category/HP queries guard. RANDOM_SWITCH1 and OVERKILL2 are not
implemented.

`journey_targeting_data.py` loads two actual targeting sets and1105 actual
targeting rules with retained source hashes. Factory1CDD1C0 decodes Decimal4
by four DOUBLE divisions by10 then converts to float32. The default_pve set
is retained as actual data, not a hardcoded first-enemy strategy.

`journey_npc_adapter.py` binds actual catalogue AbilityDO/selected tier state,
current installed effect identities, explicit native ordered basic/special
contexts, real readiness/action budget and exact runtime main pools to the
NPC policy. Five source-initialized independent streams use the actual signed
BattleSeed; ability and targeting draws remain separate. Native AI draws
owner-ability seed before a real nonempty rule evaluation, then performs
controller targeting, then owner-ability ally selection (even a singleton).
Unknown rule execution, grant mutation, active forced-ability trackers or
missing lifecycle identity guard instead of selecting an invented fallback.

The source default tree is implemented in `journey_npc_moves.py`; its required
reinforcement/summon/effect-tag/dead-ally queries remain functional callbacks.
The adapter's default path is the verified no-eligible-special provider path;
callers supply the real full tree and needed hooks for actors with specials.
The test fixture with explicit empty Stormtrooper special contexts is not
proof that every live Stormtrooper definition lacks specials.

The native target setter performs module/view callbacks. The adapter requires
a functional callback for those effects; it does not silently replace them
with a plain dictionary assignment. No supported-target primitive establishes
a complete first encounter, autonomous battle, result submission or complete
Journey coverage by itself.
