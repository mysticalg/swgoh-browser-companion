# Bounded data-card quest purchases

Smart Complete and Complete all quests recognize unqualified native
"Open N data cards in the Store" objectives. With automatic non-crystal
resources enabled, they use the existing fixed 250-ally-point Bronzium offer,
bounded by the remaining quest count, owned balance and a shared card ceiling.
The stored quest counter is checked after purchase. A counter that does not
advance is reported blocked rather than treated as completion.

For example, native `lt-open-pack` at 9/10 buys at most one card for 250 ally
points. It does not invoke an unbounded spend-all operation. Paid/pass-gated
objectives and changed-price offers are excluded; any unexpected crystal debit
stops the routine. Farming and energy are not involved. The parent reward is
picked up by the normal quest claim stages.

Six constructed cases cover the real catalogue quest at 9/10, native multi-card
requests capped to the target, partial card limits, stalled counters, changed
prices and entitlement gates. Actual native counter advancement through this
new handler remains a separate live verification requirement.
