# Native quest-toast audio runtime handoff

New isolated controller and browser adapter for immutable audio package `9755f1a`. The runtime consumes the proven event/action/layer/Sound/media associations in `assets/quest-toast-native/audio/manifest.json`; it does not substitute a cue, normalize the dry WAVs, invent a filter, change the native package or create another audio context.

## Primary-owned safe hook

The primary owner should expose a read-only getter for the existing UI SFX AudioContext and provide the current master-Sound/Effects settings. The getter must return the existing raw context or null, without constructing or resuming it. Its existing trusted pointer/key gesture remains the only unlock path.

```js
import {mountQuestToastAudio} from './quest-toast-audio.js';

const questToastAudio = mountQuestToastAudio({
  getContext: () => existingSfxContextOrNull(),
  enabled: () => masterSoundIsEnabled(),
  volume: () => currentEffectsVolume(), // normalized 0..1, applied once
});
```

The example provider names are integration placeholders, not existing exports. The only required new import/export name is `mountQuestToastAudio`. The adapter uses the raw context destination and its own Effects gain, so do not inject an already volume-attenuated bus as the destination or apply the Effects volume twice.

The adapter listens to the existing `swgoh:quest-toast-cue` event emitted by `mountQuestToasts`. Keep the visual mount's default event dispatch. Alternatively, explicitly route its `onNativeCue` callback to `questToastAudio.handleCue`; choose one route, rather than dispatching and calling twice. The controller still deduplicates the same native event/account/toast identity.

Call `questToastAudio.sync()` after changing the Effects slider if that path does not already dispatch `swgoh:sound-settings`. Existing master Sound changes, storage changes, context state changes, visibility, modal `open` changes and Cantina-mode changes are observed by the adapter. Pointer/key listeners only reread the existing context; they never create or resume it. `destroy()` detaches everything and stops/disconnects the player. There is no poll loop, helper call or game request.

The browser adapter is intentionally loopback-only (`127.0.0.1`, `localhost`, `[::1]`). No publication hook is provided.

## Exact native operations

- Intro 3785449956 and Outro 712340649 share media 29994940 but keep distinct native static routed gains: -34dB and -43dB, respectively.
- Progress-start 774923230 plays Sound 241837230/media 1021069278 at -38dB and +300 cents. Native Loop 50 is bounded to 50 complete source passes: loopStart 0/loopEnd=the original decoded source duration, with an explicit scheduled stop at `start + duration*50/playbackRate`. It cannot continue indefinitely if an end event is absent.
- Progress-end 210683367 is native `Stop_E_O`, targetSound 241837230. It stops only that target in the matching normalized account + toast/event emitter scope, including a play still awaiting fetch/decode. It fetches/plays no end media. The graph has no stop-duration property; the stop is immediate, without an invented fade or beep.
- Completion 3075011753 starts three simultaneous children: media 869024121 at -38dB/+610 cents; media 422387771 at -39dB/+760 cents; media 200517878 at -36dB/+300 cents. Static linear gain and `2^(cents/1200)` playback rate come directly from the manifest.

All completion layers reserve capacity and finish decoding before any source can become audible. A silent per-group commit gain opens only after every layer has scheduled successfully at the same context timestamp. Capacity failure, one failed decode, a failed scheduling call or a missed scheduling deadline skips the entire group. The 50ms scheduling guard is an explicitly local browser scheduling allowance, not an authored Wwise delay.

One-shots are started with no forced duration/stop argument. Their natural decoded tails remain intact, including the 2.12825-second intro/outro source even though the UI timeline is shorter. Muting, zero Effects volume, hidden documents, open dialogs, leaving Cantina, context replacement/closure and destroy deliberately stop current voices and invalidate pending loads. Re-enabling does not replay old cues.

## Bounds and provenance

The pure controller export is `createQuestToastNativeAudio({manifest, mediaUrls, getContext, enabled, volume, fetchBuffer, now, ...bounds})`. Its public methods are `handleCue(detail) -> Promise<boolean>`, `sync() -> boolean`, `destroy()` and a read-only diagnostic `snapshot()`.

A cue must name a supplied native event, have source `native-serialized-timeline`, a nine-digit account identity and a nonempty eventKey. A provided event name must match its native ID. Deduplication is account + emitter/eventKey + native event ID, bounded to 512 identities by default. Cues more than 1000ms late are consumed without playback; slow/stale decoded loads cannot later start. Suppressed or failed cues are not retried under their old identity. A future distinct cue may use a successfully decoded cache entry or retry a failed fetch.

Defaults bound voices to 12, groups to 12 and decoded/pending cache entries to the five proven media. Capacity is reserved while decoding, so three simultaneous completion children cannot be admitted partially. Natural `ended` callbacks release reservations/nodes; stop commands and destroy also release them. Failed fetch/decode cache entries are removed. Context replacement aborts and clears old pending cache work; destruction aborts remaining loads where supported.

The older visual package's `sound-cues.json` and `mediaAvailable:false` field describe its earlier installed-five-bank scan. They are immutable evidence, not a runtime denial: this new controller resolves the corrected progressive-audio package directly, which supplies all five native media. Provenance, hashes and native HIRC payloads remain in the immutable new manifest and graph evidence.

## Native parity boundary

This applies exact original media, configured event/target/loop relationships, native static routed gain and pitch values. It leaves HPF parameters 60/49 uninterpreted; they are not frequencies in Hz. It adds no BiquadFilter or synthetic replacement. Native dynamic RTPC/HDR processing, HPF transfer functions, active bank selection, emitter lifetime and voice arbitration are not proved by this static graph. Local capacity/deduplication/stale policies and the scheduling guard are not claims of native engine parity. The primary must verify audible output through the existing trusted SFX context after wiring it.

## Focused validation

```powershell
$env:RAYON_NUM_THREADS='2'
node --test tests/quest-toast-native-audio-controller.test.js tests/quest-toast-audio-runtime.browser.test.js
```

All 15 tests pass: 14 deterministic controller tests and one bounded Vite/Edge browser fixture. They cover native gains/media sharing, atomic three-layer playback and cleanup, exact pitch and finite Loop 50, target/account/emitter-isolated Stop_E_O, stop-before-decode, live Effects volume, mute/re-enable replay rejection, pending destroy/context swap, capacity reservation, failure fallback, malformed/stale events, bounded dedup/cache and failed layer scheduling behind a closed commit gate.

The browser fixture uses the five actual WAVs and an injected OfflineAudioContext wrapper. Constructing a live AudioContext or calling resume would throw and fail the check. It renders the combined native graph offline, verifies finite/nonzero PCM and retained one-shot tails, and tests the event bridge plus missing-context, master mute, Effects volume, hidden, modal, mode and destroy handling. There are zero page/console errors, zero attempted API/non-GET/external requests, zero live context constructions and zero resumes. No speaker output or system volume change occurs. Browser and server close in finally.

Private browser receipt: `work/quest-toast-audio-runtime/browser-report.json`. Build output is confined to ignored `work/quest-toast-audio-runtime-build`; primary `dist` and running companion are untouched.

Owned new files: `quest-toast-native-audio-controller.js`, `quest-toast-audio.js`, `tests/quest-toast-native-audio-controller.test.js`, `tests/quest-toast-audio-runtime.browser.test.js`, `tests/fixtures/quest-toast-audio-runtime/{index.html,fixture.js}` and this document. Existing UI SFX/controller/main/presentation/state and immutable native assets were not edited. No commit, push or publication was performed.


## Served-renderer cold-start repair

The first actual-Cantina check found visible progress/complete/claim-unmet toasts and correctly timed native cues, but no intro/progress/completion sources. Only later outro sources started. All five WAVs decoded, with 1–57ms decoder time; initial async admission resumed around 3.45s after context start, outside the unchanged 1000ms stale-cue guard. This explained why manual cue-count checks could appear successful while displayed completion notifications were silent.

The adapter now warms the five proven local WAV byte resources at mount, before a trusted gesture is needed. Fetches request high priority, are bounded and do not play, decode, create gain nodes, construct a context or resume anything. When the first existing Effects context becomes available, warmed bytes are retained; normal cue handling decodes on demand. Prepared raw bytes are released after decoding. At most five raw resources and five decoded entries are retained, representing the same five proven media identities; no arbitrary cache or file picker is introduced. `prepare()` is also exposed for explicit owner coordination. Mute still suppresses playback and stale cues still expire rather than playing later.

Optional `onDiagnostic(detail)` reports read-only playing/skipped/stopped outcomes. The browser adapter otherwise emits `swgoh:quest-toast-audio-diagnostic`, with native ID/name, account/event identity, phase, age and a precise reason such as `media-load-stale`, `scheduling-deadline`, `disabled-or-context-unavailable`, `capacity` or `duplicate`. It emits no game requests or UI popups. This is local diagnostics, not confirmation of quest/reward state.

Focused tests now total15 passing tests, including preparation without a context, preserving prepared bytes through first-context attachment, and explicit cold-load stale rejection without replay. The old one-context QA preflight also exposed two *existing* application contexts: the main battle synth's global keydown `resumeAudio()` and the UI Effects context. Notification playback uses only the injected Effects context; consolidation of the legacy main context is primary-owned and was not changed here. Actual served-renderer post-repair results are recorded separately in the final handoff.

A second actual-served trace confirmed both completion variants emitted the exact three pitched layers, but also caught a separate `scheduling-deadline` rejection for progress-start despite its source.start call. The atomic gate correctly remained closed. The local scheduling guard is therefore now50ms, with a deterministic busy-renderer regression advancing the context8ms per layer (24ms across three layers). This changes no native event/graph parameter; it is a documented browser scheduling allowance. Final served QA now requires playing-admission/gate-open, then the later native Stop_E_O, in addition to the three completion pitches. Source counts alone are explicitly insufficient.


## Final actual-served verification

Strict `proofVersion:2` in `work/displayed-quest-audio-report.json` passes against served `index-CZnzWvJA.js` at `http://127.0.0.1:5185/`. After static/font loading settled, actual displayed progress, complete and claim-unmet UI states emitted their native cues. Progress had a confirmed `playing:native-graph` admission and opened its output gate, followed by matching native Stop_E_O. Both the gold-complete and blue-claim-unmet notices committed all three native pitches (1.422406,1.551145,1.189207) at an identical timestamp within each group. Every quest source used the existing Effects context 0.

The actual Effects slider updated the native master to 0.2, Effects 0 and master Sound disabled playback while their notices still displayed, and restoring controls did not replay old cues. Re-dispatching the exact displayed event was explicitly rejected as `skipped:duplicate`; a legitimately new future outro is not falsely classified as a duplicate merely because the global source count rises. No page errors, external/non-GET/API attempts or game mutations occurred: all account-status reads were fulfilled from the private cached fixture. The existing application's separate battle synth context was observed but notification playback constructed or resumed no context. Both application destinations were forced through zero gain and HTMLMedia playback was stubbed, so speaker output was never used.

A separately retained cold-render trace shows the correct safe fallback: if a long frame has already delivered both native progress-start and its Stop before decoding finishes, the pending play is canceled. The player does not manufacture a late beep after the Stop. Final proof specifically waits for loaded-scene readiness and verifies the normal playing→Stop path, rather than weakening that cancellation rule. This does not establish native HPF/HDR or speaker-output parity.

Reproduce the actual served silent check with `node work/check-displayed-quest-audio.mjs`; its screenshot is `work/displayed-quest-audio-proof.png`. The QA browser closes in finally, and the running companion and account jobs are left intact. All 15 focused tests pass. No runtime changes were needed after the 50ms scheduling repair.
