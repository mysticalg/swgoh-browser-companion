# Owned Lightspeed tokens and Datacron upgrades

Smart Complete applies useful owned Lightspeed tokens when **Apply upgrades** is
enabled. Farming can remain disabled. Complete all quests also includes this
stage when upgrades are enabled. No token purchases, farming or crystal spending
are part of token application.

Named tokens are considered before flexible tokens. Selected objective
prerequisites take priority among eligible flexible targets, followed by the
largest core-stat improvement. Expiring tokens take priority over permanent
tokens. Native applicable-unit lists and upgrade minimums are pinned in
`consumable-upgrade-catalogue.json.gz`, including each input hash and version.

The installed native LightspeedTokenService.ApplyLightspeedToken at RVA
0x18C2420 copies the token instance ID and unit definition BaseId into request
fields 1 and 2. It does not take a full rarity-qualified unit definition ID.
Native eligibility is LightspeedTokenDomainController.CanUnitUseLightspeedToken
at 0x18BDED0. Sources refer to GameAssembly build SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

Token use can consume owned character shards up to the amount required for the
granted rarity, leaving surplus. See the current game pack description mirrored
at https://swgoh.gg/packs/kyber_support_lst_a_01/ (checked 2026-12-10).
The helper calculates that allowance using native activation and promotion
recipes. It never treats arbitrary material debits as acceptable.

After each application a fresh account snapshot must confirm the token was
consumed, other tokens remain, core stats meet the preview, previous abilities
have not decreased, currencies have not decreased, and shard/material changes
match the preview. Unexpected outcomes stop without automatic replay and report
the specific changed values. Ability-only improvements are currently skipped;
flexible tokens currently select owned units only. Unknown definitions, expired
tokens, unknown promotion chains and already-sufficient units are skipped.

## Datacrons

The separate Smart Complete Datacron activity upgrades known, unexpired owned
Datacrons using existing data-cache currency and materials. It does not buy a
Datacron or refill energy. Pending reroll choices are preserved. Template cost
overrides take precedence over set costs, including focused tiers. An eligible
owned unit must support the next tier. Level, existing affixes and exact costs
are checked after each request.

Native DatacronDetailsController.OnUpgradeConfirmClicked (0x15F0380) submits
existing affix count + 1. DatacronUpgradeRenderData.Factory.Get (0x162D730)
uses the template override or corresponding set tier recipe. UpgradeDatacron
request fields are instance ID and next tier. The owned Datacron list is initial
data field 77; token inventory is inventory field 14.

## Verification limits

Focused tests cover token routing, native shard allowances, surplus retention,
unrelated spending, unknown/expired tokens and uncertain responses. Datacron
tests cover recipe selection, affordability, roster support and verification.
On HandSolo a live Leia token was consumed: level 35 to 85, stars 4 to 7, gear
1 to 13, with no credits or crystals spent. That run preceded the corrected
shard verification and stopped as unverified; its full pre-change inventory was
not retained, so the original mismatch cannot be retrospectively proven.
Wonky's subsequent read-only snapshot returned server code 5, preventing a live
test of its remaining seven tokens. No live Datacron upgrade is proven: the
inspected accounts had no owned Datacrons. Passing tests are not proof of those
blocked live paths.
