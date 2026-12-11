# Lower-level daily energy objectives

The resource daily handler now recognises all seven native daily energy IDs,
including the pre-Episode variant. The catalogue descriptions admit Regular
and Cantina energy for the 100/200/300 objectives, add Mod energy for 400, and
add Fleet energy for 500/600. It does not spend an unrelated energy type on a
daily that cannot count it.

Only already-cleared, affordable SIM routes are used. Owned SIM tickets bound
each request; no tickets or no relevant route produces a blocker. The exact
selected daily's saved counter must increase after the request, otherwise the
handler stops without retrying. This path does not introduce energy purchases.

Six constructed tests cover catalogue wording, level-specific routing, ticket
limits, completed objectives and unchanged-counter stopping. Live daily
counter verification remains separate from these tests.
