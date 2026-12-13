// Static room assets only. Never used for account/API/game requests.
export const MODERN_SUPPORT_SHA256 = 'b1502fd5cbdc296b5682f8219cc8d5b7385fad4f9df362fe16e337bf09ef3dd7';
export const MODERN_STATIC_MAX_BYTES = 96 * 1024 * 1024;
const SUPPORT = 'assets/cantina-modern-runtime/support.json', BASE = 'assets/cantina-modern/';
const BASE_COMMIT = '1e21851b8f3f6ac8711b7c41db4c126d496114c5', HASH = /^[a-f0-9]{64}$/;
const error = message => new Error('Modern static assets: ' + message);
const aborted = () => new DOMException('Modern static asset loading aborted', 'AbortError');
const sha = async (bytes, crypto) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(v => v.toString(16).padStart(2, '0')).join('');
const json = bytes => JSON.parse(new TextDecoder().decode(bytes));

function metadataMap(rows, name, identity) {
  if (!Array.isArray(rows) || rows.length > 4096) throw error('invalid bounded ' + name);
  const map = new Map();for (const row of rows) {
    if (!row || typeof row.id !== 'string') throw error('missing ' + name + ' identity');
    const prior = map.get(row.id);if (prior && identity(prior) !== identity(row)) throw error('conflicting ' + name + ' identity');map.set(row.id, row);
  }return map;
}

/** Mirrors the immutable factory's material texture IDs, all lightmaps and ALL
 * spec.meshes. Exact duplicate paths share bytes; conflicting hashes reject.
 */
export function planModernCantinaAssets(spec) {
  const materials = metadataMap(spec?.materials, 'materials', r => JSON.stringify(r.textures));
  const textures = metadataMap(spec?.textures, 'textures', r => JSON.stringify([r.path, r.pngSha256]));
  if (!Array.isArray(spec?.renderers) || spec.renderers.length > 8192 || !Array.isArray(spec.lightmaps) || spec.lightmaps.length > 256 || !Array.isArray(spec.meshes) || spec.meshes.length > 4096) throw error('invalid bounded scene plan');
  const neededMaterials = new Set(spec.renderers.flatMap(r => {if (!Array.isArray(r.materials)) throw error('renderer materials missing');return r.materials;}).filter(Boolean));
  const neededTextures = new Set([...neededMaterials].flatMap(id => {const m = materials.get(id);if (!m || !Array.isArray(m.textures)) throw error('referenced material missing');return m.textures.map(t => t.texture).filter(Boolean);}));
  for (const id of spec.lightmaps) if (id) neededTextures.add(id);
  const plan = new Map();function add(path, hash, kind) {
    if (!HASH.test(hash || '') || typeof path !== 'string' || path.includes('..') || !new RegExp('^' + kind + '/[A-Za-z0-9][A-Za-z0-9_. -]*\\.' + (kind === 'textures' ? 'png' : 'bin') + '$').test(path)) throw error('noncanonical pinned asset path');
    const key = BASE + path, prior = plan.get(key);if (prior && prior.sha256 !== hash) throw error('conflicting asset path hash');if (!prior) plan.set(key, {path: key, sha256: hash, kind});
  }
  for (const id of neededTextures) {const t = textures.get(id);if (!t) throw error('referenced texture missing');add(t.path, t.pngSha256, 'textures');}
  for (const m of spec.meshes) add(m.path, m.sha256, 'meshes');
  return [...plan.values()];
}

/** Temporary byte cache: bounded parallel preload, then fetch-compatible exact
 * independent Responses for the unchanged eager native factory. No retries,
 * timers, network fallback, background work or persistent duplicate bytes.
 */
export function createModernCantinaAssetCache({resolveAsset, fetcher = globalThis.fetch, signal, concurrency = 4,
  maxBytes = MODERN_STATIC_MAX_BYTES, maxFiles = 384, origin = globalThis.location?.origin, crypto = globalThis.crypto} = {}) {
  if (typeof resolveAsset !== 'function' || typeof fetcher !== 'function' || !crypto?.subtle || !Number.isInteger(concurrency) || concurrency < 1 || concurrency > 6
      || !Number.isSafeInteger(maxBytes) || maxBytes < 1 || maxBytes > MODERN_STATIC_MAX_BYTES || !Number.isInteger(maxFiles) || maxFiles < 3 || maxFiles > 512) throw TypeError('Bounded Modern static preload dependencies required');
  const documentBase = globalThis.location?.href ?? (origin ? new URL('/', origin).href : undefined);
  const supportURL = new URL(resolveAsset(SUPPORT), documentBase);origin ??= supportURL.origin;
  if (!['http:', 'https:'].includes(supportURL.protocol) || supportURL.origin !== origin || globalThis.location?.origin && origin !== globalThis.location.origin
      || supportURL.username || supportURL.password || supportURL.search || supportURL.hash || !supportURL.pathname.endsWith('/' + SUPPORT)) throw error('same-origin static support URL required');
  const prefix = supportURL.pathname.slice(0, -SUPPORT.length), controller = new AbortController(), entries = new Map(), tasks = new Set();
  let disposed = false, ready = false, primeTask, retainedBytes = 0, readingBytes = 0, highWaterBytes = 0, inFlight = 0, highWaterInFlight = 0, requestCount = 0, plannedFiles = 0, failure;
  const onAbort = () => controller.abort();signal?.addEventListener('abort', onAbort, {once: true});if (signal?.aborted) controller.abort();
  function check() {if (disposed || controller.signal.aborted || signal?.aborted) throw aborted();}
  function target(path) {
    if (!(path === SUPPORT || path === BASE + 'scene-spec.json' || path === BASE + 'native-animation.json' || path.startsWith(BASE + 'textures/') || path.startsWith(BASE + 'meshes/')) || path.includes('..')) throw error('unplanned static path');
    const expected = new URL(prefix + path, origin), resolved = new URL(resolveAsset(path), documentBase);
    if (resolved.href !== expected.href || resolved.origin !== origin || resolved.username || resolved.password || resolved.search || resolved.hash) throw error('resolver escaped canonical original static path');return expected;
  }
  function take(size) {if (retainedBytes + readingBytes + size > maxBytes) throw error('aggregate byte budget exceeded');readingBytes += size;highWaterBytes = Math.max(highWaterBytes, retainedBytes + readingBytes);}
  async function read(response) {
    const length = response.headers?.get?.('content-length');if (length !== null && length !== undefined && (!/^\d+$/.test(length) || Number(length) > maxBytes - retainedBytes - readingBytes)) throw error('aggregate byte budget exceeded');
    let size = 0;const chunks = [], reader = response.body?.getReader?.();
    try {
      if (reader) {for (;;) {check();const next = await reader.read();if (next.done) break;check();take(next.value.byteLength);size += next.value.byteLength;chunks.push(next.value);}}
      else {const raw = await response.arrayBuffer();check();take(raw.byteLength);size = raw.byteLength;chunks.push(new Uint8Array(raw));}
      const raw = new Uint8Array(size);let cursor = 0;for (const chunk of chunks) {raw.set(chunk, cursor);cursor += chunk.byteLength;}return {raw: raw.buffer, size};
    } catch (e) {readingBytes -= size;try {await reader?.cancel();} catch {}throw e;}finally {reader?.releaseLock?.();}
  }
  function load(path, expected) {
    let task;task = (async () => {
      check();const url = target(path);if (entries.has(url.href)) {if (entries.get(url.href).sha256 !== expected) throw error('conflicting cached asset hash');return entries.get(url.href).raw;}
      inFlight++;highWaterInFlight = Math.max(highWaterInFlight, inFlight);requestCount++;let body;
      try {
        const response = await fetcher(url.href, {signal: controller.signal, credentials: 'same-origin', mode: 'same-origin', redirect: 'error'});check();
        if (!response?.ok) throw error(`HTTP ${response?.status ?? 'failure'}: ${path}`);
        body = await read(response);check();if (await sha(body.raw, crypto) !== expected) throw error('SHA-256 differs: ' + path);check();
        entries.set(url.href, {raw: body.raw, sha256: expected, type: response.headers?.get?.('content-type') || (path.endsWith('.json') ? 'application/json' : path.endsWith('.png') ? 'image/png' : 'application/octet-stream')});
        readingBytes -= body.size;retainedBytes += body.size;body = null;return entries.get(url.href).raw;
      } finally {if (body) readingBytes -= body.size;inFlight--;}
    })();tasks.add(task);task.then(() => tasks.delete(task), () => tasks.delete(task));return task;
  }
  async function parallel(rows) {
    let cursor = 0;const workers = Array.from({length: Math.min(concurrency, rows.length)}, async () => {
      while (!controller.signal.aborted && cursor < rows.length) {const row = rows[cursor++];try {await load(row.path, row.sha256);} catch (e) {failure ??= e;controller.abort();throw e;}}
    });await Promise.allSettled(workers);if (failure) throw failure;check();
  }
  function prime() {
    if (primeTask) return primeTask;
    primeTask = (async () => {
      try {
        const support = json(await load(SUPPORT, MODERN_SUPPORT_SHA256));if (support.baseCommit !== BASE_COMMIT || !HASH.test(support.sceneSpecSha256) || !HASH.test(support.animationSourceSha256)) throw error('original source version mismatch');
        const metadata = [{path: BASE + 'scene-spec.json', sha256: support.sceneSpecSha256}, {path: BASE + 'native-animation.json', sha256: support.animationSourceSha256}];await parallel(metadata);
        const spec = json(entries.get(target(metadata[0].path).href).raw), animation = json(entries.get(target(metadata[1].path).href).raw);if (!Array.isArray(animation)) throw error('original animation metadata invalid');
        const plan = planModernCantinaAssets(spec);plannedFiles = plan.length + 3;if (plannedFiles > maxFiles) throw error('aggregate file budget exceeded');await parallel(plan);check();ready = true;return diagnostics();
      } catch (e) {failure ??= e;controller.abort();await Promise.allSettled([...tasks]);entries.clear();retainedBytes = 0;ready = false;throw failure;}
    })();return primeTask;
  }
  async function fetchCached(input, init = {}) {
    check();if (!ready) throw error('cache is not primed');const request = typeof Request !== 'undefined' && input instanceof Request ? input : null;
    if ((init.method || request?.method || 'GET').toUpperCase() !== 'GET' || init.signal?.aborted || request?.signal.aborted) throw init.signal?.aborted || request?.signal.aborted ? aborted() : error('GET only');
    const url = new URL(request?.url ?? input, documentBase ?? new URL('/', origin).href);if (url.origin !== origin || url.username || url.password || url.search || url.hash) throw error('noncanonical cached URL');
    const row = entries.get(url.href);if (!row) throw error('asset was not in the original preload plan');
    return new Response(row.raw.slice(0), {status: 200, headers: {'Content-Type': row.type, 'Content-Length': String(row.raw.byteLength)}});
  }
  function diagnostics() {return {ready, disposed, files: entries.size, plannedFiles, retainedBytes, readingBytes, highWaterBytes, inFlight, highWaterInFlight, requestCount, concurrency, maxBytes, maxFiles};}
  async function clear() {if (!disposed) {disposed = true;ready = false;controller.abort();signal?.removeEventListener('abort', onAbort);entries.clear();retainedBytes = 0;}await Promise.allSettled([...tasks]);}
  return Object.freeze({prime, fetch: fetchCached, clear, diagnostics});
}
