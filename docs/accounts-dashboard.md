# Compact Accounts dashboard

New-file layout adapter for the current companion. It borrows existing nodes, preserves their listeners and renderer-owned `hidden` flags, and performs no requests or game operations. Account polling, sequential gain notices, authoritative quantities and operation-log rendering stay with their existing owners.

## Owner integration

In the primary-owned entry module, after the existing account imports:

```js
import {mountAccountsDashboard} from './accounts-dashboard.js';
import './accounts-dashboard.css'; // after roster.css and multi-account.css
const accountsDashboard = mountAccountsDashboard({
  dialog: document.querySelector('#accountdialog'),
});
```

Call once after the document exists. It supports mounting before or after the first confirmed status: a local MutationObserver adopts late-created view controls/log nodes and tags newly rendered panels. It does not poll or emit account actions. It waits for `simplifyCompanion` to finish its settings wrapper before borrowing Refresh account. Mount is idempotent; `destroy()` restores moved controls to comment-marked original positions and removes adapter attributes/buttons. `refresh()` is also available for explicit owner coordination.

## Layout and behavior

- The modal uses the viewport, with shared account scope/Refresh, explicit **Overview**, **Tasks & details**, and **Connection** navigation, and compact Smart complete/Quests navigation shortcuts.
- Overview keeps the seven account cards in four desktop columns and two rows. Headers use their own width; no Inspect column is reserved beneath them. The money and energy rows retain **three resource columns**, full values, thousands separators supplied by the renderer, and wrap rather than truncate.
- Main credits/crystals/ship materials plus energy remain in the overview. All currencies and daily-reset details stay expanded inside each card's bounded scroll area; no resource dropdown is required.
- Tasks retain the native shortcut handlers, source hidden/scoped state, filters, forms, settings and action buttons. One selected task fills a bounded internal workspace; the native tabs are still mounted. Long quest/roster/inventory lists scroll there. Changing dashboard views does not toggle a game option or run an action.
- Connection keeps the existing connection/helper settings and detailed group-run report in a separate, explicit internal panel.
- The existing log is in a bounded footer with its filters, cancellation, clear and collapse controls. The old fixed log resize grip is suppressed inside this dashboard; the footer has responsive bounds and Collapse remains supported.
- At narrower widths the account area scrolls internally. Mobile deliberately shows a subset of cards at once; it does not claim to fit seven readable cards simultaneously.

## Ownership

Only `accounts-dashboard.js`, `accounts-dashboard.css`, `tests/accounts-dashboard.browser.test.js` and this document are intended source changes. Primary integration is a small import/mount patch owned by the primary worker. No main, roster, helper, existing CSS, manifest, remote checkout or publication paths are edited here.

## QA

The flow under test is: cached seven-account Overview → native Quests/Smart complete tabs → Connection → Inspect account → All alts; full numeric resource values and the same native control nodes/listeners survive each transition. The browser fixture runs the real current `account-roster.js`, `simplifyCompanion`, task renderers and log renderer. Every helper GET is mocked from private local cached status; non-GET requests are blocked before networking.

Run `node --test tests/accounts-dashboard.browser.test.js`. Browser plugin is not available; validation uses installed Playwright with Edge. Private screenshot/geometry output is written to `work/dashboard-qa/` and is not part of the source handoff. The browser test requires `work/post-load-cached-status.json`; skip or supply a suitable local cache on a new checkout. Final results are recorded in the owner handoff after the run.

### Verified layout decisions

The header uses a single desktop line for title/status, retaining the full status in its live region. Setup actions stay in Connection; refresh, account scope, privacy and the main navigation remain together. At 980×620 and 1280×720, the account grid uses four columns/two rows with a bounded footer log. At 1920×1080, the account grid uses two columns/four rows with a full-height live-output panel on the right, using the extra width for useful log history. Mobile uses one internally scrolling card column with three resource columns per card.

All resource rows remain expanded; shorter laptop cards scroll their own contents without moving the desktop dashboard. Task state uses one compact summary line plus its existing full native tooltip. Main balances remain 12px; narrow energy/cap values use 11px so confirmed current/maximum numbers fit their three columns. Portrait notices use the existing queue and icons/amounts; their short float is kept inside the portrait header bounds to avoid clipping by the dashboard's internal scrolling surface, with a static readable reduced-motion state.

### Verification evidence

`node --test tests/accounts-dashboard.browser.test.js` runs two tests: shortcut target mapping and a real-renderer cached browser fixture. It builds only ignored `work/dashboard-build`, not the primary `dist`; the tested command bounds build threads with `RAYON_NUM_THREADS=2`. The fixture checks 980×620, 1280×720, 1920×1080 and 390×844, document/dialog overflow, all seven desktop card bounds, readable complete numeric balances, three resource columns, native task navigation, account Inspect/scope switching, expanded resources, busy accounts in distinct phases, reversible mount and preserved control handlers. No non-GET requests reach the network. The private cache is optional on another checkout: the browser test skips explicitly if it is absent.

Before/after inspection used the existing screen as the visual reference; this task introduces no new raster artwork. Checked hierarchy, spacing, typography, native icon use, full quantities, task-control preservation, log allocation and responsive behavior. The only new visible navigation copy is Overview / Tasks & details / Connection and the local always-expanded currency presentation. Existing native task labels and action text remain source-owned.


Final isolated QA: 2 tests passed, zero page/console errors, zero non-GET requests. The 980×620 baseline had 2,164px dialog scroll height /568px client height; after mount the dialog and document have no outer overflow at all four checked sizes. Two confirmed synthetic shard receipts, scoped to first and last cached accounts, displayed actual native icons with +5 within the correct portrait/card bounds. The QA browser and fixture server were closed after validation; the primary companion was not changed or stopped. Primary still owns the final import/mount and served-app integration check.


The primary integration keeps the daily-reset countdown in each card footer while currencies remain expanded in its bounded scroll area. Removed card timer nodes are pruned so repeated confirmed balance renders do not retain old timer elements. Galactic power stays directly below the account name. Single-account task status is projected only onto its owning account; attention details can wrap fully inside the local card scroll area.

Reset lifecycle correction: `renderAltBalances` owns exactly one `.altbalancecardfooter` per card and replaces its reset node on a changed sample. It also prunes legacy duplicates before the render-key guard. The dashboard never moves, retains or restores timer nodes. Resource bodies remain renderer-owned and keep their available flex height across repeated updates and mount/unmount cycles.

Regression coverage now drives48 changing seven-account status samples, with48x7 resource/footer checks, seeds connected legacy reset duplicates, and destroys/remounts/reopens the dashboard every8samples. Exactlyone timer and footer,3 main resource values, one currency grid and nonzero body height survive every sample. Geometry includes1500x920 in addition to980x620,1280x720,1920x1080 and390x844. Test input is cached/mocked; no game request or job control is performed.
