# Gear action lessons

Smart Complete and Complete all quests include **Equip Gear once**, **Fill N
Character Gear slot(s)**, and **Upgrade a character's gear level N times**.
They run only with Apply upgrades enabled, independently of farming and
shipment purchases. The remaining upgrade credit limit and mod credit reserve
are preserved. No energy, refills or crystals are selected.

The handler uses existing native gear definitions, crafting recipes and the
verified `CraftingRpc.Craft`, `UnitRpc.SlotEquipment` and `UnitRpc.TierUpUnit`
paths. For a gear-tier lesson it reserves the entire remaining six-slot tier
from current gear/components before starting. It checks level, rarity, recipe
gates, quantities, recursive components and total credit cost. A slot lesson
can craft its one required piece without requiring a complete tier. Existing
equipped slots are retained; units already at gear XIII are excluded.

Each operation verifies its inventory/currency/unit result. Crafting and slot
preparation do not count as a tier-up. The native quest counter is checked on
the actual slot or tier-up action, with no retry following an uncertain result,
cost mismatch or stalled counter. A one-action call reuses the compact account
snapshot and defers expensive profile enrichment to the outer run. Cancellation
is checked between actions. The existing claim stages collect server-ready
quest rewards.

Tests cover the real native lesson IDs/task counters, one-slot termination,
counted daily slots, full six-slot tier completion, recursively crafted owned
components, insufficient total resources, prerequisites, costs, counter stalls,
action bounds and the independent Smart Complete upgrade/farming switches.
This release has constructed regression evidence; no new live gear quest
counter advancement is claimed while the existing account run is still active.

This handler does not train or promote a unit to make gear eligible. Those
prerequisite paths remain separate. Guild gear donations and arbitrary gear
investment achievements are outside this action-lesson handler.
