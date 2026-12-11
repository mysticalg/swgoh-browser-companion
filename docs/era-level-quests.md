# Era-level quest upgrades

Smart Complete and Complete all quests now handle "Upgrade a unit's Era Level"
and named "Upgrade … to Era Level N" objectives when Apply upgrades is enabled.
Farming remains an independent toggle. This handler uses owned Era upgrade
currency and materials; it cannot buy resources or spend crystals.

The planner admits only released owned units in the account's active Era.
Future/unknown release dates, expired Eras, paid or shard-gated objectives,
unknown recipes, insufficient stars or an unaffordable full chain block entry.
Fresh owned units have no EraUnitStatus row until their first upgrade and start
at Era level zero. Named targets use localized game unit names.

The full chain's recipes and star gates are checked before one native request
for the target level. Afterwards one account read must confirm that level, the
exact currency/material debits, unchanged crystals and quest-counter advancement.
An unknown outcome or mismatch stops without retrying. Normal quest-claim stages
collect the reward. The standalone action is quests.era-levels (maxUpgrades).

## Native sources

The bundled catalogue contains four Era definitions and 148 recipes extracted
from the 0.41.1 EraDefinition/Recipe data. LevelUpEraUnitRequest has string UnitId
at tag 1 and Level at tag 2; its response contains Delta and EraStatus.
SagaService.LevelUpEraUnit is RVA 0x1AB96D0 in the inspected client.
EraCharacterDetailsController.PerformEraLevelUpgrade (0x1AAAF10) reads
UnitDO.Definition.BaseId (definition offset 0x58), not the owned unit UUID,
and sends selected level index + 1. Recipe type 12 admits only the known
ERA_UPGRADE_CURRENCY (currency 50) and material inputs in this implementation.

## Verification

Ten focused tests cover native recipe totals, multi-level affordability,
new-unit zero levels, release/star/time gates, entitlement and shard gates,
localized names, cost/counter mismatches and the upgrade-toggle integration.
Related Smart Complete, quest, budget and account checks also pass.

On Brill, the native server saved Edrio Two Tubes at Era level 1 and the generic
Episode quest moved 0 to 1/1. The verified debit was 100 Era upgrade currency and
5 era_upgrade_basic_1 materials; crystals spent were zero. Local receipt:
work/validation/brill-era-level-quest-live-20261211.json. The initial live probe
also exposed and corrected a future-release unit selection; that rejection did
not spend resources. Higher named/shard-gated objectives are not claimed as
live-proven by this one generic objective. A subsequent native quest-claim request
was confirmed, and the final account snapshot marks the Episode quest claimed.

Brill's remaining Era Arena daily has zero progress but all five free attempts
are already consumed. The helper now distinguishes daily attempt exhaustion
from a short battle cooldown, reports the appropriate native retry time and
makes no matchmaking or battle requests while either limit applies.
