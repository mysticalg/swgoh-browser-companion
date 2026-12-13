# Selected portrait representative motion

Independent asset milestone on `dave-desktop`, based on `1d459c98db53c7411807049820e814bc18b24f0d`. No production account, roster, navigation, UI, toast, or existing asset files are changed. No RPC or dependency installation is involved.

`PLAYERPORTRAIT_VISAS` maps directly to `tex.vanity_visas`, `VISASMARR`, and `char_visas_marr_pre` in the existing catalogue derived from native `UnitDef.unitPrefab`/thumbnail metadata. The export independently locates exactly `unit.char_visas_marr_pre`, Avatar `545065041599138601`, and exports only that actor's subtree. The manifest retains the catalogue hashes, native bundle/dependency hashes, Avatar tree hash, controller clip references, native weapon ancestry/local transforms, source clip identities/tree hashes and exported byte hashes. This is an appearance binding. It supplies **no owned roster or unlock evidence**.

`PLAYERPORTRAIT_KELDOR` has no direct portrait-to-UnitDef/prefab binding in the inspected catalogue. Installed cache names include `vanity_keldor`, contextual Kel Dor portraits and a native cantina Kel Dor actor; these do not establish the missing direct selected-portrait actor binding. No generic species model, Plo Koon, Ahsoka, or another owned unit is substituted. Jedi Consular already has motion support and is excluded from this milestone. Visas has previous model/ordinary idle exports, but was absent from the prior walk and owned poses v2 packs; these new files add its separate representative motion contract.

The six files in `assets/cantina/representative-motion/` contain the exact rigged/textured model, manifest, native `hmn_sbr_visasmarr_idle`, and three adaptations: `hmn_barpatron_walk`, `hmn_cantina_standingfidget_lookleft`, and `hmn_cantina_standingfidget_shoulder`. Adaptations decode the installed cantina patron humanoid Avatar and transfer rotations relative to the exact source/target rest poses. They do not copy source translation, scale, cup, or weapon tracks. The exact native idle retains its own weapon tracks. All clips exclude decoder padding; grounding adds only a pelvis position track selected from 169 ankle/ball-weighted sole vertices. The exported native hilt is retained; saber blade VFX, Unity shaders, and native lighting are not reconstructed here.

Use the public functions from `cantina-representative-motion-catalogue.js`:

```js
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {
  REPRESENTATIVE_MOTION_MANIFEST_URL,
  loadRepresentativeModel,
  createRepresentativePoseSession,
} from './cantina-representative-motion-catalogue.js';

const manifest = await fetch(REPRESENTATIVE_MOTION_MANIFEST_URL).then(r => r.json());
// portraitId is the primary owner's actual selected account portrait.
const loaded = await loadRepresentativeModel({manifest, portraitId, loader: new GLTFLoader()});
const {root, idleClip, receipt, idleContact} = loaded;
// The primary owner places root, owns the single mixer and starts idleAction.
// Reserve idleContact.clearanceRadius plus placement margin even while idle.
const {binding, data} = await loaded.loadMotion('walk', {
  freeRadius: measuredSweptFreeRadius,
  floorNormal: [0, 1, 0],
});
if (binding.enabled) {
  const session = createRepresentativePoseSession(root, {
    mixer, idleAction, binding, data,
  });
  session.play();
  // Each frame, with a world-space floor height under the actor:
  const contactOK = session.update(dt, worldFloorY);
  // Freeze owner navigation if contactOK is false. Stop/dispose on replacement.
}
```

The loader checks SHA-256 before model parsing and before idle/motion use. The returned receipt includes portrait, UnitDef, model key, verified model hash, Avatar ID/hash, `appearanceOnly: true`, and `ownershipEvidence: false`. Never feed this receipt to an owned-roster resolver or infer roster membership from it. Unknown portrait IDs must retain the primary owner's identity fallback. A placement object cannot override the loader's identity receipt.

`resolveRepresentativeMotion` also supports owners who already have an independently verified byte receipt. It rejects the wrong portrait/UnitDef/model/Avatar fingerprint, nonfinite or insufficient free radius, slopes, unknown motions, seats and drinks. The swept level-floor radius must be at least `binding.requiredFreeRadius` along the entire planned route, including turns and entry/exit. It includes the larger idle/motion body-and-weapon envelope plus a 0.12 local-unit blend margin (currently approximately 1.115 units for each motion). Placement requires unit world scale and yaw-only rotation. Navigation speed, path choice, pauses, and the 0.35-second blend are local reconstruction choices, not recovered native controller timing or root motion. The walk is in place.

Use exactly one mixer update per actor per frame. `session.update` caps a delta to 0.1 seconds, updates that mixer, and corrects the actual rendered skinned soles to the floor through blends. Owners already updating mixers must instead call `beforeUpdate()`, their mixer update, then `afterUpdate(worldFloorY)`. This correction remains necessary through the exit blend. `stop()` returns to the provided exact idle; one-shot fidgets return automatically on completion. `dispose()` removes this session's listeners/actions/bindings; shared model resources remain the owner’s responsibility. Stop/dispose before replacing an actor or changing its placement. Continue to reserve the standing idle envelope after a session ends.

Seated/drinking requests return standing idle with null chair/prop. No exact representative chair/pelvis/feet binding, wrist/cup/mouth attachment, or verified entry/exit pair has been established. Native room cup contacts belong to different Avatar identities and are retained as exclusion evidence only.

Reproduce using the already installed local Python extraction packages and converter installation:

```powershell
$env:PYTHONPATH = (Resolve-Path work/python).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
python tools/export_cantina_representatives.py
node --test --test-concurrency=1 tests/cantina-representative-motion*.test.js
```

Extraction lowers Windows process priority and limits numerical/worker thread environment variables to one. The converter reads the existing tool installation without altering it and writes its adapter only under ignored `work/representative-motion/`. Two consecutive serial exports produced byte-identical model, manifest and four animation files.

Nine isolated tests pass. Deterministic tests cover provenance/output hashes, native weapon ancestry, normalized complete joint bindings, wrong/substitute portraits, corrupted model/idle/motion bytes, finite geometry, dense floor and head exclusion probes, full body/weapon envelopes, level-placement gates, repeated cancel/completion and mixer cleanup. Contact sampling covers adapted motions at 60 Hz and native idle at 120 Hz. These are measured geometry checks, not an assertion of complete anatomical self-collision freedom.

The real local Chromium fixture builds only `tests/fixtures/representative-motion/index.html`, loads the GLB with GLTFLoader, runs the actual idle/mixer/blends/contact correction, and captures native idle plus all three motions. All nonlocal requests, non-GET requests and `/api/` requests are blocked. The observed run had no page errors or attempted blocked requests; measured blend/exit sole errors were below 2e-9 local units, actor roots stayed unchanged, and disposal left zero actions, bindings, geometries and textures. Four screenshots were visually inspected. Evidence is under `output/representative-motion/{idle,walk,lookleft,shoulder}.png` and `browser-report.json`. This is isolated local browser evidence, not live account placement/navigation integration or a hardware performance benchmark. The prior untracked `output/owned-poses-v2/` evidence is preserved.
