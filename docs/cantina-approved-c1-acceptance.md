# Approved automatic Conversation 1 acceptance

This is one bounded audio acceptance case, not a new dialogue generator. It uses the exact supplied `bespoke-49:forward` Old Ben/Vader exchange and its three approved speaker/text receipts. The production scheduler, parent adapter, primary runtime, speech player, shared UI Effects audio service and original-skin roster provider are imported unchanged. There is no standalone call to `audio.play`.

## Scope and the real-room boundary

The initial full-app fixture retained 32 actual confirmed-owned actors and the existing room lease callbacks. Its deterministic cohort contained two Old Bens and three Vaders, but the closest eligible pair was **7.389 source units apart**, outside the unchanged 3.2-unit near-pair requirement. That attempt is recorded as blocked in `work/cantina-approved-c1/main-near-pair-report.json`. No character was teleported and no original room/furniture/clearance guard was weakened to obtain a green test.

The authorized fallback is a separate opt-in production-factory fixture at `tests/fixtures/cantina-approved-c1/`. It creates **one** production primary-runtime/scheduler instance on an explicitly authored isolated stage, using actual complete held ownership and actual Old Ben/Vader native weighted skins, own idle cycles and full nonintersecting source envelopes. It is not a full-main/native-Cantina-room success claim. The same shared UI Effects service creates one real AudioContext, routed to a silent destination for instrumentation. Physical speaker output is not verified.

The fixture drives the existing parent RAF clock. It skips a cooldown only while there is no active turn or sound. Speech, decoded buffers and reading gaps run in real wall time at playback rate one, detune zero; no stretching, source-rate adjustment or active-turn time jump occurs. All three initial C1 sources must end naturally without a stop call. Each bubble must match its exact source start. The minimum .8-second gap is measured after caption clearing; captions can remain visible longer than speech for reading, so the test does not claim an exact audio-end-plus-.8 interval.

A later automatically scheduled repeat tests an actual mid-line mute, restore and no replay, without creating a second runtime or calling the player directly. Model roots remain unchanged through the case. Scheduler direction fairness is independently supplied by its author; population handle iteration now preserves cohort order independently of size-first physical placement.

## Running the bounded fixture

`node tools/check_cantina_approved_c1_factory.mjs` tests the legacy four-ready snapshot, including its original three C1 takes. Set `C1_SELECTED_PUBLICATION=1` to load the hash-pinned selected publication and select C1 receipts by exact speaker and text, rather than assuming the entire publication contains only three generated lines. The selected Walls take can therefore differ from the immutable legacy take. The existing owner-only status fixture is required; it is never committed or modified. Every browser request is fulfilled from local source/assets/held data. No helper/game request, generation, deployment or persistent account mutation occurs.

Portable CI skips `tests/cantina-approved-c1.browser.test.js` unless `RUN_CANTINA_APPROVED_C1=1`. The browser receipts, line screenshots and timing logs are under `work/cantina-approved-c1/legacy/` or `selected/`.

The full app now calls `loadDialoguePublication` with its existing static asset base before creating the runtime, passing the validated metadata paths, exact approved IDs and preload bound. This is static immutable metadata selection only; renderer, account feed, context, polling and actor lifecycle remain unchanged.

Both bounded factory runs passed. Legacy speech ended naturally at approximately 2751/3670/2438 ms with 800.6/801.5 ms caption gaps. The selected nine-ready publication ended its matching C1 takes at approximately 2758/3665/2717 ms with 802.2/801.7 ms caption gaps; its Walls take is SHA256 `80d905afed8262f4e3c3fa7a9353514e47b772eb89a7c15150de8330f4689869`, distinct from the immutable legacy take. Each run used one context, preserved actor roots, and stopped a later generated repeat on mute without replay after restore. Zero browser errors, blocked requests or missing assets occurred. Receipts explicitly identify production-factory coverage rather than full-main near-pair success.

The combined staged application is `work/cantina-selected-nine-build`, index SHA256 `7f47353a3e9dab8c9ccff92afb25b47e1ce18b04836e38154ab932e71e50ac61`. Its build passed; deployment remains parent-owned.
