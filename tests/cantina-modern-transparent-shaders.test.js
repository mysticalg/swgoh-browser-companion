import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import * as T from 'three';
import {createTransparentFactory,sha,SOURCE_SHA256} from '../assets/cantina-modern-transparent-shaders/factory.mjs';
const base='assets/cantina-modern-transparent-shaders/',bytes=fs.readFileSync(base+'source.json'),source=JSON.parse(bytes);
function fixture(shader='757'){
 const b=source.bindings.find(b=>b.meshId==='unity default resources:10210'&&source.materials.find(m=>m.id===b.materialId).shader.endsWith(':'+shader)),mesh=source.meshes.find(m=>m.id===b.meshId),buffer=fs.readFileSync('assets/cantina-modern/'+mesh.path),raw=buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.byteLength),g=new T.BufferGeometry();
 for(const name of ['position','uv']){const a=mesh.attributes[name];g.setAttribute(name,new T.BufferAttribute(new Float32Array(raw,a.offset,a.count*a.itemSize),a.itemSize));}
 const a=mesh.attributes.index,indices=new Uint32Array(raw,a.offset,a.count),selected=[];for(let i=0;i<b.groups.count;i++){const group=mesh.groups[b.groups.first+i];selected.push(...indices.slice(group.start,group.start+group.count));}g.setIndex(selected);for(const group of b.drawGroups)g.addGroup(group.start,group.count,group.materialIndex);
 const old=new T.MeshBasicMaterial();old.userData.nativeMaterialId=b.materialId;const object=new T.Mesh(g,[old]),root=new T.Group();object.userData.nativeRendererId=b.rendererId;root.add(object);
 return {root,object,old,array:object.material,receipt:{verified:true,rendererId:b.rendererId,materialSlot:b.materialSlot,meshSha256:mesh.sha256,shaderSha256:source.shaders[shader].serializedSha256,uv1:[.23,.71],color:[.4,.5,.6,.7],sourceRef:'SYNTHETIC constant GPU input fixture; NOT native missing-stream default proof',proofSha256:'f'.repeat(64)}};
}
function textures(){const leases=[];return {leases,async provider(meta){const s=meta.metadata.m_TextureSettings,texture=new T.DataTexture(new Uint8Array([255,255,255,255]),1,1);texture.colorSpace=T.NoColorSpace;texture.flipY=false;texture.generateMipmaps=false;texture.magFilter=texture.minFilter=s.m_FilterMode===0?T.NearestFilter:T.LinearFilter;texture.wrapS=s.m_WrapU===1?T.ClampToEdgeWrapping:T.RepeatWrapping;texture.wrapT=s.m_WrapV===1?T.ClampToEdgeWrapping:T.RepeatWrapping;let count=0;const lease={texture,pngSha256:meta.pngSha256,release(){count++;},get released(){return count;}};leases.push(lease);return lease;}};}
const factory=(t,extras={})=>createTransparentFactory({THREE:T,sourceBytes:bytes,textureProvider:t.provider,drawContext:()=>{},outputContract:'source-raw-gamma',...extras});
test('exact24programs/42bindings and original missing-channel evidence are pinned, not manufactured defaults',async()=>{
 assert.equal(await sha(bytes),SOURCE_SHA256);assert.equal(source.bindings.length,42);assert.equal(source.materials.length,11);
 for(const shader of Object.values(source.shaders))for(const p of shader.programs){assert.equal(await sha(fs.readFileSync(base+p.dxbcFile)),p.dxbcSha256);assert.equal(await sha(fs.readFileSync(base+p.assemblyFile)),p.assemblySha256);}
 for(const mesh of source.meshes){assert.equal(mesh.nativeInputChannels[3].dimension,0);assert.equal(mesh.nativeInputChannels[5].dimension,0);assert(!mesh.attributes.color&&!mesh.attributes.uv1);}
 const o=fixture(),t=textures(),api=await factory(t),h=await api.attach(o.root);assert.equal(h.count,0);assert.equal(h.pending,1);assert.equal(api.diagnostics().pending[0].reason,'native-missing-vertex-stream-context-unproved');assert.equal(t.leases.length,0);assert.equal(o.object.material,o.array);await api.dispose();
});
test('explicit scoped input permits source program but wrong source/geometry/texture/keyword never admits',async()=>{
 const o=fixture(),t=textures(),api=await factory(t,{vertexInputProvider:()=>({...o.receipt,rendererId:'wrong'})});await assert.rejects(api.attach(o.root),/identity/);await api.dispose();
 const other=await factory(t,{vertexInputProvider:()=>o.receipt});o.object.geometry.attributes.uv.setX(0,.123);await assert.rejects(other.attach(o.root),/geometry/);await other.dispose();
 await assert.rejects(factory(t,{sourceBytes:new Uint8Array([0])}),/receipt/);await assert.rejects(factory(t,{outputContract:'guess-srgb'}),/Gamma/);
});
test('reentry restores material slots/order/hooks and releases only adapter leases exactly once',async()=>{
 const o=fixture('777'),t=textures(),api=await factory(t,{vertexInputProvider:()=>o.receipt}),after=o.object.onAfterRender;
 for(let i=0;i<3;i++){const h=await api.attach(o.root);assert.equal(h.count,1);assert.equal(o.object.material[0].blendDst,T.OneMinusSrcAlphaFactor);assert.equal(o.object.material[0].forceSinglePass,true);h.release();h.release();assert.equal(o.object.material[0],o.old);assert.equal(o.object.onAfterRender,after);assert.equal(o.object.renderOrder,0);}
 await api.dispose();await api.dispose();assert(t.leases.every(l=>l.released===1));assert.equal(api.diagnostics().materials,0);assert(o.object.geometry.attributes.position.count>0);
});
test('late async evidence after abort cannot attach, and competing factory cannot replace an owned draw',async()=>{
 const o=fixture(),t=textures(),a=await factory(t,{vertexInputProvider:()=>o.receipt}),b=await factory(t,{vertexInputProvider:()=>o.receipt}),h=await a.attach(o.root);await assert.rejects(b.attach(o.root),/already-owned/);h.release();await a.dispose();await b.dispose();
 let release,started;const entered=new Promise(r=>started=r),controller=new AbortController(),c=await factory(t,{signal:controller.signal,vertexInputProvider:()=>new Promise(r=>{release=()=>r(o.receipt);started();})}),pending=c.attach(o.root);await entered;controller.abort();release();await assert.rejects(pending,/aborted/);await c.dispose();assert.equal(o.object.material[0],o.old);
});
test('native single-pass raster correction is separate from unproved program admission and restores hooks/flags',async()=>{
 const o=fixture('777'),t=textures(),api=await factory(t),other=await factory(t),oldBefore=o.old.onBeforeRender,oldAfter=o.object.onAfterRender,single=o.old.forceSinglePass;
 const h=await api.attachRasterState(o.root);assert.equal(h.count,1);assert.equal(h.mode,'raster-state-only');assert.equal(o.object.material,o.array);assert.equal(o.old.forceSinglePass,true);assert.equal(api.diagnostics().admittedBindings,0);assert.equal(api.diagnostics().rasterStateBindings,1);assert.equal(t.leases.length,0);
 await assert.rejects(other.attachRasterState(o.root),/unowned/);h.release();h.release();assert.equal(o.old.forceSinglePass,single);assert.equal(o.old.onBeforeRender,oldBefore);assert.equal(o.object.onAfterRender,oldAfter);await api.dispose();await other.dispose();
});
