# Original mission victory and rewards package

Entry point: `assets/smart-run-native-rewards/manifest.json`, schema
`smart-run-native-rewards/1`; formal shape in `manifest.schema.json`.
This is extracted original asset/evidence, with a pure curve sampler. It does not
mount a modal, read accounts, modify build output, start audio or deploy anything.

The source consists of the exact mission reward window
`battlepverewardui_view`, its separate `battlepvevictoryui_view`, the native
`battlenostarvictoryui_view`, a referenced currency reward-cell example, and the
two bounded shared atlas/font dependencies. Other candidate reward/preview views
were inspected only in `work/smart-run-native-rewards`; their layouts are not
substituted for the mission reward window. Cache revision selection is explicit
in `source-pins.json`; it does not assert which revision the running client uses.

## Parent rendering contract

`screens.rewards.roles` contains `window`, `frame`, `header`, `title`,
`description`, `continueButton`, and `rewardGrid`. Each retains the exact Unity
component ID, hierarchy, authored UI coordinates, pivot, dimensions, tint, depth,
anchors, text/localization key and sprite name. Full prefab objects, component
references and serialized-object hashes are in `prefabs/*.json`.

`screens[screen].spriteBindings[name]` resolves a unique `sprites[].key`. Use
that key, rather than a global name lookup. The selected prefab atlas metadata
is verified identical to the shared texture's atlas metadata; common CAB IDs
across cached revisions are insufficient. Each crop has its
atlas/material/texture source IDs, source rectangle, decoded RGBA hash,
`bordersLTRB`, `paddingLTRB`, and native mirror flags. Sprite pixels are direct
NGUI atlas crops, not redrawn CSS. A sliced widget (`spriteType:1`) should use its
original borders; simple widgets must not be converted to nine-slice merely
because their atlas sprite has borders. Preserve native tint and alpha separately.
`mirrorHorizontal/Vertical/Rotate` are original rendering inputs, not changes
already baked into the PNG crop.

`fonts[]` refers to the already-extracted original Futura Com Bold (title) and
Trade Gothic LT Com Bold Condensed 20 (body, counts, buttons) under
`assets/quest-toast-native/fonts`. Original font bytes are SHA verified and are
not duplicated in this package. Unity `UIFont` replacement chains, exact label
font size, style, effect and alignment fields remain in the prefab metadata.

At the native 1280×720 reference viewport, serialized authoring rectangles are:

| Role | Left, top, width, height |
|---|---|
| Rewards panel | 227.5, 30, 825, 660 |
| Header/title | 251.5, 46, 777, 64 |
| Continue button | 493, 594, 528, 64 |
| Reward-grid first cell centre | 365, 360 |
| Next cell centre | 497, 360 |
| Sixth cell centre | 365, 492 |
| Starless Victory label | 384, 296, 512, 128 |

These are original authoring coordinates relative to `UIRoot`, with Y converted
to top-left. The root's saved normalization scale and tiny scene translation are
preserved in prefab metadata and are deliberately excluded from UI-unit pixel
coordinates. Live NGUI anchor updates, text metrics and data-dependent grid
reposition/scroll can change the eventual rectangles; no client screenshot or
runtime layout parity is claimed. The reference grid has five columns at
132×132 spacing. The native currency tile has 120×128 background, 64×64 icon and
120×24 count label, with original `000000` placeholder. The parent's confirmed
reward records must supply real counts, icons and tile types. The full original
`TilePrefabPresentation.States` list is retained; other tile types are not silently
rendered as currency.

The native primary Continue is the `SmartButton` referenced by
`BattlePveRewardView._continueButton`, path ID `-9140670509513499713`. Its default
state is 0, with original `button_64`, `_hover`, `_down`, `button_disabled`,
scanline tint `[0.4980392158,0.8509804010,0.1490196139,1]`, press highlight,
label colors and native `BattleVictory_Continue` text key. Its default audio
override is `PLAY_UI_BATTLEVICTORY_CONTINUECLICKED`, not generic confirm.

## Original animation

`animation/*.json` retains exact float32 key values/slopes/weights, tween
configuration, Cinema actor bindings, cutscene membership, event fire times and
controller references. The mission rewards view explicitly references its show
and hide `TweenAlpha`: each is 0.3000000119 seconds, from 0→1 / 1→0. The rewards
title cutscene is 0.5 seconds. Its stored title scale goes 3→1 at 0.15s,
rebounds to 1.2000000477 at 0.1842818409s, and returns to 1 at 0.2208672017s.
The title alpha reaches 1 at 0.15s; description alpha reaches 1 at 0.45s.
Some stored keys/clip durations extend to five seconds, beyond the enclosing
0.5s cutscene; these must not be interpreted as a five-second dwell.

Native reward-cell scale endpoints are 0.0099999998→1, duration
0.150000006 seconds, with the original overshooting `_rewardItemScaleAnimCurve`.
Scroll time is 0.400000006 seconds. Cell readiness, reveal sequence/stagger and
scroll selection are controller/runtime inputs. The pure `curves.mjs` samples
unweighted Unity cubic Hermite curves and the original once-style fades using a
parent-injected clock. It rejects weighted/unsupported modes. It supplies no
timers, fabricated cell delay or guessed intermediate alpha easing.

The starred victory screen has the native three-second main cutscene and
separate 1/1.5/1.8-second star-tier sequences. The starless variant's original
`VICTORY_SHOWN_DELAY` is 3 seconds, with native celebration alpha tween metadata.
A successful Smart terminal can adapt the starless presentation without inventing
battle-earned stars. That Smart terminal decision remains parent behavior.

## Native sound and music

`audio/graph.json` is the bounded original HIRC graph, source payload bytes and
offsets, Wwise properties, states, routing ancestors, package pins, tool pins,
decoded WAV/WEM hashes and explicit limitations. WAVs are original-rate/channel
float32 PCM from vgmstream, with no baked gain, pitch, time stretch, normalize or
filter. They are source media, not a final native Wwise mix. Apply the graph's
sound gain/pitch and relevant parent routing/state/FX; do not normalize by ear.

| Native input | Exact graph |
|---|---|
| Victory UI at t=0 | `PLAY_UI_BATTLEHUDVIEW_VICTORY` = 3083728376; its installed Event has **zero actions** |
| Mission final-victory state | `SET_GS_COMBAT_FINAL_VICTORY` = 1515293301 |
| Audible final-victory cue | action 1018681935 → Sound 455548043 → media **733992453**, `audio/733992453.wav` |
| Rewards window enabled | `PLAY_UI_BATTLEVICTORY_REWARDS_SCREEN_START` = 569427102; action 51632126 → Sound 418854242 → media **6782557** |
| Default Continue | `PLAY_UI_BATTLEVICTORY_CONTINUECLICKED` = 674417274; action 684812695 → Sound 783886930 → media **551239909** |
| Star events | 1559615626 / 1559615625 / 1559615624 at original tier firetimes 0.8 / 1.2 / 1.6 seconds |

Continue's exact source media is in the installed
`wwise.audio_assetDownload.pck`; Progressive `sharedUI` alone does not contain it.
The generic `Play_UI_confirm` handler remains visible in the prefab, but is not
substituted for the SmartButton default override. Reward-start/Continue also set
state group 2427431700 to 2760326748 / 649689430 respectively. Their state actions
are preserved separately from their audible source tracks.

The native musical success path is retained too: combat music switch 46621213
uses state group 1238077023. Combat-victory value 3320352073 selects a nine-entry
StepRandom playlist 1057133776 for the supported default contexts. Final-victory
value 2854779314 has a default segment 524119831 → track 591149222 → media
**992408796**, `audio/992408796.wav` (10.678 seconds). Exact segment/track records,
transition rules, source trim/cue fields and all nine default victory variants
are retained. Current battle music context, Wwise random history and active bank
composition are not known. Do not arbitrarily choose a random entry and call it
the uniquely selected native mission track; do not play all variants together.

`MUS_Stingers.pck` was inspected and pinned, but these exact combat-victory music
IDs resolve to the original Combat Unit/Ship, AAT, Imperial and Onboarding
packages. Shared music-switch IDs have differing definitions in loaded package
subsets; those conflicts are explicitly recorded. This package uses the pinned
data-bank graph for static evidence and does not claim the active client's bank
load state.

`evidence/native-code.json` pins original GameAssembly and metadata hashes and
bounded native disassembly. In particular, PVE
`get_BattleVictoryKey` at RVA **0x198fcd0** returns the exact metadata literal
`SET_GS_COMBAT_FINAL_VICTORY`; starless `BaseBasicVictoryView.Show` references
`PLAY_UI_BATTLEHUDVIEW_VICTORY`. The records are PE unwind regions containing
the method entry, not a claim that every chained/hot-cold continuation was
recovered. Empty DiffableCs method signatures alone are not presented as proof
of execution flow. No original game executable was loaded or run.

## Reproduction and validation

With installed UnityPy 1.25.4 and Pillow, use:

```powershell
python -B tools/extract_smart_run_native_rewards.py
python -B tools/extract_smart_run_native_rewards.py --audio
python -B tools/extract_smart_run_native_rewards.py --native-proof
python -B tools/extract_smart_run_native_rewards.py --seal
python -B -m unittest discover -s tests -p test_smart_run_native_rewards.py -v
node --test tests/smart-run-native-rewards.test.mjs
```

`--init-pins` is only for an absent source lock. Existing source changes are
rejected. Audio extension is explicit via `--extend-audio-pins`, which permits
only new package records while requiring every old pin to remain identical.
The code reuses local read-only Wwise table/PCM readers and installed WWiser /
vgmstream; all decoder scratch output stays under this own work namespace.
Final sealing hashes every package file except the manifest itself. The work
summary pins the final manifest. No `main`, UI, backend, build or dist file is
written by this extraction.

The original window/curves/source-audio evidence is ready for parent integration.
Actual successful completion data, queue/modal lifecycle, the adapted screen
transition, browser audio scheduling and final native visual/audio parity are
parent responsibilities and are not claimed by this package.
