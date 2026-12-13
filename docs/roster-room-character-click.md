# Explicit Roster Room character-click hook

`createRosterRoom({onCharacterClick})` accepts an optional owner callback. It is called synchronously only after a trusted user activation of a rendered model-list button (including normal keyboard Enter/Space activation) or a canvas model pick. Existing focus and selection run first. Programmatic `room.focus`, viewport resize, frame-all, synthetic `.click()`, hidden view events, stale detached list buttons and missing models do not dispatch voice callbacks. The callback does not pick an account, play audio or mutate game/account state.

Payload:

```js
{
 definition,                 // exact native definition
 entry,                      // frozen snapshot; owners are frozen cloned records
 lease,                      // actual existing native provider lease
 root,                       // actual mounted actor wrapper Object3D
 head,                       // Vector3 snapshot using existing verified head anchor
 getHeadWorldPosition,       // () => fresh Vector3, or null when no longer current
 event, originalEvent,       // same original trusted activation event
 source,                     // 'model-list' or 'canvas'
 generation, privacy,
 isCurrent                   // () => boolean
}
```

`entry.owners` retains the existing projection's exact confirmed `{allyCode,instanceId,revision,syncedAt,name}` choices in memory only. A union model is still ONE actor. The parent must resolve ONE currently selected owner against its latest authoritative roster projection and provide its true instance ID; the view does not invent IDs or broadcast a click to every owner. Privacy remains unchanged and adds no account data to DOM or report output. No account/frame payload is placed in `getState` by this hook.

`isCurrent()` requires the same visible view, actor lease/wrapper, scope generation and privacy epoch. A privacy transition or hide invalidates it permanently, even after toggling back or reentry. Source/instance scope changes invalidate it through the existing generation. Ordinary unchanged status polls do not interrupt it. The fresh head getter returns null once stale instead of reading a released object. It follows the existing verified head-anchor transform; it is not a new original animation head-bone claim.

Owner callback errors/rejected promises do not disrupt selection or the render loop. The owner handles its diagnostics and cancellation; the view introduces no timers, audio contexts, polls or new game requests.

## Verification

Actual original source-skin Vader/Yoda browser fixture tests trusted list click, keyboard Enter and canvas pick; union ownership resolves to two fixture instances, then a single exact selected-account instance after scope change. Programmatic focus, resize, synthetic click and stale retained button dispatch nothing. Head/root/lease identity, immutable entry ownership, privacy off/on non-revival, hidden/reentry and destruction are checked. Deliberately rejected owner callbacks do not surface browser errors. Private identity does not appear in DOM or persisted reports. Renderer/provider teardown releases all leases.

Focused checks: character-click browser, existing Return/Escape browser, and photo-footprint tests:4 passed. Evidence `work/roster-room-character-click/report.json`, `work/roster-character-click-checks.log`. No main/controller/provider source, assets, backend, deployment or source animation was changed.
