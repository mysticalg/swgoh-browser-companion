import test from 'node:test';
import assert from 'node:assert/strict';
import {verifiedDynamicRosterLease} from '../roster-room/view.js';
const hash='a'.repeat(64);
function lease(){const pose={verified:true,baked:false,sha256:hash};return {modelSha256:hash,pose,animation:{verified:true,sourceReceipt:Object.freeze({schema:'roster-native-idle-lease/1',verified:true,modelSha256:hash,sourceCycleSha256:hash,catalogueSha256:'6488ee6e1c84dd23e3b3ee4975e1b7da1ef9bd835f33bb73ea64006eeb0adfae',originalWeightedSkinRestored:true,matrixSpace:'original-unity-prefab-local',binding:'exact-source-transform-ids',basisReceiptSha256:hash,priorSourcePoseSha256:hash,sourceBundleSha256:hash})}};}
test('only hash-pinned restored native source cycles enter the live skin loop',()=>{
 assert.equal(verifiedDynamicRosterLease(lease()),true);
 for(const [key,value] of [['modelSha256','b'.repeat(64)],['sourceCycleSha256','b'.repeat(64)],['originalWeightedSkinRestored',false],['matrixSpace','guessed-world'],['binding','name-retarget'],['priorSourcePoseSha256','missing']]){const l=lease();l.animation.sourceReceipt=Object.freeze({...l.animation.sourceReceipt,[key]:value});assert.equal(verifiedDynamicRosterLease(l),false,key);}
 const l=lease();l.animation.sourceReceipt={...l.animation.sourceReceipt};assert.equal(verifiedDynamicRosterLease(l),false);assert.equal(verifiedDynamicRosterLease({pose:{verified:true,baked:true}}),false);
});
