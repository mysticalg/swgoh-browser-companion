# Free offers in paid/free chains

Relic Ascension's store snapshot includes future free previews behind paid
steps. Previously the planner treated every zero-cost preview as available,
causing server-code9 warnings and inflated free-offer counts.

The planner now follows native cascading offer order and includes only the
current step. A current paid step blocks later free previews. It still accepts
only FREE currency13 with a zero price and no dynamic/real-money product cost;
it never follows the chain by purchasing a paid step. Ordinary non-chain free
packs retain their existing cooldown/cap/eligibility checks.

The current step is the first with fewer than one prior purchases, matching
`CascadingStoreOfferRenderData.Factory.Get` RVA1D625B0 in build0.41.1. This is
distinct from exhausting a multi-purchase limit. Prior counts follow
`StoreDomainController.GetPreviousPurchaseCountForItem`1D541B0: max(item-ID,
shared purchase-limit-ID) plus active pending EA App entitlement messages for
that item. Generic receipts and gifts do not count as that entitlement.
Inactive chains, unmet level gates and unverified gates cannot expose later
free stages. A missing predecessor is not guessed to have been purchased.

Store claims require an inventory receipt or an increased purchase count.
Disappearance or a price/tier change alone no longer proves a successful
claim. If a code9 response is followed by a fresh snapshot showing that the
offer is no longer free/unlocked, it is logged as skipped and does not count
as claimed or become a recurring free-offer failure. Genuine remaining server
declines retain their diagnostic/backoff behavior.

Obsolete declines are removed from the available-free summary. The enrichment
fallback also works after an idle helper reload without replacing the linked
Session class. Purchase/inbox counts are decoded once per planning pass; this
adds no background game-server polling.

Eleven regressions cover chain order, paid barriers, level/time/unknown gates,
missing predecessors, shared counters, EA entitlements, zero-attempt paid
chains, receipt/counter verification, price changes and older-helper reloads.
In a read-only captured account snapshot the old planner produced six false
Relic Ascension free candidates; the corrected planner produced zero. There
was no currently available free Relic step to claim during that check. No
purchase request or account-resource spending was performed for validation.
