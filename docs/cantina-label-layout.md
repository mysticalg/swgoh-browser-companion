# Pure Cantina caption layout

`layoutCantinaLabels` in `cantina-label-layout.js` places captions using cached
viewport measurements only. It does not read the DOM, move actors, run a timer,
retain global state or request data.

```js
import {layoutCantinaLabels} from './cantina-label-layout.js';

const placements = layoutCantinaLabels(visibleAccountRepresentatives.map(item => ({
  id: item.actorId,                 // stable actor ID
  accountId: item.accountId,        // stable account key
  x: item.projectedHeadX,           // actual viewport pixels, never moved
  y: item.projectedHeadY,
  width: item.cachedLabelWidth,     // complete rendered border box
  height: item.cachedLabelHeight,
})), {
  width: viewportWidth,
  height: viewportHeight,
  reserved: cachedControlRects,     // resource HUD, menus, overall run bar, etc.
  previous: previousPlacements,
});

for (const item of visibleAccountRepresentatives) {
  const placement = placements[item.actorId];
  item.label.hidden = !placement || placement.hidden;
  if (!placement || placement.hidden) continue;
  // Existing transform: translate(-50%, -100%); x/y are bottom-center.
  item.label.style.left = `${placement.x}px`;
  item.label.style.top = `${placement.y}px`;
  // Optional non-interactive thin leader:
  // from placement.lineStart to placement.anchor (actual projected head).
}
previousPlacements = placements;
```

Inputs are `{id, accountId?, x, y, width, height, previousOffset?}`. Caption IDs
are strings (finite numeric IDs are stringified). The owner should pass only its
stable account representatives, already filtered for projection depth, occlusion
and visibility. The helper additionally rejects nonfinite/outside-viewport anchors
and honors `offscreen: true` or `visible: false`; it does not clamp an offscreen
actor into an invented onscreen caption.

The returned null-prototype object is keyed by ID. Visible placements contain:

* `x`, `y`: label bottom-center in viewport pixels;
* `anchor: {x, y}`: the exact unchanged input head anchor;
* `box: {left, top, right, bottom, width, height}`;
* `lineStart: {x, y}`: nearest point on the caption boundary to the actual head;
* `offset: {x, y}`: caption position minus head anchor;
* `id`, normalized `accountId`, `hidden: false`, `searchAttempts`.

Draw a leader from `lineStart` to `anchor`; do not use the shifted label position
as an actor position. Leader lines should have no pointer events and remain below
caption content. The helper avoids caption rectangles, control rectangles, and
the small actual head anchors; it does not route leader lines around controls.
The owner may omit negligible lines. Hidden results contain `hidden: true` and a
reason, with no invented `x/y`. Finite original anchors are retained except for
ambiguous duplicate IDs.

`reserved` accepts DOMRect-style `{left, top, right, bottom}` or
`{x, y, width, height}` in the same viewport coordinates. Invalid/off-viewport
rectangles are ignored. Captions keep eight pixels inside the viewport and six
pixels from other captions, reserved rectangles and head markers. Cache complete
label/control bounds with the primary owner's resize/content observation rather
than calling layout measurements in the animation frame. The helper uses the
supplied dimensions unchanged; it does not shrink fonts or truncate text.

Identity order is deterministic, independent of input array order. At most one
caption per account is considered; `accountId`, `accountKey`, `allyCode` or an
account object's `allyCode`/`id` supplies the account key, with label ID as fallback.
If duplicates are passed, `representative: true` or `role: 'account'` wins, then
stable account/actor ID ordering. An explicit representative hidden/offscreen is
not silently replaced by another actor for that account. Duplicate actor IDs are
ambiguous and hidden without claiming either actor's anchor.

The bounded search prefers the normal position above the head and short offsets.
It explores exact blocking rectangle edges through at most 192 candidates, then
at most 35 positions on a local lattice for a dense cluster. There are no recursive
searches or retries. At most 12 account captions are considered; later captions
return `layout-capacity`. The `searchAttempts` diagnostic is at most 227 per
caption. This is a bounded greedy layout, not a proof of globally optimal packing.

`previous` may be this function's prior output or a `Map` keyed by actor ID.
Valid previous offsets are reused and follow the moving head. A strong preference
for nearby prior offsets repairs small conflicts without unnecessary repacking.
Per-label `previousOffset: {x, y}` is also accepted. Previous state for another
account is ignored. The caller owns retention and should discard stale actor IDs
on scope changes. No internal state can leak one account's caption to another.

When a viewport is too narrow or too fully reserved, captions return
`insufficient-space` or `label-too-large`, rather than overlapping/clipping or
shrinking to unreadable text. Mobile need not show all seven captions at once;
the primary UI retains its existing explicit account selection/Inspect controls.
Malformed anchors, sizes and viewport dimensions return explicit hidden reasons.

Seven deterministic tests pass:

```powershell
node --test tests/cantina-label-layout.test.js
```

They cover seven clustered 170×66 captions at 980×620, 1280×720 and 1920×1080;
top/right/bottom-left control avoidance; exact leader/head identity; small motion
and previous-offset stability; account isolation/duplicate IDs; offscreen and
malformed values; narrow/full-viewport fallback; and a bounded 12-actor cluster.
All visible test captions remain fully inside the viewport without caption or
reserved-control overlap. These are pure geometry checks; the primary owner
retains the final served-scene screenshot/measurement validation with cached
actual account labels. No main scene, CSS, UI/feed, asset or git-index file is
changed by this module.
