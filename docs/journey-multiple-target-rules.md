# Multiple-rule effect targeting

The seeded ability and triggered-child paths now accept ordered effect target
rule lists. Previously qualification rejected anything except exactly one rule.
Native module immunity filtering still runs before rule evaluation. Every rule
uses the same saved module-selection seed; no extra rule-specific roll is drawn.

## Native control flow

BattleEffectTargetController.CanBeApplied1034E2B..1034EEC distinguishes three
cases: one rule calls Evaluate1C34150; multiple rules call Evaluate1C345D0;
no rules append the context's potential targets. That controller bypass differs
from directly evaluating an empty rule sequence, which appends nothing.

Evaluate(IEnumerable)1C34722..1C34A98 walks rules outside the potential-target
loop. Each rule creates its qualified/reduced pool through FilterUnitsForRule-
AndContext1C34E10, then visits the actual potential pool in order. A successful
selection appends through List.AddD070. IsTargetLimitOne1059E30 breaks only that
rule's inner loop; it does not end evaluation of subsequent rules. List.AddD070
increments size and stores the pointer without a membership/deduplication test.
The shared selector therefore retains rule-major order and repeated occurrences.

The character candidate/evasion prepass now accepts explicit rule-major order
for multiple-rule modules. Its ordinary single-rule order check remains in place.
Controller occurrences repeated across rules are still guarded in execution:
per-occurrence chance/resistance/application bookkeeping is not yet implemented.
They are not silently deduplicated. Unsupported selectors/metadata remain guards.

## Evidence and remaining work

Nine focused tests cover source order, shared seeds, original Mara Jade self-plus-
Palpatine-leader turn-meter effect, Tusken Raider's two-rule count query, empty-
rule semantics, overlap guards and the root-module candidate/evasion/application
connection. The root-phase test is a controlled module fixture, not the complete
Mara Jade ability. Its original effect grants12.5 raw turn-meter fill to each of
the two eligible controllers. The Tusken query ignores a base tag that has no
installed persistent marker, as native effect-tag queries require.

The catalogue contains52 multi-rule effect definitions; that does not establish
52 fully executable abilities. The later journey-speed-removal.md increment closes the separate
generic_delay_self_tagged gate and tests the complete specialability_marajade02
tier6 graph and its triggered Stagger removal. Tusken Raider's whole passive
activation/lifecycle remains separate from executing its query. Repeated-target
execution and dual selected-ally selection remain outstanding.

These are offline original-effect/component checks. Full encounter readiness and
finish submission remain false. No account counter or reward claim was sent and
no account resources were spent on this increment.
