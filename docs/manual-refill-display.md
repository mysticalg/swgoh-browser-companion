# Manual refills in saved-account views

Saved-account inspection omitted `energyRefillQuotes` from its public fields.
Compact balance refreshes could then replace the all-account card with a row
that lacked offers. The UI treated that missing data as a daily refill limit.
Those summaries also dropped regeneration metadata.

Inspection now retains offers and rebuilds old display quotes from the exact
held account cap snapshot. Fresh compact balance summaries retain manual offers
and regeneration details. Selected-account merges preserve that metadata, and
new refill prices invalidate the wallet render key even if balances are unchanged.
Unknown prices no longer say the daily allowance is exhausted.

Manual prices use the native offer table with automatic price filters disabled.
The existing purchase handler still checks the current price, account, funds and
confirmed result. Neither full energy nor energy above the regeneration maximum
disables the manual button. Native purchase limits and unresolved commands still
apply. A fresh account read reconciles an uncertain command; no purchase is replayed.

Validation: four focused Python regressions, four focused JavaScript checks,
existing inspection/balance/manual-receipt and account-scope/render checks pass.
Live UI verification opened and cancelled confirmations in both the individual
view and all-account card, including Conquest at 264/144. All five offers appeared;
no purchase request was sent by that UI check. An independent refresh confirmed
another account at 247/144 regular energy and reconciled its earlier command.
