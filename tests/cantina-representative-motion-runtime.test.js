import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {webcrypto} from 'node:crypto';
import * as THREE from 'three';
import {clone} from 'three/addons/utils/SkeletonUtils.js';
import {readRig} from '../tools/owned-pose-rig.mjs';
import {createRepresentativeMotionLibrary} from '../cantina-representative-motion-runtime.js';

const base=new URL('../',import.meta.url),manifest=JSON.parse(await fs.readFile(new URL('assets/cantina/representative-motion/manifest.json',base))),rig=manifest.rigs.visas_marr;
const patron=(id='one')=>({account:{allyCode:id,portraitId:'PLAYERPORTRAIT_VISAS'},definition:'VISASMARR',modelKey:'visas_marr'});
const appearance={portraitId:'PLAYERPORTRAIT_VISAS',definition:'VISASMARR',modelKey:'visas_marr'};

// Read actual exported geometry/hierarchy/skin weights/inverse binds. Replace only
// texture decoding with untextured materials; no simplified skeleton/contact data.
function skinnedRoot(buffer){
 const rig=readRig(buffer),doc=rig.doc,view=new DataView(buffer),bin=28+view.getUint32(12,true),width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16},types={5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array};
 const accessor=id=>{const a=doc.accessors[id],b=doc.bufferViews[a.bufferView];return new types[a.componentType](buffer,bin+(b.byteOffset||0)+(a.byteOffset||0),a.count*width[a.type]);};
 const replacements=new Map();
 for(let i=0;i<doc.nodes.length;i++)if(doc.nodes[i].extras?.nativeBoneName){const old=rig.nodes[i],bone=new THREE.Bone();bone.name=old.name;bone.userData=old.userData;bone.position.copy(old.position);bone.quaternion.copy(old.quaternion);bone.scale.copy(old.scale);replacements.set(old,bone);rig.nodes[i]=bone;}
 function replaceChildren(node){for(const old of [...node.children]){const child=replacements.get(old)||old;if(child!==old){node.remove(old);node.add(child);for(const nested of [...old.children])child.add(nested);}replaceChildren(child);}}
 replaceChildren(rig.root);
 doc.nodes.forEach((node,index)=>{
  if(node.mesh===undefined)return;const host=rig.nodes[index],skin=doc.skins[node.skin];if(!skin)return;
  const matrices=accessor(skin.inverseBindMatrices),skeleton=new THREE.Skeleton(skin.joints.map(i=>rig.nodes[i]),skin.joints.map((_,i)=>new THREE.Matrix4().fromArray(matrices,i*16)));
  doc.meshes[node.mesh].primitives.forEach((p,i)=>{const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.BufferAttribute(accessor(p.attributes.POSITION).slice(),3));geometry.setAttribute('skinIndex',new THREE.BufferAttribute(accessor(p.attributes.JOINTS_0).slice(),4));geometry.setAttribute('skinWeight',new THREE.BufferAttribute(accessor(p.attributes.WEIGHTS_0).slice(),4));const mesh=new THREE.SkinnedMesh(geometry,new THREE.MeshStandardMaterial());mesh.name=i?host.name+'_'+i:host.name;host.add(mesh);mesh.bind(skeleton,new THREE.Matrix4());});
 });
 rig.root.updateMatrixWorld(true);return rig.root;
}
function harness({change,prepareAvatarRender}={}){
 const requests=[],parsed=[],loader={async parseAsync(buffer,path){parsed.push(path);return {scene:skinnedRoot(buffer)};}};
 const fetcher=async url=>{requests.push(String(url));let bytes=await fs.readFile(url);if(change)bytes=await change(String(url),bytes);return new Response(bytes);};
 return {library:createRepresentativeMotionLibrary({loader,fetcher,crypto:webcrypto,prepareAvatarRender}),requests,parsed};
}
function soleY(root){
 const meshes=new Map();root.traverse(n=>{if(n.isSkinnedMesh){n.skeleton.update();meshes.set(n.name,n);}});let min=Infinity;const point=new THREE.Vector3();
 for(const sole of rig.idle.contact.soles)for(const vertex of sole.vertices){const mesh=meshes.get(sole.mesh);mesh.getVertexPosition(vertex,point).applyMatrix4(mesh.matrixWorld);min=Math.min(min,point.y);}return min;
}

test('appearance support is exact, requires the selected account portrait and never requires or asserts ownership',async()=>{
 let prepared=0;const h=harness({prepareAvatarRender:()=>prepared++});assert.equal(h.requests.length,0);assert.equal(h.library.supports(appearance),true);
 for(const value of [{...appearance,portraitId:'PLAYERPORTRAIT_KELDOR'},{...appearance,portraitId:'PLAYERPORTRAIT_AHSOKA'},{...appearance,modelKey:'plokoon'},{...appearance,definition:'VADER'},{...appearance,portraitId:'__proto__'},null])assert.equal(h.library.supports(value),false);
 for(const p of [{...patron(),account:{portraitId:'PLAYERPORTRAIT_KELDOR'}},{...patron(),portraitId:'PLAYERPORTRAIT_KELDOR'},{...patron(),modelKey:'plokoon'},{...patron(),definition:'VADER'},{...patron(),account:{}},null])await assert.rejects(h.library.load(p),/exact selected Visas portrait/);
 assert.equal(h.requests.length,0);
 const [one,two]=await Promise.all([h.library.load(patron()),h.library.load(patron('two'))]);assert.equal(one.template,two.template);assert.equal(h.parsed.length,1);assert.equal(h.requests.length,6);assert.equal(prepared,1);
 assert.equal(one.template.userData.representativeMotionIdentity.appearanceOnly,true);assert.equal(one.template.userData.representativeMotionIdentity.ownershipEvidence,false);assert.equal(one.template.userData.ownedMotionIdentity,undefined);
 assert.equal(one.template.userData.nativeAnimation,one.idleData);assert.deepEqual(one.idleData,JSON.parse(await fs.readFile(new URL('assets/cantina/representative-motion/'+rig.idle.file,base))));assert.ok(Object.isFrozen(one.idleData));assert.ok(one.idleData.tracks.some(t=>t.bone==='Right_wpn_offsetJNT'&&t.property==='scale'));assert.equal(one.poses.length,2);assert.equal(one.template.scale.y,1);
 assert.equal(one.radius,Math.max(rig.idle.contact.clearanceRadius,...Object.values(rig.clips).map(c=>c.contact.clearanceRadius))+.12);
 await h.library.load(patron('three'));assert.equal(h.requests.length,6);h.library.dispose();
});

test('every model/idle/motion hash is checked before parsing; mismatched Avatar, model path and motion path fail closed',async()=>{
 for(const suffix of ['visas_marr.glb','visas_marr-idle.json','visas_marr-hmn_barpatron_walk.json','visas_marr-hmn_cantina_standingfidget_lookleft.json','visas_marr-hmn_cantina_standingfidget_shoulder.json']){
  const h=harness({change:(url,bytes)=>url.endsWith(suffix)?Buffer.concat([bytes,Buffer.from(' ')]):bytes});await assert.rejects(h.library.load(patron()),/SHA-256 mismatch/);assert.equal(h.parsed.length,0);await assert.rejects(h.library.load(patron()),/SHA-256 mismatch/);assert.equal(h.requests.filter(url=>url.endsWith(suffix)).length,2);h.library.dispose();
 }
 for(const mutate of [r=>r.avatar='967194091658367447',r=>r.modelFile='assets/cantina/avatars/visas_marr.glb',r=>r.portraitId='PLAYERPORTRAIT_KELDOR',r=>r.clips.hmn_barpatron_walk.file='han-hmn_barpatron_walk.json']){
  const changed=structuredClone(manifest);mutate(changed.rigs.visas_marr);const h=harness({change:(url,bytes)=>url.endsWith('manifest.json')?Buffer.from(JSON.stringify(changed)):bytes});await assert.rejects(h.library.load(patron()),/identity mismatch|asset path mismatch/);assert.equal(h.parsed.length,0);h.library.dispose();
 }
});

test('one mixer/four cached actions keep exact native soles grounded through idle, entry, fidget, interrupted and exit blends under a moving parent',async()=>{
 const h=harness(),asset=await h.library.load(patron()),root=clone(asset.template),parent=new THREE.Group();parent.position.set(3,-3.73,5);parent.rotation.y=.3;parent.add(root);root.rotation.y=-.4;
 const calls=[],motion=asset.createMotion(root,3,{floorY:()=>parent.position.y,onUnsafe:e=>calls.push(e)});assert.equal(asset.createMotion(root,3,{floorY:-3.73}),motion);assert.equal(motion.mixer._actions.length,4);assert.equal(motion.mixer._listeners.finished.length,1);
 let now=0,maxError=0;const sample=()=>{now+=1/120;root.position.x+=.0002;parent.position.z+=.0001;parent.rotation.y+=.00005;parent.position.y+=.00001;const before=root.position.clone();assert.equal(motion.sample(now),true,JSON.stringify(motion.contactState));maxError=Math.max(maxError,Math.abs(soleY(root)-parent.position.y));assert.deepEqual(root.position,before);};
 for(let frame=0;frame<240;frame++)sample();
 for(const clip of [asset.walkData,...asset.poses]){assert.equal(motion.play(clip.name),true);for(let i=0;i<90;i++)sample();motion.play(asset.idleData.name);for(let i=0;i<90;i++)sample();}
 motion.play(asset.walkData.name);for(let i=0;i<10;i++)sample();motion.play(asset.poses[1].name);for(let i=0;i<10;i++)sample();motion.play(asset.poses[0].name);for(let i=0;i<90;i++)sample();
 assert.ok(maxError<1e-5,String(maxError));assert.deepEqual(calls,[]);assert.equal(root.position.y,0);assert.equal(motion.mixer._actions.length,4);h.library.dispose();
});

test('bounded delta updates exactly once per sample, one-shot clips return to the actual idle and unsupported seat/drink actions remain unavailable',async()=>{
 const h=harness(),asset=await h.library.load(patron()),root=clone(asset.template),motion=asset.createMotion(root,0,{floorY:0});const updates=[],update=motion.mixer.update.bind(motion.mixer);motion.mixer.update=dt=>{updates.push(dt);return update(dt);};
 motion.sample(0);motion.sample(10);motion.sample(10.01);motion.sample(9);motion.sample(Infinity);assert.deepEqual(updates.map(n=>Math.round(n*100)/100),[0,.1,.01,0,0]);
 assert.equal(motion.play('seated'),false);assert.equal(motion.play('drinking'),false);motion.play(asset.poses[1].name);for(let i=0;i<55;i++)motion.sample(11+i*.1);assert.equal(motion.currentClip,asset.idleData.name);assert.equal(motion.disabled,false);h.library.dispose();
});

test('bad contact, nonlevel/scaled placement and selection changes disable once, restore exact idle and never teleport or substitute a root',async()=>{
 for(const failure of ['floor','nan','probe','tilt','scale','portrait','account']){
  const p=patron(),h=harness(),asset=await h.library.load(p),root=clone(asset.template),calls=[];let floor=0;
  const motion=asset.createMotion(root,1,{floorY:()=>floor,onUnsafe:e=>calls.push(e)});motion.sample(0);motion.play(asset.walkData.name);
  if(failure==='floor')floor=4;if(failure==='nan')floor=NaN;if(failure==='probe')root.traverse(n=>{if(n.isSkinnedMesh)n.geometry.setAttribute('position',new THREE.BufferAttribute(new Float32Array(3),3));});if(failure==='tilt')root.rotation.x=.1;if(failure==='scale')root.scale.setScalar(2);if(failure==='portrait')p.account.portraitId='PLAYERPORTRAIT_KELDOR';if(failure==='account')p.account.allyCode='different';
  const position=root.position.clone();assert.equal(motion.sample(.1),false);assert.equal(motion.disabled,true);assert.equal(motion.currentClip,asset.idleData.name);assert.equal(motion.play(asset.walkData.name),false);assert.deepEqual(root.position,position);
  motion.sample(.2);motion.sample(.3);assert.equal(calls.length,1);assert.equal(calls[0].appearanceOnly,true);assert.equal(calls[0].ownershipEvidence,false);assert.ok(motion.contactState.reason);h.library.dispose();
 }
});

test('account mixers stay separate, foreign/mutated clone receipts fail, and disposal releases cached actions/listeners and shared GPU resources once',async()=>{
 const h=harness(),one=await h.library.load(patron()),two=await h.library.load(patron('two')),root=clone(one.template),other=clone(two.template);
 assert.throws(()=>one.createMotion(new THREE.Group(),0,{floorY:0}),/verified representative model/);assert.throws(()=>one.createMotion(root,0,{}),/floorY/);
 const bad=clone(one.template);bad.userData.representativeMotionIdentity.avatar='0';assert.throws(()=>one.createMotion(bad,0,{floorY:0}),/verified representative model/);
 const tilted=clone(one.template);tilted.rotation.x=.1;assert.throws(()=>one.createMotion(tilted,0,{floorY:0}),/level yaw/);
 const first=one.createMotion(root,0,{floorY:0}),second=two.createMotion(other,0,{floorY:0});assert.notEqual(first.mixer,second.mixer);assert.throws(()=>two.createMotion(root,0,{floorY:0}),/another representative mixer\/account/);
 first.sample(0);second.sample(0);first.play(one.walkData.name);first.sample(.1);assert.equal(second.currentClip,two.idleData.name);
 const resources=new Set(),texture=new THREE.Texture();one.template.traverse(n=>{if(n.geometry)resources.add(n.geometry);for(const material of [n.material].flat().filter(Boolean)){material.map=texture;resources.add(material);}});resources.add(texture);let freed=0;resources.forEach(r=>r.addEventListener('dispose',()=>freed++));
 first.dispose();first.dispose();assert.equal(first.mixer._actions.length,0);assert.equal(first.mixer._bindings.length,0);assert.equal(first.mixer._listeners.finished.length,0);assert.equal(freed,0);assert.equal(first.sample(.2),false);
 h.library.dispose();h.library.dispose();assert.equal(second.mixer._actions.length,0);assert.equal(freed,resources.size);await assert.rejects(h.library.load(patron()),/disposed/);
});

test('pending selection switches fail closed and disposal during preparation releases its eventual template exactly once',async()=>{
 let begin,finish;const ready=new Promise(resolve=>begin=resolve),gate=new Promise(resolve=>finish=resolve),p=patron();const h=harness({prepareAvatarRender:async()=>{begin();await gate;}}),pending=h.library.load(p);
 await ready;p.account.portraitId='PLAYERPORTRAIT_KELDOR';finish();await assert.rejects(pending,/changed while loading/);h.library.dispose();
 let start,release,freed=0;const entered=new Promise(resolve=>start=resolve),wait=new Promise(resolve=>release=resolve),second=harness({prepareAvatarRender:async gltf=>{gltf.scene.traverse(n=>n.geometry?.addEventListener('dispose',()=>freed++));start();await wait;}}),loading=second.library.load(patron());
 await entered;second.library.dispose();const before=freed;release();await assert.rejects(loading,/disposed/);assert.ok(before>0);assert.equal(freed,before);
});
