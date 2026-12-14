# Smart run completion data

```js
import {createSmartRunRewardsTracker} from './smart-run-rewards-state.js';

const tracker = createSmartRunRewardsTracker({storage, now: Date.now});
const summary = tracker.ingest(rawStatus); // summary object or null
```

`ingest` is the entire public API. Feed it existing **raw** `/api/status`
objects, before UI account scoping. Do not construct one tracker per account.
There are no imports, requests, timers, DOM access, backend changes or renderer
hooks in this module. Inputs are not mutated. The caller owns the completion
window and must gate its success music/sting on **`summary.success === true`**.
An emitted failure/partial summary is still suitable for a stopped-run window.

`storage` is optional and has synchronous `getItem(key)`/`setItem(key, value)`
methods, like localStorage. The module never discovers browser storage itself.
Use a persistent caller-supplied store for reload deduplication. Storage failures
fall back to in-memory deduplication. `now()` returns epoch milliseconds; backend
`operationProgress.startedAt`/`sampledAt` are epoch **seconds**. The fixed storage
key is `swgoh.smart-run-rewards.v1`; its versioned ledger holds at most 128
handled operation keys and one timing/identity watermark, with no account names,
ally codes, rewards or raw status. No active account snapshot is persisted.

## Admitted backend shapes

Read against `helper/server.py` (`action_worker`, `multi_action_worker`),
`helper/actions.py` (`execute`, Smart's registry label), `helper/multi_account.py`
(`run` and its safe progress projection), `helper/smart.py` (`emit`, return) and
`helper/operation_progress.py` (`tracked`, `snapshot`).

* Single: title **`Smart complete supported account activities`**, with
  `actionResults['smart.run'].running` explicitly true/false. The account identity
  is captured from `profile` at admission and does not change on later selection.
* Group: title **`Multi-account activity`** and `multiRun.path` exactly
  **`/api/action/smart.run`**, with `multiRun.running` explicitly true/false.
  Per-account cumulative roots are `accounts[i].progress` and `accounts[i].result`.
  The group emits only after `multiRun.running === false`, even if individual
  accounts finished earlier. A one-member multiRun is still `scope: 'group'`.
* Operation IDs, exact titles and positive finite start times define run identity.
  Account order, selection, names, busy flags, elapsed time and progress percentages
  are not identities or terminal signals. `accountRuns` (the separate selected
  account queue route) is deliberately outside this reducer's requested contract.

The first terminal observation is consumed silently. A first observation while
running is tracked normally. A later, newer matching operation identity can
prove a run started and finished between polls. If there was no prior operation,
its start must be at/after this tracker's first status observation time. Earlier
source samples and older operation start times are ignored. Equal start times
with different IDs require a strictly later source sample. Without those ordering
inputs, ambiguity is suppressed rather than presented as new completion.

An already observed Smart run can finish using its retained terminal container
after an unrelated queued manual operation replaces `operationProgress`. The
summary keeps the original Smart ID/account cohort; the manual operation's error
is not borrowed. Retained old Smart results do not start a completion under an
unrelated operation. If a newer Smart run has already overwritten the earlier
result, the earlier run is retired silently; its final outcome cannot be proved.

## Rewards and confirmation

Only each admitted Smart root's `.rewards` list is read. `.details`, `.results`,
wallets, balance differences, conversion descriptions, operation logs and
`loggedClaims` are neither traversed nor added/subtracted. No recursive counting.
The backend root totals are the producer contract; this module cannot recover
missing raw receipts or prove omitted counters from wallet changes.

Each row requires nonempty `category`/`id` and nonnegative safe-integer `quantity`
and optional `bonus` (missing bonus means zero). Only positive resulting totals
are included. Output **`quantity` already equals input quantity + bonus**; output
rows have **no `bonus` field**. Do not add a bonus again in the renderer.
Rows combine by category + id, preserving available name/icon/iconId. Repeated
keys in a single root list sum within that list; per-account cumulative totals
then use their maximum across polls, never their sum. Different accounts sum.
Result/progress roots are alternatives, not additive sources. A valid terminal
root is preferred; confirmed active highwater can survive a dropped/error result.

`ok` is per-account **true/false/null**. A single terminal requires explicit
`error: null` (or an empty error string) to confirm success. Group rows require
explicit `ok: true`; missing accounts/flags remain unknown. Root/account errors,
cancellation, incomplete membership, missing/malformed rewards, unknown reward
fields and terminal regressions make `partial: true` and `success: false`.
The success gate is intentionally conservative. An explicit successful empty
`.rewards: []` is valid and can produce `success: true`; no prizes are fabricated.

`rewardReceipts` is an observed nonnegative safe-integer highwater, or null if
unavailable; group totals are null if any member's counter is unknown. Missing
counts are never converted to zero. `unparsedRewardFields` is the union of
explicit producer fields or null if absent. `rewardsComplete` distinguishes a
complete terminal list from a confirmed fallback/lower bound. `rewardSource` is
`terminal`, `progress`, `terminal+progress`, or `missing`. Summary `error` can be
null with an unknown outcome; `success: false` does not invent a failure reason.

## Exact examples

Given one account with allyCode `111111111`, name `One`, operation `s1` started
at 110 seconds, a confirmed terminal list containing Credits quantity 10, bonus
2, and receipt count 1, with `now() === 120000`:

```json
{
  "runKey": "[\"smart.run\",\"s1\",\"Smart complete supported account activities\",110]",
  "scope": "single",
  "operationId": "s1",
  "startedAt": 110,
  "completedAt": 120000,
  "accounts": [{
    "allyCode": "111111111",
    "name": "One",
    "rewards": [{"category":"Currencies","id":"1","quantity":12,"name":"Credits","icon":"credits"}],
    "ok": true,
    "error": null,
    "cancelled": false,
    "rewardsComplete": true,
    "rewardSource": "terminal",
    "rewardReceipts": 1,
    "unparsedRewardFields": []
  }],
  "rewards": [{"category":"Currencies","id":"1","quantity":12,"name":"Credits","icon":"credits"}],
  "success": true,
  "partial": false,
  "cancelled": false,
  "error": null,
  "rewardsComplete": true,
  "rewardReceipts": 1
}
```

For a group cancelled after one account completed with 5 Credits and a second
account reported 3 Credits before its result was lost:

```json
{
  "runKey": "[\"smart.run\",\"g1\",\"Multi-account activity\",130]",
  "scope": "group",
  "operationId": "g1",
  "startedAt": 130,
  "completedAt": 150000,
  "accounts": [{
    "allyCode":"111111111","name":"One",
    "rewards":[{"category":"Currencies","id":"1","quantity":5,"name":"Credits","icon":"credits"}],
    "ok":true,"error":null,"cancelled":false,"rewardsComplete":true,
    "rewardSource":"terminal","rewardReceipts":1,"unparsedRewardFields":[]
  }, {
    "allyCode":"222222222","name":"Two",
    "rewards":[{"category":"Currencies","id":"1","quantity":3,"name":"Credits","icon":"credits"}],
    "ok":null,"error":null,"cancelled":false,"rewardsComplete":false,
    "rewardSource":"progress","rewardReceipts":1,"unparsedRewardFields":[]
  }],
  "rewards":[{"category":"Currencies","id":"1","quantity":8,"name":"Credits","icon":"credits"}],
  "success":false,"partial":true,"cancelled":true,"error":"Cancelled by user",
  "rewardsComplete":false,"rewardReceipts":2
}
```

Focused check: `node --test tests/smart-run-rewards-state.test.js`.
