// Raw /api/status only. The caller owns polling, presentation and audio.
import {isDailyResumeWait} from './account-run-status.js';
const SMART_PATH = '/api/action/smart.run';
const SINGLE_TITLE = 'Smart complete supported account activities';
const GROUP_TITLE = 'Multi-account activity';
const STORAGE_KEY = 'swgoh.smart-run-rewards.v1';
const LEDGER_LIMIT = 128;
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const own = (value, key) => Object.hasOwn(value, key);
const text = value => typeof value === 'string' && value.trim() ? value.trim() : null;
const count = value => Number.isSafeInteger(value) && value >= 0;
const code = value => text(value) ?? (Number.isSafeInteger(value) && value > 0 ? String(value) : null);
const keyFor = op => JSON.stringify(['smart.run', op.id, op.title, op.startedAt]);
const itemKey = row => JSON.stringify([row.category, row.id]);

function operation(value) {
  if (!object(value) || !text(value.id) || !text(value.title) ||
      typeof value.startedAt !== 'number' || !Number.isFinite(value.startedAt) || value.startedAt <= 0) return null;
  return {id: value.id, title: value.title, startedAt: value.startedAt,
    running: value.running, error: value.error,
    sampledAt: typeof value.sampledAt === 'number' && Number.isFinite(value.sampledAt) ? value.sampledAt : null};
}

function rootFor(status, scope) {
  const root = scope === 'group' ? status.multiRun : status.actionResults?.['smart.run'];
  return object(root) && (scope !== 'group' || root.path === SMART_PATH) ? root : null;
}

function candidate(status, op) {
  const scope = op.title === GROUP_TITLE ? 'group' : op.title === SINGLE_TITLE ? 'single' : null;
  const root = scope && rootFor(status, scope);
  return root && typeof root.running === 'boolean' ? {scope, root} : null;
}

function problem(value) {
  if (value === undefined || value === null || value === '') return null;
  return text(value) ?? 'Malformed error confirmation';
}
function hasTaskFailures(value) {
  return object(value) && (value.completedWithErrors === true || value.reconciliationNeeded === true ||
    value.accountUnavailable === true || value.spendingUncertain === true ||
    Array.isArray(value.stageFailures) && value.stageFailures.length > 0);
}

function newAccount(allyCode, name) {
  return {allyCode, name: text(name), rewards: new Map(), rewardReceipts: null,
    unknown: new Set(), unknownSeen: false, cancelled: false, ok: null, error: null,
    rewardsComplete: false, rewardSource: 'missing'};
}

// Only the cumulative root reward list is admitted. No recursive receipt walk.
function rewardSnapshot(value) {
  if (!object(value) || !Array.isArray(value.rewards)) return null;
  const rows = new Map();
  let valid = true;
  for (const row of value.rewards) {
    const category = object(row) && text(row.category), id = object(row) && code(row.id);
    const bonus = object(row) && own(row, 'bonus') ? row.bonus : 0;
    if (!category || !id || !count(row.quantity) || !count(bonus) || !count(row.quantity + bonus)) {
      valid = false;
      continue;
    }
    const quantity = row.quantity + bonus;
    if (!quantity) continue;
    const key = itemKey({category, id}), before = rows.get(key);
    const total = (before?.quantity ?? 0) + quantity;
    if (!count(total)) { valid = false; continue; }
    const item = {category, id, quantity: total};
    for (const field of ['name', 'icon', 'iconId']) {
      const label = text(row[field]) ?? before?.[field];
      if (label) item[field] = label;
    }
    rows.set(key, item);
  }
  return {rows, valid};
}

function absorb(account, value, terminal) {
  account.hasTaskFailures ||= hasTaskFailures(value);
  const snapshot = rewardSnapshot(value);
  if (snapshot) {
    for (const [key, row] of snapshot.rows) {
      const before = account.rewards.get(key);
      account.rewards.set(key, {...before, ...row, quantity: Math.max(before?.quantity ?? 0, row.quantity)});
    }
    account.rewardSource = terminal ? 'terminal' : 'progress';
  }
  if (object(value) && count(value.rewardReceipts)) {
    account.rewardReceipts = Math.max(account.rewardReceipts ?? 0, value.rewardReceipts);
  }
  const malformedCounter = object(value) && own(value, 'rewardReceipts') && !count(value.rewardReceipts);
  const unknown = object(value) ? value.unparsedRewardFields : undefined;
  let malformedUnknown = false;
  if (unknown !== undefined) {
    if (Array.isArray(unknown) && unknown.every(field => text(field) !== null || count(field))) {
      account.unknownSeen = true;
      for (const field of unknown) account.unknown.add(field);
    } else malformedUnknown = true;
  }
  // A final list smaller than previously confirmed progress is a fallback,
  // not proof that the retained highwater is the complete terminal reward set.
  const retainedProgress = [...account.rewards].some(([key, row]) => row.quantity > (snapshot?.rows.get(key)?.quantity ?? 0));
  if (terminal && retainedProgress) account.rewardSource = snapshot ? 'terminal+progress' : 'progress';
  account.rewardsComplete = Boolean(terminal && snapshot?.valid && !malformedCounter && !malformedUnknown &&
    !account.unknown.size && !retainedProgress);
}

function observeRun(run, root) {
  run.root = {error: root.error, cancelled: root.cancelled, running: root.running, hasTaskFailures:hasTaskFailures(root)};
  run.accountsMalformed = own(root, 'cancelled') && typeof root.cancelled !== 'boolean';
  if (run.scope === 'single') {
    const account = run.accounts.values().next().value;
    absorb(account, root, root.running === false);
    if (root.running === false) {
      account.cancelled = root.cancelled === true;
      account.error = problem(root.error);
      account.ok = account.cancelled || account.error || account.hasTaskFailures ? false :
        own(root, 'error') && (root.error === null || root.error === '') ? true : null;
    }
    return;
  }
  if (own(root, 'parallelLimit')) {
    if (count(root.parallelLimit) && root.parallelLimit > 0) run.expected = Math.max(run.expected, root.parallelLimit);
    else run.accountsMalformed = true;
  }
  if (!Array.isArray(root.accounts)) { run.accountsMalformed = true; return; }
  const seen = new Set();
  for (const row of root.accounts) {
    const allyCode = object(row) && code(row.allyCode);
    if (!allyCode || seen.has(allyCode)) { run.accountsMalformed = true; continue; }
    seen.add(allyCode);
    let account = run.accounts.get(allyCode);
    if (!account) { account = newAccount(allyCode, row.name); run.accounts.set(allyCode, account); }
    account.name ??= text(row.name);
    const result = object(row.result) ? row.result : null;
    if (own(row, 'cancelled') && typeof row.cancelled !== 'boolean' ||
        result && own(result, 'cancelled') && typeof result.cancelled !== 'boolean') run.accountsMalformed = true;
    // Progress may remain alongside result in server.py's row.update(). Take
    // the result as authoritative; fall back only when its root list is absent.
    if (!Array.isArray(result?.rewards) && object(row.progress)) absorb(account, row.progress, false);
    if (result) absorb(account, result, result.running !== true);
    else if (root.running === false) account.rewardsComplete = false;
    account.waitingForDailyResume = isDailyResumeWait(row) && !problem(result?.error) &&
      !result?.reconciliationNeeded && !result?.spendingUncertain && !result?.accountUnavailable &&
      !result?.stageFailures?.length && !result?.warnings?.length;
    if (typeof row.ok === 'boolean' || root.running === false) {
      account.cancelled = row.cancelled === true || result?.cancelled === true;
      account.error = problem(row.error) ?? problem(result?.error);
      account.ok = account.cancelled || account.error || account.hasTaskFailures || hasTaskFailures(row) || row.ok === false ? false :
        row.ok === true && result?.running !== true ? true : null;
    }
  }
  run.expected = Math.max(run.expected, run.accounts.size);
  if (root.running === false) {
    for (const [allyCode, account] of run.accounts) if (!seen.has(allyCode)) {
      account.ok = null;
      account.error = null;
      account.rewardsComplete = false;
    }
  }
}

function sorted(rows) {
  return [...rows].map(row => ({...row})).sort((a, b) =>
    a.category.localeCompare(b.category) || a.id.localeCompare(b.id));
}

function summarize(run, terminalOp, completedAt) {
  const accounts = [...run.accounts.values()].map(account => ({
    allyCode: account.allyCode, name: account.name, rewards: sorted(account.rewards.values()),
    ok: account.ok, error: account.error, cancelled: account.cancelled,
    rewardsComplete: account.rewardsComplete, rewardSource: account.rewardSource,
    rewardReceipts: account.rewardReceipts,
    unparsedRewardFields: account.unknownSeen ? [...account.unknown] : null,
    ...(account.waitingForDailyResume ? {waitingForDailyResume:true} : {}),
  }));
  const combined = new Map();
  let overflow = false;
  for (const account of accounts) for (const row of account.rewards) {
    const key = itemKey(row), before = combined.get(key), quantity = (before?.quantity ?? 0) + row.quantity;
    if (!count(quantity)) { overflow = true; continue; }
    combined.set(key, {...row, ...before, quantity});
  }
  const cancelled = run.root.cancelled === true || accounts.some(account => account.cancelled);
  const error = problem(run.root.error) ?? problem(terminalOp?.error) ?? run.operationError ?? accounts.find(account => account.error)?.error ?? null;
  const rootConfirmed = own(run.root, 'error') && (run.root.error === null || run.root.error === '');
  const membershipKnown = !run.accountsMalformed && accounts.length > 0 && accounts.length === run.expected &&
    accounts.every(account => account.allyCode !== null);
  const rewardsComplete = membershipKnown && !overflow && accounts.every(account => account.rewardsComplete);
  // Reward decoding can be incomplete even when every task has a confirmed
  // successful result. Keep that distinction without relaxing the reward proof
  // required for the full victory presentation.
  const tasksSuccessful = !cancelled && !error && !run.root.hasTaskFailures && rootConfirmed &&
    membershipKnown && accounts.every(account => account.ok === true);
  const partial = !tasksSuccessful || !rewardsComplete;
  const dailyContinuationQueued = !cancelled && !error && !run.root.hasTaskFailures && rootConfirmed && membershipKnown &&
    accounts.some(account => account.waitingForDailyResume) && accounts.every(account => account.waitingForDailyResume || account.ok === true);
  return {runKey: run.key, scope: run.scope, operationId: run.op.id, startedAt: run.op.startedAt,
    completedAt, accounts, rewards: sorted(combined.values()), success: !partial, tasksSuccessful, partial, cancelled, error,
    rewardsComplete, rewardReceipts: membershipKnown && accounts.every(account => account.rewardReceipts !== null) &&
      count(accounts.reduce((sum, account) => sum + account.rewardReceipts, 0)) ?
      accounts.reduce((sum, account) => sum + account.rewardReceipts, 0) : null,
    ...(dailyContinuationQueued ? {dailyContinuationQueued:true} : {})};
}

/**
 * storage: optional localStorage-shaped getItem/setItem object (never discovered
 * globally). now: milliseconds since epoch, used only for observation metadata.
 * ingest returns one whole-run completion or null; never mutates rawStatus.
 */
export function createSmartRunRewardsTracker({storage, now = Date.now} = {}) {
  let handled = [], frontier = null, lastSample = null, initialized = false, observedAt = null, active = null;
  try {
    const raw = storage?.getItem(STORAGE_KEY);
    const saved = typeof raw === 'string' && raw.length <= 100000 ? JSON.parse(raw) : null;
    if (saved?.version === 1 && Array.isArray(saved.handled)) {
      handled = saved.handled.filter(key => {
        try { const fields = JSON.parse(key); return Array.isArray(fields) && fields.length === 4 &&
          fields[0] === 'smart.run' && operation({id: fields[1], title: fields[2], startedAt: fields[3]}); }
        catch { return false; }
      }).slice(-LEDGER_LIMIT);
      frontier = operation(saved.frontier);
      lastSample = frontier?.sampledAt ?? null;
    }
  } catch { /* Unavailable persistence must not prevent in-memory deduplication. */ }

  function persist() {
    const identity = frontier && {id: frontier.id, title: frontier.title, startedAt: frontier.startedAt, sampledAt: frontier.sampledAt};
    try { storage?.setItem(STORAGE_KEY, JSON.stringify({version: 1, handled, frontier: identity})); } catch { /* Optional. */ }
  }
  function remember(key) {
    if (!handled.includes(key)) handled.push(key);
    handled = handled.slice(-LEDGER_LIMIT);
    persist();
  }
  function time() { const value = now(); return typeof value === 'number' && Number.isFinite(value) ? value : null; }
  function finish(op) {
    const run = active;
    active = null;
    remember(run.key);
    return summarize(run, op, time());
  }

  return {ingest(rawStatus) {
    if (!object(rawStatus)) return null;
    const first = !initialized;
    if (first) { initialized = true; observedAt = time(); }
    const op = operation(rawStatus.operationProgress);
    if (!op) return null;
    if (op.sampledAt !== null && lastSample !== null && op.sampledAt < lastSample) return null;
    if (frontier && (op.startedAt < frontier.startedAt ||
      op.id === frontier.id && (op.startedAt !== frontier.startedAt || op.title !== frontier.title))) return null;
    const previous = frontier;
    const same = previous && keyFor(previous) === keyFor(op);
    // Equal start times without a later source sample cannot order two IDs.
    if (previous && !same && op.startedAt === previous.startedAt &&
        (op.sampledAt === null || lastSample === null || op.sampledAt <= lastSample)) return null;
    const newIdentity = !same && (previous ? op.startedAt > previous.startedAt ||
      op.startedAt === previous.startedAt : observedAt !== null && op.startedAt >= observedAt / 1000);
    frontier = op;
    if (op.sampledAt !== null) lastSample = op.sampledAt;
    const current = candidate(rawStatus, op), key = keyFor(op);
    if (active && active.key !== key) {
      if (!current) {
        const retained = rootFor(rawStatus, active.scope);
        if (retained?.running === false) { observeRun(active, retained); persist(); return finish(null); }
        persist();
        return null;
      }
      // A newer Smart operation has already replaced the old result. Never
      // attribute its receipts to the abandoned operation or mix their scopes.
      remember(active.key);
      active = null;
    }
    persist();
    if (!current || handled.includes(key)) return null;
    if (!active) {
      if (current.root.running === false && (first || !newIdentity)) { remember(key); return null; }
      if (current.root.running === true && op.running !== true) return null;
      active = {key, op, scope: current.scope, accounts: new Map(), expected: current.scope === 'single' ? 1 : 0, operationError: null};
      if (current.scope === 'single') {
        const profile = object(rawStatus.profile) ? rawStatus.profile : {};
        active.accounts.set('single', newAccount(code(profile.allyCode), profile.name));
      }
    }
    active.operationError = problem(op.error) ?? active.operationError;
    observeRun(active, current.root);
    return current.root.running === false ? finish(op) : null;
  }};
}
