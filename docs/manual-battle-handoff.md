# Manual battle 3D handoff

Completed bounded local practice milestone on branch
`codex/manual-single-player-battles` in
`C:\Users\drhoo\Documents\Codex\2026-12-12\swgoh-manual-battles`.
Starting HEAD: `892946468ca27aa4fffa969bc473840d28b61394`.
Starting `git status --short`: empty. No subagents, new dependencies, helper/game
calls, account mutation, networking features, publishing, push or deployment.
Only this checkout was inspected; primary Cantina and quest-overlay checkouts
were not accessed. Existing root files and assets were read only.

## Exact changed files

- `manual-battle/state.js`: detached last-action snapshot (serial, actor, target,
  special, actual damage/death hits); existing deterministic turn rules retained.
- `manual-battle/ui.js`: persistent isolated scene mount, lazy import, DOM-only
  switch, accessible controls near the stage, camera help, owner visibility API,
  async generation guard and teardown. Shadow DOM and native keyboard controls.
- `manual-battle/character.js`: isolated skinned mesh/skeleton construction and
  streamed/dense/constant curve sampler; explicit existing clip-role lookup.
- `manual-battle/scene.js`: local asset loading, scene/camera, raycast targeting,
  acting/target rings, HP labels, bounded attack staging and clip transitions,
  reduced motion, visibility lifecycle, diagnostics and resource disposal.
- `manual-battle/verified-assets.json`: exact source/texture SHA-256 hashes,
  vertex/node counts and real clip names/durations, plus opening-consumer hash.
- `manual-battle/vite.config.js`: standalone fixture build, separate output.
- `manual-battle/.gitignore`: ignores `.build/` and `.checks/` artifacts only.
- `manual-battle/progress.md`: task scope and completed verification notes.
- `tests/manual-battle-scene.test.js`: asset provenance, curve/skeleton sampling,
  disposal events, missing-special fallback and detached action snapshot checks.
- `tests/manual-battle.browser.mjs`: standalone Edge checks, bounded loopback
  requests, gameplay, pointer/keyboard input, lifecycle and failure fallback.
- `tests/manual-battle-server.mjs`: allowlisted standalone loopback server.
- `tests/fixtures/manual-battle.html`: import map for installed Three.js, optional
  synthetic defeat squad, inspection hooks; no root application imports.
- `tests/fixtures/manual-battle-3d.png`: inspected real 3D target selection.
- `tests/fixtures/manual-battle-attack.png`: inspected action / HP feedback.
- `tests/fixtures/manual-battle-wave.png`: inspected second wave with Ventress.
- `tests/fixtures/manual-battle-artifacts/mobile.png`: inspected 390 x 844 layout.
- `docs/manual-battle-handoff.md`: this handoff.

The prior state/mission tests, mission presets and pinned native-reference JSON
remain in place. No engine/main/index/Cantina/statistics/HUD/audio/navigation,
helper, root package manifest or lockfile was edited.

## Verified local asset provenance

Read-only `main.js` lines 27-55 and 102-107 show the opening scene consuming
`assets/{anakin,ahsoka,b1,droideka,ventress}.json` and their `*_tex.png` textures.
The new adapter reuses those existing files directly, without copying assets or
importing the existing application's global loop/listeners/persistence/audio.
Its mesh conversion follows the same bone hierarchy, bind poses, mirrored Z,
skin weights and curve sampling format. It uses a direct sampler, no Three.js
AnimationMixer; per-character prepared curve caches are cleared on disposal.

The repository README describes these as skeletons, meshes, textures and
streamed/dense/constant curves extracted from local `resources.assets` of SWGoH
PC 0.41.1 / Unity 6000.3.27f2. That historical extraction claim was not rerun or
verified against an installed game. Verification here means matching the local
files to the pinned hashes and opening consumer, and sampling/rendering them.
Assets retain their existing ownership and notices described in README and
THIRD_PARTY_NOTICES.txt. No rights or native fidelity claim is added.

| Kind | Vertices / nodes | Exact clips present |
| --- | --- | --- |
| Anakin | 6349 / 28 | `knightanakin_idle`, `knightanakin_basic_attack`, `knightanakin_special_ability_01`, `hmn_male_death`, `hmn_male_hitreact` |
| Ahsoka | 3379 / 27 | `hmn_dualsbr_idle_ahsoka`, `hmn_dualsbr_atk_ahsoka`, `hmn_spcl_dualsbrtwirl_ahsoka`, `hmn_dualsbr_female_death`, `hmn_dualsbr_female_hitreact` |
| B1 | 5354 / 27 | `hmn_b1_idle`, `hmn_b1_atk`, `hmn_dth_01`, `hmn_hit_01` |
| Droideka | 8172 / 48 | `gen_droideka_idle`, `gen_droideka_basic_attack`, `gen_droideka_death`, `gen_droideka_hitreact` |
| Ventress | 3954 / 30 | `hmn_dualsbr_ventress_idle`, `hmn_dualsbr_ventress_basic_attack`, `hmn_dualsbr_ventress_special_ability_01`, `hmn_dualsbr_female_death`, `hmn_dualsbr_female_hitreact` |

B1 and Droideka have no separate special clip in these JSON files. Their practice
specials intentionally reuse the verified basic attack clip. No invented clip
names. Full durations and hashes are in `verified-assets.json` and tested.
The plain arena floor is a new primitive; no extracted environment fidelity is
claimed. No weapon attachments, particles or audio were added.

## Lifecycle and integration contract

Selection loads no Three.js or asset data. Starting a practice battle imports the
scene and fetches only participating local kinds/textures, sharing data/textures
within that scene (maximum five kinds). No global asset cache survives teardown.
Battle models are bounded to two allies, three current opponents and at most
three previous-wave dying models. There are no particles, damage timers,
intervals, effect queues or global input listeners. Rapid input replaces the
current presentation; it does not queue additional turns or rendering work.

Draws are capped at 30 fps and pixel ratio at 1.5, without shadows/postprocessing.
Offscreen or hidden scenes cancel RAF; document visibility and owner visibility
are also checked. Reduced motion renders static idle/final death poses on state,
camera or size changes, without a continuous loop or attack travel. Asset failure
aborts remaining loads and disposes the scene, leaving functional DOM controls.

Retreat resolves locally; return to missions disposes assets and restores
selection. Owner return and idempotent `unmount()` abort fetches, disconnect
resize/intersection/mutation observers, remove input/media/document listeners,
release pointer capture, clear curves, dispose skeletons/geometries/materials/
textures/renderer, close ImageBitmaps and release WebGL context. Late async
completions cannot reattach a scene. Direct host removal is also observed.

Minimal future owner hook only (not added to any owner file):

```js
import { mountManualBattle } from './manual-battle/ui.js';
const host = document.createElement('div');
practiceContainer.append(host);
const practice = mountManualBattle(host, {
  onReturn() { host.remove(); /* owner restores view and focus */ },
});
// If the owner temporarily hides its view:
practice.setVisible(false); // true when shown again
// Always on navigation or owner teardown:
practice.unmount();
host.remove();
```

Use a fresh host for each mount. Owner return has no progress/result payload.
The owner must guard its own global gamepad/keyboard shortcuts while practice
owns input: Shadow DOM does not suppress composed document keyboard events.
The standalone fixture proves isolated behavior, not integration coexistence.
`diagnostics()` and `snapshot()` expose detached inspection data for tests.
The fixture exposes `render_game_to_text()`; battle time remains explicit
state-machine actions, independent of animation frames.

## Reproduction and results

Use installed lockfile dependencies; no installation/download was needed.

```powershell
node --test tests/manual-battle*.test.js tests/engine.test.js
npm test
npm run build
npx vite build --config manual-battle/vite.config.js --base=./
$env:MANUAL_BATTLE_BROWSER_CHANNEL = 'msedge'
node tests/manual-battle.browser.mjs
```

Results: focused tests 15/15; complete JavaScript suite 49/49; root build passed;
standalone build passed. Both builds report the existing/Three.js large-chunk
warning. The root build does not include this unintegrated module; the separate
build explicitly bundles the fixture, scene and Three.js. A separate browser
smoke check of that built fixture verified local meshes/textures, input and
unmount. No Python/native suite or account tests were run.

The standalone browser script passed on installed Edge / Chromium
159.0.4402.55. It verifies no initial asset fetches, all three victories, two-wave
models (including Ventress), death/hit/special presentation, bounded models and
resource counts, actual mesh-click target changes, keyboard target focus and
ability input, camera keys/reset, cooldown use, retreat, owner return/idempotent
unmount, explicit synthetic defeat, mobile resize/no horizontal overflow,
DOM-only teardown/re-enable, real ancestor CSS hiding, owner hiding, host removal
and a deliberately failed local asset with usable DOM combat. Document visibility
uses a deterministic overridden `document.hidden` + visibility event fixture;
it is not claimed as an OS/minimized-window test. Draw counters verify stopped
rendering and cleared resources. No uncaught page errors or requests outside the
local source/Three.js/character-asset allowlist occurred.

The develop-web-game skill action client was also run with a temporary local
adaptation for installed Edge, the fixture's shadow canvas, and waiting/scrolling
to the on-demand scene. Its screenshot and JSON state were inspected, with no
console/page errors on the final run. Temporary skill artifacts live under
ignored `manual-battle/.checks/`; the committed screenshots above were generated
by the focused browser check and visually inspected, including the mobile view.

Interactive standalone launch:

```powershell
node tests/manual-battle-server.mjs
# Open http://127.0.0.1:5179/tests/fixtures/manual-battle.html
# Ctrl+C stops the server.
```

`?fixture=defeat` selects only an explicitly synthetic one-HP/slow ally test
squad. Camera: drag/scroll, or focus canvas and use arrows, +/- and Home. The
collapsed camera/display section contains reset, DOM-only/3D switching and the
projected turn order. Tab/Enter works on native target/ability controls. All
verification servers closed in `finally`; no server is left running.

## Practice boundaries and remaining limitations

Rules remain the reconstructed `engine.js` presets: fixed Anakin/Ahsoka squad,
explicit deterministic enemy steps, special multiplier/healing/cooldowns, wave
healing and projected meter order. The newly exposed action payload reports
those actual practice results; it adds no native combat rules. Damage/next turn
resolve synchronously before cosmetic attack/hit/death playback finishes.
Attack travel and simultaneous hit playback are reconstructed staging, not
verified source event timing. Animations can be replaced by the next action;
there is no blocking animation queue. Dead units in reduced motion use final
poses; previous-wave deaths are omitted in that mode.

Native Light Side, Dark Side and Cantina campaign mission inputs remain
unavailable and unplayable. Prior `verified-mission-references.json` records
local catalogue/entry metadata only; no encounter, stat/passive/ability graph,
native AI, protection/mod/gear/roster rules or native outcome fidelity is implied.
No rewards, saved stars, energy debit, counters or authoritative quest/account
progress are simulated. No multiplayer, networking/sync/matchmaking, persistence,
account calls, deployment or owner integration. Mobile labels use compact fixed
columns; DOM HP/target controls retain full names and values. Screen-reader and
OS-level minimized-window audits were not performed. Visual material, weapon and
environment fidelity remain limited to the existing converted character data.
