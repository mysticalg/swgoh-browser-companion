import test from 'node:test';
import assert from 'node:assert/strict';
import {rosterRoomInput, createRosterRoomFeed} from '../roster-room-feed.js';
import {projectConfirmedRosterScope} from '../roster-room/projection.js';
const A = '111222333', B = '444555666';
const catalogue = {units: {VADER: {type: 1, alignment: 3}, REY: {type: 1, alignment: 2}}};
const profile = (allyCode, definition, extra = {}) => ({allyCode, name: 'Private account', snapshotRevision: 'native:1', syncedAt: 100, rosterCount: 1, roster: [{definition, instanceId: allyCode + '-unit'}], ...extra});
const detail = () => ({all: true, status: {nonce: 'MUST-NOT-COPY', savedAccounts: [{allyCode: A}, {allyCode: B}], accountBalances: {accounts: [profile(A, 'VADER'), profile(B, 'REY')]}}});
test('confirmed all/single/subset scopes reach strict collection projection without copying a nonce', () => {
  const source = detail(), union = rosterRoomInput(source);
  assert.equal(projectConfirmedRosterScope(union.frames, union.scope, catalogue).counts.total, 2);
  assert.equal(JSON.stringify(union).includes('MUST-NOT-COPY'), false);
  const single = rosterRoomInput({...source, all: false, accountCode: B});
  assert.deepEqual(single.scope, {mode: 'single', accounts: [B]});
  assert.equal(projectConfirmedRosterScope(single.frames, single.scope, catalogue).entries[0].definition, 'REY');
  assert.deepEqual(rosterRoomInput({...source, selectedAccountCodes: [B]}).scope.accounts, [B]);
  assert.equal(rosterRoomInput({...source, selectedAccountCodes: ['999999999']}).ready, false);
});
test('legacy credential does not block confirmed alts, while malformed accounts still reject the scope', () => {
  const source = detail();
  source.status.savedAccounts.push({allyCode: 'legacy', legacy: true});
  const input = rosterRoomInput(source);
  assert.equal(input.ready, true);
  assert.deepEqual(input.scope.accounts, [A, B]);
  assert.equal(projectConfirmedRosterScope(input.frames, input.scope, catalogue).counts.total, 2);
  assert.equal(rosterRoomInput({...source, selectedAccountCodes: ['legacy']}).ready, false);
  source.status.savedAccounts.push({allyCode: 'invalid'});
  assert.equal(rosterRoomInput(source).ready, false);
  assert.equal(rosterRoomInput({all: true, status: {savedAccounts: [{allyCode: 'legacy', legacy: true}]}}).ready, false);
});

test('same-read resource revision wins over deliberately retained quest revision; older snapshots do not overwrite', () => {
  const source = detail(); source.status.accountBalances.accounts[0] = profile(A, 'VADER', {balanceRevision: 'native:2', balanceSyncedAt: 101});
  source.status.profile = profile(A, 'REY', {snapshotRevision: 'old:quest'});
  const input = rosterRoomInput(source), p = input.frames.find(row => row.profile.allyCode === A).profile;
  assert.equal(p.snapshotRevision, 'native:2'); assert.equal(p.syncedAt, 101); assert.equal(p.roster[0].definition, 'VADER');
});
test('missing, partial and opponent data remain missing coverage; identity errors are rejected by strict projection', () => {
  for (const extra of [{rosterPartial: true}, {isOpponent: true}, {preview: true}, {rosterCount: 2}, {syncedAt: 0}]) {
    const source = detail(); source.status.accountBalances.accounts[0] = profile(A, 'VADER', extra);
    const input = rosterRoomInput(source), result = projectConfirmedRosterScope(input.frames, input.scope, catalogue);
    assert.equal(result.completeScope, false); assert.equal(result.counts.confirmedAccounts, 1);
  }
  const source = detail(); source.status.accountBalances.accounts[0].roster[0].instanceId = '';
  const input = rosterRoomInput(source); assert.equal(projectConfirmedRosterScope(input.frames, input.scope, catalogue).completeScope, false);
  assert.equal(rosterRoomInput({...detail(), all: false}).ready, false);
  assert.equal(rosterRoomInput(null).ready, false);
  const malformed = rosterRoomInput({...detail(), status: {...detail().status, accountBalances: {accounts: {}}, multiRun: {accounts: 'invalid'}}});
  assert.equal(malformed.frames.length, 0);
});
test('wallet replay does not rebuild; activation and scope changes do, latest revisions remain available', () => {
  const eventTarget = new EventTarget(), calls = [], unavailable = [];
  const feed = createRosterRoomFeed({eventTarget, onInput: value => calls.push(value), onUnavailable: reason => unavailable.push(reason)});
  const source = detail(); feed.update(source);
  for (let i = 0; i < 50; i++) {source.status.accountBalances.accounts[0].balanceRevision = `native:${i}`; source.status.accountBalances.accounts[0].balanceSyncedAt = 100 + i; feed.update(source);}
  assert.equal(calls.length, 1); assert.equal(feed.getInput().frames[0].profile.snapshotRevision, 'native:49');
  source.status.accountBalances.accounts[0].roster.push({definition: 'REY', instanceId: 'new-activation'}); source.status.accountBalances.accounts[0].rosterCount = 2; feed.update(source);
  assert.equal(calls.length, 2); feed.update({...source, all: false, accountCode: B}); assert.equal(calls.length, 3);
  feed.update({...source, all: false}); assert.deepEqual(unavailable, ['select-an-account']);
  feed.destroy(); feed.destroy(); feed.update(source); assert.equal(calls.length, 3); assert.equal(feed.getInput().reason, 'destroyed');
});

 test('native ownership rank survives normalization for ship projection without inferring a rank',()=>{
 const source=detail();source.status.accountBalances.accounts[0].roster[0].stars=5;
 const input=rosterRoomInput(source);assert.equal(input.frames.find(f=>f.profile.allyCode===A).profile.roster[0].stars,5);
 assert.equal(input.frames.find(f=>f.profile.allyCode===B).profile.roster[0].stars,undefined);
});
