import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {RUNTIME_COMMIT,CATALOGUE_SHA256,loadEngineInputCatalogue,createModernEngineInputs,packFog,fogFactor} from '../assets/cantina-modern-engine-globals/inputs.mjs';
const raw=await readFile(new URL('../assets/cantina-modern-engine-globals/catalogue.json',import.meta.url));
const catalogue=JSON.parse(raw),sha=x=>createHash('sha256').update(x).digest('hex');

test('pinned source catalogue and b904 adapter never silently select active fog',()=>{
 assert.equal(sha(raw),CATALOGUE_SHA256);
 const inputs=createModernEngineInputs(catalogue,{runtimeCommit:RUNTIME_COMMIT});
 assert.deepEqual(inputs.nativeGlobals,{lightmapDecodeMultiplier:5,fog:null});
 assert.throws(()=>createModernEngineInputs(catalogue,{runtimeCommit:'new-runtime'}),/guard/);
 const changed=structuredClone(catalogue);changed.projectColorSpace.value=1;
 assert.throws(()=>createModernEngineInputs(changed,{runtimeCommit:RUNTIME_COMMIT}),/guard/);
 assert.throws(()=>createModernEngineInputs(catalogue,{runtimeCommit:RUNTIME_COMMIT,fogProfile:'current'}),/profile/);
});

test('explicit authored profiles and confirmed parent fog are independent copies and validated',()=>{
 for(const fogProfile of ['scene-authored','environment-authored']){
  const inputs=createModernEngineInputs(catalogue,{runtimeCommit:RUNTIME_COMMIT,fogProfile});
  assert.deepEqual(inputs.nativeGlobals.fog,catalogue.fogProfiles[fogProfile]);
  inputs.nativeGlobals.fog.color[0]=99;assert.notEqual(catalogue.fogProfiles[fogProfile].color[0],99);
 }
 const base={...catalogue.fogProfiles['scene-authored']};
 for(const bad of [{...base,enabled:1},{...base,density:-1},{...base,start:60},{...base,color:[0,NaN,0]},{...base,density:1e50}]){
  assert.throws(()=>createModernEngineInputs(catalogue,{runtimeCommit:RUNTIME_COMMIT,confirmedFog:bad}),/Fog/);
 }
 assert.throws(()=>createModernEngineInputs(catalogue,{runtimeCommit:RUNTIME_COMMIT,fogProfile:'scene-authored',confirmedFog:base}),/one explicit/);
 assert.throws(()=>createModernEngineInputs(catalogue,{runtimeCommit:RUNTIME_COMMIT,confirmedFog:{...base,start:0,end:.00001}}),/degenerate/);
});

test('fog float packing agrees exactly with original native execution in both profiles and three modes',()=>{
 for(const record of Object.values(catalogue.nativeNumericalChecks.fog))assert.deepEqual(packFog(record.input),record.result.packed);
 assert.equal(fogFactor(catalogue.fogProfiles['scene-authored'],0),1);
 assert.equal(fogFactor(catalogue.fogProfiles['scene-authored'],60),0);
 for(const mode of [2,3])assert.ok(fogFactor({...catalogue.fogProfiles['scene-authored'],mode},30)>0);
 const tiny={...catalogue.fogProfiles['scene-authored'],start:0,end:.00001};
 assert.deepEqual(packFog(tiny).slice(2),[-0,0]);
});

test('catalogue loader resolves private subpaths, uses only injected fetch and rejects mutation/abort',async()=>{
 const calls=[];
 const load=bytes=>loadEngineInputCatalogue({resolveAsset:p=>new URL(p,'https://private.invalid/starwars/'),fetcher:async(url,opts)=>{
  calls.push({url:String(url),credentials:opts.credentials});return {ok:true,arrayBuffer:async()=>bytes};
 }});
 assert.equal((await load(raw)).unityVersion,'6000.3.27f2');
 assert.equal(calls[0].url,'https://private.invalid/starwars/assets/cantina-modern-engine-globals/catalogue.json');
 assert.equal(calls[0].credentials,'same-origin');
 await assert.rejects(load(new TextEncoder().encode('{}')),/hash mismatch/);
 const controller=new AbortController();controller.abort();let called=false;
 await assert.rejects(loadEngineInputCatalogue({resolveAsset:x=>x,signal:controller.signal,fetcher:()=>{called=true;}}),{name:'AbortError'});
 assert.equal(called,false);
});
