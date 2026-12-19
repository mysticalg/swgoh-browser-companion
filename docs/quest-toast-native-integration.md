# Native quest-toast runtime integration

The quest toast now renders the original installed pixels and extracted Trade Gothic font from immutable package commit `10ba23b`. It no longer draws procedural borders, gradients, Unicode checkmarks or system-font substitute toast text. No game/cache installation, asset-package file, helper producer, quest-state model, root entry, Cantina, dashboard or audio file was modified.

## Integration and confirmed state

The existing `mountQuestToasts()` call and `quest-toast.css` import remain valid; the primary owner does not need another mount, feed or polling loop. `quest-toast.js` consumes the same `swgoh:resource-status` event and unchanged `confirmedQuestFrames` / `createQuestToastQueue` implementation. Silent initial/reloaded baselines, revision/replay guards, pending coalescing, count-complete versus claim-unmet, confirmed claim transitions and account identities remain source-owned.

There are at most three native visual slots, with each event retaining its own account identity and the remaining events queued. The existing viewport slot bound is preserved. Accounts do not share quest state. Native queue ordering, per-account priority and server dwell are not established by this asset package; the bounded FIFO is local delivery policy.

The root pauses for hidden documents, any open dialog and non-Cantina game modes. Short pauses shift the presentation clock, preserving the remaining readable interval without repeating cue events. Active and queued notices older than the existing 120-second bound are discarded after a long suspension. Destroy cancels timers/animation frames and detaches observers/listeners. Reduced motion keeps the text and native static final art readable, suppressing the slide, flash and fade without shortening the local readable hold.

The returned API adds `refresh()` and `element` for deterministic presentation testing; the existing `destroy()` remains supported.

## Original art and geometry

The renderer uses all eight supplied sprite paths and both unchanged TTF resources through Vite asset URLs. Trade Gothic is used by the native toast labels; Futura is defined and decode-tested for future native list-heading use, not incorrectly substituted into the toast labels.

- Standard background: 410×142, original fixed L/R/T/B borders 78/78/64/70.
- Completed background: 406×144 at local(2,-1), borders 78/78/72/72. The zero-height center is preserved; the frame is not compressed into142 units.
- Native bar frame 346×6 with 3px borders, fill 346×8 with 2/2/4/4 borders, full bar 386×46 with 32/32/23/23 borders.
- Native completion/claim-unmet checkmarks retain the 64×60 widget and each sprite's separate trimming padding, rather than stretching the cropped 52×52 or 55×50 pixels across the full widget.
- Native title 24px, secondary 18px and counter 20px; widget anchors are title left 32/top 20 (animated 40px label height), description left 32/top 88/width 282, counter right 32/top 88/width 64. The title's native ShrinkContent constraint is implemented with browser measurement after font load; the exact Unity wrapping/rasterization algorithm is not established.
- Background/complete/check/progress/text/burst layers retain native depths 1/2/3/4/6/10. The burst uses the original 434×167 widget and original crop padding.
- The compact top-right account name is explicitly marked `data-presentation="local-account-context"`; the native prefab does not contain a multi-account corner label. A confirmed claim uses a local “Reward claimed” context label and stable completed art. It does not fabricate a native claim timeline or emit a completion cue again.

Source pinning remains in `assets/quest-toast-native/manifest.json`. Primary prefab source SHA-256 is `0eff6e0f914e2ed029223a475bfc5ddf6a07643844d7173464fc2e10b231c150`. Shared UI source SHA-256 is `a178e7449fa59f046ae0844cbe66f6c5bca6c5f2b048f433220eb68e21627c3d`. The package's verified crop bytes match both inspected shared-UI revisions.

## Actual animation and the local delivery policy

`quest-toast-native-presentation.js` compiles the original prefab, manifest and animation data, resolves AnimationTrack→PlayableDirector bindings→GameObject component ownership, and evaluates each original streamed key polynomial `((a*dt+b)*dt+c)*dt+d`. Boundary sentinel records are excluded from playback. Constants and exact pathID identities are retained, including duplicate clip names.

The runtime applies normal-quality native Intro alpha, title effect metadata, objective color/alpha, Complete/ClaimUnmet burst alpha, completion objective colors, and Outro alpha. It does not add the former guessed CSS ease/28px outro translation or generated completion sweep. Native title effect-style 0 remains effect-style 0; effect-color animation does not justify inventing an extra CSS glow. Normal Outro has no position track.

Intro position uses the original 0→-410 locations, actual overlapping PositionStaticClip ranges and unweighted Hermite mix curves with their supplied tangents. The normalized track blend is an explicit port assumption: the native custom PositionStatic mixer implementation is not present in this package. The three-slot introduction offsets are read only when their actual native track is present; absent offsets are not invented.

Local sequence is native configured Intro 0.55s → native configured Progress 0.583333s or Complete/ClaimUnmet 0.75s → **local readable hold 2400ms** → native configured Outro 0.583333s. A confirmed claim has no invented action timeline. `readableHoldMs` is an optional bounded local setting, and the root is labelled `data-hold-policy="local-readable-hold"`. Serialized spans do not prove the native controller invocation order, hold, playback speed or observed total on-screen time. This is native art/curve integration, not a claim of full native runtime parity.

## Cue-only audio contract

No audio playback request or substitute sound was added. On each original timeline cue offset the mount emits `swgoh:quest-toast-cue`, or calls the optional `onNativeCue(detail)` instead of dispatching. The detail includes native name/id, timeline/pathID, offset, accountCode, eventKey, phase, scheduledAt and lateByMs. Duplicate cue keys are suppressed, modal/visibility pauses shift their clock, and nothing emits after destroy.

Normal cue offsets: Intro 3785449956 at 1/60s; Progress start 774923230 at 1/60s and end 210683367 at 0.25s; Complete/ClaimUnmet 3075011753 at 1/60s; Outro 712340649 at 1/60s. `mediaAvailable:false` describes this immutable package's absence of proven audio media; a separately authorized audio consumer resolves its own event→media mapping. No synthetic or unrelated cue is used.

## Remaining evidence gaps

1. Active runtime atlas/prefab revision and actual controller hold/order/speed remain unproved, despite matching source crop bytes.
2. The ninth `progress_bar_progress` sprite has now been recovered separately in `assets/quest-toast-native/progress/`, matching both pinned atlases. Its three native 362x22/depth5 widgets are serialized disabled; the custom enable/fill mixer remains unverified. The original `progress_bar_fill` is rendered at the authoritative confirmed endpoint; no replacement highlight or invented intermediate counter is drawn.
3. Native custom ProgressBar/TextValue mixer implementation is absent. The existing serialized initial/target tracks are retained as evidence; the UI does not guess their counter interpolation. Native mixed position behavior is likewise flagged above.
4. Browser TTF rasterization/label fitting is not proof of identical Unity glyph atlas generation, material/shader blend or text wrapping.
5. Multi-account corner context and confirmed-claim visual reuse are local extensions. The native “more/list” controller interaction and its ordering were not invented.
6. This asset package contains no audio media. Event timing is ready for the separately owned audio consumer.

## Completed counters and Earner delivery

Visible progress and comparisons are capped at a valid positive target; the unmodified server count is retained as `rawCurrent`. A bounded per-account lifecycle ledger consumes completed baselines silently and prevents further progress/completion notices from above-target drift. A later authoritative claim may notify once, while count-complete but claim-blocked tasks retain their distinct state. Native task/parent identity and expiry, rather than a counter change, distinguish lifecycles.

The canonical credit-achievement stages `earn-credits`, `earn-credits1` and `earn-credits2` all reference `CHALLENGE_EARN_CREDITS_NAME` in the local objective catalogue and appear as **Earner** in the confirmed feed. These three root achievements use completion-only delivery: one newly observed crossing, including when its claim arrives in the same snapshot; no progress or duplicate claim popup/sound. Completed/reloaded baselines stay silent. `earn_guild_currency` (**Guild Earner**) and other achievements keep their usual delivery. This is presentation policy only; it changes no claiming or account operation.

## Validation and ownership

Run with bounded build threads:

```powershell
$env:RAYON_NUM_THREADS='2'
node --test tests/quest-toast.test.js tests/quest-toast-presentation.test.js tests/quest-toast-presentation.browser.test.js
```

All 11 tests pass. The focused browser test builds only `work/quest-toast-presentation-build`, uses installed Edge via Playwright because the Browser plugin is unavailable, and blocks all non-GET, external and `/api/` requests. It consumes the actual cached confirmed producer payload as a silent baseline, then tests explicitly simulated confirmed-format edges. It verifies progress/complete/claim-unmet, three slots plus two queued events, two account identities, explicit confirmed claim without a fabricated complete cue, native frame geometry, both TTF decodes, 24/18/20px labels, a screenshot corner pixel against the original crop, native completion burst, mobile/desktop fit, modal pause, stale suspension, replay silence, reduced motion, mode hiding and destroy. There are zero page/console errors and zero blocked/attempted game requests. Browser and test server close in finally; no background QA service remains.

Private evidence is in `work/quest-toast-presentation/`: native 1280×900, 980×620, 390×844 screenshots, completion-burst/reduced-motion screenshots and `browser-report.json`. The montage and latest desktop/mobile screenshots were visually inspected; no procedural frame/font mismatch remains. The primary owner still needs the full served-Cantina build/check with the live existing feed when safe; no state producer or running account job was restarted here.

Owned changes: `quest-toast.js`, `quest-toast.css`, new `quest-toast-native-presentation.js`, `tests/quest-toast-presentation.test.js`, `tests/quest-toast-presentation.browser.test.js`, `tests/fixtures/quest-toast-presentation/{index.html,fixture.js}` and this document. No commit, public build, push, deployment or publication was performed.

