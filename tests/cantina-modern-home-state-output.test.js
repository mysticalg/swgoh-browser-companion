import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {resolveModernOutputPolicy,expectedPresentedRGBA8,OUTPUT_EVIDENCE_SHA256,UNITY_PLAYER_SHA256} from '../assets/cantina-modern-home-state/output-policy.mjs';

test('output advice preserves review by default and requires original pass evidence for identity transfer',async()=>{
 const raw=await readFile(new URL('../assets/cantina-modern-home-state/output-boundary.json',import.meta.url));
 assert.equal(createHash('sha256').update(raw).digest('hex'),OUTPUT_EVIDENCE_SHA256);
 assert.equal(resolveModernOutputPolicy().rendererChange,null);assert.equal(resolveModernOutputPolicy().nativePresentedParity,false);
 const mode='confirmed-gamma-unorm-pass',p={unityPlayerSha256:UNITY_PLAYER_SHA256,activeColorSpace:0,sourceProgramDomain:'Gamma',targetGraphicsFormat:8,targetHDR:false,sRGBWrite:false,laterTransfer:'none',evidenceReference:'test synthetic descriptor, not a captured native state'};
 assert.equal(resolveModernOutputPolicy({mode,originalPass:p}).sourceToTarget,'identity');
 for(const [k,v] of Object.entries({unityPlayerSha256:'other',activeColorSpace:1,sourceProgramDomain:'unknown',targetGraphicsFormat:4,targetHDR:true,sRGBWrite:true,laterTransfer:'unknown',evidenceReference:''}))assert.throws(()=>resolveModernOutputPolicy({mode,originalPass:{...p,[k]:v}}));
 assert.throws(()=>resolveModernOutputPolicy({mode}));assert.throws(()=>resolveModernOutputPolicy({mode:'nativeGamma'}));
 assert.deepEqual(expectedPresentedRGBA8([.2,.5,.9,1],{transfer:'identity'}),[51,128,230,255]);
 assert.deepEqual(expectedPresentedRGBA8([.2,.5,.9,1],{transfer:'linear-to-srgb'}),[124,188,243,255]);
});
