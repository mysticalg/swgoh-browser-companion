# Private-host native sound eligibility

Both `ui-sfx.js` and `quest-toast-audio.js` now use `nativeAudioEligible` from the new small shared helper. Original loopback hosts remain eligible on their existing ports. In addition, the existing `companionEndpoint({location,document}).privateServer` declaration admits the designated same-origin HTTPS app subpath through `swgoh-companion-base` metadata. Public/GitHub endpoint support alone does not enable native sound. No hostname, credentials, login, endpoint requests or authentication layer is introduced.

The original shared `nativeEffectsContext` export and context construction remain unchanged in UI SFX. Only a trusted pointer/key event calls its existing unlock. Quest audio still borrows that context without constructing/resuming one, and keeps the existing Sound/Effects volume, hidden-page, modal, menu-mode, stale-cue, deduplication and native graph routing. The original progress-end event is a Stop action; completion retains all three original layers. No generated sound or user file picker is added.

## Checks

23 tests pass: loopback/private/public/malformed metadata eligibility, existing endpoint/native-audio/native-quest-controller tests, plus generated-module browser integration. The browser serves the actual Vite output under a designated HTTPS fixture path without any live server requests. One shared fake AudioContext is constructed only after a trusted Playwright click; an untrusted synthetic gesture constructs none. Actual displayed progress and completion toast DOM dispatches source cues; completion schedules all three layers (including their distinct native pitch values), and progress-end stops the original progress group.

Mute, zero Effects volume, hidden page and open modal stop/suppress playback; reenabling does not replay suppressed event identities. A second public HTTPS origin without private metadata cannot construct/unlock the UI context or play a quest cue even after trusted input. Browser reports no page errors and no API/game/externally issued requests. Existing controller tests cover stale expiry, deferred decoding, atomic layers and cancellation. Local fake-media decoding verifies scheduling/routing, not acoustic/speaker output.

Evidence: `work/private-native-sfx/report.json`, `work/private-sfx-all.log`. The current frozen release was not rebuilt, changed or deployed; parent may include this scoped fix in the next voice/audio frontend release. No main/controller/provider/emitter/backend source changed.
