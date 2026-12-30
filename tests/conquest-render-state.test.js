import test from 'node:test';
import assert from 'node:assert/strict';
import {accountRenderKeys} from '../account-render-state.js';

test('enriched Conquest data refreshes panels even when the native revision was already displayed',()=>{
 const base={viewAccountCode:'411234815',profile:{allyCode:'411234815',snapshotRevision:'same-native-read',energy:[],roster:[]}};
 const loaded={...base,profile:{...base.profile,conquest:{joined:true,totalKeycards:98,maximumKeycards:530}}};
 const before=accountRenderKeys(base),after=accountRenderKeys(loaded);
 assert.notEqual(before.panels,after.panels);assert.equal(before.roster,after.roster);assert.equal(before.balances,after.balances);
 assert.notEqual(after.panels,accountRenderKeys({...loaded,profile:{...loaded.profile,conquest:{...loaded.profile.conquest,totalKeycards:101}}}).panels);
});
