import test from 'node:test';
import assert from 'node:assert/strict';
import {createCantinaActivationArrivals} from '../cantina-activation-arrivals.js';

const A = '111222333', B = '444555666', START = 1800000000000;
const unit = (definition, instanceId = definition.toLowerCase(), extra = {}) => ({definition, instanceId, definitionId: `${definition}:SEVEN_STAR`, ...extra});
const catalogue = () => ({units: {A: {type: 1}, B: {type: 1}, C: {type: 1}, D: {type: 1}, SHIP: {type: 2}}});
function setup(options = {}) {
  let time = START;
  const types = catalogue(), storageValues = new Map();
  const storage = {getItem: key => storageValues.get(key) ?? null, setItem: (key, value) => storageValues.set(key, value)};
  const api = createCantinaActivationArrivals({clock: () => time, catalogue: types, storage, ...options});
  const frame = (revision, roster, account = A, at = time / 1000, extra = {}) => ({source: 'confirmed-snapshot', confirmed: true,
    profile: {allyCode: account, snapshotRevision: revision, syncedAt: at, roster, rosterCount: roster.length, ...extra}});
  const ready = row => ({source: {confirmed: true, account: row.account, definition: row.definition, instanceId: row.instanceId, revision: row.proofRevision},
    model: {ready: true, verified: true, definition: row.definition, modelKey: `exact-${row.definition}`},
    walk: {ready: true, verified: true, definition: row.definition, modelKey: `exact-${row.definition}`, id: `native-evidence-${row.definition}`},
    door: {ready: true, verified: true, id: 'owner-verified-door'}, path: {ready: true, verified: true, id: `owner-safe-path-${row.instanceId}`}});
  return {api, frame, ready, types, storage, storageValues, advance: delta => time += delta, time: () => time,
    observe: (...args) => api.observe(frame(...args))[0], command: () => api.next({availableMovers: 1, readiness: ready})};
}
function finish(api, command) {assert.equal(api.acknowledge(command.token, {accepted: true, actorKey: `owned:${command.account}:${command.instanceId}`}), true);assert.equal(api.complete(command.token), true);}

test('silent baseline → confirmed new owned unit → exact readiness → one completed entrance', () => {
  const s = setup();
  assert.equal(s.observe('r1', [unit('A')]).baseline, true);
  assert.equal(s.api.inspect().entries.length, 0);
  s.advance(1000); assert.equal(s.observe('r2', [unit('A'), unit('B')]).queued, 1);
  assert.equal(s.api.next({availableMovers: 0, readiness: () => assert.fail('No asset work without mover budget')}), null);
  assert.equal(s.api.inspect().blockingReason, 'global-mover-budget');
  assert.equal(s.api.next({availableMovers: 1, readiness: row => ({...s.ready(row), model: {ready: false}})}), null);
  assert.equal(s.api.inspect().entries[0].reason, 'exact-model-not-ready');
  const command = s.command(); assert.equal(command.definition, 'B'); assert.equal(command.instanceId, 'b');
  assert.equal(command.source, 'confirmed-owned-addition'); assert.equal(s.command(), null);
  assert.equal(s.api.complete(command.token), false); // A reservation is not a completed walk.
  finish(s.api, command);
  assert.equal(s.api.complete(command.token), false);
  assert.equal(s.observe('r2', [unit('A'), unit('B')]).reason, 'snapshot-replay');
  s.advance(1000); s.observe('r3', [unit('A'), unit('B', 'b', {level: 85, stars: 7, gear: 13})]);
  assert.equal(s.command(), null); assert.equal(s.api.inspect().entries.length, 1);
  assert.equal(s.api.inspect().entries[0].status, 'completed');
});

test('confirmed activation receipt waits for subsequent exact owned-roster proof', () => {
  const s = setup(); s.observe('r1', [unit('A')]); s.advance(1000);
  const receipt = {source: 'confirmed-character-activation', confirmed: true, allyCode: A, eventId: 'activation-1', definition: 'B', instanceId: 'new-b', observedAt: s.time() / 1000};
  assert.equal(s.api.observe(receipt)[0].reason, 'subsequent-roster-proof-required');
  assert.equal(s.command(), null); assert.equal(s.api.inspect().entries.length, 0);
  assert.equal(s.api.observe(receipt)[0].reason, 'receipt-replay');
  s.advance(1000); s.observe('r2', [unit('A')]); assert.equal(s.command(), null);
  s.advance(1000); s.observe('r3', [unit('A'), unit('B', 'new-b')]);
  const command = s.command(); assert.equal(command.source, 'confirmed-character-activation');
  assert.equal(command.receiptId, 'activation-1'); assert.equal(command.instanceId, 'new-b');
  assert.equal(s.api.inspect().receipts[0].status, 'matched'); finish(s.api, command);
});

test('receipt alone, stale receipt and an already-owned activation never invent an entrance', () => {
  const s = setup();
  const receipt = {source: 'confirmed-character-activation', confirmed: true, allyCode: A, eventId: 'activation-1', definition: 'B', instanceId: 'b', observedAt: s.time() / 1000};
  assert.equal(s.api.observe(receipt)[0].reason, 'account-baseline-required');
  s.observe('r1', [unit('A'), unit('B')]);
  assert.equal(s.api.observe(receipt)[0].reason, 'already-owned-baseline');
  assert.equal(s.command(), null);
  assert.equal(s.api.observe({...receipt, eventId: 'old', definition: 'C', instanceId: 'c', observedAt: (s.time() - 700000) / 1000})[0].reason, 'stale-or-future-activation');
});

test('a different roster instance cannot be attributed to a pending receipt', () => {
  const s = setup(); s.observe('r1', [unit('A')]); s.advance(1000);
  s.api.observe({source: 'confirmed-character-activation', confirmed: true, allyCode: A, eventId: 'receipt-b', definition: 'B', instanceId: 'receipt-instance', observedAt: s.time() / 1000});
  s.advance(1000); s.observe('r2', [unit('A'), unit('B', 'actual-owned-instance')]);
  const command = s.command();
  assert.equal(command.instanceId, 'actual-owned-instance'); assert.equal(command.source, 'confirmed-owned-addition');
  assert.equal(command.receiptId, null); assert.equal(s.api.inspect().receipts[0].status, 'waiting');
});

test('upgrades, existing-definition instance changes, shards, ships, loans and previews are not new characters', () => {
  const s = setup(); s.observe('r1', [unit('A')]); s.advance(1000);
  s.observe('r2', [unit('A', 'a', {definitionId: 'A:FIVE_STAR', stars: 5, level: 60}), unit('SHIP'), unit('B', 'borrowed-b', {loaned: true}), unit('C', 'preview-c', {preview: true})]);
  assert.equal(s.api.inspect().entries.length, 0);
  s.advance(1000); s.observe('r3', [unit('A', 'new-a-instance')], A, undefined, {inventoryItems: [{id: 'B', category: 'UnitShards', quantity: 1000}]});
  assert.equal(s.api.inspect().entries.length, 0);
  assert.equal(s.command(), null);
});

test('missing true instance/type/complete source and log summaries do not establish an arrival', () => {
  const s = setup(); s.observe('r1', [unit('A')]); s.advance(1000);
  const invalid = [s.frame('r2', [unit('A'), {definition: 'B'}]), s.frame('r2', [unit('A'), unit('B')], A, undefined, {rosterCount: 99}),
    s.frame('r2', [unit('A'), unit('B')], A, undefined, {rosterPartial: true}), s.frame('r2', [unit('A'), unit('B')], A, undefined, {inspectionCached: true}),
    {...s.frame('r2', [unit('A'), unit('B')]), confirmed: false}, {source: 'log', message: 'Unlocked B'},
    {source: 'confirmed-snapshot', confirmed: true, account: {allyCode: A, rosterConfirmed: true, ownedDefinitions: ['A', 'B']}}];
  for (const frame of invalid) assert.equal(s.api.observe(frame)[0].accepted, false);
  assert.equal(s.api.inspect().entries.length, 0);
  s.observe('r2', [unit('A'), unit('UNKNOWN')]); assert.equal(s.api.inspect().entries.length, 0);
  s.types.units.UNKNOWN = {type: 1}; s.advance(1000); s.observe('r3', [unit('A'), unit('UNKNOWN')]);
  assert.equal(s.api.inspect().entries.length, 0); // Classifying an old member is not a fresh activation.
});

test('wrong source/model/rig/walk/door/path keep explicit waiting state without substitution', () => {
  const s = setup(); s.observe('r1', [unit('A')]); s.advance(1000); s.observe('r2', [unit('A'), unit('B')]);
  for (const [field, change, reason] of [
    ['source', {account: B}, 'source-identity-not-ready'], ['source', {instanceId: 'wrong'}, 'source-identity-not-ready'],
    ['model', {definition: 'A'}, 'exact-model-not-ready'], ['model', {verified: false}, 'exact-model-not-ready'],
    ['walk', {modelKey: 'arbitrary-supported-rig'}, 'exact-walk-not-ready'], ['walk', {verified: false}, 'exact-walk-not-ready'],
    ['door', {verified: false}, 'verified-door-not-ready'], ['path', {ready: false}, 'safe-path-not-ready'],
  ]) {
    assert.equal(s.api.next({availableMovers: 2, readiness: row => {const resource = s.ready(row);resource[field] = {...resource[field], ...change};return resource;}}), null);
    assert.equal(s.api.inspect().entries[0].reason, reason);
  }
  assert.equal(s.api.inspect().active, null);
});

test('account scope and generation changes require cleanup before another actor can enter', () => {
  const s = setup(); s.api.observe([s.frame('a1', [unit('A')]), s.frame('b1', [unit('A')], B)]);s.advance(1000);
  s.api.observe([s.frame('a2', [unit('A'), unit('B', 'same-native-id')]), s.frame('b2', [unit('A'), unit('B', 'same-native-id')], B)]);
  s.api.switchGeneration('scene-1', [A]); const first = s.command(); assert.equal(first.account, A);
  s.api.acknowledge(first.token, {accepted: true, actorKey: 'account-a-new-b'});
  const cleanup = s.api.switchGeneration('scene-2', [B]); assert.equal(cleanup.command, 'cancel-arrival'); assert.equal(cleanup.actorKey, 'account-a-new-b');
  assert.equal(s.api.complete(first.token), false); assert.equal(s.api.acknowledge(first.token, {accepted: true, actorKey: 'old'}), false);
  assert.equal(s.command().command, 'cancel-arrival'); assert.equal(s.api.cancel(first.token), false);
  assert.equal(s.api.cancel(first.token, {released: true}), true);
  const second = s.command(); assert.equal(second.account, B); assert.notEqual(first.id, second.id);finish(s.api, second);
  s.api.switchGeneration('scene-3', [A]); const retried = s.command(); assert.equal(retried.account, A);assert.notEqual(retried.token, first.token);finish(s.api, retried);
  assert.equal(s.api.inspect().entries.filter(row => row.status === 'completed').length, 2);
});

test('unsupported older rows do not starve a later ready arrival; only one is in flight', () => {
  const s = setup({maxPending: 1}); s.observe('r1', [unit('A')]); s.advance(1000);s.observe('r2', [unit('A'), unit('B'), unit('C')]);
  assert.deepEqual(s.api.inspect().entries.map(row => row.status), ['waiting', 'deferred']);
  const command = s.api.next({availableMovers: 2, readiness: row => {const resources = s.ready(row);if (row.definition === 'B') resources.walk.ready = false;return resources;}});
  assert.equal(command.definition, 'C');assert.equal(s.api.inspect().entries.find(row => row.definition === 'B').reason, 'exact-walk-not-ready');assert.equal(s.command(), null);finish(s.api, command);
  const next = s.command();assert.equal(next.definition, 'B');finish(s.api, next);
});

test('capacity refusal does not consume an unqueued addition or its snapshot revision', () => {
  const s = setup({maxEntries: 1});s.observe('r1', [unit('A')]);s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);
  s.advance(1000);const held = s.frame('r3', [unit('A'), unit('B'), unit('C')]);
  assert.deepEqual(s.api.observe(held)[0], {accepted: false, deferred: true, reason: 'arrival-ledger-capacity', additions: 1});
  finish(s.api, s.command());
  assert.equal(s.api.observe(held)[0].queued, 1);assert.equal(s.api.inspect().entries.length, 1);assert.equal(s.command().definition, 'C');
});

test('completed replay never returns after terminal-ledger compaction', () => {
  const s = setup({maxEntries: 1});s.observe('r1', [unit('A')]);s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);finish(s.api, s.command());
  s.advance(1000);s.observe('r3', [unit('A'), unit('B'), unit('C')]);finish(s.api, s.command());
  s.advance(1000);s.observe('r4', [unit('A'), unit('B'), unit('C')]);assert.equal(s.command(), null);
  assert.equal(s.api.inspect().entries.length, 1);
});

test('reload deduplicates completed events and silently baselines offline additions', () => {
  const s = setup();s.observe('r1', [unit('A')]);s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);finish(s.api, s.command());
  const reload = createCantinaActivationArrivals({clock: s.time, catalogue: s.types, storage: s.storage});
  assert.equal(reload.observe(s.frame('r3', [unit('A'), unit('B'), unit('C')]))[0].baseline, true);
  assert.equal(reload.next({availableMovers: 2, readiness: s.ready}), null);
  assert.equal(reload.inspect().entries.length, 1);assert.equal(reload.inspect().entries[0].status, 'completed');
  s.advance(1000);reload.observe(s.frame('r4', [unit('A'), unit('B'), unit('C'), unit('D')]));
  assert.equal(reload.next({availableMovers: 1, readiness: s.ready}).definition, 'D');
});

test('saved pending disposition resumes only after a fresh exact roster, not restored resources', () => {
  const s = setup();s.observe('r1', [unit('A')]);s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);
  const original = s.command();s.api.acknowledge(original.token, {accepted: true, actorKey: 'old-generation-actor'});
  const reload = createCantinaActivationArrivals({clock: s.time, catalogue: s.types, savedLedger: s.api.exportLedger()});
  let readinessCalls = 0;
  assert.equal(reload.next({availableMovers: 1, readiness: row => {readinessCalls++;return s.ready(row);}}), null);
  assert.equal(readinessCalls, 0);assert.equal(reload.inspect().entries[0].reason, 'fresh-roster-proof-required');
  reload.observe(s.frame('r2', [unit('A'), unit('B')]));
  const resumed = reload.next({availableMovers: 1, readiness: s.ready});assert.equal(resumed.definition, 'B');
  assert.notEqual(resumed.token, original.token);assert.equal(resumed.actorKey, null);
});

test('a saved confirmed activation awaiting roster proof survives reload without replaying unrelated baseline members', () => {
  const s = setup();s.observe('r1', [unit('A')]);s.advance(1500);
  s.api.observe({source: 'confirmed-character-activation', confirmed: true, allyCode: A, eventId: 'activation-before-reload', definition: 'B', instanceId: 'new-b', observedAt: s.time() / 1000});
  const reload = createCantinaActivationArrivals({clock: s.time, catalogue: s.types, savedLedger: s.api.exportLedger()});
  // GetInitialData syncedAt has whole-second precision in the current producer.
  reload.observe(s.frame('r2', [unit('A'), unit('B', 'new-b'), unit('C')], A, Math.floor(s.time() / 1000)));
  const command = reload.next({availableMovers: 1, readiness: s.ready});
  assert.equal(command.definition, 'B');assert.equal(command.receiptId, 'activation-before-reload');
  assert.equal(reload.inspect().entries.length, 1);finish(reload, command);
});

test('stale pending rows expire and active expiry requires explicit actor release', () => {
  const s = setup({maxAgeMs: 2000});s.observe('r1', [unit('A')]);s.advance(100);s.observe('r2', [unit('A'), unit('B')]);
  const command = s.command();s.api.acknowledge(command.token, {accepted: true, actorKey: 'actor-b'});
  s.advance(2001);
  assert.equal(s.command().command, 'cancel-arrival');assert.equal(s.api.inspect().blockingReason, 'awaiting-owner-release');
  assert.equal(s.api.complete(command.token), false);assert.equal(s.api.cancel(command.token, {released: true}), true);
  assert.equal(s.api.inspect().entries[0].status, 'expired');assert.equal(s.command(), null);
  s.observe('r3', [unit('A'), unit('B')]);assert.equal(s.command(), null);
});

test('reservation timeout cannot release a mover behind the owner’s back', () => {
  const s = setup({reservationTimeoutMs: 100});s.observe('r1', [unit('A')]);s.advance(10);s.observe('r2', [unit('A'), unit('B')]);
  const command = s.command();s.advance(101);
  const cleanup = s.command();assert.equal(cleanup.reason, 'reservation-timeout');assert.equal(cleanup.token, command.token);
  assert.equal(s.api.acknowledge(command.token, {accepted: true, actorKey: 'late'}), false);
  s.api.cancel(command.token, {released: true});const retried = s.command();assert.notEqual(retried.token, command.token);
});

test('reserved slots and completion identities cannot be reassigned to another account/actor', () => {
  const s = setup();s.observe('r1', [unit('A')]);s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);
  const command = s.api.next({availableMovers: 1, readiness: s.ready, reserveActor: () => ({id: 'source-slot', actorKey: 'exact-actor'})});
  assert.equal(command.slotId, 'source-slot');assert.equal(command.actorKey, 'exact-actor');
  assert.equal(s.api.acknowledge(command.token, {accepted: true, actorKey: 'wrong-actor'}), false);
  assert.equal(s.api.acknowledge(command.token, {accepted: true}), true);
  for (const identity of [{account: B}, {definition: 'C'}, {instanceId: 'c'}, {actorKey: 'wrong'}]) assert.equal(s.api.complete(command.token, identity), false);
  assert.equal(s.api.complete(command.token, {account: A, definition: 'B', instanceId: 'b', actorKey: 'exact-actor'}), true);
});

test('later authoritative loss of exact roster proof cancels an active entrance safely', () => {
  const s = setup();s.observe('r1', [unit('A')]);s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);
  const command = s.command();s.api.acknowledge(command.token, {accepted: true, actorKey: 'actor-b'});
  s.advance(1000);s.observe('r3', [unit('A')]);
  assert.equal(s.command().reason, 'owned-roster-proof-lost');s.api.cancel(command.token, {released: true});
  assert.equal(s.command(), null);assert.equal(s.api.inspect().entries[0].reason, 'fresh-roster-proof-required');
});

test('malformed or unavailable persistence is explicit and cannot replay an initial roster', () => {
  const bad = setup({savedLedger: {version: 1, session: 'must-not-import'}});
  assert.equal(bad.api.inspect().restoreError, 'invalid-or-unreadable-ledger');bad.observe('r1', [unit('A'), unit('B')]);assert.equal(bad.command(), null);
  const broken = setup({storage: {getItem() {throw Error('private');}, setItem() {throw Error('private');}}});
  broken.observe('r1', [unit('A')]);assert.equal(broken.api.inspect().persistenceError, 'storage-write-failed');
  assert.equal(JSON.stringify(broken.api.exportLedger()).includes('private'), false);
});

test('account, known-identity, receipt and observation batch capacities are bounded and explicit', () => {
  const s = setup({maxAccounts: 1, maxKnown: 2, maxReceipts: 1});s.observe('r1', [unit('A')]);
  assert.equal(s.observe('b1', [unit('A')], B).reason, 'account-capacity');
  s.advance(1000);s.observe('r2', [unit('A'), unit('B')]);
  assert.equal(s.observe('r3', [unit('A', 'another-a'), unit('B')]).reason, 'known-identity-capacity');
  assert.equal(s.api.observe([s.frame('x', [unit('A')]), s.frame('y', [unit('A')]), s.frame('z', [unit('A')])])[0].reason, 'observation-batch-capacity');
  const receipt = definition => ({source: 'confirmed-character-activation', confirmed: true, allyCode: A, eventId: `activate-${definition}`, definition, instanceId: definition.toLowerCase(), observedAt: s.time() / 1000});
  assert.equal(s.api.observe(receipt('C'))[0].accepted, true);assert.equal(s.api.observe(receipt('D'))[0].reason, 'receipt-capacity');
});
