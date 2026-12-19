# Automatic energy refill policy

Smart Complete and Quests share saved automatic-refill controls. Regular, fleet,
mod and Conquest energy default to a maximum **50 crystals per refill**. Cantina
defaults to **100**. Select higher ceilings of 100/150/200 (Cantina 100/150/200).
These are per-purchase prices, not a new allowance: the existing total run budget
and saved-alt budget shares remain enforced. Conquest also retains its budget
share; closed events are not joined or refreshed.

Refills happen only when an eligible pending action lacks energy. No eligible
route, no SIM tickets, an unknown quote, disabled purchases, insufficient balance,
a price above the selected ceiling or exhausted total budget prevents purchase.
The native daily-cap status supplies the current escalating quote. Every actual
purchase still gets fresh cost/energy verification before further spending.

The policy is isolated per account worker and inherited through nested quest,
campaign, material farming, mod farming and Conquest routines. Admitted external
quest executors receive no independent crystal allowance under this policy;
known quest energy routes use capped native preflight instead. This adds no new
combat admission or unsupported quest executor.

With automatic refills enabled, quests run first and crystals are reserved for
energy rather than required shipment purchases. Explicitly enabled objective
and selected-node farming can then run after the first quest passes. Turning
refills off still allows owned energy to be used by enabled farming. The separate
farming and upgrade toggles remain independent.

Validation: native price-table fixtures exercise the 50→100 regular and 100→200
Cantina transitions, total-budget checks, mismatched costs, disabled refills,
worker isolation, alt budget splitting, nested policies and quest-before-farming
order. Real Smart/Quest components were checked in isolated Playwright views for
defaults, linked controls, request payloads, separate total budgets, persistence,
disabled states and desktop/mobile layouts. No crystals were spent merely to
exercise a refill in this release; live purchase behavior beyond the previously
verified native refill path is not claimed as a new full-run benchmark.
