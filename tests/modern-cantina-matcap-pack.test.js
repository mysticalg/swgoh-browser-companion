import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as T from 'three';
import {WebGLUniforms} from 'three/src/renderers/webgl/WebGLUniforms.js';
import {packNativeConstants,selectedPrograms} from '../assets/cantina-modern-matcap/adapter.mjs';
import {createModernCantinaRoom} from '../assets/cantina-modern-runtime/room.mjs';
import {attachModernMatcap,modernMatcapReviewFrame} from '../modern-cantina-matcap.js';
import {createModernMatcapConstantPacker,createModernMatcapPackedUpdate} from '../modern-cantina-matcap-pack.js';

const source=JSON.parse(await fs.readFile('assets/cantina-modern-matcap/source.json'));
const admitted=source.materials.flatMap(material=>{try{return [{material,selected:selectedPrograms(source,material)}];}catch{return [];}});
const flat=rows=>new Float32Array(rows.flat(2));
const frame=named=>({output:'raw-Gamma-no-encoding',coordinates:'Unity-local-LH/column-major/D3D-clip01',provenance:'pure differential fixture',named});
function namedValues(seed=0){
 let state=seed+417;const random=()=>((state=Math.imul(state,1664525)+1013904223>>>0)/2**32);
 const names=new Set([...source.shader.nameIndices.map(([name])=>name),...source.programs.flatMap(program=>program.parameters.records.map(record=>record.name))]);
 return Object.fromEntries([...names].map(name=>[name,Array.from({length:64},(_,i)=>i%13===0?-0:(random()-.5)*1000)]));
}
function liveMaterial(){return {uniforms:Object.fromEntries(Array.from({length:5},(_,c)=>['c'+c,{value:Array.from({length:64},()=>new T.Vector4(17,18,19,20))}]))};}
const liveRows=material=>Array.from({length:5},(_,c)=>material.uniforms['c'+c].value.map(v=>v.toArray()));
function originalUpdate(src,native,selected,materials,input){
 if(input?.output!=='raw-Gamma-no-encoding'||input?.coordinates!=='Unity-local-LH/column-major/D3D-clip01'||!input?.named||!input.provenance)throw Error('Explicit source/App review frame provenance required');
 for(let i=0;i<materials.length;i++){
  const rows=packNativeConstants(src,native[i],selected[i],input.named);
  for(let c=0;c<5;c++)for(let row=0;row<64;row++)materials[i].uniforms['c'+c].value[row].fromArray(rows[c][row]);
 }
 return true;
}
function outcome(fn){try{return {value:fn()};}catch(error){return {error:{name:error.name,message:error.message}};}}

test('all admitted native material/program pairs match every Float32 lane, current material values and input read order',()=>{
 assert(admitted.length>=10);
 for(const {material,selected} of admitted){
  const current=structuredClone(material),pack=createModernMatcapConstantPacker(source,current,selected);
  for(let sample=0;sample<24;sample++){
   const named=namedValues(sample),expectedReads=[],actualReads=[];
   // Source values remain live; replacement/removal of saved entries is also
   // handled by the canonical materialValues call, rather than a value cache.
   if(sample===5)for(const entry of current.native.m_SavedProperties.m_Floats)entry[1]*=.75;
   if(sample===8)for(const entry of current.native.m_SavedProperties.m_Colors){entry[1].r=-0;entry[1].g=.333333333333;}
   if(sample===12)current.native.m_SavedProperties.m_Floats=current.native.m_SavedProperties.m_Floats.slice(1);
   if(sample===16)current.native.m_SavedProperties.m_Colors=current.native.m_SavedProperties.m_Colors.slice(1);
   const expected=packNativeConstants(source,current,selected,new Proxy(named,{get(o,key){expectedReads.push(key);return o[key];}}));
   const actual=pack(new Proxy(named,{get(o,key){actualReads.push(key);return o[key];}}));
   assert.deepEqual(actual,flat(expected),`${material.id}/${sample}`);
   assert.deepEqual(actualReads,expectedReads,'ordered external reads, including repeated/overlapping writes');
   const reused=pack(named);assert.equal(reused,actual,'one private reusable numeric buffer');
   // Every unwritten lane is zero again even if a previous consumer modified
   // the scratch. Live uniform holes are copied too, rather than left stale.
   reused.fill(1234);assert.deepEqual(pack(named),flat(expected));
  }
 }
});

test('validation, unused trailing lanes, signed zero, sparse inputs and Float32 overflow exactly match the native packer',()=>{
 for(const {material,selected} of admitted){
  const pack=createModernMatcapConstantPacker(source,material,selected),named=namedValues(),reads=[];
  packNativeConstants(source,material,selected,new Proxy(named,{get(o,key){reads.push(key);return o[key];}}));
  for(const key of new Set(reads))for(const bad of [undefined,null,[],new Float32Array(64),[NaN],Array(64).fill(Infinity),[...named[key],Number.MAX_VALUE],[...named[key],NaN]]){
   const changed={...named,[key]:bad},expected=outcome(()=>flat(packNativeConstants(source,material,selected,changed))),actual=outcome(()=>pack(changed));
   assert.deepEqual(actual,expected,`${material.id}/${key}/${String(bad)}`);
   assert.deepEqual(pack(named),flat(packNativeConstants(source,material,selected,named)),'recovery after private partial writes');
  }
  for(const special of [-0,0,Number.MIN_VALUE,-Number.MIN_VALUE,Math.fround(3.4028234663852886e38)]){
   const changed=Object.fromEntries(Object.entries(named).map(([key,value])=>[key,value.map(()=>special)]));
   assert.deepEqual(pack(changed),flat(packNativeConstants(source,material,selected,changed)));
  }
  const sparse=Object.fromEntries(Object.keys(named).map(key=>[key,Array(64)]));
  assert.deepEqual(pack(sparse),flat(packNativeConstants(source,material,selected,sparse)),'native sparse-array validation/write semantics');
 }
});

test('ordered overlaps, material precedence and per-material failure/partial-update boundaries remain native',()=>{
 const src={shader:{nameIndices:[['$Globals',0],['UnityPerCamera',1],['x',2],['y',3]],properties:{m_Props:[{m_Name:'x','m_DefValue[0]':1,'m_DefValue[1]':2,'m_DefValue[2]':3,'m_DefValue[3]':4}]},commonParameters:{progVertex:{m_ConstantBuffers:[{m_NameIndex:0,m_VectorParams:[{m_NameIndex:2,m_Index:0,m_Dim:4}],m_MatrixParams:[]}]},progFragment:{m_ConstantBuffers:[]}}}},material={native:{m_SavedProperties:{m_Floats:[],m_Colors:[]}}};
 const program=[{stage:15,parameters:{records:[{buffer:'UnityPerCamera',name:'y',followingInt32:[0,1,4,0,0,0]}]}},{stage:17,parameters:{records:[{buffer:'$Globals',name:'x',followingInt32:[0,1,4,0,0,0]}]}}];
 const pack=createModernMatcapConstantPacker(src,material,program),named={x:[91,92,93,94],y:[5,6,7,8]};
 assert.deepEqual(pack(named),flat(packNativeConstants(src,material,program,named)));
 assert.deepEqual([...pack(named).slice(0,4)],[1,2,3,4]);
 // A saved color overrides both the source default and supplied named globals.
 material.native.m_SavedProperties.m_Colors.push(['x',{r:-0,g:11,b:12,a:13}]);
 assert.deepEqual(pack(named),flat(packNativeConstants(src,material,program,named)));
 const second=structuredClone(material);second.native.m_SavedProperties.m_Colors[0][1].a=Number.MAX_VALUE;
 const expected=[liveMaterial(),liveMaterial()],actual=[liveMaterial(),liveMaterial()];
 const update=createModernMatcapPackedUpdate(src,[material,second],[program,program],actual);
 const before=liveRows(actual[1]);
 assert.deepEqual(outcome(()=>update(frame(named))),outcome(()=>originalUpdate(src,[material,second],[program,program],expected,frame(named))));
 assert.deepEqual(actual.map(liveRows),expected.map(liveRows));assert.deepEqual(liveRows(actual[1]),before);
 second.native.m_SavedProperties.m_Colors[0][1].a=14;
 assert.equal(update(frame(named)),true);originalUpdate(src,[material,second],[program,program],expected,frame(named));assert.deepEqual(actual.map(liveRows),expected.map(liveRows));
 for(const input of [null,{},frame(null),{...frame(named),output:'encoded'},{...frame(named),coordinates:'other'},{...frame(named),provenance:''}]){
  const saved=actual.map(liveRows);assert.deepEqual(outcome(()=>update(input)),outcome(()=>originalUpdate(src,[material,second],[program,program],expected,input)));assert.deepEqual(actual.map(liveRows),saved);
 }
});

// Use Three's actual uniform parser/upload path; this is transport equality,
// not a model of render scheduling or a claim about the number of uploads.
function transport(material,size=64){
 const log=[],infos=Array.from({length:5},(_,c)=>({name:'c'+c+'[0]',size,type:0x8b52}));
 for(const name of Object.keys(material.uniforms).filter(name=>/^tex\d+$/.test(name)))infos.push({name,size:1,type:0x8b5e});
 const gl={ACTIVE_UNIFORMS:0x8b86,getProgramParameter:()=>infos.length,getActiveUniform:(_,i)=>infos[i],getUniformLocation:(_,name)=>name,uniform4fv:(name,data)=>log.push([name,Array.from(data)]),uniform1i:(name,unit)=>log.push([name,unit])};
 const uniforms=new WebGLUniforms(gl,{});let next=0;
 const textures={allocateTextureUnit:()=>next++,setTexture2D:(texture,unit)=>log.push(['texture',unit,texture])};
 WebGLUniforms.upload(gl,WebGLUniforms.seqWithValue(uniforms.seq,material.uniforms),material.uniforms,textures);
 return log;
}
test('actual Three serialization remains equal for all active row sizes and current textures/uniform containers',()=>{
 const {material,selected}=admitted[0],expected=liveMaterial(),actual=liveMaterial(),update=createModernMatcapPackedUpdate(source,[material],[selected],[actual]);
 const vectors=actual.uniforms.c0.value;
 for(let i=0;i<8;i++){
  const named=namedValues(i);update(frame(named));originalUpdate(source,[material],[selected],[expected],frame(named));
  assert.equal(actual.uniforms.c0.value,vectors);assert(actual.uniforms.c0.value.every(value=>value.isVector4));
  const texture=new T.Texture();actual.uniforms.tex0=expected.uniforms.tex0={value:texture};
  for(const size of [1,2,8,16,32,64]){
   const a=transport(actual,size),b=transport(expected,size);assert.deepEqual(a,b);
   for(const [name,value] of a)if(/^c\d/.test(name))assert.equal(value.length,size*4);
  }
  texture.dispose();
 }
});

const resolveAsset=path=>'https://matcap-pack.invalid/'+path,image=async()=>({width:1,height:1,close(){}});
async function fetcher(url,{signal}={}){signal?.throwIfAborted();const path=decodeURIComponent(new URL(url).pathname.slice(1));assert(path.startsWith('assets/'));return new Response(await fs.readFile(path));}
async function createRoom(){const before=globalThis.createImageBitmap;globalThis.createImageBitmap=image;try{return await createModernCantinaRoom({THREE:T,resolveAsset,fetcher,nativeGlobals:{lightmapDecodeMultiplier:5,fog:null}});}finally{globalThis.createImageBitmap=before;}}
function objects(room){const result=new Map();room.root.traverse(o=>{if(o.isMesh)result.set(o.userData.nativeRendererId,o);});return result;}

test('actual admitted factory hooks match the unchanged custom-frame path across every material and dispose/abort ownership',async()=>{
 const room=await createRoom(),map=objects(room),original=new Map([...map].map(([id,o])=>[id,{material:o.material,hook:o.onBeforeRender}]));
 const camera=new T.PerspectiveCamera(43,1.6,.1,800),renderer={getDrawingBufferSize:v=>v.set(1280,800)},records=[];
 let api;
 try{
  for(const custom of [false,true]){
   let calls=0;
   api=await attachModernMatcap({room,THREE:T,resolveAsset,fetcher,imageDecoder:image,...(custom?{getFrame:context=>{calls++;return modernMatcapReviewFrame(context);}}:{})});
   const pass=[];
   for(let sample=0;sample<5;sample++){
    camera.position.set(sample*.3,2-sample*.1,3+sample*.2);camera.near=.1+sample*.01;camera.aspect=1.6+sample*.1;camera.updateProjectionMatrix();camera.updateMatrixWorld(true);room.root.updateMatrixWorld(true);api.update(sample*.137);
    for(const id of api.diagnostics().admitted){
     const o=map.get(id),m=[o.material].flat()[0];
     // Corrupt every live row, including unused rows; every draw resets the
     // complete native buffers, while preserving all public Vector4 identities.
     const before=m.uniforms.c0.value[0];for(let c=0;c<5;c++)for(const v of m.uniforms['c'+c].value)v.set(9,8,7,6);
     o.onBeforeRender(renderer,null,camera,o.geometry,m);
     assert.equal(m.uniforms.c0.value[0],before);pass.push({id,rows:liveRows(m),transport:transport(m)});
    }
   }
   if(custom)assert.equal(calls,5*api.diagnostics().admitted.length);
   records.push(pass);api.dispose();await api.settled();api=null;
   for(const [id,o] of map){assert.equal(o.material,original.get(id).material);assert.equal(o.onBeforeRender,original.get(id).hook);assert.equal(o.userData.nativeMatcapPoseLease,undefined);}
  }
  // Texture resources belong to each admission, so compare native slot IDs
  // separately while keeping transport numerics and sampler unit ordering exact.
  const normalize=pass=>pass.map(record=>({...record,transport:record.transport.map(entry=>entry[0]==='texture'?[entry[0],entry[1],entry[2].userData.nativeTextureId??'owned-native-texture']:entry)}));
  assert.deepEqual(normalize(records[0]),normalize(records[1]));
  const controller=new AbortController();api=await attachModernMatcap({room,THREE:T,resolveAsset,fetcher,imageDecoder:image,signal:controller.signal});
  const o=map.get(api.diagnostics().admitted[0]),foreign=()=>{};o.onBeforeRender=foreign;controller.abort();await api.settled();
  assert.equal(o.onBeforeRender,foreign,'later callback owner survives abort');assert.equal(o.material,original.get(o.userData.nativeRendererId).material);assert.equal(api.diagnostics().textureRefs,0);
  o.onBeforeRender=original.get(o.userData.nativeRendererId).hook;
 }finally{api?.dispose();room.dispose();}
});

test('default packed hooks keep prior-hook order and leave complete live uniforms unchanged on rejected draw inputs',async()=>{
 const room=await createRoom(),o=objects(room).get('4478'),before=o.onBeforeRender,events=[];
 o.onBeforeRender=function(...args){events.push('prior');before.call(this,...args);};
 let api;
 try{
  api=await attachModernMatcap({room,THREE:T,resolveAsset,fetcher,imageDecoder:image});
  const camera=new T.PerspectiveCamera();camera.updateMatrixWorld(true);room.root.updateMatrixWorld(true);const unity=room.root.children.find(n=>n.name==='unity-native-space'),material=[o.material].flat()[0];
  let width=1280;const renderer={getDrawingBufferSize:v=>{events.push('viewport');return v.set(width,800);}},draw=()=>o.onBeforeRender(renderer,null,camera,o.geometry,material);
  draw();assert.deepEqual(events,['viewport','prior']);events.length=0;const saved=liveRows(material);
  width=0;assert.throws(draw,/Actual drawing-buffer/);assert.deepEqual(events,['viewport','prior']);assert.deepEqual(liveRows(material),saved);width=1280;events.length=0;
  const value=unity.matrixWorld.elements[0];unity.matrixWorld.elements[0]=NaN;assert.throws(draw,/Required native input/);assert.deepEqual(liveRows(material),saved);unity.matrixWorld.elements[0]=value;
  draw();assert.deepEqual(liveRows(material),saved,'recovery after a failed packed frame');
 }finally{api?.dispose();room.dispose();}
});

test('abort between native attachment resolution and parent continuation cannot reinstall a released packed hook',async()=>{
 const room=await createRoom(),map=objects(room),original=new Map([...map].map(([id,o])=>[id,{material:o.material,hook:o.onBeforeRender}])),controller=new AbortController();let queued=false;
 class ShaderMaterial extends T.ShaderMaterial{
  constructor(...args){super(...args);if(!queued){queued=true;queueMicrotask(()=>controller.abort());}}
 }
 try{
  await assert.rejects(attachModernMatcap({room,THREE:{...T,ShaderMaterial},resolveAsset,fetcher,imageDecoder:image,signal:controller.signal}),/aborted/);
  assert(queued,'abort was scheduled by actual native material admission');
  for(const [id,o] of map){assert.equal(o.material,original.get(id).material);assert.equal(o.onBeforeRender,original.get(id).hook);assert.equal(o.userData.nativeMatcapPoseLease,undefined);}
 }finally{room.dispose();}
});
