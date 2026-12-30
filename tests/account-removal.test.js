import test from 'node:test';
import assert from 'node:assert/strict';
import {accountRemovalTarget} from '../account-scope.js';
const status={profile:{allyCode:'111222333'},savedAccounts:[{allyCode:'111222333'},{allyCode:'legacy'},{allyCode:'444555666'}]};
test('selected inactive legacy entry is removable without targeting the connected account',()=>{
 assert.equal(accountRemovalTarget(status,'legacy'), 'legacy');
 assert.equal(accountRemovalTarget(status,'444555666'), '444555666');
 assert.equal(accountRemovalTarget(status), '111222333');
});
test('stale selections and aggregate mode cannot remove an unintended saved slot',()=>{
 assert.equal(accountRemovalTarget(status,'999999999'),null);
 assert.equal(accountRemovalTarget(status,'legacy',true),null);
 assert.equal(accountRemovalTarget({},'legacy'),null);
});
