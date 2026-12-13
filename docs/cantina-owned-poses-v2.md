# Owned Cantina poses v2 — independent sidecars

Implemented on `codex/cantina-owned-poses-expansion`, starting at
`eb5401ddca70296304e6d12ec24d4a8d8a1e0473`. Production integration is deliberately
left to the primary owner. Recent-unlock selection, accounts, game/helper RPC,
production UI, existing motion modules, prior exporters and assets are unchanged.

## Delivered bindings

Each exact rig has the installed `hmn_barpatron_walk` (1.3333334922790527 s),
`hmn_cantina_standingfidget_lookleft` (4.583335876464844 s), and
`hmn_cantina_standingfidget_shoulder` (3.0833358764648438 s). These are the actual
clip names. All three are referenced by active native room controllers. Walk is
looping and in place; fidgets play once and blend back to the exact native idle.

| Confirmed owned UnitDef | Exact native rig | Avatar PathID | Required maximum swept radius |
| --- | --- | --- | ---: |
| LUKESKYWALKER | luke_ep4 | 4964127476062172997 | 1.865 |
| PRINCESSLEIA | leia_princess | 6490477365356316041 | 0.925 |
| HANSOLO | han | 3543163799147845521 | 0.832 |
| OLDBENKENOBI | obiwanep4 | -1326451575689183190 | 0.694 |
| MACEWINDU | macewindu | -1674429792681577404 | 0.671 |
| REY | reyjakku | -1410558675439265498 | 1.290 |

The table rounds the maximum across all three motions upward, in the exported model's
world units at unit scale (height normalized to 1.75). The resolver returns the
precise radius for each requested clip, including a 0.12 margin. Reserve the
maximum when planning a route that can change motion. Existing three-rig bindings
are untouched; this catalogue adds six more availability bindings, without choosing
an account character or changing recent-unlock order. Actual ownership is a runtime
requirement: `rosterConfirmed === true` and the exact ID in `ownedDefinitions`.

`assets/cantina/owned-poses-v2/` contains six exact-subtree GLBs, six controller-
selected native idle sidecars, 18 adapted clips and `manifest.json`. Use these
models and these idles together. The new exports retain the exact Animator's
Avatar, bone hierarchy, mesh skinning, weapon and holster local transforms.
Leia's bundle includes a detached sibling blaster and `weapon_ref_area`; the old
bundle-wide export included that unrelated prop at the floor. The new exporter
selects only descendants of `unit.char_leia_princess_pre`, keeping her actual
wrist-mounted blaster. Old assets are preserved, and old model hashes are recorded
as `previousModelSha256`. The resolver refuses those old bytes for these clips.

## Installed evidence and source fingerprints

The read-only source is `%USERPROFILE%/AppData/LocalLow/Unity/Electronic Arts_SWGoH`.
No source files are copied from the other computer or fetched from the game.

* Cantina bundle: `env_home_screen_cantina_01_pre`, SHA-256
  `6742c75957d633202d054174914d110ba9df789fdc54fe8c1dec8868765e961b`.
* Shared animations SHA-256:
  `72a2da2a9a2d5b72a732a18c45089831e26ca1b349c64db704349eb8db78ddca`.
* Source humanoid decoder Avatar: `967194091658367447`,
  `unit.char_barpatron_05_pre`.
* Walk PathID: `-613430701424065626`, 30 Hz.
* Look-left PathID: `-1701464592980311718`, 24 Hz.
* Shoulder PathID: `-5526934274623804961`, 24 Hz.

The manifest records all dependency bundle hashes, each exact character bundle
hash, canonical target Avatar tree hash, model/idle/clip hashes, source clip tree
hashes and serialized-file names, controller references, and pipeline file hashes
(UTF-8 with LF newlines so Windows checkout newline conversion is harmless).
PathIDs are strings throughout the new evidence to avoid JavaScript integer loss.
The unchanged converter uses `unity-asset-reader-animation` 2.0.0 in the existing
isolated `work/animation-tools` installation. Conversion is serial, below-normal
priority on Windows, with numeric-library, Rayon and libuv thread counts set to 1.

Generic humanoid muscles decode through the verified source Avatar. Joint
rotations adapt relative to source and exact target rest rotations using the
existing converter, retaining its intermediate-parent handling and the model's
single root reflection. No target rest rotation is replaced with another rig's
rest. Output quaternion tracks are normalized, sign-continuous, strictly ordered,
and interpolated at the exact native endpoint; decoder padding is discarded.
The resulting 21 quaternion tracks retain native weapon attachment transforms.
One extra target-pelvis position track changes only elevation to ground the actual
skinned boot soles. Maximum correction across all six rigs is under 0.064 units.
No borrowed root translation, bone scale, weapon track or finger interaction is
introduced. Walk endpoints agree within 0.00001 radians.

The exported footprint includes all posed geometry, including Luke's rifle and
Rey's staff. Tests evaluate weapon triangles against a conservative 0.14-radius
head exclusion sphere; minimum observed clearance is over 0.175 units. Weapon
local transforms and parent chains match the installed native transforms, including
Han's native hip holster. No off-hand grip IK or new prop grasp is claimed.

## Seated/drinking investigation and explicit blocker

Actual installed clips include `hmn_barpatron_sitting_idle`,
`hmn_barpatron_sitting_lookovershoulder`, `hmn_barpatron_sitting_talk`,
`hmn_barpatron_sitting_takedrink` (PathID `1930574174834820503`, 3.100001335144043 s)
and `hmn_barpatron_leanatbar_takedrink`. They are recorded, not renamed or invented.
The audit captures six stool transforms (including an inactive one), full native
local matrices and reflected scene matrices, plus both cup bindings:

* `home_cantina_cup_mesh`, PathID `3200575496964784463`, belongs to
  `unit.char_cantina_keldor_pre`, Avatar `-3221122753211764340`, under
  `Right_wpnJNT / Right_wpn_offsetJNT / Right_wrstJNT`. Its native local translation
  is approximately `(0.061, 0.0234, -0.0254)`.
* `home_cantina_cup_mesh (1)`, PathID `9204267583121261761`, belongs to
  `char_barpatron_07_pre`, Avatar `-6044196550915763167`, under
  `Right_wpn_offsetJNT / Right_wrstJNT`. Its different native local translation is
  approximately `(0.148, 0.008, -0.014)`, with a different rotation as well.

These are distinct authored actors and distinct contacts. None of the six owned
prefabs has a chair/seat/stool/cup/glass transform or a controller-referenced
sitting/drinking clip. Stool mesh transforms do not establish an owned actor's
seat surface, pelvis offset, foot reach or mouth contact. The installed Cantina
clip inventory also supplies no verified sit-down/stand-up entry/exit pair for
these targets. Standing rotation adaptation alone cannot recover those contacts,
and the generic poses must retain their native held weapons. Copying a cup or a
seated patron's placement would not prove hand/mouth or pelvis/seat compatibility.

Accordingly, no owned seated/drinking binding is enabled in this milestone.
Every rig has `contactPolicy.seated=false`, `drinking=false` and a concrete blocker.
Every seat/drink/unknown request resolves to `native-idle-standing`, with `chair`
and `prop` null. Unsupported rig, mismatched Avatar/model fingerprint, absent
ownership, insufficient clearance or a sloped floor also fails closed. A fallback
never swaps a model, spawns an unowned character, moves the root or attaches a prop.
The existing authored room patrons and their working drinks remain unchanged.

## Exact primary-owner integration hook

Import `OWNED_MOTION_MODELS`, `OWNED_MOTION_MANIFEST_URL`, `resolveOwnedMotion`,
`ownedPoseClip` and `createOwnedPoseSession` from `cantina-owned-motion-catalogue.js`.
The catalogue supplies content-hashed asset URLs under Vite and normal source URLs
under Node/dev. The isolated fixture builds and exercises those hashed URLs.

1. Extend supported-motion availability with the six exact UnitDef bindings;
   retain the existing `latestConfirmedUnlocks` and selection ordering unchanged.
2. Load the new manifest, exact v2 model and exact v2 idle. Compute SHA-256 of the
   bytes actually loaded and compare with the manifest. Resolve with that model
   hash, the recorded exact Avatar, confirmed owned definitions, `kind` (`walk`,
   `lookleft`, `shoulder`), measured `freeRadius`, and verified level floor normal.
   The result supplies `modelUrl`, `idleUrl`, `idleSha256`, clip `url` and `sha256`.
   On `enabled:false`, keep the current actor's native standing idle. Never use
   a descriptor to bypass ownership or choose a different model.
3. Verify clip and idle byte hashes before parsing. Retain existing stale-load /
   account-generation cancellation guards. Clone the verified exact model with
   the existing skeleton-aware clone path. Keep external scale 1, with level yaw
   placement only; the session rejects tilted or scaled placements.
4. Use the existing `nativeAnimationClip(root, idleData)` for the new idle. Create
   ONE actor mixer and idle action, then a session for the selected motion:

```js
const idleClip = nativeAnimationClip(root, idleData);
const mixer = new THREE.AnimationMixer(root);
const idleAction = mixer.clipAction(idleClip).play();
const session = createOwnedPoseSession(root, {
  mixer, idleAction, binding, data: verifiedPoseData,
});
session.play();
// Once per visible, unpaused frame. This advances that SAME mixer exactly once.
// floorY is the actual world-space floor height, without an arbitrary lift.
const contactOK = session.update(deltaSeconds, floorY);
```

`session.update` caps delta at 0.1, removes the previous contact correction before
advancing the mixer, then samples only the exported sole-vertex probes and changes
pelvis elevation in the parent's frame. This is necessary even while blending
back to idle: pure rotation blending produced up to 0.056 units of drift during
investigation. The guard rejects a correction exceeding 0.15 units and stops the
pose; `contactOK=false` requires the caller to keep that actor planted in idle and
report the unavailable contact. Do not advance the mixer again after this hook.
Alternatively use `beforeUpdate(); mixer.update(dt); afterUpdate(floorY)` around
the caller's one existing mixer update. Do not bypass those hooks or expose a
seated/drinking action through a raw native-motion extras array.

The session blends over 0.35 s. Fidgets automatically return to idle on finish;
`session.stop()` handles cancellation. Keep one session per actor; dispose the
previous session before binding a different extra clip to the same mixer. Reserve
the maximum swept radius continuously during transitions. Navigation still owns
path/root motion, obstacle occupancy and actor separation. Visibility/modal pause
still owns whether an update happens. No extra timer or poll is created.

On actor removal call `session.dispose()` first, then the actor owner's usual
`mixer.stopAllAction(); mixer.uncacheRoot(root)` and clone/skeleton resource cleanup.
Session disposal is idempotent, removes its finished listener and only its own
action/clip, removes contact correction, and restores native idle weight. It does
not dispose shared template geometry, materials or textures.

## Reproduction and verification

Run from this checkout with the existing local Python dependencies and decoder:

```powershell
$env:PYTHONPATH='work/python'
python tools/export_owned_cantina_poses.py
$env:RAYON_NUM_THREADS='1'
node --test tests/cantina-owned-motion*.test.js
```

`--audit-only` records evidence and exact models without invoking an animation
decoder. Export writes only `assets/cantina/owned-poses-v2` and ignored
`work/owned-poses-v2`. No deployment or production build is performed.

Seven focused tests pass: source/model/Avatar/output hashes; exact native hand/
holster transforms and loop closure; dense 60 Hz actual skinned floor/clearance/
weapon-head checks across 18 clips; ownership/contact fallbacks; malformed and
wrong-rig rejection; repeated one-shot/cancellation cleanup; isolated built-browser
playback and cleanup. The browser test builds ONLY the new fixture and catalogue
into `work/owned-poses-v2/browser-build`, then opens installed Chrome headless with
SwiftShader and one renderer process. Set `OWNED_POSE_BROWSER_CHANNEL=msedge` to use
installed Edge. No browser installation is required on this machine.

Browser source is exclusively the new fixture and sidecar module plus Three.js;
it imports no production Cantina entrypoint. All non-local requests, `/api/`
requests and non-GET requests are blocked. Six synthetic confirmed ownership
records are fixture data, not claims about an account's current live roster.
Actual GLTFLoader skinning is checked through entry and exit blends at 120 Hz;
maximum sole error in the local run was below 0.000000002 world units. All 18
bindings rendered, roots stayed unchanged, cleanup left zero mixer actions/
bindings and zero tracked GPU geometries/textures. No RPC, mutation or page error
occurred. This is deterministic software-rendered evidence, not a GPU performance
benchmark or proof of full-body collision IK.

A second serial export reproduced all 31 asset files byte-for-byte, including
the evidence manifest and all models, native idles and adapted motions.

Local-only evidence (excluded from the intended commit):
`output/owned-poses-v2/browser-report.json`, `walk.png`, `lookleft.png`,
`shoulder.png`. Full machine-readable source and output fingerprints are committed
in `assets/cantina/owned-poses-v2/manifest.json`. Production behavior remains as at
the base commit until the primary owner integrates this contract.
