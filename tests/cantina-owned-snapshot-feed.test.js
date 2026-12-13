import test from 'node:test';
import assert from 'node:assert/strict';
import {createCantinaOwnedSnapshotFeed} from '../cantina-owned-snapshot-feed.js';

const A = '111222333', B = '444555666', epoch = 'abcdef0123456789abcdef0123456789';
const catalogue = {units: {VADER: {type: 1}, REY: {type: 1}, XWING: {type: 2}, AHSOKA: {type: 1}}};
const unit = (definition, instanceId = definition + '-instance') => ({definition, instanceId, definitionId: definition + ':SEVEN_STAR', stars: 7});
const profile = (allyCode = A, revision = 1, units = [unit('VADER')], extra = {}) => ({allyCode,
  snapshotRevision: `${epoch}:${revision}`, syncedAt: 100 + revision, rosterCount: units.length, roster: units, ...extra});
const detail = (...rows) => ({all: false, accountCode: A, status: {savedAccounts: [{allyCode: A}, {allyCode: B}],
  accountBalances: {accounts: rows}, token: 'DO-NOT-COPY'}, selectedProfile: null});
const feed = options => createCantinaOwnedSnapshotFeed({catalogue, eventTarget: null, ...options});

test('all saved accounts are independently baselined, with only exact native identities copied', () => {
  const f = feed(), data = detail(profile(), profile(B, 1, [unit('REY'), unit('XWING')]));
  data.status.accountBalances.accounts[0].name = 'DO-NOT-COPY';
  data.status.accountBalances.accounts[0].roster[0].shards = 999;
  const result = f.update(data);
  assert.equal(result.frames.length, 2);
  for (const frame of result.frames) {
    assert.equal(frame.continuity.baseline, true);
    assert.equal(frame.continuity.kind, 'baseline');
    assert.equal(frame.source, 'confirmed-snapshot');
    assert.equal(frame.profile.rosterComplete, true);
    assert.equal(Object.isFrozen(frame.profile.roster[0]), true);
  }
  assert.equal(result.frames[1].profile.roster[1].type, 2);
  assert.equal(JSON.stringify(result).includes('DO-NOT-COPY'), false);
  assert.equal(JSON.stringify(result).includes('shards'), false);
  assert.equal(f.getLatest(A).profile.allyCode, A);
});

test('new complete observations are continuous; repeated polls, upgrades and scope changes cannot fabricate identities', () => {
  const f = feed(), initial = profile(); f.update(detail(initial));
  assert.equal(f.update(detail(initial)).frames.length, 0);
  const upgraded = profile(A, 2, [{...unit('VADER'), level: 85, relic: 7}]);
  const update = f.update({...detail(upgraded), all: true});
  assert.equal(update.frames[0].continuity.kind, 'continuous');
  assert.deepEqual(update.frames[0].profile.roster, f.getLatest(A).profile.roster);
  const activated = f.update(detail(profile(A, 3, [unit('VADER'), unit('REY')])));
  assert.equal(activated.frames[0].profile.rosterCount, 2);
  assert.equal(activated.frames[0].continuity.baseline, false);
  for (let i = 0; i < 80; i++) assert.equal(f.update(detail(profile(A, 3, [unit('REY'), unit('VADER')]))).frames.length, 0);
  const reload = feed().update(detail(profile(A, 3, [unit('VADER'), unit('REY')])));
  assert.equal(reload.frames[0].continuity.baseline, true);
});

test('same-read balance provenance wins over deliberately older foreground quest provenance', () => {
  const f = feed(), value = profile(A, 1, [unit('REY')], {balanceRevision: `${epoch}:3`, balanceSyncedAt: 103});
  const data = detail(value); data.status.profile = profile(A, 2, [unit('VADER')]);
  const frame = f.update(data).frames[0];
  assert.equal(frame.profile.snapshotRevision, `${epoch}:3`);
  assert.equal(frame.profile.syncedAt, 103);
  assert.equal(frame.profile.roster[0].definition, 'REY');
  assert.equal(frame.provenance.revisionField, 'balanceRevision');
  const olderBalance = profile(A, 4, [unit('REY')], {balanceRevision: `${epoch}:2`, balanceSyncedAt: 102});
  assert.equal(f.update(detail(olderBalance)).frames[0].profile.snapshotRevision, `${epoch}:4`);
});

test('partial/newer missing identity observations break continuity and force a silent rebaseline', () => {
  for (const extra of [{rosterPartial: true}, {inspectionPartial: true}, {preview: true}, {isOpponent: true}, {rosterCount: 2}]) {
    const f = feed(); f.update(detail(profile()));
    const result = f.update(detail(profile(A, 2, [unit('VADER')], extra)));
    assert.equal(result.frames.length, 0); assert.equal(result.gaps.length, 1); assert.equal(f.getLatest(A), null);
    assert.equal(f.update(detail(profile(A, 2, [unit('VADER')], extra))).gaps.length, 0);
    const restored = f.update(detail(profile(A, 3, [unit('VADER'), unit('REY')]))).frames[0];
    assert.equal(restored.continuity.kind, 'rebaseline'); assert.equal(restored.continuity.baseline, true);
    assert.equal(restored.continuity.generation, 1);
  }
});

test('newer incomplete source cannot be hidden behind an older complete copy', () => {
  const f = feed(); f.update(detail(profile()));
  const value = detail(profile(A, 3, [unit('VADER')], {rosterPartial: true}));
  value.status.profile = profile(A, 2);
  assert.equal(f.update(value).frames.length, 0);
  assert.equal(f.getLatest(A), null);
});

test('a pre-gap cached complete revision cannot rearm arrival comparison before a genuinely newer complete sample', () => {
  const f = feed(), first = profile(); f.update(detail(first));
  f.update(detail(profile(A, 3, [unit('VADER')], {rosterPartial: true})));
  for (const stale of [first, profile(A, 2, [unit('VADER')])]) {
    const result = f.update(detail(stale));
    assert.equal(result.frames.length, 0); assert.equal(f.getLatest(A), null);
    assert.equal(result.ignored[0].reason, 'waiting-for-new-complete-source');
  }
  const next = f.update(detail(profile(A, 4, [unit('VADER'), unit('REY')]))).frames[0];
  assert.equal(next.continuity.kind, 'rebaseline'); assert.equal(next.continuity.baseline, true);
  assert.equal(f.update(detail(profile(A, 5, [unit('VADER'), unit('REY')]))).frames[0].continuity.kind, 'continuous');
});

test('old responses, old partial data and replayed revisions are ignored without disrupting continuity', () => {
  const f = feed(); f.update(detail(profile(A, 3)));
  const old = f.update(detail(profile(A, 2, [unit('VADER')], {rosterPartial: true})));
  assert.equal(old.gaps.length, 0); assert.equal(old.ignored[0].reason, 'older-or-replayed-source');
  assert.equal(f.update(detail(profile(A, 4))).frames[0].continuity.kind, 'continuous');
  assert.equal(f.update(detail(profile(A, 3, [unit('VADER')], {syncedAt: 999}))).frames.length, 0);
  assert.equal(f.getLatest(A).profile.snapshotRevision, `${epoch}:4`);
});

test('same-second native counters have verified ordering; different epochs with different contents are ambiguous', () => {
  const f = feed(), data = detail(profile(A, 2, [unit('VADER')], {syncedAt: 105}));
  data.status.profile = profile(A, 3, [unit('REY')], {syncedAt: 105});
  assert.equal(f.update(data).frames[0].profile.roster[0].definition, 'REY');
  const old = f.update(detail(profile(A, 2, [unit('VADER')], {syncedAt: 105})));
  assert.equal(old.frames.length, 0); assert.equal(old.gaps.length, 0);
  const conflict = detail(profile(A, 4, [unit('VADER')], {syncedAt: 106}));
  conflict.status.profile = profile(A, 1, [unit('REY')], {snapshotRevision: '0123456789abcdef0123456789abcdef:1', syncedAt: 106});
  assert.equal(f.update(conflict).gaps[0].reason, 'ambiguous-same-time-observations');
});

test('a known older native sequence stays old after the replay window expires, even with a later clock stamp', () => {
  const f = feed();
  for (let i = 1; i <= 80; i++) f.update(detail(profile(A, i)));
  const replay = f.update(detail(profile(A, 1, [unit('VADER'), unit('REY')], {syncedAt: 999})));
  assert.equal(replay.frames.length, 0); assert.equal(replay.gaps.length, 0);
  assert.equal(replay.ignored[0].reason, 'older-or-replayed-source');
  assert.equal(f.getLatest(A).profile.snapshotRevision, `${epoch}:80`);
  assert.equal(f.update(detail(profile(A, 81))).frames[0].continuity.kind, 'continuous');
});

test('same revision with changed content and exact instance rebinding are explicit identity gaps', () => {
  const f = feed(); f.update(detail(profile()));
  const conflict = f.update(detail(profile(A, 1, [unit('REY')])));
  assert.equal(conflict.gaps[0].reason, 'source-revision-content-conflict');
  const rebind = f.update(detail(profile(A, 2, [unit('REY', 'VADER-instance')])));
  assert.equal(rebind.gaps[0].reason, 'native-instance-identity-conflict');
});

test('missing, duplicated, foreign and non-native identities cannot establish an absence baseline', () => {
  const invalid = [
    [{definition: 'VADER'}], [unit('VADER'), unit('VADER', 'other')], [unit('VADER'), unit('REY', 'VADER-instance')],
    [{...unit('VADER'), definitionId: 'REY:SEVEN_STAR'}], [{...unit('VADER'), loaned: true}],
    [{...unit('VADER'), borrowed: true}], [{...unit('VADER'), temporary: true}], [{...unit('VADER'), npc: true}],
    [{...unit('VADER'), owned: false}], [unit('UNKNOWN')], [{...unit('VADER'), type: 2}],
    [{...unit('VADER'), instanceId: 'bad\nidentity'}], [{...unit('VADER'), stars: 0}], [{...unit('VADER'), stars: undefined}],
  ];
  for (const roster of invalid) {
    const f = feed(); assert.equal(f.update(detail(profile(A, 1, roster))).frames.length, 0);
    assert.equal(f.update(detail(profile(A, 2))).frames[0].continuity.kind, 'baseline');
  }
  const f = feed(); assert.equal(f.update(detail(profile(A, 1, []))).frames.length, 0);
  assert.equal(f.update(detail(profile(A, 2, [], {rosterComplete: true}))).frames[0].profile.rosterCount, 0);
});

test('cached inspections cannot create live arrivals or replace the normal resource source', () => {
  const f = feed(); f.update(detail(profile()));
  const data = detail(profile(A, 2)); data.selectedProfile = profile(A, 3, [unit('VADER'), unit('REY')], {inspectionCached: true});
  assert.equal(f.update(data).frames[0].profile.rosterCount, 1);
  const onlyCached = detail(); onlyCached.selectedProfile = data.selectedProfile;
  assert.equal(f.update(onlyCached).frames.length, 0);
  assert.equal(f.getLatest(A), null);
});

test('saved-account removal, missing status and account switching have separate bounded baselines', () => {
  const f = feed(); f.update(detail(profile(), profile(B, 1, [unit('REY')])));
  const onlyA = detail(profile()); onlyA.status.savedAccounts.pop();
  assert.equal(f.update(onlyA).gaps[0].reason, 'account-no-longer-saved'); assert.equal(f.getLatest(B), null);
  assert.equal(f.update(detail(profile(), profile(B, 2, [unit('REY')]))).frames[0].profile.allyCode, B);
  assert.equal(f.update(null).reason, 'invalid-confirmed-account-status');
  assert.equal(f.update(detail(profile(A, 2))).frames[0].continuity.kind, 'rebaseline');
  for (const data of [detail(), {...detail(), status: {savedAccounts: [{allyCode: A}, {allyCode: A}]}},
    {...detail(), status: {savedAccounts: [{allyCode: A}], accountBalances: {accounts: {}}}}]) {
    assert.doesNotThrow(() => f.update(data));
  }
});

test('existing status event lifecycle has no timers or requests and tears down idempotently', () => {
  const eventTarget = new EventTarget(), frames = [], gaps = [], f = feed({eventTarget, onFrame: frame => frames.push(frame), onGap: gap => gaps.push(gap)});
  const send = value => {const event = new Event('swgoh:resource-status'); event.detail = value; eventTarget.dispatchEvent(event);};
  send(detail(profile())); send(detail(profile(A, 2, [unit('VADER'), unit('REY')])));
  assert.equal(frames.length, 2); assert.equal(frames[1].continuity.kind, 'continuous');
  f.destroy(); f.destroy(); send(detail(profile(A, 3)));
  assert.equal(frames.length, 2); assert.equal(f.getLatest(A), null); assert.equal(f.update(detail()).frames.length, 0);
});

test('invalid limits and unsupported constructor inputs are rejected without retaining large rosters', () => {
  assert.throws(() => createCantinaOwnedSnapshotFeed({catalogue: {}}), TypeError);
  assert.throws(() => feed({eventTarget: {}}), TypeError);
  const tooMany = Array.from({length: 2049}, (_, i) => unit('VADER', `instance-${i}`));
  assert.equal(feed().update(detail(profile(A, 1, tooMany))).frames.length, 0);
  const data = detail(); data.status.savedAccounts = Array.from({length: 65}, (_, i) => ({allyCode: String(100000000 + i)}));
  assert.equal(feed().update(data).reason, 'invalid-confirmed-account-status');
});
