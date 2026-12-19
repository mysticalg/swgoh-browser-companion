import test from 'node:test';
import assert from 'node:assert/strict';
import {createScenePreferenceClient} from '../scene-preference-client.js';
import {SCENE_VIEW_KEY as VIEW, CANTINA_VARIANT_KEY as VARIANT} from '../scene-view-controls.js';

const deferred = () => {let resolve, reject;const promise = new Promise((a, b) => {resolve = a;reject = b;});return {promise, resolve, reject};};
const memory = (values = {}) => {const data = new Map(Object.entries(values)), writes = [];return {data, writes, setItem(key, value) {data.set(key, value);writes.push({key, value});}};};
const context = (url = 'https://private.invalid/game/', meta = '/game/') => ({location: new URL(url), document: {querySelector: () => meta === null ? null : {content: meta}}});
const response = (request, extra = {}) => new Response(JSON.stringify({schema: 1, values: {...extra, ...JSON.parse(request.body).values}}), {status: 200});
const make = options => createScenePreferenceClient({...context(), initialStatus: {nonce: 'fixture-nonce-one'}, storage: memory(), ...options});
test('Ship Hangar enum saves through the existing tiny preference route without account fields', async () => {
  const calls = [], c = make({fetcher: async (url, request) => {calls.push({url, request});return response(request);}});
  await c.savePreference(VIEW, 'ship-hangar');await c.whenIdle();assert.equal(calls.length, 1);
  assert.equal(calls[0].url, '/game/api/browser-settings');assert.deepEqual(JSON.parse(calls[0].request.body), {schema: 1, values: {[VIEW]: 'ship-hangar'}});c.destroy();
});
function statusEvent(target, status, other = {}) {const event = new Event('swgoh:resource-status');event.detail = {status, ...other};target.dispatchEvent(event);}

test('local Windows and non-private modes save only the fixed local enums without any transport or status subscription', async () => {
  for (const ctx of [context('http://127.0.0.1:5185/', null), context('https://mysticalg.github.io/app/', null),
    context('http://private.invalid/game/'), context('https://private.invalid/other/'), context('https://private.invalid/game/', '//outside/')]) {
    const storage = memory({unrelated: 'preserved'});let calls = 0, subscriptions = 0;
    const c = createScenePreferenceClient({...ctx, storage, fetcher: async () => {calls++;throw Error();}, eventTarget: {addEventListener() {subscriptions++;}}});
    assert.equal((await c.savePreference(VIEW, 'roster-room')).mode, 'local');assert.equal((await c.savePreference({key: VARIANT, value: 'classic'})).saved, true);
    assert.equal(calls, 0);assert.equal(subscriptions, 0);assert.equal(storage.data.get('unrelated'), 'preserved');assert.equal(c.getState().nonceReady, false);c.destroy();
  }
});

test('private gate posts a tiny same-origin schema1 subset with the latest in-memory nonce', async () => {
  const calls = [], storage = memory(), c = make({storage, fetcher: async (url, request) => {calls.push({url, request});return response(request, {'swgoh-progress-history-v1': 'preserved server data'});}});
  c.observeStatus({nonce: 'fixture-nonce-latest', profile: {allyCode: '111222333'}});
  const result = await c.savePreference({key: VIEW, value: 'roster-room'});await c.whenIdle();
  assert.equal(result.saved, true);assert.equal(calls.length, 1);const {url, request} = calls[0];
  assert.equal(url, '/game/api/browser-settings');assert.equal(request.method, 'POST');assert.equal(request.mode, 'same-origin');assert.equal(request.credentials, 'same-origin');assert.equal(request.redirect, 'error');assert.equal(request.cache, 'no-store');
  assert.equal(request.headers['X-Companion-Nonce'], 'fixture-nonce-latest');assert.deepEqual(JSON.parse(request.body), {schema: 1, values: {[VIEW]: 'roster-room'}});assert.ok(request.body.length < 256);
  assert.deepEqual(storage.writes, [{key: VIEW, value: 'roster-room'}]);assert.doesNotMatch(JSON.stringify(c.getState()), /fixture-nonce|111222333|preserved server data/);c.destroy();
});

test('bursts coalesce latest per-key values and preserve all other imported preferences', async () => {
  const imports = Object.fromEntries(Array.from({length: 29}, (_, i) => ['existing-import-' + i, 'original-' + i])), server = {...imports}, storage = memory(imports), calls = [];
  const c = make({storage, fetcher: async (url, request) => {calls.push(request);Object.assign(server, JSON.parse(request.body).values);return response(request, server);}});
  const old = c.savePreference(VIEW, 'cantina'), view = c.savePreference(VIEW, 'roster-room'), room = c.savePreference(VARIANT, 'modern');
  assert.equal((await old).superseded, true);await Promise.all([view, room]);await c.whenIdle();
  assert.equal(calls.length, 1);assert.deepEqual(JSON.parse(calls[0].body).values, {[VIEW]: 'roster-room', [VARIANT]: 'modern'});
  for (const [key, value] of Object.entries(imports)) {assert.equal(server[key], value);assert.equal(storage.data.get(key), value);}c.destroy();
});

test('a slow old write cannot finish after a newer write: one transport slot drains before latest values', async () => {
  const first = deferred(), calls = [], server = {};let flights = 0, maximum = 0;
  const c = make({fetcher: async (url, request) => {calls.push(request);flights++;maximum = Math.max(maximum, flights);try {if (calls.length === 1) await first.promise;Object.assign(server, JSON.parse(request.body).values);return response(request);} finally {flights--;}}});
  const old = c.savePreference(VIEW, 'cantina');await Promise.resolve();
  const middle = c.savePreference(VIEW, 'roster-room'), latest = c.savePreference(VIEW, 'cantina'), other = c.savePreference(VARIANT, 'modern');
  assert.equal((await middle).superseded, true);assert.equal(calls.length, 1);first.resolve();await Promise.all([old, latest, other]);await c.whenIdle();
  assert.equal(maximum, 1);assert.equal(calls.length, 2);assert.deepEqual(server, {[VIEW]: 'cantina', [VARIANT]: 'modern'});c.destroy();
});

test('missing or rejected nonce never fetches status or retries a write, even on repeated old account events', async () => {
  const target = new EventTarget(), calls = [], c = make({initialStatus: undefined, eventTarget: target, fetcher: async (url, request) => {calls.push({url, request});return new Response('{}', {status: 403});}});
  await assert.rejects(c.savePreference(VIEW, 'roster-room'), {code: 'nonce-required'});assert.equal(calls.length, 0);
  statusEvent(target, {nonce: 'fixture-rejected-nonce'});await assert.rejects(c.savePreference(VIEW, 'roster-room'), {code: 'nonce-rejected'});assert.equal(calls.length, 1);
  statusEvent(target, {nonce: 'fixture-rejected-nonce', profile: {allyCode: '444555666'}});assert.equal(c.getState().nonceReady, false);
  await assert.rejects(c.savePreference(VARIANT, 'modern'), {code: 'nonce-rejected'});assert.equal(calls.length, 1);
  statusEvent(target, {nonce: 'fixture-new-nonce'});assert.equal(c.getState().nonceReady, true);await c.whenIdle();assert.equal(calls.length, 1);c.destroy();
});

test('old request rejection cannot invalidate a newer nonce received while it was pending', async () => {
  const gate = deferred(), calls = [], c = make({fetcher: async (url, request) => {calls.push(request);if (calls.length === 1) return gate.promise;return response(request);}});
  const first = c.savePreference(VIEW, 'roster-room');const caught = first.catch(e => e.code);await Promise.resolve();
  c.observeStatus({nonce: 'fixture-fresh-nonce'});const next = c.savePreference(VARIANT, 'modern');gate.resolve(new Response('{}', {status: 403}));
  assert.equal(await caught, 'nonce-rejected');assert.equal((await next).saved, true);assert.equal(calls[1].headers['X-Companion-Nonce'], 'fixture-fresh-nonce');assert.equal(c.getState().nonceReady, true);c.destroy();
});

test('network/HTTP/wrong receipt failures reject without undoing a successful local scene selection or leaking private errors', async () => {
  for (const fetcher of [async () => {throw Error('private session diagnostic');}, async () => new Response('{}', {status: 503}),
    async () => new Response('{"schema":1,"values":{}}'), async () => new Response('{"schema":1,"values":{"swgoh-scene-view-v1":"cantina"}}')]) {
    const storage = memory(), c = make({storage, fetcher});
    await assert.rejects(c.savePreference(VIEW, 'roster-room'), e => !e.message.includes('private session') && ['transport-failed', 'http-error', 'acknowledgement-mismatch'].includes(e.code));
    assert.equal(storage.data.get(VIEW), 'roster-room');await c.whenIdle();assert.equal(c.getState().inFlight, false);c.destroy();
  }
});

test('unknown keys, envelopes, case changes and malformed signals reject before any local or remote write', () => {
  const storage = memory(), calls = [], c = make({storage, fetcher: (...args) => calls.push(args)});
  for (const input of [{key: 'nonce', value: 'never-store'}, {key: VIEW, value: 'Cantina'}, {key: VARIANT, value: {}}, {key: VIEW, value: 'cantina', account: '111222333'}, {schema: 1, values: {[VIEW]: 'cantina'}}]) assert.throws(() => c.savePreference(input));
  assert.throws(() => c.savePreference(VIEW, 'cantina', {account: '111222333'}));assert.throws(() => c.savePreference(VIEW, 'cantina', {signal: {}}));
  assert.deepEqual(storage.writes, []);assert.equal(calls.length, 0);c.destroy();
});

test('only raw status nonce is observed; account selection/detail events cause no request or preference change', async () => {
  const target = new EventTarget(), storage = memory(), calls = [], c = make({storage, eventTarget: target, fetcher: async (...args) => calls.push(args)});
  statusEvent(target, {nonce: 'fixture-nonce-one', profile: {allyCode: '111222333', account: 'ignored'}}, {selectedProfile: {nonce: 'do-not-trust-this'}, accountCode: '444555666', all: false});
  statusEvent(target, {profile: {allyCode: '444555666'}});await c.whenIdle();assert.equal(calls.length, 0);assert.deepEqual(storage.writes, []);assert.equal(c.getState().nonceReady, true);
  statusEvent(target, {nonce: 'invalid\nheader'});assert.equal(c.getState().nonceReady, false);c.destroy();
});

test('cancel before dispatch removes only that queued key and never sends it', async () => {
  const calls = [], cancelled = new AbortController(), c = make({fetcher: async (url, request) => {calls.push(request);return response(request);}});
  const pending = c.savePreference(VIEW, 'roster-room', {signal: cancelled.signal}), caught = pending.catch(e => e.code), other = c.savePreference(VARIANT, 'modern');
  cancelled.abort();assert.equal(await caught, 'cancelled');await other;await c.whenIdle();assert.deepEqual(JSON.parse(calls[0].body).values, {[VARIANT]: 'modern'});
  await assert.rejects(c.savePreference(VIEW, 'cantina', {signal: cancelled.signal}), {name: 'AbortError'});c.destroy();
});

test('cancel after send rejects the caller but retains ordering until the old server write settles', async () => {
  const gate = deferred(), cancelled = new AbortController(), calls = [], server = {};
  const c = make({fetcher: async (url, request) => {calls.push(request);if (calls.length === 1) await gate.promise;Object.assign(server, JSON.parse(request.body).values);return response(request);}});
  const first = c.savePreference(VIEW, 'cantina', {signal: cancelled.signal}), caught = first.catch(e => e.code);await Promise.resolve();cancelled.abort();
  assert.equal(await caught, 'cancelled');const second = c.savePreference(VIEW, 'roster-room');await Promise.resolve();assert.equal(calls.length, 1);assert.equal(calls[0].signal.aborted, false);
  gate.resolve();await second;await c.whenIdle();assert.equal(server[VIEW], 'roster-room');assert.equal(calls.length, 2);c.destroy();
});

test('destroy removes the status listener, aborts transport and rejects pending promises without starting another write', async () => {
  const gate = deferred(), calls = [];let attached = 0, removed = 0;const target = new EventTarget();
  const c = make({eventTarget: {addEventListener(...args) {attached++;target.addEventListener(...args);}, removeEventListener(...args) {removed++;target.removeEventListener(...args);}},
    fetcher: async (url, request) => {calls.push(request);return gate.promise;}});
  const active = c.savePreference(VIEW, 'roster-room').catch(e => e.code);await Promise.resolve();const queued = c.savePreference(VARIANT, 'modern').catch(e => e.code);c.destroy();
  assert.equal(await active, 'destroyed');assert.equal(await queued, 'destroyed');assert.equal(removed, attached);assert.equal(calls[0].signal.aborted, true);assert.equal(c.getState().nonceReady, false);
  statusEvent(target, {nonce: 'fixture-after-destroy'});assert.equal(c.getState().nonceReady, false);await assert.rejects(c.savePreference(VIEW, 'cantina'), {code: 'destroyed'});
  gate.resolve(response(calls[0]));await c.whenIdle();assert.equal(calls.length, 1);assert.equal(c.getState().queuedKeys, 0);
});

test('private remote confirmation remains usable when browser storage is blocked; local mode reports its storage failure', async () => {
  const blocked = {setItem() {throw Error('blocked');}}, c = make({storage: blocked, fetcher: async (url, request) => response(request)});
  assert.equal((await c.savePreference(VIEW, 'roster-room')).saved, true);assert.equal(c.getState().localAvailable, false);c.destroy();
  const local = createScenePreferenceClient({...context('http://127.0.0.1:5185/', null), storage: blocked});await assert.rejects(local.savePreference(VIEW, 'cantina'), {code: 'storage-unavailable'});local.destroy();
});
