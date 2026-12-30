# Event bonus receipts in Smart Complete

This handling is automatic in the shared Smart receipt and mod-farming paths
for every selected alt, including newly added accounts. It has no per-account
switch, event-date check or fixed assumption that rewards must stay doubled.
Each run uses the actual receipt quantities and received instances, so returning
to normal rewards needs no configuration change.

Inventory delta field 3 records a reward's bonus annotation. The receipt's
quantity already contains the credited total. Adding the annotation to the
held wallet produced false `currency.bonus` differences when a fresh native
account correctly reported zero bonus balance. These differences could also
interrupt saved quest-counter and campaign-star checks after accepted battles.

Smart now applies the credited/debited quantity to currencies, materials and
gear while retaining bonus annotations in reward reporting. Native starting
inventory rows remain intact. Actual resource quantities, spending, account
identity and final account reconciliation remain strict; a real quantity
difference still stops verification.

Mod farming previously expected exactly one mod per SIM. During double-drop
events, it now checks the exact definition/count totals in the native receipt
against the newly received mod instances. Every received mod must still be a
known five-dot mod in the selected set. Additional mods without matching receipt
evidence, wrong sets and unknown definitions remain failures. After observing
the drop rate, later batch sizes account for that rate and available storage.

No ambiguous request is replayed by these changes. Existing pending battle
guards, native attempt limits, mod overflow handling and crystal limits remain
in force. An expired account session still needs the normal Link running game
flow.

Focused verification includes native-shaped bonus SIM and battle receipts,
fresh quest-counter checks, rejection of real quantity mismatches, double mod
grants, mismatched mod receipts, capacity reserves, overflow, reset boundaries
and final publication. Live saved-account results are recorded separately in
the task workspace.

`test_bonus_rewards_every_run.py` also exercises 11 distinct synthetic accounts
through normal, double, triple and normal-again reward phases, using real Smart
entry points for both resource farming and mod farming. These 88 simulated
Smart runs check account identity, accumulating held balances, reward totals,
mod receipts, and zero crystal spending. Synthetic checks are separate from
the live all-alt validation recorded in the task workspace.
