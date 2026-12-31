# Accounts dashboard

The layout adapter borrows existing controls and preserves their listeners and renderer-owned hidden flags. Account polling, confirmed balances, portraits, account names and aliases, gain notices, selection, Inspect and operation-log rendering retain their existing owners. Changing the layout makes no helper requests or game operations.

## Integration

```js
import {mountAccountsDashboard} from './accounts-dashboard.js';
import './accounts-dashboard.css';
const dashboard = mountAccountsDashboard({dialog: document.querySelector('#accountdialog')});
```

Import the stylesheet after `roster.css` and `multi-account.css`. Mount is idempotent and can precede the first account response. The MutationObserver adopts controls and cards added by later confirmed account updates. `refresh()` supports explicit owner coordination. `destroy()` restores borrowed controls, original attributes and column styling, removes layout controls and disconnects listeners/observers.

## Summary layout

Open **Layout settings** beside the saved-account summary heading. Settings are saved on this browser under `swgoh:accounts-summary-layout:v1`; missing, malformed or unavailable local storage uses the defaults below.

| Setting | Choices | Default |
| --- | --- | --- |
| Layout | Grid, List | Grid |
| Columns | Auto, 2-6 | Auto |
| Density | Compact, Comfortable | Compact |
| Balances | Key balances, All balances | Key balances |
| Log position | Bottom, Side on wide screens | Bottom |

Auto uses the available account-pane width, up to six readable columns. A requested column count is a maximum: the grid reduces it when the pane is narrower. Compact cards require at least 260px per column, comfortable cards 340px; very narrow screens use one column. List mode uses one account per row and stacks its sections on narrow screens. The columns selector is disabled while List is active, retaining the chosen grid preference.

Cards and their resource bodies have natural height and do not scroll internally. The account pane provides one summary scroll surface. No account count is hard-coded; newly linked accounts use the same settings when the native renderer adds them.

Key balances shows credits, crystals, ship building materials and every available energy balance. All balances also shows the remaining currencies in the same card, expanding its height rather than adding a nested scrollbar. Native account status and warnings can wrap fully. Player names remain next to their aliases in the summary, genuine portraits remain unchanged, and Inspect opens the full account.

The log defaults to the bottom in the all-account summary, preserving the full width for accounts. Side places it on the right only at desktop widths of at least 1500px and heights of at least 850px; smaller windows retain the footer. The existing log Collapse button, filters, cancellation and clear controls keep their native behavior. The log's own scroll surface is independent of the account summary.

Drag the divider above Live output to change the bottom log's height. Focus the divider and use Up/Down for 24px steps, Home/End for its current limits, or double-click for Auto. Layout settings also provides a Bottom log height slider, pixel input and Auto height reset. The chosen pixel height is saved separately under `swgoh:accounts-summary-log-height:v1`, preserving the five summary preferences. Collapse keeps its compact 42px state; Expand restores the chosen expanded height.

The pixel input retains its focused draft through account polling and timer updates. Blur or Enter commits the value against the current window bounds; an empty committed value restores Auto.

The log fits within the current window and reserves 180px for the account pane on desktop, or 140px on mobile when space allows. A smaller window clamps the displayed height without overwriting the saved preference, so returning to a larger window restores it. Bottom logs resize in Overview, Tasks and Connection; a wide side log continues to use its full pane height. The dashboard divider owns only dashboard geometry; the original standalone log handle and its saved-height key remain unchanged.

## Other views and ownership

Overview, Tasks & details and Connection remain explicit views. Task shortcuts still invoke native navigation, and a selected task fills its own bounded workspace. Connection retains the existing sign-in/helper settings. The adapter does not toggle game settings or submit actions. Infinite Dimensions branding remains in the existing headers.

`renderAltBalances` owns one `.altbalancecardfooter` and one reset timer per card. The dashboard never retains or moves timer nodes, resource rows or account action buttons. Repeated resource updates therefore preserve the renderer's footer lifecycle and the existing account selection handlers.

An active selected-account task is displayed only on its bound account, including when another account remains in the foreground. Its current text and stage come from that account's job row; global progress is never used as another account's task progress. A live selected-account row takes precedence over a stale group-run row for the same account.

## Validation

The synthetic summary-layout browser regression exercises the real account renderer with 20-40 dynamically added accounts and mocked helper GET responses. It covers saved settings, Grid/List changes, readable responsive column limits, key/all balances, no per-card scrolling, Inspect and account selection. Mutation requests are blocked before networking. Screenshots and temporary browser artifacts belong outside the source checkout.

Run `node --test tests/accounts-summary-layout.browser.test.js tests/accounts-dashboard.browser.test.js`. Targeted validation passed three tests with one explicit private-cache skip. Edge/Playwright checked 980x620, 1280x720, 1920x1080, 760x700 and 390x844; the synthetic fixture needs no saved account sessions. It also verifies that early mount, destroy and remount retain the identical Link, Refresh, Refresh all and Close nodes and their existing handlers.

`tests/accounts-dashboard.browser.test.js` also retains the older private-cache workflow checks for native task navigation, gain notices and repeated timer/footer updates. That fixture requires its private local status cache and explicitly skips when it is absent. Its historical fixed seven-card geometry is not a product requirement; larger summaries scroll in the main account pane.
