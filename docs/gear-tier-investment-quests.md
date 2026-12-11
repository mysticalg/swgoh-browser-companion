# Counted gear-tier investments

The owned-resource gear quest handler now recognises generic roster investments
such as "Get 5 Characters to Gear tier III", "Power up 5 Characters to Gear X"
and "Reach Gear X with 5 Characters". Smart Complete and Complete all quests
already call this handler under their independent Apply upgrades selection.

The target planner counts qualified owned characters and selects only the
remaining required characters. Generic investments consider all owned eligible
characters so missing pieces on an initial preferred five cannot hide other
affordable candidates. The actor reserves the complete path to the requested
tier's owned pieces/craft inputs and credits before beginning it. Owned-droid
training can resolve required unit levels, within the account's player level
and credit allowance. Missing star requirements still block the route. It does
not farm or buy resources.

Intermediate tiers are verified against saved unit state. The counted quest
counter is required to increase when a character crosses the final requested
tier, rather than after each intermediate tier-up. Missing final counter progress
or any existing cost verification mismatch stops without retrying. Ready quests
are picked up by normal claim stages. Multi-task investment parents remain
excluded from this new route.

A bounded standalone action, quests.gear-investments, runs just this investment
family with creditLimit (default zero) and maxActions (default 100, maximum 500).
Existing slot/tier-action lessons retain their separate counter semantics.

Constructed checks cover native Guild_Rancor_Tier_0 metadata and child counter,
two-tier progression, an intermediate tier with no counter change, rejection of
missing final counter progress, owned-input reservation and existing gear gates.
Live results are recorded separately from these tests.

## Grouped owned gear pieces

Tier/investment routes can equip several eligible owned pieces for the same unit
in one SlotEquipment request. The native SlotEquipmentRequest metadata defines
UnitId at tag 1 and Equipment, a List of slot records, at tag 2. Each record uses
its gear ID and slot index. Owned duplicates are reserved before building the
list. One account read must verify every requested slot and exact combined gear
debits. Partial application stops without replay or tier-up.

Gear-slot action counters keep their single-slot behavior so "Equip Gear once"
does not equip extra pieces. Ordinary upgrade callers also keep their existing
default; grouping is explicitly enabled for gear tier/investment operations.
Current Era units are excluded from ordinary equipment requests and use their
separate Era-level upgrade path.

## Live Brill verification

The saved Guild_Rancor_Tier_0_2 counter advanced 0 to 4/5 through verified tier
III upgrades of Luke Skywalker (Farmboy), Dark Trooper, Jedi Knight Anakin and
Admiral Ackbar. Two bounded continuations used 2,200 credits combined and no
crystals or energy. The original test bound remained 100,000 credits/100 actions;
the second continuation retained the first run's remaining limits.

The grouped request was live-confirmed 17 times, equipping 101 pieces in total
with every slot and aggregate inventory debit verified. A later dry attempt
using the complete-path reservation/training check made no writes: no fifth
complete route was available with current inputs/prerequisites. The 4/5 parent
is not claimed as complete. Local receipts are retained under work/validation/
brill-gear-investment-first-live-20261211.json, brill-gear-batches-live-20261211.json
and brill-gear-full-path-live-20261211.json. Complete-path training is tested;
this account did not have an eligible route for a live training dependency.
