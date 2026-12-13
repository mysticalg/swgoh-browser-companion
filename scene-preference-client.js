import {companionEndpoint} from './companion-endpoint.js';
import {SCENE_VIEW_KEY, CANTINA_VARIANT_KEY} from './scene-view-controls.js';

const enums = new Map([[SCENE_VIEW_KEY, ['cantina', 'roster-room', 'ship-hangar']], [CANTINA_VARIANT_KEY, ['modern', 'classic']]]);
const eventName = 'swgoh:resource-status';
function browserStorage() {try {return globalThis.localStorage ?? null;} catch {return null;}}
export class ScenePreferenceError extends Error {
  constructor(code, message) {super(message);this.name = code === 'cancelled' || code === 'destroyed' ? 'AbortError' : 'ScenePreferenceError';this.code = code;}
}
const error = (code, message) => new ScenePreferenceError(code, message);
function argumentsFor(keyOrUpdate, valueOrOptions, options) {
  let key, value;
  if (typeof keyOrUpdate === 'string') {key = keyOrUpdate;value = valueOrOptions;}
  else if (keyOrUpdate && typeof keyOrUpdate === 'object' && !Array.isArray(keyOrUpdate) && Object.keys(keyOrUpdate).sort().join() === 'key,value') {
    ({key, value} = keyOrUpdate);options = valueOrOptions;
  } else throw TypeError('One exact scene preference key/value required');
  if (!enums.has(key) || typeof value !== 'string' || !enums.get(key).includes(value)) throw TypeError('Unsupported scene preference enum');
  options ??= {};
  if (typeof options !== 'object' || Array.isArray(options) || Object.keys(options).some(k => k !== 'signal')) throw TypeError('Only an optional AbortSignal is accepted');
  const signal = options.signal;
  if (signal !== undefined && (!signal || typeof signal.aborted !== 'boolean' || typeof signal.addEventListener !== 'function' || typeof signal.removeEventListener !== 'function')) throw TypeError('AbortSignal required');
  return {key, value, signal};
}

/** Protected UI preferences only. No GET, poll, account action, session storage,
 * nonce persistence, retry or imported-preference replacement is performed.
 * Use one client for the app lifetime; actual scene switching stays elsewhere.
 */
export function createScenePreferenceClient({location = globalThis.location, document = globalThis.document,
  eventTarget = globalThis.window, storage = browserStorage(), fetcher = globalThis.fetch, initialStatus} = {}) {
  const endpoint = companionEndpoint({location, document}), privateServer = endpoint.privateServer;
  if (privateServer && typeof fetcher !== 'function') throw TypeError('Protected preference transport required');
  const pending = new Map(), idleWaiters = new Set();let nonce = '', nonceRejected = false, dead = false, scheduled = false, active = null, lastError = null;
  let localAvailable = Boolean(storage && typeof storage.setItem === 'function');
  function observeStatus(status) {
    if (dead || !privateServer || !status || typeof status !== 'object' || !Object.hasOwn(status, 'nonce')) return false;
    const next = typeof status.nonce === 'string' && /^[A-Za-z0-9_-]{8,256}$/.test(status.nonce) ? status.nonce : '';
    if (next !== nonce) {nonce = next;nonceRejected = false;}
    return Boolean(nonce && !nonceRejected);
  }
  const statusListener = event => observeStatus(event.detail?.status);
  if (privateServer) eventTarget?.addEventListener?.(eventName, statusListener);
  observeStatus(initialStatus);initialStatus = null;
  function settle(waiter, failure, value) {
    if (waiter.settled) return;waiter.settled = true;waiter.signal?.removeEventListener('abort', waiter.abort);
    if (failure) waiter.reject(failure);else waiter.resolve(value);
  }
  function notifyIdle() {
    if (active || scheduled || pending.size) return;
    for (const done of idleWaiters) done();idleWaiters.clear();
  }
  function schedule() {
    if (dead || active || scheduled) return;scheduled = true;
    queueMicrotask(() => {scheduled = false;drain();});
  }
  async function drain() {
    if (dead || active || !pending.size) {notifyIdle();return;}
    const rows = [...pending.values()];pending.clear();
    if (!nonce || nonceRejected) {
      lastError = nonceRejected ? 'nonce-rejected' : 'nonce-required';
      for (const row of rows) settle(row, error(lastError, 'Private scene saving needs a current trusted status update.'));
      notifyIdle();return;
    }
    const values = Object.fromEntries(rows.map(row => [row.key, row.value])), body = JSON.stringify({schema: 1, values}), usedNonce = nonce, controller = new AbortController();
    if (body.length > 256) throw Error('Fixed scene preference payload bound exceeded');
    const batch = {rows, controller};active = batch;
    try {
      const response = await fetcher(endpoint.apiBase + '/api/browser-settings', {
        method: 'POST', mode: 'same-origin', credentials: 'same-origin', cache: 'no-store', redirect: 'error', signal: controller.signal,
        headers: {'Content-Type': 'application/json', 'X-Companion-Nonce': usedNonce}, body,
      });
      if (dead) return;
      if (!response?.ok) {
        if (response?.status === 403) {if (nonce === usedNonce) nonceRejected = true;throw error('nonce-rejected', 'Private scene saving was rejected; wait for a fresh trusted status update.');}
        throw error('http-error', 'Private scene preferences could not be saved.');
      }
      const data = await response.json();if (dead) return;
      if (!data || data.schema !== 1 || !data.values || typeof data.values !== 'object' || Array.isArray(data.values)
          || rows.some(row => data.values[row.key] !== row.value)) throw error('acknowledgement-mismatch', 'Private scene preferences were not confirmed.');
      lastError = null;
      for (const row of rows) settle(row, null, {ok: true, saved: true, mode: 'private', superseded: pending.has(row.key)});
    } catch (failure) {
      if (dead) return;
      const safe = failure instanceof ScenePreferenceError ? failure : error('transport-failed', 'Private scene preference transport failed.');
      lastError = safe.code;for (const row of rows) settle(row, safe);
    } finally {
      if (active === batch) active = null;
      if (!dead && pending.size) schedule();else notifyIdle();
    }
  }
  function savePreference(keyOrUpdate, valueOrOptions, options) {
    const {key, value, signal} = argumentsFor(keyOrUpdate, valueOrOptions, options);
    if (dead) return Promise.reject(error('destroyed', 'Scene preference client is closed.'));
    if (signal?.aborted) return Promise.reject(error('cancelled', 'Scene preference saving was cancelled.'));
    try {if (!storage) throw Error();storage.setItem(key, value);localAvailable = true;} catch {localAvailable = false;}
    if (!privateServer) return localAvailable ? Promise.resolve({ok: true, saved: true, mode: 'local'})
      : Promise.reject(error('storage-unavailable', 'Browser scene preference storage is unavailable.'));
    return new Promise((resolve, reject) => {
      const row = {key, value, signal, resolve, reject, settled: false};
      row.abort = () => {
        if (pending.get(key) === row) pending.delete(key);
        settle(row, error('cancelled', 'Scene preference saving was cancelled.'));
        // A sent request keeps its serialization slot until transport settles:
        // aborting a fetch cannot prove the server did not commit its write.
        notifyIdle();
      };
      signal?.addEventListener('abort', row.abort, {once: true});
      const previous = pending.get(key);
      if (previous) settle(previous, null, {ok: true, saved: false, superseded: true, mode: 'private'});
      pending.set(key, row);schedule();
    });
  }
  function getState() {return {privateServer, mode: privateServer ? 'private' : 'local', nonceReady: Boolean(nonce && !nonceRejected),
    queuedKeys: pending.size, inFlight: Boolean(active), localAvailable, destroyed: dead, lastError};}
  function whenIdle() {if (!active && !pending.size && !scheduled) return Promise.resolve();return new Promise(resolve => idleWaiters.add(resolve));}
  function destroy() {
    if (dead) return;dead = true;nonce = '';nonceRejected = false;
    if (privateServer) eventTarget?.removeEventListener?.(eventName, statusListener);
    for (const row of pending.values()) settle(row, error('destroyed', 'Scene preference client is closed.'));pending.clear();
    if (active) {for (const row of active.rows) settle(row, error('destroyed', 'Scene preference client is closed.'));active.controller.abort();}
    notifyIdle();
  }
  return Object.freeze({savePreference, observeStatus, getState, whenIdle, destroy});
}
