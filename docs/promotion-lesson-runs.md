# Owned-shard promotion quests

Smart Complete and Complete all quests now run a bounded promotion lesson loop
when Apply upgrades is enabled, independently of farming or shipment purchases.
The standalone action is quests.promotions with maxPromotions (default 20,
maximum 100). It uses released owned characters/ships and owned promotion inputs
only; previews requiring currency are not admitted.

Supported single-task lessons include counted promotion actions, named rarity
targets and faction rarity counts such as five Jedi or Rebels at three stars.
Faction choices consider all eligible owned members and choose the least costly
verified native promotion chain. Shorter goals precede longer achievements.
Unowned, paid, shard-gated and unsupported multi-task parents remain excluded.

The native PromoteUnit request has no requested rarity and can advance through
several affordable star steps. The existing promotion engine quotes the entire
native chain and verifies its exact shard/material debits, saved rarity and
unchanged currency balances. The lesson counter must also advance on the server;
unknown outcomes, mismatches and stalled counters stop without retrying. Logs
show the saved rarity and owned shard quantity used. Native counters may advance
more than once for one request; the helper records the actual saved value.

Ready rewards are claimed between promotions, including other quests completed
by the same action. Blocked choices are reconsidered after real inventory
changes; there is no repeat loop without verified progress.

The shared faction prerequisite planner now excludes unreleased units in the
active Era. Brill's raw roster contained eight three-star Rebels but the native
quest counter was four: four of those roster entries had future Era release
dates. Counting them as eligible previously yielded an empty upgrade plan.
Past Eras retain normal handling and released current Era units can count.

Tests cover repeated counted promotions, claiming, unchanged-counter stopping,
whole-chain cost selection, unreleased Era filtering, entitlement/multi-task
gates and short-faction-before-long-achievement ordering. Existing upgrade,
quest, Smart Complete and account budget checks are run alongside them.

## Live Brill verification

Two bounded tests (ten and five promotions) completed 15 native PromoteUnit
requests without a cost/counter mismatch, using zero credits, crystals or
energy. The saved Protocol_Promote parent and both three-star faction parents,
RecommendedSquad_EmperorPalpatine_Invest_01 and
RecommendedSquad_GrandMasterYoda_Invest_01, are confirmed claimed. Promotion
achievements also advanced and their ready rewards were collected.

The first test exposed action-type priority allowing long achievements ahead of
short faction goals. The final ordering was then tested live: Ezra and Kanan
advanced the remaining Jedi counter 3 to 4 to 5/5 before the longer achievement.
The later five-star faction requirements remain incomplete (one of five), so
these tests do not establish their completion or Journey battle clears.

Local detailed receipts: work/validation/brill-promotion-lessons-first-live-20261211.json
and brill-promotion-lessons-second-live-20261211.json. A subsequent complete-path
gear check still made no writes; Guild_Rancor_Tier_0 remains 4/5 with current
owned inputs/prerequisites. The original crystal test allowance is unchanged by
these zero-crystal actions: 600 used cumulatively, 150 remaining.
