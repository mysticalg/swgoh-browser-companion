# Original quest-toaster audio package

Completed independently on `codex/quest-toast-native-audio`, starting at
`10ba23b2870f2fc60e794f014db10c2fec6ba4ce`. The visual package and its existing
`sound-cues.json` are immutable in this milestone. Their earlier five-bank
absence result applies only to the installation-bank scan. The corrected
progressive folder resolves **all five named events and all five unique media
files**; no requested source media remains missing in this package.

Open `assets/quest-toast-native/audio/preview.html` through a local static
server for five dry-source playback controls. The original WEM files and
source-format float32 WAVs are separate files. There is no synthetic cue,
substituted sound, soundtrack, public deployment or application integration.
No game/account request, credential access, source write, settings change or
other worker was involved. The four old reports remain untracked and untouched.

## Source provenance and graph coverage

Read-only source root:
`C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/Progressive/Audio`.
The three required packages are pinned by SHA-256:

| Package | SHA-256 | Role |
|---|---|---|
| wwise.audio_data.pck | b09468d1442d3c1c327f32afa8c9b104e3cbf37048c5b62c536313cfd5cbe150 | Event/action/container/sound definitions and actor routing |
| wwise.audio_sharedUI.pck | 747249a8f0e854d6128f0c18412a55efdb948b583222f49f5fb9649408857d34 | Exact embedded DIDX/DATA media |
| wwise.audio_Init.pck | 55bb74019ec3b5ae7a4c325a979f567f8246f9cc983b4b9b202c6c65688e2af9 | Bus hierarchy and RTPC defaults |

`dataPrimer` was also inspected during discovery; it was unnecessary for the
resolved closure and is not packaged. No music package was extracted. The
exporter parses AKPK member tables and version150 bank/HIRC/DIDX/DATA bounds.
The metadata-definition bank is member1959470013, package offset80,
size1414919. Media bank3519767056 starts at package offset180, size3002371.
The Init member1355168291 starts at80, size5763.

The manifest retains package/bank hashes and offsets, media sizes, original
media hashes, decoder versions, WAV formats/frame counts/PCM hashes and the
unaltered visual cue-file hash. `graph-evidence.json` retains the23 required
event/action/container/sound/actor/bus records, native payload hex/hashes,
package/bank offsets, parsed properties and RTPC metadata. It does not contain
the full game's definition bank. An unrelated actor-mixer ID867747913 differs
between the definition and media banks; it is outside this closure. A conflict
in any required graph record would fail the exporter instead of choosing one.

## Verified event associations

These event IDs and timeline offsets were already proven by the original toast
prefab. They now resolve through the following native HIRC associations:

| Event suffix (prefix Play_UI_toaster_) | Event ID | Action ID | Target | Operation |
|---|---|---|---|---|
| intro_01 | 3785449956 | 341576699 | Sound765636269 -> media29994940 | Play |
| outro_01 | 712340649 | 751440888 | Sound938614573 -> media29994940 | Play |
| progress_start_01 | 774923230 | 582406389 | Sound241837230 -> media1021069278 | Play |
| progress_end_01 | 210683367 | 108483721 | Sound241837230 | Stop |
| complete_01 | 3075011753 | 662258591 | Layer893354214 -> three children below | Play |

Play action type is`0x0403`; progress-end is`0x0103`, parsed as `Stop_E_O`.
The latter is a command targeting the same sound as progress-start, **not a
missing fifth one-shot cue**. It must not be replaced with an unrelated end
sound or a synthesized beep. Scope/fade flags remain in the graph evidence.

Completion's configured layer children are:

| Sound ID | Media ID | Local volume | Container volume | Static routed base total | Pitch |
|---|---|---|---|---|---|
| 283560148 | 869024121 | -18dB | -6dB | -38dB | +610 cents |
| 847165680 | 422387771 | -19dB | -6dB | -39dB | +760 cents |
| 984812796 | 200517878 | -16dB | -6dB | -36dB | +300 cents |

These are three configured simultaneous children, with no authored initial or
action-delay property in these records. No guessed concatenation or baked
replacement `complete.wav` is supplied. Voice-limit and override flags are
preserved; runtime voice arbitration is not demonstrated by a static graph.

Intro/outro share exactly the same original media bytes but differ in their
Sound properties. Intro is-20dB local/-34dB static routed base, HPF parameter60;
outro is-29dB local/-43dB static routed base, HPF49. HPF values are native
parameters, **not frequencies in Hz**. Progress is-24dB local/-38dB static base,
pitch+300 cents and native Loop property50. Its source media has no embedded
loop marker; the repetition belongs to the Sound graph, not the WAV file.
Do not reinterpret Loop50 as an infinite file loop or invent a separate stop
sample. Progress-end targets the active progress Sound.

## Timing and gain boundaries

`manifest.json.events[].timelineUses` copies the original exact source timeline
references, track/clip path IDs, offsets and durations:

- Intro, outro and progress-start start at1/60s in their normal/low-quality
  timeline families.
- Progress-end is at0.25s normal,0.18333333333333332s low-quality.
- Complete/claim-unmet posts the same completion event at1/60s normally and
  1/30s in low-quality timelines.

These offsets schedule Wwise events, not forced WAV truncation times. The
2.12825s intro/outro source duration is independent of the shorter UI timeline.
Live emitter lifetime and interrupt/stop behavior remain native-controller
questions, not grounds for trimming original media.

Sound ancestors resolve through actor417083966 to buses
1551306167 ->2420281969 ->2956659805 ->2520043608 ->3803692087. The first and
last buses each have static BusVolume-7dB; other base BusVolume values on this
route contribute0. Each layer records its exact gain contributors, static dB
sum, linear gain and pitch playback-rate multiplier `2^(cents/1200)`.

Bus2520043608 also has additive BusVolume RTPC3673881719, curve110565559;
the Init default is1.0. The source graph retains its raw points/scaling and
the route's HDR parameters. No current game/user setting was read. Therefore
the static sums above are not a claim about live audible volume, HDR processing
or native HPF transfer functions. No volume, filter, normalization, pitch or
loop repetitions are baked into the WAVs. The primary owner can apply the
verified graph parameters separately and must not label an approximate filter
implementation as native-identical.

## Original media and browser files

All five original WEMs are byte-for-byte DIDX/DATA slices from sharedUI. They
decode with pinned vgmstream r2168 using `-i -W 4`: one source pass, original
sample rate/channel count and IEEE float32 WAV output.

| Media ID | Decoder codec description | Rate | Channels | Frames | Seconds |
|---|---|---|---|---|---|
| 29994940 | Custom Vorbis | 32000 | 2 | 68104 | 2.12825 |
| 200517878 | Platinum 4-bit ADPCM | 44100 | 1 | 2944 | 0.06675736961451247 |
| 422387771 | Custom Vorbis | 48000 | 2 | 76009 | 1.5835208333333333 |
| 869024121 | Custom Vorbis | 48000 | 2 | 28258 | 0.5887083333333333 |
| 1021069278 | Custom Vorbis | 44100 | 1 | 2893 | 0.06560090702947846 |

The Vorbis decode of29994940 has a floating peak about1.24607. Float32 preserves
this decoder output; a PCM16 conversion would clamp that peak. The WAVs are dry
sources, with the native authored attenuation retained as sidecar parameters.
The preview's manual controls play dry media; there is no automatic audible
playback. The browser check uses OfflineAudioContext, preserving system volume.

## Reproduction and checks

The extractor uses its own bounded package parser and pinned external tools:
[wwiser v20260808](https://github.com/bnnm/wwiser/releases/tag/v20260808)
for version150 property semantics, and
[vgmstream r2168](https://github.com/vgmstream/vgmstream/releases/tag/r2168)
for native codec decoding. Tool release URLs/executable hashes are recorded in
the manifest. This milestone downloaded those tools into the reserved,
git-ignored `work/quest-toast-native/audio/tool-runtime/`; their executable code
is not part of the native-media commit. No game assets were fetched online.

```powershell
python -B tools/extract_quest_toast_native_audio.py
python -B tests/test_quest_toast_native_audio.py
node --test tests/quest-toast-native-audio-browser.test.js
```

The exporter accepts `--source`, `--wwiser`, `--vgmstream`; source/tool hashes
must match the pinned versions. It fails on changed required definitions or
missing media. Parser XML/intermediate bank files are confined to ignored
`work/quest-toast-native/audio/scratch/`. The existing read-only Playwright
library and installed Chrome were selected with test-only environment variables
`QUEST_TOAST_PLAYWRIGHT_ROOT` and `QUEST_TOAST_BROWSER`, as in the visual pass.

Six Python tests and one isolated browser test passed. They verify original
package/member/media hashes, exact event/action/target relationships, the stop
relationship, gains/loops/pitch/bus ancestry, source rates/channels/frame counts,
float PCM hashes, malformed-input/output-path guards and unchanged visual
assets. All five WAVs decode in Chrome at their original rate/channel/frame
counts, with matching peak/RMS, and render into OfflineAudioContext. There were
no external requests or page errors, and no speaker playback or volume change.
The loopback server/browser/profile are closed/removed when the test finishes.

## Exact committed files and remaining proof

```text
assets/quest-toast-native/audio/.gitattributes
assets/quest-toast-native/audio/manifest.json
assets/quest-toast-native/audio/graph-evidence.json
assets/quest-toast-native/audio/preview.html
assets/quest-toast-native/audio/raw/29994940.wem
assets/quest-toast-native/audio/raw/200517878.wem
assets/quest-toast-native/audio/raw/422387771.wem
assets/quest-toast-native/audio/raw/869024121.wem
assets/quest-toast-native/audio/raw/1021069278.wem
assets/quest-toast-native/audio/pcm/29994940.wav
assets/quest-toast-native/audio/pcm/200517878.wav
assets/quest-toast-native/audio/pcm/422387771.wav
assets/quest-toast-native/audio/pcm/869024121.wav
assets/quest-toast-native/audio/pcm/1021069278.wav
tools/extract_quest_toast_native_audio.py
docs/quest-toast-native-audio.md
tests/test_quest_toast_native_audio.py
tests/quest-toast-native-audio-browser.test.js
work/quest-toast-native/audio/.gitignore
work/quest-toast-native/audio/extraction-receipt.json
work/quest-toast-native/audio/browser-decode-check.json
```

All21 files are new and within the reserved audio paths. The local tool-runtime
and temporary scratch paths are ignored rather than committed. No previous
visual file or other checkout was modified. No public push/deployment occurred.

**Verified:** exact five event associations, complete dependency closure for
these bytes, all five original media and browser-decodable copies, source format
and configured timing/gain/pitch/loop/stop metadata.

**Inference boundary:** translating native HPF/HDR/RTPC behavior into a browser
mix requires an integration decision and matching native engine evidence.

**Remaining proof:** active runtime bank selection, live user/RTPC values,
native filter/HDR implementation, emitter lifetime, voice arbitration and
speaker-output parity. None of these is a missing-media blocker. This milestone
ends with the local package and report; no integration/background task continues.
