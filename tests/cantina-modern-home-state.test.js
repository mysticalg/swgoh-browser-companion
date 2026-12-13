import test from 'node:test';import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';import {resolve} from 'node:path';import {pathToFileURL} from 'node:url';import {createHash} from 'node:crypto';
import {loadModernHomeCatalogue,resolveModernHomeState,describeAuthoredHomeCamera,nativeYawFromScroll,sampleAuthoredHomeEase,CATALOGUE_SHA256} from '../assets/cantina-modern-home-state/home-state.mjs';
import {packFog} from '../assets/cantina-modern-engine-globals/inputs.mjs';
const lib=process.env.CANTINA_MODERN_NODE_MODULES||'E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules',T=await import(pathToFileURL(resolve(lib,'three/build/three.module.js')).href);
const raw=await readFile('assets/cantina-modern-home-state/catalogue.json'),c=JSON.parse(raw),native=JSON.parse(await readFile('work/cantina-modern-home-state/native-numerical-checks.json'));
const context={THREE:T,viewport:{width:1461,height:822},state:'constructor-default-entry',cameraStack:{scope:'pinned-rig-only',soloCamera:null,brainOverride:false,timelineOverride:false,priorities:{VCam_ArcMain:50,VCam_CloseUp:10}},sceneContext:{resourceHandleClass:'RC.SceneResourceHandle',requestedSceneName:'scene.home_scene',renderSettingsSceneKey:'main'}};

test('exact original yaw arithmetic and source camera/lens/default fog',()=>{
 assert.equal(createHash('sha256').update(raw).digest('hex'),CATALOGUE_SHA256);
 for(const r of native.yaw)assert.equal(nativeYawFromScroll(r.normalizedScroll),r.targetYaw);
 const result=resolveModernHomeState(c,context),authored=describeAuthoredHomeCamera(c,context);
 assert.equal(result.camera.sourceName,'VCam_ArcMain');assert.equal(result.camera.targetYaw,0);
 assert.ok(Math.max(...result.camera.nativeWorldMatrix.map((v,i)=>Math.abs(v-authored.nativeWorldMatrix[i])))<2e-6);
 assert.equal(result.camera.cameraSeek,null);assert.equal(result.camera.orbitControlsTarget,null);assert.equal(result.camera.lookAt.m_PathID,'0');
 assert.equal(result.camera.allowHDRAuthored,false);assert.equal(result.camera.lens.verticalFieldOfView,40);assert.equal(result.camera.lens.aspect,1461/822);
 assert.equal(result.environment.componentFogApplied,false);assert.deepEqual(result.nativeGlobals.fog,c.environmentPolicy.profiles['scene-authored']);
 const old=JSON.parse(readFileSync('assets/cantina-modern-engine-globals/catalogue.json'));
 assert.deepEqual(packFog(result.nativeGlobals.fog),old.nativeNumericalChecks.fog['scene-authored'].result.packed);
});
import {readFileSync} from 'node:fs';

test('unknown/substituted scene, priority, override, current state and retained scroll are rejected',()=>{
 for(const state of ['current-live-home','overview','authored-wide',undefined])assert.throws(()=>resolveModernHomeState(c,{...context,state}),/unproved/);
 assert.throws(()=>resolveModernHomeState(c,{...context,cameraStack:undefined}),/Unknown camera/);
 assert.throws(()=>resolveModernHomeState(c,{...context,cameraStack:{...context.cameraStack,priorities:{VCam_ArcMain:10,VCam_CloseUp:50}}}),/priorities/);
 assert.throws(()=>resolveModernHomeState(c,{...context,cameraStack:{...context.cameraStack,timelineOverride:true}}),/Unknown camera/);
 assert.throws(()=>resolveModernHomeState(c,{...context,sceneContext:{...context.sceneContext,resourceHandleClass:'PrefabResourceHandle'}}),/Unknown resource/);
 assert.throws(()=>resolveModernHomeState(c,{...context,gameConstants:{HomeBaseEnvironment:'env_other',HomeBaseTableLayout:'prefab.rotation_camera_rig'}}),/Substituted/);
 assert.throws(()=>resolveModernHomeState(c,{...context,scrollBarValue:.7}),/exactly 0.5/);
 assert.throws(()=>resolveModernHomeState(c,{...context,state:'confirmed-settled-home'}),/retained/);
 const r=resolveModernHomeState(c,{...context,state:'confirmed-settled-home',scrollBarValue:.75,gameConstants:{HomeBaseEnvironment:'scene.home_scene',HomeBaseTableLayout:'prefab.rotation_camera_rig'}});
 assert.equal(r.camera.targetYaw,17.5);assert.notDeepEqual(r.camera.positionNative,resolveModernHomeState(c,context).camera.positionNative);
});

test('aspect changes lens only; original ease keys, null targets and source values stay immutable',()=>{
 const before=JSON.stringify(c),a=resolveModernHomeState(c,context),b=resolveModernHomeState(c,{...context,viewport:{width:390,height:844}});
 assert.deepEqual(a.camera.nativeWorldMatrix,b.camera.nativeWorldMatrix);assert.equal(b.camera.lens.aspect,390/844);
 for(const k of c.sourceEase.m_Curve)assert.ok(Math.abs(sampleAuthoredHomeEase(c,k.time)-k.value)<1e-14);
 a.nativeGlobals.fog.color[0]=99;assert.equal(JSON.stringify(c),before);
 assert.throws(()=>resolveModernHomeState(c,{...context,viewport:{width:0,height:1}}),/viewport/);
 const close=describeAuthoredHomeCamera(c,{...context,name:'VCam_CloseUp'});assert.match(close.claim,/authored source/);assert.notDeepEqual(close.positionNative,b.camera.positionNative);
});

test('hash-guarded private-subpath loader and cancellation use injected fetch only',async()=>{
 const calls=[];const load=bytes=>loadModernHomeCatalogue({resolveAsset:p=>new URL(p,'https://private.invalid/starwars/'),fetcher:async(url,opts)=>{calls.push([String(url),opts.credentials]);return {ok:true,arrayBuffer:async()=>bytes};}});
 assert.equal((await load(raw)).homeEntry.scrollInitialValue,.5);assert.equal(calls[0][0],'https://private.invalid/starwars/assets/cantina-modern-home-state/catalogue.json');assert.equal(calls[0][1],'same-origin');
 await assert.rejects(load(new TextEncoder().encode('{}')),/hash mismatch/);
 const a=new AbortController();a.abort();let called=false;await assert.rejects(loadModernHomeCatalogue({resolveAsset:x=>x,signal:a.signal,fetcher:()=>{called=true;}}),{name:'AbortError'});assert.equal(called,false);
});
