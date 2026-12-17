# Exact challenge quest tiers

Active Tier V/VI Bounty Hunter and Training Droid quests are matched to their native challenge event link and mission tier. Events and challenge dailies select that tier before a higher cleared tier. The normal native battle/SIM path, eligibility checks and free daily caps still apply.

After a saved counter advances, the same tier can repeat within available attempts. A reward receipt or consumed attempt alone cannot justify repeating a tier whose quest did not advance. Logs report the actual before/current/target values. No extra account request is made just to plan the tier.

The quest must be active, unclaimed and not pass gated. Once complete, the runner returns to normal tier selection. Unsupported or mismatched event links are not substituted with another challenge. There is no additional paid reset or energy purchase.

Verification: tests/test_challenge_quests.py and tests/test_events.py. Live progression remains pending the next eligible event/attempt window.


## Daily completion and first-clear follow-up — 12 December 2026

The daily helper now continues for an active exact-tier quest even if its ordinary daily objective is already met. It selects only the required challenge tiers once the daily is complete, retains the eight-attempt-per-category bound and native resources/attempt eligibility, and stops if neither daily nor quest progress advances. Individual receipt rewards are attached to the result row and emitted to the reward log. Planning uses compact account profiles instead of enriching all dashboard previews at each read.

A focused `quests.challenges` action uses the event planner to handle an unlocked uncleared required tier through its established client-reported win entry, then uses native SIM after its saved three-star clear. Its maximum is the sum of pending exact-tier wins, capped16; only required event/tier pairs are selected. Earned free reward claims follow confirmed event progress. Empty event eligibility leaves quests pending with an explicit unavailable reason. No energy refill or premium purchase is added. Reward receipt counts and amounts combine event rewards and subsequent claims.

Smart Complete now checks exact-tier quest work whenever Quests is enabled, independently of the Dailies and general Events switches. Complete All Quests has the same stage even with farming/resource preparation disabled. Both avoid another final dashboard enrichment for the nested helper; their stage upper bounds include the optional challenge stage.

Tests cover completion after the daily is already done, one-attempt stop on a stalled quest, no SIM/battle for a closed event, one first-clear entry followed by native SIM, exact-tier event filtering, no-request empty targets, combined reward amounts/counts and independent Smart quest selection.84 combined focused tests passed before the final receipt-count/stage-bound edits, with focused follow-up tests rerun afterward.

Live Sebulbah inspection/action returned no eligible Tier V Bounty Hunter or Training Droid entry. Both counters remain0/2. No battle or SIM and no claim was sent; this is availability evidence, not a live completion proof. Artifact: work/validation/exact-tier-challenges-live-20261212.json. Live exact-tier progression remains unverified until the server supplies an eligible event/attempt window. Original Shahnit selection restored.
