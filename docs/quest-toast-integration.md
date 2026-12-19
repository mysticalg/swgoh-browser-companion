# Confirmed quest progress and completion toasts

The primary Cantina mounts `quest-toast.js` once below its resource HUD. This is separate from portrait item/currency gain notices. Three slots show confirmed partial progress, count completion, completion with an unmet claim requirement, and an observed claimed flag. Additional changes queue; a narrow viewport limits visible slots. The account name appears in the corner and follows existing privacy redaction. Modal/hidden/battle views hold delivery, stale held content expires, and reduced motion retains the readable dwell.

## Producer and confirmation boundary

`helper/quest_toast_feed.py` reads the already-confirmed `Session._initial[21]` through the existing `objectives.overview` gate evaluation. No RPC, claim, account switch or new poll is performed. It preserves task/parent identity, opaque native expiry, current/target, claimed, ready, pass gate and claim-block reason. Inventory and Episode-entitlement fields participate in the metadata cache key so a changed gate is recomputed; unchanged metadata is reused. UI-only derivation errors omit the feed without stopping account work.

The existing `account_updates.publish` attaches `questToasts` to the profile, saved balance row and multi-account row; summary serialization preserves it. The frame has a stable account code, original snapshot revision/time and high-resolution publication time. The browser consumes this explicit complete feed. A selected, normally enriched profile can also supply its existing confirmed `objectives` plus revision/time; currency-only rows never masquerade as objective snapshots.

First snapshots/reloads establish silent baselines. Later observed edges queue by account and quest lifecycle. Same-revision/status replay, older publication times and older sequence numbers from the same revision epoch are ignored. Counts alone never mean claimed. Missing/disappeared quests never imply a claim. Count-complete and claim-unmet are distinct presentations. Recurring expiry changes and observed counter resets establish quiet new baselines; a newly discovered already-complete quest is not treated as a newly earned reward. Pending changes for the same account/quest coalesce, retaining the first previous count and latest confirmed value. State/revision lists, account count, queue length and two-minute backlog lifetime are bounded. No claim reward quantities are guessed or attributed by this overlay.

## Native evidence and remaining visual gaps

Reviewed remote evidence commits `9e1dd98` and `414461b` on `codex/quest-overlay-cantina`. Compressed original metadata manifests are in `docs/evidence/quest-toast/`; they contain metadata, not texture/font/audio bytes.

The inspected native `ChallengeQuestToastView` has three toast elements and a more/list control. First widget dimensions are 410×142 local NGUI units; following slots anchor below their predecessor. Native render data has separate Progress, PreviousProgress and ClaimRequirementMet fields. Directors distinguish Intro, Progress, Complete, CompleteClaimUnmet and Outro. Example view bundle SHA-256: `0eff6e0f914e2ed029223a475bfc5ddf6a07643844d7173464fc2e10b231c150`.

Resolved `misc_atlas` metadata: 2048×2048; standard background rect 689,1612,266,154; completed 851,1896,266,152; burst 631,803,179,173; completion checkmarks 1519,750,52,52 and blue variant 1468,571,55,50. Shared UI dependency CAB is `CAB-5c7f37f29e1798d2d3bdc65696be32ac`. Its two inspected revisions agree on these selected definitions. The declared native font is TradeGothicLTCom-BdCn20, with title/counter/secondary sizes 24/20/18 local units.

Configured timeline clip-end spans are .55s intro, .583333s progress/outro and .75s complete/claim-unmet. The local CSS uses those spans as motion references with a **locally chosen total 3.6-second presentation**, not a measured native dwell. Native sort/coalescing, hold tokens, active asset revision, easing and viewport scaling were not established. The frame/checkmarks/burst here are original procedural CSS and system fonts; original native atlas pixels and font files are not packaged. The native overflow-list control is represented by bounded queued delivery, not an asserted replica of its native controller. Do not describe this as native art/timing parity.

## Verification and rollout

Focused JavaScript tests cover baseline, partial/complete/claimed/claim-unmet, replay/stale sequence rejection, pending coalescing, accounts, nested tasks, recurring expiry, malformed input and backlog expiry. Python tests cover existing-read publication, metadata reuse, gates/expiry/parent identity, cached return/summary propagation and UI-only failure isolation. Browser fixtures exercise three distinct states, a fourth queued update, modal hold/resume, narrow layout, reduced motion and destruction with no game requests.

The companion must load the new hook before all running accounts can publish this feed. The active account run is intentionally left untouched; backend reload/restart waits for it to finish. Initial data after loading is silent; subsequent confirmed progress produces notifications.
