// Owns leases, never their shared geometries/materials/textures. No polling.
const bounded = (value, fallback, maximum) => value === undefined ? fallback : Number.isInteger(value) && value >= 0 && value <= maximum ? value : (() => {throw new TypeError('Invalid roster resource budget');})();
const reason = value => typeof value === 'string' && value.length > 0 && value.length <= 160 && !/[\x00-\x1f\x7f]/.test(value) ? value : 'exact-native-model-unavailable';

export function createRosterResources({provider, maxConcurrent = 2, maxResident = 48, maxCache = 8, validate = value => value, onChange = () => {}, onDetach = () => {}}) {
  if (typeof provider?.acquire !== 'function') throw new TypeError('Injected exact native model provider required');
  maxConcurrent = bounded(maxConcurrent, 2, 4);maxResident = bounded(maxResident, 48, 1024);maxCache = bounded(maxCache, 8, 32);
  if (!maxConcurrent || !maxResident) throw new TypeError('Positive roster loading/render budgets required');
  const current = new Map(), cache = new Map(), jobs = new Set(), released = new WeakSet(), waiters = new Set();
  let generation = 0, dead = false, pumping = false;
  function release(lease) {if (lease && typeof lease === 'object' && !released.has(lease)) {released.add(lease);try {lease.release?.();} catch {}}}
  function notify() {if (!dead) onChange(snapshot());if (!jobs.size && ![...current.values()].some(row => row.status === 'queued')) {for (const done of waiters) done();waiters.clear();}}
  function detach(row, keep) {
    if (!row.lease) return;
    onDetach(row.entry.definition, row.lease);
    if (keep && maxCache) {cache.delete(row.entry.definition);cache.set(row.entry.definition, row.lease);while (cache.size > maxCache) {const [key, value] = cache.entries().next().value;cache.delete(key);release(value);}}
    else release(row.lease);
    row.lease = null;
  }
  function support(entry) {
    if (typeof provider.supports !== 'function') return true;
    try {const value = provider.supports(entry.definition);return value === true ? true : reason(value?.reason);} catch {return 'provider-availability-error';}
  }
  function pump() {
    if (pumping || dead) return;pumping = true;
    try {
      let resident = [...current.values()].filter(row => row.status === 'ready' || row.status === 'loading').length;
      const candidates = [...current.values()].filter(row => row.status === 'queued' || row.status === 'pending' && row.reason === 'render-budget');
      for (const row of candidates) {
        if (resident >= maxResident) {row.status = 'pending';row.reason = 'render-budget';continue;}
        if (jobs.size >= maxConcurrent) {row.status = 'queued';row.reason = 'bounded-load-queue';continue;}
        resident++;row.status = 'loading';row.reason = 'loading-exact-native-model';
        const controller = new AbortController(), job = {controller, generation, definition: row.entry.definition};jobs.add(job);
        Promise.resolve().then(() => provider.acquire(row.entry, {signal: controller.signal, generation: job.generation})).then(lease => {
          if (dead || job.generation !== generation || controller.signal.aborted || current.get(job.definition) !== row) {release(lease);return;}
          if (!lease || lease.pending === true) {row.status = 'pending';row.reason = reason(lease?.reason);release(lease);return;}
          try {row.lease = validate(lease, row.entry);if (!row.lease) throw Error();row.status = 'ready';row.reason = null;}
          catch {release(lease);row.lease = null;row.status = 'pending';row.reason = 'native-model-or-pose-admission-failed';}
        }, () => {
          if (!dead && job.generation === generation && current.get(job.definition) === row) {row.status = 'pending';row.reason = controller.signal.aborted ? 'load-cancelled' : 'exact-native-model-load-failed';}
        }).finally(() => {jobs.delete(job);if (!dead) {pump();notify();}else notify();});
      }
    } finally {pumping = false;}
  }
  function setEntries(entries, nextGeneration, {reuse = true} = {}) {
    if (dead || !Array.isArray(entries) || entries.length > 2048 || !Number.isSafeInteger(nextGeneration) || nextGeneration <= generation) throw new TypeError('Live bounded generation update required');
    if (entries.some(entry => typeof entry?.definition !== 'string') || new Set(entries.map(entry => entry.definition)).size !== entries.length) throw new TypeError('Unique exact native base identities required');
    for (const job of jobs) job.controller.abort();
    generation = nextGeneration;
    if (!reuse) {for (const row of current.values()) detach(row, false);for (const lease of cache.values()) release(lease);cache.clear();}
    const wanted = new Map(entries.map(entry => [entry.definition, entry]));
    for (const [definition, row] of current) if (!wanted.has(definition)) detach(row, true);
    const previous = new Map(current);current.clear();
    let resident = 0;
    for (const entry of entries) {
      const old = previous.get(entry.definition), held = old?.lease ?? cache.get(entry.definition);
      if (held && resident < maxResident) {cache.delete(entry.definition);current.set(entry.definition, {entry, status: 'ready', reason: null, lease: held});resident++;continue;}
      if (old?.lease) detach(old, true);
      const available = support(entry);
      current.set(entry.definition, {entry, lease: null, status: available === true ? 'queued' : 'pending', reason: available === true ? 'bounded-load-queue' : available});
    }
    pump();notify();
  }
  function retry() {if (dead) return;for (const row of current.values()) if (row.status === 'pending') {const available = support(row.entry);row.status = available === true ? 'queued' : 'pending';row.reason = available === true ? 'bounded-load-queue' : available;}pump();notify();}
  function refreshEntries(entries) {if (dead || !Array.isArray(entries) || entries.length !== current.size || entries.some(entry => !current.has(entry.definition))) throw TypeError('Same roster identities required for incremental metadata update');for (const entry of entries) current.get(entry.definition).entry = entry;notify();}
  function snapshot() {return {generation, destroyed: dead, loading: jobs.size, resident: [...current.values()].filter(row => row.status === 'ready').length, cache: cache.size,
    entries: [...current.values()].map(row => ({definition: row.entry.definition, status: row.status, reason: row.reason})), maxConcurrent, maxResident, maxCache};}
  function getReady() {return [...current.values()].filter(row => row.status === 'ready').map(row => ({entry: row.entry, lease: row.lease}));}
  function destroy() {if (dead) return;dead = true;for (const job of jobs) job.controller.abort();for (const row of current.values()) detach(row, false);for (const lease of cache.values()) release(lease);current.clear();cache.clear();notify();}
  function whenIdle() {if (!jobs.size && ![...current.values()].some(row => row.status === 'queued')) return Promise.resolve();return new Promise(resolve => waiters.add(resolve));}
  return Object.freeze({setEntries, refreshEntries, retry, snapshot, getReady, whenIdle, destroy});
}
