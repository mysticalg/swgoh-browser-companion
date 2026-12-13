# Original native quest-toast asset package

Local integration-review package built on `codex/quest-toast-native-assets`,
starting HEAD `414461b5c86c0bfeb964e23aeec02360b2705803`. This implements the
new authorization to extract the original referenced art, fonts and animation
data; the earlier metadata-only reports describe the previous task boundary.
Configuration was left unchanged. No other worker was started.

The package is `assets/quest-toast-native/`. Open `preview.html` through a local
static server, or inspect `montage.png` directly. The montage uses the extracted
pixels, recorded nine-slice borders and extracted Trade Gothic font. It is an
asset review sheet, not a claim of native scene composition or runtime parity.
There are no procedural substitute frames, recolored sprites or synthesized cues.
The original game/cache files were read-only throughout.

## Delivered source coverage

`manifest.json` records absolute source paths, cache revision identifiers,
SHA-256 hashes, serialized CAB identities/external dependency tables, object
path IDs, original atlas rectangles, normalized UVs, borders/padding and every
output hash. Unity int64 path IDs are strings to avoid JavaScript rounding.

Nine cache files are pinned to the hashes already established by the evidence
pass: both revisions of the toast view/container/list prefabs, both revisions
of `shared_uicontainer`, and `shared_resourcecontainer`.

- Primary animation/prefab source:
  `challengetoastui_view/1fff5cbe848d00000000000000000000/__data`, SHA-256
  `0eff6e0f914e2ed029223a475bfc5ddf6a07643844d7173464fc2e10b231c150`.
- Primary pixel source:
  `shared_uicontainer/e4f12010506381000000000000000000/__data`, SHA-256
  `a178e7449fa59f046ae0844cbe66f6c5bca6c5f2b048f433220eb68e21627c3d`.
  External CAB `CAB-5c7f37f29e1798d2d3bdc65696be32ac` matches the prefab.
- Alternate pixel source:
  `shared_uicontainer/f2235a57d34f81000000000000000000/__data`, SHA-256
  `2931e9537a0ee13b426d35508c2bb3cb86a02be670a0a49c26d823f94214b5f1`.
  All eight selected rectangles, borders/padding and decoded crop RGBA bytes
  match across these two revisions. The exporter checks this and fails if they
  differ; duplicate image files are unnecessary.
- Font source:
  `shared_resourcecontainer/6384382a935f51000000000000000000/__data`, SHA-256
  `c23189d63c073554ab9d01869e735320ae89605ec720f7a0cc4e96aeaf303a81`, CAB
  `CAB-ce44cf6c2f620770f26c1d1a4b37aa28`.

The other five prefab revisions are identified/fingerprinted, not exported as
separate animation packages. This is an explicit reproducible source selection.
Neither modification time nor equal CAB names establish the active runtime
revision, which remains unknown.

## Original pixels, geometry and materials

Each PNG is a lossless RGBA crop from the decoded original texture, without
resizing, alpha premultiplication, color matching or generated artwork. Full
atlases containing unrelated icons were not packaged. Atlas RGBA hashes and
extent remain in the manifest so the crops are independently reproducible.
Both referenced atlases are2048x2048; NGUI pixelSize is1.

| Sprite | Source rect x,y,w,h | Nine-slice L/R/T/B | Padding L/R/T/B |
|---|---|---|---|
| toast_bg_standard | 689,1612,266,154 | 78/78/64/70 | 0/0/0/0 |
| toast_bg_completed | 851,1896,266,152 | 78/78/72/72 | 0/0/0/0 |
| toast_bg_burst | 631,803,179,173 | 78/78/56/56 | 0/1/0/1 |
| checkmark_complete | 1519,750,52,52 | 0/0/0/0 | 12/12/12/12 |
| checkmark_complete_blue | 1468,571,55,50 | 0/0/0/0 | 11/10/13/13 |
| progress_bar_frame | 1326,420,8,8 | 3/3/3/3 | 0/0/0/0 |
| progress_bar_fill | 1296,1452,100,16 | 2/2/4/4 | 0/0/0/0 |
| progress_bar_full | 1718,460,72,48 | 32/32/23/23 | 0/0/0/0 |

The first five resolve through `misc_atlas_ref`9142681570282855040 ->
`misc_atlas`-5383612128047702067 -> material-2789233258857770055 -> texture
-1615550926322172058. The progress sprites resolve through embedded
`standard_atlas`-3876598707914989183 and its corresponding shared UI material/
texture. Each variant's exact PPtr chain is retained in the manifest.

Atlas crop coordinates use top-left image origin. `uvTopLeft` is
`[x/W,y/H,(x+w)/W,(y+h)/H]`; `uvUnityBottomLeft` records the vertically converted
range. Native widget `mPivot`, `mType`, color, depth, dimensions and anchors are
retained for every occurrence in `widgetReferences` and `prefab.json`.
NGUI rectangles do not carry an independent sprite pivot. Do not replace
per-widget pivots with a guessed shared pivot.

The manifest includes the four referenced atlas/font Material records and
saved texture/float/color properties. Atlas materials resolve to embedded
shader `Unlit/Transparent Colored`, including its native property definitions.
Font materials reference an engine builtin shader through
`Library/unity default resources`; no standalone builtin shader program is
exported. Web-font rasterization is a usable review path, not proof of identical
Unity glyph atlas generation or shader blending.

The montage stretches native frames to410 units wide for convenient review.
Its gallery dimensions are not a measured native layout. Preserve borders as
fixed corner/edge regions, respect padding separately, and consult the original
widget geometry when the primary owner integrates these assets. In particular,
the completed image's top/bottom borders already total144 units.

## Original fonts and metrics

Both font files are unchanged bytes from the referenced Unity Font objects:

| File | Source pathID | Units/em | hhea ascent/descent/line gap |
|---|---|---|---|
| TradeGothicLTCom-BdCn20.ttf | -5777418815205038549 | 1000 | 964 / -236 / 0 |
| FuturaCom-Bold.ttf | -3619015168467181621 | 1000 | 825 / -175 / 200 |

Each has388 glyphs; its OS/2 embedding flag is recorded as4. The manifest
retains native Unity font-size/line-spacing/ascent/descent/tracking/kerning/
fallback metrics and OpenType glyph advances. Trade Gothic is reached through
the toast labels' UIFont replacement chain; Futura is the list-heading font.
Native label sizes/colors remain available in the prefab (e.g. title24,
secondary18, counter20), distinct from the Font object's default size16.
The preview actually loads the extracted Trade Gothic file.

These are proprietary native assets retained locally for the requested
integration review; no public distribution or open-source asset licence is
implied. No font conversion or substitute face was used.

## Actual animation data and timing

`animation-curves.json` contains13 native AnimationClip objects,43 bound scalar
channels and81 streamed keys including boundary sentinel keys (54 keys fall
within their clip's finite playback range). Every binding property hash resolves
against an actual serialized property name using CRC32; unresolved hashes are
empty for this source set. The original streamed uint32 words, decoded frame/
key records, dense data and constant values are preserved, with source PPtrs.
No authored key was replaced by a CSS easing guess or a sampled approximation.

Streamed keys retain the four native cubic coefficients. For time offset `dt`
from that key, the polynomial is `((a*dt+b)*dt+c)*dt+d`. The infinity sentinel
frames are boundary records and must not be scheduled as real wall-clock keys.
Channels include native color/alpha/effect-color/aspect-ratio/height properties.
Duplicate clip names such as `Recorded` must be distinguished by pathID.

All14 normal/low-quality timeline graphs retain actual clip starts/durations,
clipIn/timeScale, mix curves/tangents/weights, playable assets and child tracks.
`prefab.json` contains their custom progress/text/position clips, exposed target
references and PlayableDirector scene bindings. Those references are needed to
apply path-zero animation bindings to the correct UI instance. Custom progress
targets are contextual inputs; this package does not fabricate quest counters.

| Timeline family | Configured maximum clip end |
|---|---|
| Toast_Intro / Low_Quality_Toast_Intro | 0.55s |
| Toast_Progress / Low_Quality_Toast_Progress | 0.5833333333s |
| Toast_Complete / Toast_Complete_Claim_Unmet and low-quality counterparts | 0.75s |
| Toast_Outro / Low_Quality_Toast_Outro | 0.5833333333s |
| Toasts_Intro / Toasts_Intro_Low_Quality | 0.8333333333s / 0.8s |
| Toasts_Outro / Toasts_Outro_Low_Quality | 0.5833333333s |

These are verified serialized timing values. Native director invocation order,
hold time, runtime speed and observed entry-to-dismiss duration remain unproved.
The old procedural scaffold's2400ms hold is not promoted to native behavior.
Normal Complete and CompleteClaimUnmet remain distinct references and visual
states; count completion must not be conflated with claim availability.

## Referenced sound cues and concrete media gap

`sound-cues.json` records the actual WwisePostEventClip reference chains and
timing offsets, not associations inferred from filenames:

| Event | Wwise short ID | Timeline start |
|---|---|---|
| Play_UI_toaster_intro_01 | 3785449956 | 1/60s in normal/low-quality Intro |
| Play_UI_toaster_progress_start_01 | 774923230 | 1/60s in normal/low-quality Progress |
| Play_UI_toaster_progress_end_01 | 210683367 | 0.25s normal;0.1833333333s low-quality Progress |
| Play_UI_toaster_complete_01 | 3075011753 | 1/60s normal Complete/ClaimUnmet;1/30s low-quality |
| Play_UI_toaster_outro_01 | 712340649 | 1/60s normal/low-quality Outro |

The five installed `.pck` files under
`SWGoH_Data/StreamingAssets/Audio/GeneratedSoundBanks/StandaloneWindows64`
were hashed and their contained Wwise150 HIRC tables parsed. They expose290
Event records in total. None matches these five event IDs. The inspected named
Unity/game cache roots did not provide a separate downloaded UI sound bank.
There is therefore no proven Event -> Action -> Sound -> media chain to decode
on this computer. **No audio file is packaged.** No unrelated UI effect or
login soundtrack was substituted. The precise missing input is the matching
downloaded bank/package containing these Event IDs plus its referenced media;
decoding should follow that chain when those files become available.

## Reproduction and focused validation

```powershell
uv run --with UnityPy --with fonttools python tools/extract_quest_toast_native_assets.py
uv run --with UnityPy --with fonttools python -B tests/test_quest_toast_native_assets.py
node --test tests/quest-toast-native-render.test.js
```

The browser test normally resolves the checkout's declared Playwright package.
This isolated clone has no node_modules. The completed check used the existing
installed Playwright library read-only via `QUEST_TOAST_PLAYWRIGHT_ROOT` and
installed Chrome via `QUEST_TOAST_BROWSER`, without installing or changing the
other checkout. These are optional test-only environment variables accepting
the package directory and browser executable respectively. Temporary browser
profiles are created only in `work/quest-toast-native` and removed after closing.
The loopback server/browser are closed in `finally`; no background work remains.

All six Python tests and the one browser test passed. They compare crops against
both original atlases, compare TTFs and animation words against their actual
source objects, check hashes/UVs/borders/channel decoding, validate the missing
audio mapping, and exercise nine-slice corner preservation including zero-size
center strips. The bounded browser check verifies font load, image decode,
viewport fit and zero external requests/page errors. Its screenshot and JSON
receipt are under `work/quest-toast-native/`. The montage was visually inspected.
No application, helper or game/account endpoint was exercised.

## Exact owned files

The package contains17 files. Its local attributes preserve LF text bytes for
the recorded output hashes across Windows checkouts:

```text
assets/quest-toast-native/.gitattributes
assets/quest-toast-native/manifest.json
assets/quest-toast-native/prefab.json
assets/quest-toast-native/animation-curves.json
assets/quest-toast-native/sound-cues.json
assets/quest-toast-native/montage.png
assets/quest-toast-native/preview.html
assets/quest-toast-native/fonts/TradeGothicLTCom-BdCn20.ttf
assets/quest-toast-native/fonts/FuturaCom-Bold.ttf
assets/quest-toast-native/sprites/toast_bg_standard.png
assets/quest-toast-native/sprites/toast_bg_completed.png
assets/quest-toast-native/sprites/toast_bg_burst.png
assets/quest-toast-native/sprites/checkmark_complete.png
assets/quest-toast-native/sprites/checkmark_complete_blue.png
assets/quest-toast-native/sprites/progress_bar_frame.png
assets/quest-toast-native/sprites/progress_bar_fill.png
assets/quest-toast-native/sprites/progress_bar_full.png
```

The remaining seven owned files are:

```text
tools/extract_quest_toast_native_assets.py
tests/test_quest_toast_native_assets.py
tests/quest-toast-native-render.test.js
docs/quest-toast-native-assets.md
work/quest-toast-native/extraction-summary.json
work/quest-toast-native/render-check.json
work/quest-toast-native/isolated-preview.png
```

All24 are new files. The four previous untracked reports, original overlay,
root UI/Cantina/helper/statistics/audio files and every other checkout were
preserved. Nothing was written to dist, pushed or deployed. The remaining
integration work belongs to the primary owner: consume these local assets and
metrics, bind the exported curves to its state/feed code, and verify native
screen composition and controller timing against permitted runtime evidence.
