# Log presentation API

`presentOperationLogRow(row, accountName)` from `operation-log-presentation.js`
returns **`{message, tone}`** without mutating the row or touching the DOM,
storage, timers, account state or network. `accountName` is the exact identity
already rendered in the account column; it defaults to `row.accountName`.

Parent integration (not mounted by this change):

```js
const presentation=presentOperationLogRow(row, name);
line.className=`operationline ${presentation.tone}`;
message.textContent=readableMessage(presentation.message);
```

`tone` is a **space-separated CSS class list**, using the existing `info`,
`success`, `warning`, `error` and `debug` levels. Known spending adds
`is-deduction` and replaces `success` with `info`. Warning/error remain, e.g.
`warning is-deduction`. The parent owns importing the CSS for
`.operationline.is-deduction`; neither `operation-log.js` nor CSS is changed here.

Only a literal leading `[same account] ` is removed. Repeated identical leading
prefixes are removed; other-account prefixes, embedded names, case differences,
quest titles and bracketed prose elsewhere stay intact. No HTML is produced.

Spending evidence is limited to explicit `direction: 'spent'` on the row or
`rewardItems`, standalone expense clauses, the confirmed balance-decrease
message and recognized native receipt templates. Structured items match their
resource name and quantity when provided; numbers are never extracted from
arbitrary structured `credits`, `cost`, `expectedCredits` or budget fields.
Only positive safe integer resource amounts are formatted as `−149,105`.
Balances, previews, quotes, counters, arrows, fractions, positive gains and
refill energy stay intact. Explicit unverified training/no-saved-progress
outcomes remain warnings; no successful quest advancement is inferred.

Inspected source:

- `helper/upgrades.py`: `{name} {kind}: verified/unverified · {max(0,debit)} credits`.
  This is an observed debit after the native action/account snapshot, with
  warning status when verification fails. Training costs use this exact form.
- `helper/account_updates.py`: confirmed balance decreases carry absolute
  quantities with `direction: 'spent'` in `rewardItems`.
- `helper/energy_refills.py`: energy gain and crystal cost share a receipt;
  only the crystal cost is signed.
- `helper/questmodlevels.py` / `helper/questskills.py`: recognized enhancement
  and skill-rank receipts include credit costs alongside unchanged XP/rank data.

`createRewardChip()` keeps its existing API and `.operationreward.spent` class
(already styled in `roster.css`). A spent chip shows `−149,105`; a gained chip
keeps its icon and `× 149,105`. Tooltip/ARIA wording still describes spending
and balances. Quantities and grouping/claim deduplication are unchanged.

Focused checks:

```text
node --test tests/operation-log-presentation.test.js tests/reward-chip.test.js tests/operation-log-rewards.test.js tests/operation-log-accounts.test.js tests/portrait-reward-gains.test.js
```
