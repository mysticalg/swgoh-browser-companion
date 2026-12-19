# Dedicated mod-energy farming

Smart Complete includes a separate **Farm five-dot mods with mod energy**
activity. It operates independently of the general missing-material farming
switch and can be disabled in the activity checklist. It runs after quest work
and uses only mod energy. Any refills share the remaining crystal allowance;
a zero allowance permits only already available energy. Direct `mods.farm`
runs also divide their single crystal cap across selected accounts.

The selector uses current native cleared SIM status, matching energy costs and
five-dot mystery-mod previews. The eight current C01MB stage-1 routes correspond
to the eight mod sets. Speed, Offense and Health holdings are balanced with
weights 4:2:2; other verified sets are fallbacks when those routes are unavailable.
Selection uses all owned/equipped five-dot-or-better mods, rather than assuming
the same set is needed on every account. General guidance supports starting
with these sets ([SWGoH Wiki farming guide](https://swgoh.wiki/wiki/Mods_Farming_Guide));
route IDs, set IDs, rarity and energy costs come from the pinned game tables.

The catalogue records each input table's content version and SHA-256 hash.
The local native campaign export includes the current TU40 mod routes; the
public repository's campaign table is older, so it is deliberately not used
to replace those routes. Mystery-mod, mod-definition and set metadata are
pinned separately. A node must match the helper's mission cost and current
account's cleared state before it is used. One initial SIM verifies the real
five-dot/set drops before subsequent batches of up to ten. Unknown or mismatched
drops stop the run. Missing tickets never trigger a refill.

Each SIM verifies the native mod-energy debit. Received mods must appear as
new inventory IDs with the expected set and rarity. Reward receipts include
native normal/overflow mod fields, so mods have named quantities in the output
alongside credits and materials. Full/overflow inventories can stop validation;
this implementation does not silently continue farming into an unverified bag.
Automatic evaluation, equipping and selling remain separate outstanding work.

Live evidence: one Doughpot SIM on `C01MB:M01:N01:5:Mi06` consumed 10 mod energy,
spent zero crystals and returned one five-dot Offense mod (definition `254`),
7,500 credits, 50 ally points and training/ability materials. The received mod,
energy debit and crystal allowance passed the handler's native-state checks.
This single probe does not establish every route or refill path live; those
paths have constructed regression tests, including the first-SIM stop guard,
ticket shortage, zero/49/50 crystal limits and Smart Complete integration with
general farming disabled.
