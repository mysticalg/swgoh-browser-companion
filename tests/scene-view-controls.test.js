import test from 'node:test';
import assert from 'node:assert/strict';
import {createSceneViewController, SCENE_VIEW_KEY, CANTINA_VARIANT_KEY} from '../scene-view-controls.js';

const deferred = () => {let resolve, reject;const promise = new Promise((a, b) => {resolve = a;reject = b;});return {promise, resolve, reject};};
function storage(values = {}) {const data = new Map(Object.entries(values)), writes = [];return {data, writes, getItem: key => data.get(key) ?? null, setItem(key, value) {writes.push({key, value});data.set(key, value);}};}
const ready = {views: {'roster-room': 'ready'}, variants: {modern: 'ready'}};
const acknowledge = async ({view, variant}) => ({view, variant});

test('third Ship Hangar view round-trips without changing explicit room preference and restores only after readiness', async () => {
  const store = storage({[CANTINA_VARIANT_KEY]: 'classic'}), calls = [];
  const c = createSceneViewController({storage: store, capabilities: {...ready, views: {...ready.views, 'ship-hangar': 'ready'}},
    activate: async target => {calls.push(target.view);return acknowledge(target);}});
  for (const view of ['ship-hangar', 'cantina', 'roster-room', 'ship-hangar', 'cantina']) {
    assert.equal((await c.selectView(view)).ok, true);assert.equal(c.getState().view, view);assert.equal(c.getState().variant, 'classic');
  }
  assert.equal(store.data.get(CANTINA_VARIANT_KEY), 'classic');assert.equal(calls.filter(v => v === 'ship-hangar').length, 2);c.destroy();
  const restore = createSceneViewController({storage: storage({[SCENE_VIEW_KEY]: 'ship-hangar', [CANTINA_VARIANT_KEY]: 'classic'}), activate: acknowledge});
  await restore.whenSettled();assert.equal(restore.getState().view, 'cantina');
  restore.setCapabilities({views: {'ship-hangar': 'ready'}});await restore.whenSettled();assert.equal(restore.getState().view, 'ship-hangar');
  assert.equal(restore.getState().message, 'Ship Hangar active.');restore.destroy();
});

test('Modern is the default only after an actual provider is ready, once without retries', async () => {
  const store = storage(), calls = [], controller = createSceneViewController({storage: store, activate: async target => {calls.push(target);return acknowledge(target);}, capabilities: {variants: {modern: 'loading'}}});
  await controller.whenSettled();assert.equal(controller.getState().variant, 'classic');assert.equal(calls.length, 0);assert.match(controller.getState().message, /Modern room loading/);
  controller.setCapabilities({variants: {modern: 'ready'}});await controller.whenSettled();
  assert.equal(controller.getState().variant, 'modern');assert.equal(calls.length, 1);assert.equal(calls[0].reason, 'modern-default');assert.equal(store.data.get(CANTINA_VARIANT_KEY), 'modern');
  controller.setCapabilities({variants: {modern: 'ready'}});await controller.whenSettled();assert.equal(calls.length, 1);controller.destroy();
});

test('explicit saved or newly selected Classic wins over a late Modern default', async () => {
  for (const saved of [true, false]) {
    const store = storage(saved ? {[CANTINA_VARIANT_KEY]: 'classic'} : {}), calls = [];
    const c = createSceneViewController({storage: store, activate: async target => {calls.push(target);return acknowledge(target);}});
    if (!saved) assert.equal((await c.selectVariant('classic')).ok, true);
    c.setCapabilities({variants: {modern: 'ready'}});await c.whenSettled();
    assert.equal(c.getState().variant, 'classic');assert.equal(calls.length, 0);assert.equal(c.getState().explicitVariant, true);c.destroy();
  }
});

test('valid stored Modern stays pending without overwriting it with a Classic fallback', async () => {
  const store = storage({[CANTINA_VARIANT_KEY]: 'modern', unrelated: 'untouched'}), calls = [];
  const c = createSceneViewController({storage: store, activate: async target => {calls.push(target);return acknowledge(target);}});
  await c.whenSettled();assert.equal(c.getState().variant, 'classic');assert.equal(store.writes.length, 0);assert.match(c.getState().message, /Modern room unavailable; Classic remains active/);
  c.setCapabilities({variants: {modern: 'ready'}});await c.whenSettled();assert.equal(c.getState().variant, 'modern');assert.equal(calls.length, 1);assert.equal(store.data.get('unrelated'), 'untouched');c.destroy();
});

test('stored Roster Room restores when its late factory is available without activating a room behind it', async () => {
  const calls = [], c = createSceneViewController({storage: storage({[SCENE_VIEW_KEY]: 'roster-room'}), activate: async target => {calls.push(target);return acknowledge(target);}, capabilities: {views: {'roster-room': 'loading'}, variants: {modern: 'ready'}}});
  await c.whenSettled();assert.equal(c.getState().view, 'cantina');assert.equal(c.getState().variant, 'modern');
  c.setCapabilities({views: {'roster-room': 'ready'}});await c.whenSettled();assert.equal(c.getState().view, 'roster-room');
  const before = calls.length;assert.equal((await c.selectVariant('classic')).ok, false);assert.equal(calls.length, before);
  await c.selectView('cantina');assert.equal(c.getState().view, 'cantina');assert.equal(c.getState().variant, 'modern');c.destroy();
});

test('pending UI retains the actual scene and persists only an exact acknowledgement', async () => {
  const gate = deferred(), store = storage({[CANTINA_VARIANT_KEY]: 'classic'}), c = createSceneViewController({storage: store, activate: () => gate.promise, capabilities: ready});
  const switching = c.selectView('roster-room');assert.equal(c.getState().view, 'cantina');assert.equal(c.getState().pending.view, 'roster-room');assert.equal(store.writes.length, 0);
  gate.resolve({view: 'roster-room', variant: 'classic'});assert.equal((await switching).ok, true);
  assert.equal(c.getState().view, 'roster-room');assert.equal(c.getState().pending, null);assert.equal(store.data.get(SCENE_VIEW_KEY), 'roster-room');c.destroy();
});

test('rejection or wrong actual receipt rolls back selected controls without persisting a fake switch', async () => {
  for (const activate of [async () => {throw Error('internal private diagnostic');}, async () => true, async () => ({view: 'cantina', variant: 'classic'})]) {
    const store = storage({[CANTINA_VARIANT_KEY]: 'classic'}), c = createSceneViewController({storage: store, activate, capabilities: ready});
    assert.equal((await c.selectView('roster-room')).ok, false);assert.equal(c.getState().view, 'cantina');assert.equal(c.getState().pending, null);assert.equal(store.writes.length, 0);assert.match(c.getState().message, /Scene change failed/);assert.doesNotMatch(c.getState().message, /private diagnostic/);c.destroy();
  }
});

test('new selection and generation revoke old work; stale completion cannot persist or change controls', async () => {
  const first = deferred(), second = deferred(), calls = [], store = storage({[CANTINA_VARIANT_KEY]: 'classic'});
  const c = createSceneViewController({storage: store, capabilities: ready, activate: target => {calls.push(target);return calls.length === 1 ? first.promise : second.promise;}});
  const old = c.selectView('roster-room');await Promise.resolve();
  const current = c.selectVariant('modern');await Promise.resolve();assert.equal(calls[0].signal.aborted, true);assert.ok(calls[1].generation > calls[0].generation);
  second.resolve({view: 'cantina', variant: 'modern'});assert.equal((await current).ok, true);
  first.resolve({view: 'roster-room', variant: 'classic'});assert.equal((await old).reason, 'superseded');assert.equal(c.getState().view, 'cantina');assert.equal(c.getState().variant, 'modern');assert.ok(store.writes.every(row => row.value !== 'roster-room'));c.destroy();
});

test('capability loss cancels pending activation and does not spin when a default activation fails', async () => {
  const gate = deferred(), calls = [], c = createSceneViewController({storage: storage(), activate: target => {calls.push(target);return gate.promise;}, capabilities: {variants: {modern: 'ready'}}});
  await Promise.resolve();await Promise.resolve();assert.equal(c.getState().pending.variant, 'modern');
  c.setCapabilities({variants: {modern: 'loading'}});assert.equal(calls[0].signal.aborted, true);assert.equal(c.getState().variant, 'classic');
  gate.resolve({view: 'cantina', variant: 'modern'});await c.whenSettled();assert.equal(c.getState().variant, 'classic');c.destroy();
  let count = 0;const failed = createSceneViewController({storage: storage(), activate: async () => {count++;throw Error();}, capabilities: ready});
  await failed.whenSettled();failed.setCapabilities({variants: {modern: 'ready'}});await failed.whenSettled();assert.equal(count, 1);failed.destroy();
});

test('private saves serialize exact two-key updates and cannot roll back an already active scene', async () => {
  const remote = [], gate = deferred(), c = createSceneViewController({storage: storage({[CANTINA_VARIANT_KEY]: 'classic'}), capabilities: ready, activate: acknowledge,
    savePreference: async value => {remote.push(value);if (remote.length === 1) await gate.promise;}});
  await c.selectView('roster-room');await c.selectView('cantina');await c.selectVariant('modern');assert.equal(c.getState().variant, 'modern');
  assert.equal(remote.length, 1);gate.resolve();await c.whenSettled();assert.ok(remote.length >= 3);assert.ok(remote.every(row => Object.keys(row).sort().join() === 'key,value' && [SCENE_VIEW_KEY, CANTINA_VARIANT_KEY].includes(row.key)));
  assert.deepEqual(remote.at(-1), {key: CANTINA_VARIANT_KEY, value: 'modern'});c.destroy();
  const failure = createSceneViewController({storage: null, activate: acknowledge, capabilities: ready, savePreference: async () => false});
  await failure.whenSettled();assert.equal(failure.getState().variant, 'modern');assert.equal(failure.getState().persistence.remote, 'failed');assert.match(failure.getState().message, /private preference saving failed/);failure.destroy();
});

test('malformed local values are ignored, blocked storage remains usable, and account scope is absent', async () => {
  const c = createSceneViewController({storage: storage({[SCENE_VIEW_KEY]: '{"account":"secret"}', [CANTINA_VARIANT_KEY]: 'MODERN'}), activate: acknowledge});
  await c.whenSettled();assert.equal(c.getState().view, 'cantina');assert.equal(c.getState().preferredVariant, null);assert.throws(() => c.request({account: '111222333'}));assert.throws(() => c.request({view: 'battle'}));assert.throws(() => c.setCapabilities({views: {unknown: 'ready'}}));c.destroy();
  const blocked = createSceneViewController({storage: {getItem() {throw Error();}, setItem() {throw Error();}}, activate: acknowledge});
  await blocked.selectVariant('classic');assert.equal(blocked.getState().persistence.local, 'unavailable');blocked.destroy();
});

test('destroy aborts work, removes subscribers, and suppresses late writes and callbacks', async () => {
  const gate = deferred(), store = storage({[CANTINA_VARIANT_KEY]: 'classic'}), states = [], remote = [];
  const c = createSceneViewController({storage: store, capabilities: ready, activate: () => gate.promise, savePreference: value => remote.push(value)});
  const off = c.subscribe(value => states.push(value));off();const pending = c.selectView('roster-room');await Promise.resolve();const before = states.length;c.destroy();
  gate.resolve({view: 'roster-room', variant: 'classic'});assert.equal((await pending).reason, 'superseded');assert.equal(states.length, before);assert.equal(store.writes.length, 0);assert.equal(remote.length, 0);assert.equal(c.getState().destroyed, true);assert.equal((await c.selectView('cantina')).reason, 'destroyed');
});

test('an automatic activation superseded before dispatch never calls the renderer', async () => {
  const calls = [], c = createSceneViewController({storage: storage(), activate: async target => {calls.push(target);return acknowledge(target);}, capabilities: ready});
  await Promise.resolve();assert.equal(c.getState().pending.variant, 'modern');
  await c.selectVariant('classic');await c.whenSettled();assert.equal(calls.length, 0);assert.equal(c.getState().variant, 'classic');c.destroy();
});

test('reentry restores only the persisted two enums and cannot carry account input into activation', async () => {
  const store = storage({[CANTINA_VARIANT_KEY]: 'classic'}), calls = [];
  const first = createSceneViewController({storage: store, capabilities: ready, activate: acknowledge});
  await first.selectView('roster-room');first.destroy();
  const second = createSceneViewController({storage: store, capabilities: ready, initial: {view: 'cantina', variant: 'classic', account: 'must-not-propagate'}, activate: async target => {calls.push(target);return acknowledge(target);}});
  await second.whenSettled();assert.equal(second.getState().view, 'roster-room');assert.equal(calls.length, 1);assert.deepEqual(calls[0].previous, {view: 'cantina', variant: 'classic'});
  assert.throws(() => second.request(7));assert.throws(() => second.request([]));assert.throws(() => second.request({view: 'cantina'}, {reason: {account: 'invalid'}}));second.destroy();
});
