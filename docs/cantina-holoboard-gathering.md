# Cantina holoboard gathering coordinator

`cantina-holoboard-gathering.js` is an isolated geometry planner and deterministic
command coordinator. It selects no account character, loads no asset, modifies no
scene object, and creates no timer, DOM work, polling or game request. The primary
owner wires its commands into the existing navigation/motion engine and keeps
status/reward anchors on the existing representative objects.

## Exact board geometry

The board is the unique pair `holotable_base_low_mesh` and
`holotable_surface_low_mesh` in `assets/cantina/cantina.glb`, extracted from native
`env_home_screen_cantina_01_pre`. This GLB's SHA-256 is
`9cc5d81e374259c91515401bceb1407b7a2fb34bb5febea4d5206ba9e559f422`.
The test reads its actual positions, indices and native node matrices, then
reproduces main's 0.72 scale and conservative `Box3.setFromObject` centering.
The resulting board is approximately:

* surface center: `x=-5.77219988`, `y=2.78147932`, `z=-4.39878964`;
* conservative base bounds: `x=[-9.63914740,-1.90525240]`,
  `z=[-7.54636982,-1.25120914]`;
* the actual lowest floor is around `y=1.06165`; main's avatar placement adds its
  existing 0.04 floor offset independently of this coordinator.

Do not hard-code those coordinates for layout. Call
`deriveCantinaHoloboard(meshObservations)` **after the actual room world transform
and before batch rendering discards individual mesh names**. Observations are
`{name, bounds}` with a Three-style Box3 (`min/max`) or plain
`{minX,maxX,minY,maxY,minZ,maxZ}`. It requires exactly one matching base and surface,
consistent centers, an in-base surface and finite bounds. Missing, mismatched or
ambiguous evidence returns `null`; a tournament/mod/other table or room origin is
never selected as a fallback.

## API

```js
import {
  deriveCantinaHoloboard,
  planHoloboardGathering,
  createHoloboardGathering,
} from './cantina-holoboard-gathering.js';

const board = deriveCantinaHoloboard(cachedNativeMeshBounds);
const gathering = createHoloboardGathering({board, navigation, maxMoving: 2});

// Existing frame/status stream only. Actor positions/phases are the actual
// navigation observations; account status comes from the existing runner feed.
const commands = gathering.update(deltaSeconds, {
  actors: accountRepresentativeDescriptors,
  runs: {'111222333': 'running', '444555666': 'attention'},
  otherActors: currentOwnedExtraStates,
  reservations: cachedStationaryBodyBounds,
  active: visibleAndUnpaused,
});
const accepted = cantinaWander.applyCommands(commands); // primary-owner integration
for (const command of Object.values(commands)) if (command.command === 'route') {
  gathering.acknowledgeRoute(command.actorKey, accepted[command.actorKey] === true);
}
```

Actor descriptors are existing account representatives: `{accountId,id,modelKey,
role:'account',x,z,yaw,radius,idleClip,walkClip,contexts}` and either confirmed
roster ownership (`confirmedRoster:true`) or independently verified cosmetic
appearance (`verifiedAppearance:true`). `walkClip` must be `{name,verified:true}`.
At most one stable representative per account and 12 total are admitted. Owned
extras are not promoted to account anchors. Unsupported/missing models retain
their current identity and position with a precise stationary reason.

`runs` accepts an object or Map of account IDs to `running`, `attention`, `paused`,
`needs-attention`, `completed`, or `idle`. Explicit objects with `running`,
`paused`/`needsAttention`, or completed `ok`/`error` flags are also supported. The
owner must adapt its per-account feed accurately; one global task is not copied
to every account. Idle/unknown status does not start gathering.

`planHoloboardGathering({board,navigation,actors,reservations,previous})` can be
used separately. Its account-keyed `slots` contain exact `actorKey`, `modelKey`,
`anchorKey`, target, path, full radius, reserved body bounds, inward yaw and look
target. A previous valid slot for the same actor/model is preferred. Each loose
ring radius surrounds the actual base's circumscribed footprint plus the actor's
complete swept body/weapon radius and 0.55 clearance. Three nearby rings and 72
deterministic angles per ring offer safe local alternatives. Up to three actual
path searches per actor are admitted; unavailable paths return a stationary
reason rather than moving through a prop or off the floor. All candidate points
are checked with the supplied navigation, stationary reservations, other bodies
and earlier reserved destinations. The owner supplies its actual native floor
triangle guard and furniture obstacles, including stationary representatives.

## Commands and lifecycle

`update` returns an object keyed by account ID. Every entry retains the exact
`actorKey` (`accountId:id`) and `anchorKey`; it never recreates or moves the actor.
The primary command consumer validates those identities before applying:

* `route`: consume the supplied path/target once through the existing turn/walk
  engine; retain segment/swept-actor checks and the verified contact runtime;
* `hold`: suppress free wandering/pair planning while queued, gathered, blocked,
  missing a supported clip, or needing attention; keep native idle/contact updates;
* `stop`: end an existing route safely without teleporting; used when entering
  gathering from free wandering, needing attention, losing verified walk support,
  or returning excess capacity to the global two-mover limit;
* `fidget`: play only the supplied verified, contact-free standing clip for its
  bounded native duration, then return to idle;
* `release`: remove external control once when running/attention changes to idle
  or completed, or its representative disappears. Resume normal wandering from
  the current physical position. Subsequent idle/completed updates emit no release;
* `null`: an already-consumed route is approaching, awaiting its observation, or
  visible scheduling is paused; do not reset/replay its path.

Apply stop/hold/release decisions before new route decisions. The consumer should
mark controlled actors so normal random navigation and paired-context selection
cannot compete with this plan. Arrival is observed within 0.3 units of the actual
target; the coordinator never treats a requested destination as a new position.
Movement observations must be fed back with actual `phase`, `x`, and `z`.

The consumer must immediately call `acknowledgeRoute(actorKey, accepted)` for
each route command. A rejected command clears its pending in-flight reservation;
the coordinator retries only after occupancy changes or a one-second scheduling
cooldown (whichever permits the next bounded attempt). It does not remain stuck
waiting for a route the engine refused. Accepted routes still require actual
motion observations. If no motion is observed within three active scheduling
seconds, that pending route is also cleared and receives a bounded retry delay.
These are frame-driven navigation decisions, with no timers or game requests.

Starts are deterministic by account, staggered by 0.75 seconds, with at most one
new route per update and two total movers. `otherActors` must include currently
moving extras; if an extra starts while two representatives approach, an excess
representative receives `stop`. The existing engine remains responsible for
preventing independent free planners from consuming the same capacity and for
physical collision checks throughout a route. The coordinator does not bypass
those checks. A blocked route is not repeatedly searched until observed obstacle
locations change. It uses no wall clock or scheduled retry.

The owner's frame delta advances the clock, capped at 0.1 seconds. `active:false`
freezes scheduling; it does not catch up elapsed hidden/modal time on resume.
`getPlan()` exposes the current read-only plan. `invalidate()` requests replanning
after a stopped layout/navigation configuration change. `dispose()` drops all
reservations and makes future updates empty. Account/model/clip changes replan
without broadcasting a previous account's target, label or reward anchor.

Gathered representatives face the measured surface. `holoboardLookTarget`
optionally returns a geometric target and clamped yaw/pitch offsets (at most
0.35/0.2 radians) when an actual world-space head position and body yaw are supplied.
These are local presentation angles, **not verified native face/eye animation**.
The owner must apply them only in a known compatible bone basis and avoid fighting
native fidget tracks; body yaw and native idle are the safe fallback. No seated,
drinking, facial, gesture-pair or source controller parity is invented.

## Validation

```powershell
node --test tests/cantina-holoboard-gathering.test.js
```

Ten deterministic tests pass. They cover the actual GLB fingerprint/board
transform, seven account clearances from 0.67 to 1.86 units, separated deterministic
ring reservations, routes checked against real floor triangles/native furniture,
stationary bodies and unsupported rigs, staggered two-mover scheduling including
an extra starting mid-route, attention-to-idle/completed release, account switching,
hidden clock pause, explicit route refusal/acceptance and missing-motion timeout,
missing-board fallback, exact surface facing and only supplied
verified standing fidgets. Actual-room tests permit safe stationary fallback when
a complete scene route cannot be established; fixture reservations do not prove
all seven live account models have native walking bindings.

Only this new module, its new test and this document are changed. Main, existing
navigation/wander, backend, model assets and git index remain primary-owned.
The primary owner retains actual cached-account scene/browser validation.
