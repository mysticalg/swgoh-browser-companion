# Cantina navigation and contextual planner

This change owns only `cantina-navigation.js`, `cantina-wander.js`, the focused test and this document. Scene integration, native clip extraction, floor geometry and publication remain with the primary owner. The files add no timers, account requests, model loads or Three.js render passes.

## Evidence boundary

The existing room is transformed by its native instance matrices, centered, and scaled by 0.72. Existing `cantina-layout.js` standing points and furniture-name selection are browser-authored placement aids. They are **not** a recovered native navmesh.

The primary owner inspected the lowest active `cantina_floor_mesh`: 81 vertices / 140 triangles, approximately world Y 1.06165. The similarly named upper floor is around Y 9.833 and must not be admitted. See the primary-owned `work/cantina-floor-evidence.json`. The full lowest-floor AABB is much larger than the public room. Do not use that whole box as a navigation area.

The intended integration intersects a conservative browser-authored public-area rectangle (x -19..12, z -14..6.5) with the actual lowest native floor triangles. Existing world-space wall, bar, table, prop and native-patron AABBs remain obstacles. Both the area restriction and this routing/interaction state machine are reconstructed browser behavior; native locomotion clips come from the separate extraction pass.

## Navigation API

```js
const nav = createCantinaNavigation({
  floorRegions: [{minX:-19,maxX:12,minZ:-14,maxZ:6.5}],
  obstacles: cantinaObstacles,
  floorContains(point, clearance) { /* test native lowest-floor coverage */ },
  cellSize: .65, padding: .08, maxNodes: 4096
});
nav.isWalkable(point, radius);
nav.isSegmentClear(a, b, radius, extraObstacles);
nav.findPath(a, b, {radius, extraObstacles}); // array, or null
nav.safeTargets(CANTINA_SPOTS, radius);
```

`floorRegions` is mandatory evidence. No region means no movement. Regions are eroded by the actor clearance; their union must cover every segment continuously. The optional `floorContains` callback samples the segment at intervals no larger than 0.2 world units; it should test the actor footprint against the actual floor triangles as well as the point. Native floor coverage is an additional restriction, never a substitute for the public-area boundary. Obstacles inflate by actor radius plus padding. Analytic segment/slab checks prevent crossing even a thin AABB or clipping a corner.

Routes use a bounded deterministic eight-neighbor grid search, then clearance-preserving line-of-sight smoothing. Up to four radius grids/edge caches are retained. A room exceeding the node bound fails to stationary idle rather than allocating an unbounded grid. Dynamic actor boxes participate in route planning. Movement additionally checks swept actor circles every update so actors cannot tunnel through each other between samples.

## Wander API and animation integration

```js
const wander = createCantinaWander({
  navigation: nav, targets: verifiedClearTargets, seed: 17,
  maxMoving: 3,
  onTransition(state, {from,to,phase,duration}) { /* native mixer crossfade */ }
});
wander.setActors([{
  id: unitInstanceId, accountId: allyCode, modelKey,
  confirmedRoster: true,
  x: stand.position.x, z: stand.position.z, yaw: stand.rotation.y,
  radius: conservativeAnimatedFootprint, speed: recoveredOrDeclaredSpeed,
  idleClip: actualNativeIdleName,
  walkClip: {name:actualNativeWalkName,verified:true},
  contexts: []
}]);
wander.update(deltaSeconds, {active: visibleCantina});
for (const state of wander.getStates()) {
  // apply x/z/yaw to the matching stand; update its fixed matrix afterwards
}
```

Account/unit identities are separate, and only `confirmedRoster:true` inputs are admitted. The caller must establish this from the actual account's verified roster. Portrait/model availability is not roster ownership proof. Missing or unverified walk descriptors leave the actor planted. No route, invalid start, blocked route, unavailable floor or missing destination also falls back to idle; the planner never teleports an actor to repair it.

Phases are `idle`, `turn`, `walk`, `context`. Turning uses the idle clip before translation starts, so a character does not move backward while rotating toward a route. The glTF forward direction is -Z, matching existing `avatarFootprint` placement yaw. The default 0.7 world units/second, 2.5 radians/second turns, 3–8 second pauses and 0.25 second crossfade are declared browser tuning values, not recovered native timing. Prefer verified native speed/timing when available. Root motion must not also translate the stand, or locomotion would apply twice. Only one new route is planned per update. Delta is capped at 0.1 seconds; hidden or inactive updates do not advance time.

The same account/unit/model retains its position through ordinary status refreshes. A model or account change creates a fresh state; removed actors disappear from the controller. Losing a walk descriptor cancels movement. Disposal clears all states and makes later updates inert. Existing native idle/fidget samplers must not simultaneously write the same joints while a separate walking/context mixer is active.

## Contextual poses and pairs

An authored target may include `{contextKey, pose:'standing', verifiedAnchor:true, lookX,lookZ}`. A compatible actor context must contain `{key, pose:'standing', verified:true, clip:actualNativeClipName, duration}`. Only an exact matching context is selected. No animation name is guessed. Seated clips are deliberately refused by this standing-actor controller: seating requires the native chair/contact transform and a separately validated seated rig placement.

Compatible standing contexts may also carry a shared logical `pairKey`. Two idle, nonoverlapping actors within three world units and a clear line between them can face each other and use their supplied clips for a synchronized window bounded by both native clip lengths and six seconds. The facing/window coordination is browser-authored, not native interaction AI parity. A cooldown prevents immediate repeated pairing. Missing clips, a missing partner, incompatible poses or blocked geometry leave ordinary native idle. Conservative footprints must include props, weapons and the selected clip's reach; this planner does not perform animated limb-level collision detection.

## Validation

`node --test tests/cantina-navigation.test.js` passes eight focused tests: obstacle-cleared routes, disconnected floor, narrow passages/corners, native-floor callback holes, deterministic route choices, per-step collision avoidance, missing-walk fallback, visibility freezing, bounded deltas, account switching, verified pair selection/timing, shortest-angle turns and swept tunneling checks. The 50-second two-actor simulation stays on valid floor with no overlap. Final native-scene/offscreen/browser validation is the primary owner's integration responsibility.
