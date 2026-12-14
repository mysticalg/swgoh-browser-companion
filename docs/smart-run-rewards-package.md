# Rewards package loader and bounded source-audio compiler

`loadSmartRunRewardsPackage({baseURL?, fetcher?})` in
`smart-run-rewards-package.js` returns `{presentation, baseURL, programs,
continueEventId, successMusic, successMusicDiagnostic, audioLimitations}`.
The default base is `assets/smart-run-native-rewards/` relative to the document
base (module directory in a non-DOM test). Explicit bases must end in that exact
namespace. The fetcher has the standard Fetch response/byte-stream interface.

Only eight JSON files are fetched: manifest, three layouts, two animations,
the rewards prefab, and audio graph. Seven payload byte lengths and SHA-256
digests must match the manifest. Concurrency is at most three; failure drains
in-flight reads without starting later ones. Per-file and aggregate bounds are
2 MiB and 6 MiB. Images/fonts/media are not prefetched or decoded by this loader.
All requests are static GETs with omitted credentials and rejected redirects.
No contexts, clocks, game API, accounts, backend, build or dist are touched.

The presentation is the parent's `compileSmartRunNativePresentation` output.
`programs` is a numeric event-ID Map. Each value has `tracks`, `status`, source
event/action facts and limitations. Usable tracks have `{url, bus, start, gain,
rate, offset, duration, source}`, with seconds for timing. Empty native events
have zero tracks and `empty-native-event`; missing media and unsupported context
have zero tracks with a reason and `missingMedia` IDs. There is no fallback sound.

The current sealed package has recovered exact Continue media 551239909 from
`wwise.audio_assetDownload.pck`. Default Continue remains event 674417274, Sound
783886930, source volume -14 dB. A package lacking that media returns an explicit
missing program; generic confirm 3022734157 is never substituted. Reward-start
569427102 uses Sound 418854242 / media 6782557, -12 dB and +200 cents. Including
UI/master base bus gains (-7/-7 dB), its normalized gain is `10**(-26/20)` and
rate `2**(200/1200)`. Continue's corresponding base gain is `10**(-28/20)`.
Properties in ranged/state blocks are not mistaken for base gain. Unknown
randomization, filters or music scheduling branches are not silently implemented.

`successMusic` is a finite, explicitly parent-selected authoring
FINAL_VICTORY default, separately played at Smart celebration start. It is NOT
attached to empty display event 3083728376, and does not choose a StepRandom
VICTORY sample. It uses segment 524119831, track 591149222, media 992408796.
The segment -2 dB, global music parent -4 dB, effective nearest output bus
2940432316 -2 dB and master -7 dB total -15 dB. Native unbound bus RTPC defaults
are 1, yielding zero added dB; parent Music/Effects/master volume remains separate.
The clip starts at source zero, offset zero, duration 10.678049886621315 seconds.
Entry/exit marker fields are retained as facts, not treated as an invented seek.

Music track `automation` is an array containing
`{type:'gain', sourceType:'FadeOut', timeBasis:'source-seconds', points}`.
Points are `{time,value,sourceInterp,sourceInterpName}`; interpolation belongs to
the segment OUTGOING from that point. The points are 0→1 (Constant),
10.033312797546387→1 (SineRecip, code 7), and 10.67805004119873→0 (Constant).
The last float32 point exceeds the decoded source end by about 0.15 microseconds;
the source duration remains unchanged. Parent audio playback must honor
`offset`, `duration` and the source interpolation rather than silently converting
the native fade to a linear ramp. This compiler does not edit the audio player.

Routing receipts retain exact parent/bus IDs, source hashes, base properties,
RTPC default points, FX IDs, HDR and voice limits. The shared master FX 142186443,
runtime states, active-bank composition, HDR/limiter and voice arbitration are
not emulated: this is bounded source-derived default playback, not mixer bit
parity. Complex state/stop events remain unsupported as complete event programs;
their audible/state facts are not misreported as equivalent playback. Missing
success media produces `successMusicDiagnostic`, never a random replacement.

Validation: `node --test tests/smart-run-rewards-package.test.js` uses the actual
sealed files, an injected byte fetcher and offline source-WAV digest checks.
