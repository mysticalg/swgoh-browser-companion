# Confirmed Cantina cohorts and shared dialogue runtime

The full app now mounts `createPrimaryRuntime` with a dedicated viewport-sized overlay, the existing main RAF clock and the existing UI Effects context/volume/mute getters. Its five static JSON inputs and reviewed mapped audio are supplied by the existing private asset emitter. There is no account request, extra poll, renderer, audio context or speech generation service.

Cantina population comes from `rosterRoomInput({status: rawStatus, all: true})`. The facade validates complete authoritative rosters and recommends **four total exact owned instances per saved account**, retaining that cohort through ordinary revision/wallet updates. This replaces the separate account representative plus supported-rig extras. Ships, shards, previews, partial ownership and portraits cannot authorize actors. One rendered member per account carries its task/progress/reward anchor. Unsupported assets or lack of safe floor remain explicit pending reasons; another character is never substituted.

`cantina-confirmed-population.js` retains one scene-local population and stable handles across normal polls and view changes. It uses the general original-skin native-idle provider, rather than the older short supported-walk list. Every accepted idle has exact model/cycle fingerprints and a verified original weighted-skin receipt. Source repeat qualifications remain those of the existing provider. Original reference-renderer floor area (including held props) prioritizes larger actors before smaller ones; this is an ordering heuristic, never a replacement for the actual full-idle placement check. The representative remains the cohort-first available instance, independently of placement order. Full emitted idle bounds, including held props, are transformed by the original facing matrix into oriented floor envelopes. Modern uses its existing source-floor/prop/occupancy validator; Classic uses actual retained floor triangles and furniture polygons. Modern's original basis is one; Classic applies the measured 1.982143 outer room factor without changing native inner rig matrices.

Exact THEMANDALORIAN may use the already-verified original Run package and existing Modern source-corridor planner when genuinely selected and a full envelope fits. It is placed before fixed idles to reserve its corridor. This is not a shared walk retarget for other characters. Source-backed general idle/fidgets continue for other rigs. Relaxed slow walk, universal navigation and native social FSM parity are not claimed.

Automatic conversations select nearby visible nonmoving actors. Their fixed source-idle floor reservations remain intact; the caption lease does not invent approach motion, rotate an actor outside its validated envelope or overwrite bone poses. Its diagnostics identify fixed-source-idle/caption mode. Mobile actors are excluded from these leases so dialogue cannot fight navigation. Text for other pairs remains authored captions; only the three reviewed natural generated lines and one reviewed classic encounter have automatic spoken delivery.

Trusted model clicks in Cantina use the actual shared canvas raycast. Roster Room uses its trusted character callback and chooses one current exact owner from the confirmed projection. Both preserve existing controls. The runtime performs its existing hash verification, bounded decoding and current-ownership/generation checks. A locked context returns silently without replay. The trusted Sound-on event unlocks the same UI Effects context; the legacy menu shortcut no longer creates an unused second oscillator context. Sound off, Effects zero, hidden document, modal and view changes cancel/suppress audio; restoring controls cannot replay the suppressed click. Muting does not hide captions. Visibility/settings callbacks synchronize policy without advancing time: only the main RAF advances dialogue seconds.

Identity privacy continues to hide account/guild labels and suppress automatic
conversations, their captions, and private Roster Room clicks. The companion
explicitly opts into `characterClicksWhilePrivate: true` so a trusted Cantina
model click can play that public character's reviewed clip while identities stay
hidden. This option defaults to false in both runtime and parent adapter. The
programmatic `clickCharacter` API is a parent-authorized explicit action; the
companion admits it only from the existing trusted model-click route. The
privacy exception applies only to the explicit Cantina voicebox channel,
including pending loads, and retains ownership, current actor, scene, visibility,
modal and sound gates. Automatic dialogue and view policy receive the real
privacy setting unchanged.

## Parent APIs and lifecycle

Sound controls and playback share the effective stored preference. Scene setup
resynchronizes them after asynchronous private preference restoration, including
the Effects volume; an imported mute or zero volume remains muted. Explicit
session changes survive failed storage writes. A matching browser storage event
releases only that preference's temporary override.

Character voice availability remains limited to the reviewed identity mappings.
The voicebox's `inspect().lastClick` reports bounded outcomes for a missing clip,
cooldown, mute, cancellation, or fetch/fingerprint/decode/playback failure. It
never substitutes another character's voice and does not expose raw error text.

`sceneViews.getInteractionRuntime()`, `getInteractionHandles()`, `getCohort()` and `getCantinaActors(variant)` expose existing state for local QA. `clickRosterCharacter(detail)` is the stable injected Roster Room callback. `getState().interactions`, `.classicPopulation`, and `.modern.pending` distinguish runtime, actor and asset availability.

The parent retains the sole renderer and clock. Cached Classic and Modern populations survive view changes; real cohort changes cancel generation, dispose old cloned skeleton/player leases and rebuild once. Actor-label records are reconciled incrementally, preserving the representative's existing notice DOM and queue through ordinary updates. Scene disposal removes overlay/listeners/observer, aborts late loads and releases only owned leases. The original source provider, shared context and immutable assets retain their established ownership.

Portable checks: `node --test tests/cantina-confirmed-population.test.js tests/cantina-custom-interactions-primary-runtime.test.js tests/cantina-custom-interactions-parent-adapter.test.js tests/scene-view-controls.test.js tests/portrait-reward-gains.test.js`. The independent full-app cached-fixture QA is `tools/check_cantina_relationships.mjs`; its actual rendering/audio results are reported separately. Silent-destination decode/source-start proof is not physical speaker verification.

## Final local acceptance

The frozen `work/cantina-relationships-v7-build` passed actual cached-account browser checks: 32 exact actors (four per each of eight accounts), zero pending, 32 native source-frame changes, stable roots through ordinary status polls and zero initial Classic payloads. Four warm roundtrips completed in 532/603/560/598 ms, retaining actors; each performed only the existing manifest revalidation. Trusted Cantina and Roster Room model/list clicks each fetched, hash-checked, decoded and started an actual mapped original MP3 through **one** shared AudioContext routed to a silent destination. Native display-name captions, Sound mute, Effects-zero, no replay, modal/privacy cancellation and reentry passed with zero page errors. This particular random cohort did not include Mandalorian, so it does not certify that conditional Run branch in the new population.

`work/cantina-primary-integration/packing-replay.mjs` additionally replays the actual 32 admitted source envelopes against the actual native floor triangles and obstacle boxes without a renderer or model reload. Three deterministic candidate phases each placed the same 32/32 with no missing actors, reroll, scale/weapon change or clearance waiver. The sanitized receipt pins its source input and V7 build hashes. This is bounded packing regression coverage, not a universal guarantee for every future collection. The combined focused suite passed 56 tests. No game action, helper restart or deployment was performed by this integration workstream.
