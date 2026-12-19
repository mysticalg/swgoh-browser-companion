# Isolated Cantina resource HUD

Ownership: only `cantina-resource-hud.js`, `cantina-resource-hud.css`, `cantina-menu-layout.css`, `tests/cantina-resource-hud.test.js`, and this document. No existing scene, menu, audio, statistics, account or helper file was edited. No build or deployment was performed by this worker.

## Confirmed feed and aggregation

The actual existing `swgoh:alt-roster` event contains identity, level, GP and portrait/model selection only. It does **not** contain resources or account-view scope, so this HUD cannot safely derive balances from that event. The existing `account-roster.js show(raw)` already has the necessary confirmed status plus `all`, `viewCode`, and scoped `data.profile`.

`cantinaResourceModel(raw, {all, accountCode, selectedProfile})` consumes that data directly. All-alt mode uses the distinct valid saved ally codes and ignores the dropdown. Single mode uses the specified inspected account only. Resource candidates come from `raw.profile`, `raw.accountBalances.accounts`, `raw.multiRun.accounts` and the optional inspected `selectedProfile`. A candidate must have a valid ally code, no error, and a source timestamp or revision. For each account and resource field, the freshest available confirmed array wins. Missing entries are unknown, not inferred zeroes. Quantities/caps must be nonnegative safe integer numbers; current energy may exceed its cap.

Known amounts sum across accounts. A partial sum is shown with `known/expected` coverage. Combined maxima appear only when every expected account has both a verified amount and maximum. Mixed/missing energy caps show `cap ?` when amount coverage is complete and an explanation in the tooltip. Currency caps are never invented. Sim tickets use native currency type 15; they are not mislabeled as another energy pool. Resources use existing asset IDs via the injected `gameIcon` helper.

## Minimal owner integration

Import the JS and CSS in the Cantina-owned integration, then mount once:

```js
import {mountCantinaResourceHud} from './cantina-resource-hud.js';
import './cantina-resource-hud.css';
import './cantina-menu-layout.css'; // after the existing menu, HUD and audio styles
const resourceHud = mountCantinaResourceHud({host: document.body, iconFactory: gameIcon});
```

In `account-roster.js show(raw)`, after `all` and scoped `data` are computed, emit the existing-feed projection (no extra poll):

```js
window.dispatchEvent(new CustomEvent('swgoh:resource-status', {
  detail: {status: raw, all, accountCode: viewCode, selectedProfile: data.profile}
}));
```

Alternatively call `resourceHud.update(raw, {all, accountCode, selectedProfile})` directly. Use `setVisible(mode === 'menu')` for battle-mode visibility and `destroy()` on teardown. Identical projections do not rebuild DOM. No timers, animation loop, RPC, account switching or backend mutation are included.

The separate `cantina-menu-layout.css` overrides the current markup without moving/rebinding controls: header options become a compact left-side stack, Inspect accounts/Reset view stay at bottom-left, and the visible intro/card/background/instructions disappear. The header changes apply only while `#menu` is visible, so battle-mode header layout remains separate. It hides the existing intro with its status node still present; if the owner removes that intro markup entirely, preserve `#cantina-roster-status` directly under `#menu` and the override will visually hide it. Current scene code writes to that node.

At widths up to 680px, the HUD occupies the top-right/top band, option buttons start at y=142px, and the account action buttons remain bottom-left. The left control stack scrolls in short viewports and the Audio panel becomes in-flow, preventing the popover from escaping or forcing horizontal scrolling. The HUD defaults to fixed top-right position; override `--cantina-hud-top` only if the final owner header differs from the current one. No JS layout timer or animation loop is used.

## Validation

Run `node --test tests/cantina-resource-hud.test.js`. Cases cover aggregate/single scope, stale/fresh caches, missing resources, mixed caps, errored/unconfirmed candidates, zero and over-cap values, malformed fields, and input immutability. Parent integration should run the local browser check with all backend requests mocked/blocked and assert no additional poll loop, correct scope changes and no header overlap at desktop/mobile widths.

Isolated Chromium DOM/CSS check passed at 1366×768 and 390×844: nine resource cells, correct two-account fleet total 129/263, switching to the second account changed crystals to 40, no horizontal overflow, no page errors, zero requests, and destroy removed the HUD. This validates the isolated mount, not final header/menu integration. All nine configured icon IDs resolve to existing local icon assets.

The follow-up layout check uses the current `index.html` header/menu markup plus the existing `style.css` and `ui-audio.css`, with the new overrides imported last. It passed at 1366×768, 1050×768, 750×700, 681×700, 650×700, 390×844, 390×540 and 390×300: HUD within viewport, no header/HUD or header/action-menu rectangle overlap, visible retained action buttons, hidden intro, no card background, no horizontal overflow and no page errors. The final live app still needs the owner's mount/event/import integration check.
