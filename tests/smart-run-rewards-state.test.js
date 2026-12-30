import test from 'node:test';
import assert from 'node:assert/strict';
import {createSmartRunRewardsTracker} from '../smart-run-rewards-state.js';

const SINGLE = 'Smart complete supported account activities', GROUP = 'Multi-account activity';
const PATH = '/api/action/smart.run';
const profile = {allyCode: '111111111', name: 'One'};
const other = {allyCode: '222222222', name: 'Two'};
const reward = (quantity, bonus = 0, extra = {}) => ({category: 'Currencies', id: '1', name: 'Credits', icon: 'credits', quantity, bonus, ...extra});
const receipt = (quantity = 0, extra = {}) => ({rewards: quantity ? [reward(quantity)] : [], rewardReceipts: quantity ? 1 : 0, unparsedRewardFields: [], ...extra});
const result = (quantity = 0, extra = {}) => ({running: false, error: null, ...receipt(quantity), ...extra});
const op = (id, title = SINGLE, running = true, startedAt = 110, extra = {}) => ({id, title, running, startedAt, sampledAt: startedAt + (running ? 1 : 2), error: null, ...extra});
const single = (operation, value, extra = {}) => ({busy: value?.running === true, profile, operationProgress: operation, actionResults: {'smart.run': value}, ...extra});
const row = (account = profile, value = result(5), extra = {}) => ({...account, ok: true, result: value, ...extra});
const group = (operation, accounts, running = true, extra = {}) => ({busy: running, profile, operationProgress: operation,
  multiRun: {path: PATH, running, error: null, accounts, parallelLimit: accounts.length}, ...extra});
const tracker = options => createSmartRunRewardsTracker({now: () => 100000, ...options});

test('queued daily continuations show a waiting outcome without an all-success presentation',()=>{
 const t=tracker();t.ingest(group(op('queued',GROUP),[profile,other]));
 const queued={ok:false,waitingForDailyResume:true,completedWithErrors:false};
 const summary=t.ingest(group(op('queued',GROUP,false),[row(profile,result(0),queued),row(other,result(0),queued)],false));
 assert.equal(summary.dailyContinuationQueued,true);assert.equal(summary.success,false);assert.equal(summary.tasksSuccessful,false);
 for(const failure of [{error:'failed'},{reconciliationNeeded:true},{stageFailures:[{}]}]){
  const x=tracker();x.ingest(group(op('failed-queue',GROUP),[profile]));
  const bad=x.ingest(group(op('failed-queue',GROUP,false),[row(profile,result(0,failure),queued)],false));
  assert.equal(bad.dailyContinuationQueued,undefined);assert.equal(bad.success,false);
 }
});
test('recoverable task failures keep confirmed rewards but never play the all-success presentation',()=>{
 for(const failure of [{completedWithErrors:true},{stageFailures:[{activity:'Read',recoverable:true}]},{reconciliationNeeded:true},{spendingUncertain:true}]){
  const t=tracker();t.ingest(single(op('warn'),{running:true,...receipt(3)}));
  const summary=t.ingest(single(op('warn',SINGLE,false),result(3,failure)));
  assert.equal(summary.success,false);assert.equal(summary.tasksSuccessful,false);assert.equal(summary.partial,true);assert.equal(summary.rewards[0].quantity,3);assert.equal(summary.rewardsComplete,true);
 }
});
function storage() {
  const entries = new Map();
  return {entries, getItem: key => entries.get(key) ?? null, setItem: (key, value) => entries.set(key, value)};
}
function freeze(value) {
  if (value && typeof value === 'object') { Object.freeze(value); for (const child of Object.values(value)) freeze(child); }
  return value;
}

test('single: first seen running is tracked and the whole terminal receipt is emitted once', () => {
  const t = tracker();
  assert.equal(t.ingest(single(op('s1'), {running: true, ...receipt(3)})), null);
  const final = single(op('s1', SINGLE, false), result(10));
  assert.deepEqual(t.ingest(final), {
    runKey: JSON.stringify(['smart.run', 's1', SINGLE, 110]), scope: 'single', operationId: 's1', startedAt: 110, completedAt: 100000,
    accounts: [{...profile, rewards: [{category: 'Currencies', id: '1', quantity: 10, name: 'Credits', icon: 'credits'}],
      ok: true, error: null, cancelled: false, rewardsComplete: true, rewardSource: 'terminal', rewardReceipts: 1, unparsedRewardFields: []}],
    rewards: [{category: 'Currencies', id: '1', quantity: 10, name: 'Credits', icon: 'credits'}],
    success: true, tasksSuccessful: true, partial: false, cancelled: false, error: null, rewardsComplete: true, rewardReceipts: 1,
  });
  for (let i = 0; i < 5; i++) assert.equal(t.ingest(final), null);
});

test('group: finishing an account does not close the window before the entire group', () => {
  const t = tracker(), start = op('g1', GROUP);
  assert.equal(t.ingest(group(start, [{...profile}, {...other}])), null);
  const rows = [row(profile, result(5)), {...other, progress: receipt(7)}];
  assert.equal(t.ingest(group({...start, sampledAt: 112}, rows)), null);
  const summary = t.ingest(group(op('g1', GROUP, false), [row(other, result(9)), row(profile, result(5))], false));
  assert.equal(summary.scope, 'group');
  assert.equal(summary.accounts.length, 2);
  assert.equal(summary.rewards[0].quantity, 14);
  assert.equal(summary.rewardReceipts, 2);
  assert.equal(summary.success, true);
  assert.equal(t.ingest(group(op('g1', GROUP, false), rows, false)), null);
});

test('first terminal status is a silent baseline for either scope and survives reload', () => {
  for (const status of [single(op('baseline', SINGLE, false), result(30)),
    group(op('baseline', GROUP, false), [row()], false)]) {
    const saved = storage(), t = tracker({storage: saved});
    assert.equal(t.ingest(status), null);
    assert.equal(t.ingest(status), null);
    assert.equal(tracker({storage: saved}).ingest(status), null);
  }
});

test('persistent dedup also rejects an emitted operation replayed as running after reload', () => {
  const saved = storage(), t = tracker({storage: saved});
  t.ingest(single(op('persist'), {running: true}));
  assert(t.ingest(single(op('persist', SINGLE, false), result(5))));
  const reloaded = tracker({storage: saved});
  assert.equal(reloaded.ingest(single(op('persist'), {running: true})), null);
  assert.equal(reloaded.ingest(single(op('persist', SINGLE, false), result(5))), null);
});

test('a reloaded active run can still finish, without needing persisted account data', () => {
  const saved = storage();
  tracker({storage: saved}).ingest(single(op('active'), {running: true, ...receipt(5)}));
  const t = tracker({storage: saved});
  assert.equal(t.ingest(single(op('active'), {running: true, ...receipt(5)})), null);
  assert.equal(t.ingest(single(op('active', SINGLE, false), result(8))).rewards[0].quantity, 8);
});

test('the same accounts can complete identical rewards in separate operations', () => {
  const t = tracker();
  for (let i = 0; i < 3; i++) {
    t.ingest(group(op(`repeat${i}`, GROUP, true, 110 + i * 10), [profile, other]));
    const summary = t.ingest(group(op(`repeat${i}`, GROUP, false, 110 + i * 10), [row(), row(other)], false));
    assert.equal(summary.rewards[0].quantity, 10);
    assert.equal(summary.success, true);
  }
});

test('later new operation identity admits a run missed entirely between polls', () => {
  const t = tracker();
  t.ingest(single(op('old', SINGLE, false, 90), result(2)));
  const summary = t.ingest(group(op('missed', GROUP, false, 120), [row()], false));
  assert.equal(summary.operationId, 'missed');
  assert.equal(summary.success, true);
  assert.equal(t.ingest(group(op('missed', GROUP, false, 120), [row()], false)), null);
});

test('without an earlier operation, observation time prevents discovering old terminal history as new', () => {
  const t = tracker();
  t.ingest({});
  assert.equal(t.ingest(single(op('old', SINGLE, false, 99), result(9))), null);
  assert.equal(t.ingest(single(op('new', SINGLE, false, 101), result(9))).success, true);
});

test('an unrelated queued manual op can close the observed Smart run but cannot rename it or lend its error', () => {
  for (const scope of ['single', 'group']) {
    const t = tracker(), begin = op('smart', scope === 'group' ? GROUP : SINGLE);
    t.ingest(scope === 'group' ? group(begin, [profile]) : single(begin, {running: true}));
    const manual = op('manual', 'Buy energy refill', true, 120, {error: 'Manual failure'});
    const done = scope === 'group' ? group(manual, [row()], false) : single(manual, result(5));
    const summary = t.ingest(done);
    assert.equal(summary.operationId, 'smart');
    assert.equal(summary.success, true);
    assert.equal(summary.error, null);
    assert.equal(t.ingest({...done, operationProgress: op('next-manual', 'Refresh account', true, 130)}), null);
  }
});

test('unobserved retained Smart results never complete on unrelated operations or wrong group paths', () => {
  const t = tracker(); t.ingest({});
  for (const title of ['Refresh account', 'Buy energy refill', 'smart.run', 'Selected account activity']) {
    const unrelated = op(title, title, true, 120);
    assert.equal(t.ingest(group(unrelated, [row()], false)), null);
    assert.equal(t.ingest(single(unrelated, result(5))), null);
  }
  const s = tracker(); s.ingest({});
  const wrongPath = group(op('not-smart', GROUP, false), [row()], false);
  wrongPath.multiRun.path = '/api/action/farming.run';
  assert.equal(s.ingest(wrongPath), null);
});

test('an unrelated running action with retained old multiRun cannot become another group window', () => {
  const t = tracker();
  const old = group(op('g', GROUP, false), [row()], false);
  t.ingest(old);
  const next = single(op('s', SINGLE, true, 120), {running: true}, {multiRun: old.multiRun});
  assert.equal(t.ingest(next), null);
  const summary = t.ingest({...next, operationProgress: op('s', SINGLE, false, 120), actionResults: {'smart.run': result(2)}});
  assert.equal(summary.scope, 'single'); assert.equal(summary.rewards[0].quantity, 2);
});

test('account switches, names and group row order do not change operation identity', () => {
  const t = tracker();
  t.ingest(single(op('bound'), {running: true, ...receipt(3)}));
  t.ingest(single({...op('bound'), sampledAt: 111.5}, {running: true, ...receipt(3)}, {profile: other}));
  const summary = t.ingest(single(op('bound', SINGLE, false), result(8), {profile: other}));
  assert.equal(summary.accounts[0].allyCode, profile.allyCode);
  assert.equal(summary.accounts[0].name, profile.name);
  assert.equal(summary.operationId, 'bound');
});

test('newer scopes replace an unconfirmed earlier run without leaking its highwater', () => {
  const t = tracker();
  t.ingest(single(op('single'), {running: true, ...receipt(100)}));
  assert.equal(t.ingest(group(op('group', GROUP, true, 120), [profile, other])), null);
  const summary = t.ingest(group(op('group', GROUP, false, 120), [row(), row(other)], false));
  assert.equal(summary.scope, 'group'); assert.equal(summary.rewards[0].quantity, 10);
  const next = t.ingest(single(op('single2', SINGLE, false, 130), result(3)));
  assert.equal(next.scope, 'single'); assert.equal(next.rewards[0].quantity, 3);
});

test('cumulative snapshots use a per-run highwater, including bonus only once', () => {
  const t = tracker();
  for (const [quantity, bonus] of [[5, 2], [5, 2], [8, 3], [2, 1], [8, 3]]) {
    assert.equal(t.ingest(single(op('totals'), {running: true, ...receipt(0, {rewards: [reward(quantity, bonus)]})})), null);
  }
  const summary = t.ingest(single(op('totals', SINGLE, false), result(0, {rewards: [reward(8, 3)]})));
  assert.equal(summary.rewards[0].quantity, 11);
  assert.equal(Object.hasOwn(summary.rewards[0], 'bonus'), false);
});

test('same category/id combines across accounts and rows; categories and ids remain distinct', () => {
  const t = tracker(); t.ingest(group(op('sum', GROUP), [profile, other]));
  const summary = t.ingest(group(op('sum', GROUP, false), [
    row(profile, result(0, {rewards: [reward(3, 2), reward(4, 1, {name: 'Renamed credits'}), reward(2, 0, {category: 'Gear'})]})),
    row(other, result(0, {rewards: [reward(5, 2), reward(1, 0, {id: '2', name: 'Crystals'})]})),
  ], false));
  assert.equal(summary.rewards.find(r => r.category === 'Currencies' && r.id === '1').quantity, 17);
  assert.equal(summary.rewards.length, 3);
  assert.equal(summary.rewards[0].icon, 'credits');
});

test('starting wallets, balance deltas, loggedClaims and nested receipts are never counted or subtracted', () => {
  const t = tracker();
  const root = result(5);
  root.rewards[0].loggedClaims = [{id: 'already-in-log', quantity: 5}];
  Object.defineProperties(root, {details: {get() { throw new Error('Nested details read'); }},
    results: {get() { throw new Error('Nested results read'); }}});
  t.ingest(single(op('root'), {running: true, ...receipt(2)}, {profile: {...profile, currencies: [{quantity: 1000000}]}}));
  const summary = t.ingest(single(op('root', SINGLE, false), root, {accountBalances: {accounts: [{...profile, rewards: [reward(999999)]}]}}));
  assert.equal(summary.rewards[0].quantity, 5);
});

test('explicit empty root rewards can be a successful empty completion', () => {
  const t = tracker(); t.ingest(single(op('empty'), {running: true, ...receipt()}));
  const summary = t.ingest(single(op('empty', SINGLE, false), result()));
  assert.equal(summary.success, true); assert.equal(summary.partial, false);
  assert.deepEqual(summary.rewards, []); assert.equal(summary.rewardReceipts, 0);
});

test('terminal single failure keeps confirmed progress when the exception drops result rewards', () => {
  const t = tracker(); t.ingest(single(op('fail'), {running: true, ...receipt(8)}));
  const summary = t.ingest(single(op('fail', SINGLE, false), {running: false, error: 'Request unconfirmed'}));
  assert.equal(summary.rewards[0].quantity, 8); assert.equal(summary.accounts[0].rewardSource, 'progress');
  assert.equal(summary.success, false); assert.equal(summary.partial, true); assert.equal(summary.accounts[0].ok, false);
  assert.equal(summary.rewardsComplete, false);
});

test('whole-group cancellation retains the latest confirmed per-account cumulative progress', () => {
  const t = tracker();
  t.ingest(group(op('cancel', GROUP), [{...profile, progress: receipt(4)}, {...other, progress: receipt(6)}]));
  t.ingest(group({...op('cancel', GROUP), sampledAt: 111.5}, [{...profile, progress: receipt(8)}, {...other, progress: receipt(6)}]));
  const final = group(op('cancel', GROUP, false), [row(profile, result(8)), {...other, progress: receipt(6)}], false);
  final.multiRun.cancelled = true; final.multiRun.error = 'Cancelled by user';
  const summary = t.ingest(final);
  assert.equal(summary.rewards[0].quantity, 14); assert.equal(summary.accounts[1].ok, null);
  assert.equal(summary.cancelled, true); assert.equal(summary.success, false); assert.equal(summary.partial, true);
});

test('failure plus successfully completed account is partial, never victory', () => {
  const t = tracker(); t.ingest(group(op('mixed', GROUP), [profile, other]));
  const summary = t.ingest(group(op('mixed', GROUP, false), [row(profile, result(8)),
    {...other, ok: false, error: 'Inactive session'}], false));
  assert.equal(summary.accounts[0].ok, true); assert.equal(summary.accounts[1].ok, false);
  assert.equal(summary.rewards[0].quantity, 8); assert.equal(summary.success, false); assert.equal(summary.partial, true);
});

test('missing terminal confirmation, missing account, malformed cohort and zero accounts cannot claim success', () => {
  const cases = [
    [], [row(profile, result(), {ok: undefined})], [row(profile)], [row(profile), {...other, allyCode: null}],
  ];
  for (const accounts of cases) {
    const t = tracker(); t.ingest(group(op('unknown', GROUP), [profile, other]));
    const final = group(op('unknown', GROUP, false), accounts, false);
    const summary = t.ingest(final);
    assert.equal(summary.success, false); assert.equal(summary.partial, true);
    assert.equal(summary.accounts.length, 2);
  }
  const t = tracker(); t.ingest({});
  const empty = t.ingest(group(op('zero', GROUP, false), [], false));
  assert.equal(empty.success, false); assert.equal(empty.partial, true);
});

test('a missing single error confirmation or identity stays unknown instead of all-success', () => {
  for (const [terminal, p] of [[{running: false, ...receipt()}, profile], [result(), null]]) {
    const t = tracker(); t.ingest(single(op('unknown-single'), {running: true}, {profile: p}));
    const summary = t.ingest(single(op('unknown-single', SINGLE, false), terminal, {profile: p}));
    assert.equal(summary.success, false); assert.equal(summary.partial, true);
    if (!Object.hasOwn(terminal, 'error')) assert.equal(summary.accounts[0].ok, null);
    if (!p) assert.equal(summary.accounts[0].allyCode, null);
  }
});

test('malformed and unknown reward counters stay explicit; no invented zero proof', () => {
  for (const extra of [{rewardReceipts: -1}, {rewardReceipts: '2'}, {unparsedRewardFields: [23]}, {unparsedRewardFields: 'unknown'}]) {
    const t = tracker(); t.ingest(single(op('unknown-rewards'), {running: true}));
    const summary = t.ingest(single(op('unknown-rewards', SINGLE, false), result(2, extra)));
    assert.equal(summary.success, false); assert.equal(summary.partial, true);
    if (Object.hasOwn(extra, 'rewardReceipts')) assert.equal(summary.rewardReceipts, null);
    if (Array.isArray(extra.unparsedRewardFields)) assert.deepEqual(summary.accounts[0].unparsedRewardFields, [23]);
  }
  const t = tracker(); t.ingest(single(op('missing-counters'), {running: true}));
  const summary = t.ingest(single(op('missing-counters', SINGLE, false), {running: false, error: null, rewards: []}));
  assert.equal(summary.rewardReceipts, null); assert.equal(summary.accounts[0].unparsedRewardFields, null);
  assert.deepEqual(summary.rewards, []);
});

test('eleven successful accounts with an unparsed reward field distinguish task completion from reward completeness', () => {
  const cohort = Array.from({length: 11}, (_, i) => ({allyCode: String(100000000 + i), name: `Alt ${i + 1}`}));
  const finish = (extra = {}) => {
    const t = tracker();
    t.ingest(group(op('all-alts', GROUP), cohort));
    const accounts = cohort.map((account, i) => row(account, result(5, i === 7 ? {unparsedRewardFields: [33]} : {})));
    return t.ingest(group(op('all-alts', GROUP, false), accounts, false, extra));
  };
  const summary = finish();
  assert.equal(summary.tasksSuccessful, true);
  assert.equal(summary.rewardsComplete, false);
  assert.equal(summary.success, false);
  assert.equal(summary.partial, true);
  assert.equal(summary.rewards[0].quantity, 55);
  assert.deepEqual(summary.accounts[7].unparsedRewardFields, [33]);

  // An explicit operation failure must still prevent task-success wording,
  // even when every per-account result was successful.
  const t = tracker();
  t.ingest(group(op('failed-op', GROUP), cohort));
  const failed = t.ingest(group(op('failed-op', GROUP, false, 110, {error: 'Unconfirmed result'}),
    cohort.map(account => row(account)), false));
  assert.equal(failed.tasksSuccessful, false);
});

test('only positive finite safe-integer reward totals with valid keys are admitted', () => {
  const invalid = [reward(-1), reward(1.5), reward(Infinity), reward(NaN), reward('7'), reward(true),
    reward(1, -2), reward(1, 0.1), reward(1, '2'), reward(Number.MAX_SAFE_INTEGER, 1),
    reward(1, 0, {category: ''}), reward(1, 0, {id: null}), null, [], {}];
  const t = tracker(); t.ingest(single(op('bad-rows'), {running: true}));
  const summary = t.ingest(single(op('bad-rows', SINGLE, false), result(0, {rewards: [...invalid, reward(0), reward(0, 2)]})));
  assert.equal(summary.rewards.length, 1); assert.equal(summary.rewards[0].quantity, 2);
  assert.equal(summary.partial, true); assert.equal(summary.success, false);
});

test('terminal regression does not erase confirmed highwater or manufacture combined base/bonus', () => {
  const t = tracker();
  t.ingest(single(op('regress'), {running: true, ...receipt(0, {rewards: [reward(10, 2)]})}));
  t.ingest(single(op('regress'), {running: true, ...receipt(0, {rewards: [reward(2, 10)]})}));
  const summary = t.ingest(single(op('regress', SINGLE, false), result(4)));
  assert.equal(summary.rewards[0].quantity, 12); assert.equal(summary.rewardsComplete, false);
  assert.equal(summary.accounts[0].rewardSource, 'terminal+progress');
  assert.equal(summary.success, false);
});

test('out-of-order samples, old operation IDs and identity mutations cannot regress or replay', () => {
  const t = tracker();
  t.ingest(single(op('ordered', SINGLE, true, 110, {sampledAt: 115}), {running: true, ...receipt(9)}));
  assert.equal(t.ingest(single(op('ordered', SINGLE, false, 110, {sampledAt: 114}), result(2))), null);
  assert.equal(t.ingest(single(op('ordered', SINGLE, false, 109, {sampledAt: 116}), result(99))), null);
  assert.equal(t.ingest(single(op('ordered', 'Changed title', false, 110, {sampledAt: 116}), result(99))), null);
  const summary = t.ingest(single(op('ordered', SINGLE, false, 110, {sampledAt: 116}), result(9)));
  assert.equal(summary.rewards[0].quantity, 9);
  assert.equal(t.ingest(single(op('older', SINGLE, false, 100, {sampledAt: 117}), result(100))), null);
});

test('missing/malformed frames cannot finish an active run, throw, or poison the next valid sample', () => {
  const t = tracker(); t.ingest(single(op('robust'), {running: true, ...receipt(5)}));
  for (const malformed of [null, [], true, 2, 'status', {}, {operationProgress: {}},
    single({...op('robust'), startedAt: '110'}, result(9)),
    single(op('robust'), {running: 'false', ...receipt(99)}),
    single(op('robust'), null)]) assert.equal(t.ingest(malformed), null);
  assert.equal(t.ingest(single(op('robust', SINGLE, false), result(8))).rewards[0].quantity, 8);
});

test('missing terminal rewards remain unknown even when the account execution is confirmed', () => {
  const t = tracker(); t.ingest(group(op('no-rewards', GROUP), [profile]));
  const summary = t.ingest(group(op('no-rewards', GROUP, false), [row(profile, {running: false, error: null})], false));
  assert.deepEqual(summary.rewards, []); assert.equal(summary.accounts[0].ok, true);
  assert.equal(summary.rewardsComplete, false); assert.equal(summary.success, false); assert.equal(summary.partial, true);
});

test('terminal operation error/cancel beats apparently successful rows', () => {
  const t = tracker(); t.ingest(group(op('contradiction', GROUP), [profile]));
  const summary = t.ingest(group(op('contradiction', GROUP, false, 110, {error: 'Operation failed'}), [row()], false));
  assert.equal(summary.success, false); assert.equal(summary.error, 'Operation failed');
  const s = tracker(); s.ingest(single(op('cancelled'), {running: true}));
  assert.equal(s.ingest(single(op('cancelled', SINGLE, false), result(0, {cancelled: true}))).success, false);
});

test('malformed cancellation flags cannot authorize victory music', () => {
  for (const scope of ['single', 'group']) {
    const t = tracker();
    if (scope === 'single') {
      t.ingest(single(op('bad-cancel'), {running: true}));
      assert.equal(t.ingest(single(op('bad-cancel', SINGLE, false), result(0, {cancelled: 'yes'}))).success, false);
    } else {
      t.ingest(group(op('bad-cancel', GROUP), [profile]));
      assert.equal(t.ingest(group(op('bad-cancel', GROUP, false), [row(profile, result(), {cancelled: 1})], false)).success, false);
    }
  }
});

test('group results and progress are alternatives, never two additive receipt sources', () => {
  const t = tracker();
  t.ingest(group(op('alternatives', GROUP), [{...profile, progress: receipt(5)}]));
  const final = row(profile, result(8), {progress: receipt(8)});
  const summary = t.ingest(group(op('alternatives', GROUP, false), [final], false));
  assert.equal(summary.rewards[0].quantity, 8); assert.equal(summary.rewardReceipts, 1);
});

test('unknown expected group members and malformed terminal accounts stay partial', () => {
  for (const accounts of [null, {}, [row(), row(profile)]]) {
    const t = tracker(); t.ingest(group(op('cohort', GROUP), [profile, other]));
    const final = group(op('cohort', GROUP, false), [], false);
    final.multiRun.accounts = accounts; final.multiRun.parallelLimit = 3;
    const summary = t.ingest(final);
    assert.equal(summary.partial, true); assert.equal(summary.success, false);
  }
});

test('same-time distinct operations require a later source sample; exact operation IDs remain stable', () => {
  const t = tracker();
  t.ingest(single(op('same-time-a', SINGLE, false, 110, {sampledAt: 120}), result(1)));
  assert.equal(t.ingest(single(op('same-time-b', SINGLE, false, 110, {sampledAt: 119}), result(2))), null);
  const summary = t.ingest(single(op('same-time-b', SINGLE, false, 110, {sampledAt: 121}), result(2)));
  assert.equal(summary.operationId, 'same-time-b');
  assert.equal(summary.rewards[0].quantity, 2);
});

test('an expected but unidentified member prevents complete group rewards or a fabricated total receipt count', () => {
  const t = tracker();
  t.ingest(group(op('missing-member', GROUP), [profile]));
  const final = group(op('missing-member', GROUP, false), [row()], false);
  final.multiRun.parallelLimit = 2;
  const summary = t.ingest(final);
  assert.equal(summary.success, false); assert.equal(summary.rewardsComplete, false);
  assert.equal(summary.rewardReceipts, null);
  assert.equal(summary.rewards[0].quantity, 5);
});

test('a group result still marked running cannot confirm the account or its terminal rewards', () => {
  const t = tracker(); t.ingest(group(op('inconsistent', GROUP), [profile]));
  const summary = t.ingest(group(op('inconsistent', GROUP, false), [row(profile, result(2, {running: true}))], false));
  assert.equal(summary.success, false); assert.equal(summary.accounts[0].ok, null);
  assert.equal(summary.rewardsComplete, false);
});

test('a previously observed matching operation error survives a subsequent unrelated header', () => {
  const t = tracker();
  t.ingest(single(op('op-error'), {running: true, ...receipt(1)}));
  const stopped = op('op-error', SINGLE, false, 110, {error: 'Confirmed operation failure'});
  assert.equal(t.ingest(single(stopped, {running: true, ...receipt(2)})), null);
  const summary = t.ingest(single(op('manual-later', 'Refresh account', true, 120), result(2)));
  assert.equal(summary.success, false); assert.equal(summary.error, 'Confirmed operation failure');
  assert.equal(summary.operationId, 'op-error');
});

test('a successful group with explicit empty receipts has a complete empty reward state', () => {
  const t = tracker(); t.ingest(group(op('empty-group', GROUP), [profile, other]));
  const summary = t.ingest(group(op('empty-group', GROUP, false), [row(profile, result()), row(other, result())], false));
  assert.equal(summary.success, true); assert.equal(summary.partial, false);
  assert.deepEqual(summary.rewards, []); assert.equal(summary.rewardReceipts, 0);
});

test('the bounded persisted ledger contains no account identities, names or receipts', () => {
  const saved = storage(), t = tracker({storage: saved}); t.ingest({});
  for (let i = 0; i < 145; i++) {
    assert(t.ingest(single(op(`bounded${i}`, SINGLE, false, 110 + i), result(5))));
  }
  assert.equal(saved.entries.size, 1);
  const serialized = [...saved.entries.values()][0], ledger = JSON.parse(serialized);
  assert.equal(ledger.handled.length, 128);
  assert.equal(serialized.includes(profile.allyCode), false);
  assert.equal(serialized.includes('Credits'), false);
  assert.equal(t.ingest(single(op('bounded0', SINGLE, false, 110, {sampledAt: 999}), result(5))), null);
});

test('corrupt/unavailable storage does not break pure in-memory tracking', () => {
  for (const saved of [{getItem() { return '{invalid'; }, setItem() { throw new Error('quota'); }},
    {getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); }}]) {
    const t = tracker({storage: saved}); t.ingest(single(op('storage'), {running: true}));
    assert.equal(t.ingest(single(op('storage', SINGLE, false), result(5))).success, true);
    assert.equal(t.ingest(single(op('storage', SINGLE, false), result(5))), null);
  }
});

test('frozen raw status is untouched and returned objects cannot mutate future runs', () => {
  const t = tracker(); t.ingest(freeze(single(op('immutable'), {running: true, ...receipt(5)})));
  const summary = t.ingest(freeze(single(op('immutable', SINGLE, false), result(8))));
  summary.accounts[0].rewards[0].quantity = 999;
  summary.rewards[0].quantity = 999;
  const next = t.ingest(freeze(single(op('immutable2', SINGLE, false, 120), result(8))));
  assert.equal(next.rewards[0].quantity, 8);
});
