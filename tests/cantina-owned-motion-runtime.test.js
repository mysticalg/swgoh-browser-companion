import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {webcrypto} from 'node:crypto';
import * as THREE from 'three';
import {clone} from 'three/addons/utils/SkeletonUtils.js';
import {readRig} from '../tools/owned-pose-rig.mjs';
import {OWNED_MOTION_MODELS} from '../cantina-owned-motion-catalogue.js';
import {createOwnedMotionLibrary} from '../cantina-owned-motion-runtime.js';

const base=new URL('../',import.meta.url),manifest=JSON.parse(await fs.readFile(new URL('assets/cantina/owned-poses-v2/manifest.json',base)));
const patron=(key='han',id='one')=>({account:{id,rosterConfirmed:true,ownedDefinitions:[manifest.rigs[key].definition]},definition:manifest.rigs[key].definition,modelKey:key});

// Real exported GLB hierarchy, geometry, skin weights and inverse-bind matrices.
// Avoid texture/browser APIs while retaining the exact production sole contacts.
function skinnedRoot(buffer){
 const rig=readRig(buffer),doc=rig.doc,view=new DataView(buffer),bin=28+view.getUint32(12,true),width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16},types={5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array};
 const accessor=id=>{const a=doc.accessors[id],b=doc.bufferViews[a.bufferView];return new types[a.componentType](buffer,bin+(b.byteOffset||0)+(a.byteOffset||0),a.count*width[a.type]);};
 const replacements=new Map();
 for(let i=0;i<doc.nodes.length;i++)if(doc.nodes[i].extras?.nativeBoneName){
  const old=rig.nodes[i],bone=new THREE.Bone();bone.name=old.name;bone.userData=old.userData;bone.position.copy(old.position);bone.quaternion.copy(old.quaternion);bone.scale.copy(old.scale);replacements.set(old,bone);rig.nodes[i]=bone;
 }
 // Preserve original child order while replacing Object3D joints with Bones.
 function replaceChildren(node){const children=[...node.children];for(const old of children){const child=replacements.get(old)||old;if(child!==old){node.remove(old);node.add(child);for(const nested of [...old.children])child.add(nested);}replaceChildren(child);}}
 replaceChildren(rig.root);
 doc.nodes.forEach((node,index)=>{
  if(node.mesh===undefined)return;
  const host=rig.nodes[index],skin=doc.skins[node.skin];
  if(!skin)return;
  const matrices=accessor(skin.inverseBindMatrices),skeleton=new THREE.Skeleton(skin.joints.map(i=>rig.nodes[i]),skin.joints.map((_,i)=>new THREE.Matrix4().fromArray(matrices,i*16)));
  doc.meshes[node.mesh].primitives.forEach((p,i)=>{
   const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.BufferAttribute(accessor(p.attributes.POSITION).slice(),3));geometry.setAttribute('skinIndex',new THREE.BufferAttribute(accessor(p.attributes.JOINTS_0).slice(),4));geometry.setAttribute('skinWeight',new THREE.BufferAttribute(accessor(p.attributes.WEIGHTS_0).slice(),4));
   const mesh=new THREE.SkinnedMesh(geometry,new THREE.MeshStandardMaterial());mesh.name=i?host.name+'_'+i:host.name;host.add(mesh);mesh.bind(skeleton,new THREE.Matrix4());
  });
 });
 rig.root.updateWorldMatrix(true,true);return rig.root;
}

function harness({change,prepareAvatarRender}={}){
 const requests=[],parsed=[],loader={async parseAsync(buffer,path){parsed.push(path);return {scene:skinnedRoot(buffer)};}};
 const fetcher=async url=>{requests.push(String(url));let bytes=await fs.readFile(url);if(change)bytes=await change(String(url),bytes);return new Response(bytes);};
 const library=createOwnedMotionLibrary({loader,fetcher,crypto:webcrypto,prepareAvatarRender});
 return {library,requests,parsed};
}
function soleY(root,key){
 const meshes=new Map();root.traverse(n=>{if(n.isSkinnedMesh){n.skeleton.update();meshes.set(n.name,n);}});
 let min=Infinity;const point=new THREE.Vector3();for(const sole of Object.values(manifest.rigs[key].clips)[0].contact.soles){const mesh=meshes.get(sole.mesh);for(const index of sole.vertices){mesh.getVertexPosition(index,point).applyMatrix4(mesh.matrixWorld);min=Math.min(min,point.y);}}
 return min;
}

test('library is lazy, ownership is checked per account, exact selected assets are verified and six templates bound the cache',async()=>{
 let prepared=0;const h=harness({prepareAvatarRender:()=>{prepared++;}});
 assert.equal(h.requests.length,0);assert.equal(h.library.supports('HANSOLO'),true);assert.equal(h.library.supports('VADER'),false);
 for(const bad of [{...patron(),definition:'VADER'},{...patron(),modelKey:'luke_ep4'},{...patron(),account:{rosterConfirmed:false,ownedDefinitions:['HANSOLO']}},{...patron(),account:{rosterConfirmed:true,ownedDefinitions:[]}}])await assert.rejects(h.library.load(bad),/confirmed exact ownership/);
 assert.equal(h.requests.length,0);
 const [one,two]=await Promise.all([h.library.load(patron()),h.library.load(patron('han','two'))]);
 assert.equal(one.template,two.template);assert.equal(h.parsed.length,1);assert.equal(h.requests.length,6);assert.equal(prepared,1);
 assert.equal(one.template.userData.nativeAnimation,one.idleData);assert.equal(one.template.scale.x,1);assert.ok(Object.isFrozen(one.walkData));assert.equal(one.poses.length,2);
 assert.equal(one.radius,Math.max(...Object.values(manifest.rigs.han.clips).map(c=>c.contact.clearanceRadius)));
 for(const key of Object.values(OWNED_MOTION_MODELS))await h.library.load(patron(key));
 assert.equal(h.parsed.length,6);assert.equal(h.requests.length,31);assert.equal(h.requests.filter(s=>s.endsWith('manifest.json')).length,1);
 h.library.dispose();h.library.dispose();await assert.rejects(h.library.load(patron()),/disposed/);
});

test('corrupt model, idle or any motion bytes fail before GLTF parsing and never enter the cache',async()=>{
 for(const suffix of ['han.glb','han-idle.json','han-hmn_barpatron_walk.json','han-hmn_cantina_standingfidget_lookleft.json','han-hmn_cantina_standingfidget_shoulder.json']){
  const h=harness({change:(url,bytes)=>url.endsWith(suffix)?Buffer.concat([bytes,Buffer.from(' ')]):bytes});
  await assert.rejects(h.library.load(patron()),/SHA-256 mismatch/);assert.equal(h.parsed.length,0);
  await assert.rejects(h.library.load(patron()),/SHA-256 mismatch/);assert.equal(h.requests.filter(s=>s.endsWith(suffix)).length,2);h.library.dispose();
 }
 const h=harness({change:(url,bytes)=>url.endsWith('manifest.json')?Buffer.from(JSON.stringify({...manifest,rigs:{...manifest.rigs,han:{...manifest.rigs.han,modelFile:'wrong.glb'}}})):bytes});
 await assert.rejects(h.library.load(patron()),/exact-rig identity mismatch/);assert.equal(h.parsed.length,0);h.library.dispose();
});

test('all six exact rigs use one mixer/four cached actions and keep real sole contacts through blends and moving parents',async()=>{
 const h=harness();
 for(const key of Object.values(OWNED_MOTION_MODELS)){
  const asset=await h.library.load(patron(key)),root=clone(asset.template),parent=new THREE.Group();parent.position.set(2,-3.73,4);parent.add(root);root.rotation.y=.4;
  let unsafe=0;const motion=asset.createMotion(root,2,{floorY:()=>parent.position.y,onUnsafe:()=>unsafe++});
  assert.equal(asset.createMotion(root,2,{floorY:-3.73}),motion);assert.equal(motion.mixer._actions.length,4);assert.equal(motion.mixer._listeners.finished.length,1);
  let now=0;for(const data of [asset.walkData,...asset.poses]){
   assert.equal(motion.play(data.name),true);
   for(let frame=0;frame<55;frame++){now+=1/120;root.position.x+=.0005;parent.position.x+=.0003;const x=root.position.x;assert.equal(motion.sample(now),true,JSON.stringify(motion.contactState));assert.ok(Math.abs(soleY(root,key)+3.73)<1e-5,key);assert.equal(root.position.x,x);}
   motion.play(asset.idleData.name);for(let frame=0;frame<55;frame++){now+=1/120;assert.equal(motion.sample(now),true);assert.ok(Math.abs(soleY(root,key)+3.73)<1e-5,key);}
  }
  assert.equal(unsafe,0);assert.equal(root.position.y,0);assert.equal(motion.mixer._actions.length,4);motion.dispose();assert.equal(motion.mixer._actions.length,0);assert.equal(motion.mixer._bindings.length,0);
 }
 h.library.dispose();
});

test('bounded dt advances exactly once, fidgets return to native idle, and unsupported actions do nothing',async()=>{
 const h=harness(),asset=await h.library.load(patron()),root=clone(asset.template),motion=asset.createMotion(root,0,{floorY:0});
 const updates=[],update=motion.mixer.update.bind(motion.mixer);motion.mixer.update=dt=>{updates.push(dt);return update(dt);};
 motion.sample(0);motion.sample(10);motion.sample(10.01);motion.sample(9);motion.sample(NaN);
 assert.deepEqual(updates.map(n=>Math.round(n*100)/100),[0,.1,.01,0,0]);
 assert.equal(motion.play('seated'),false);assert.equal(motion.play('drinking'),false);assert.equal(motion.play(asset.poses[1].name),true);
 for(let i=0;i<50;i++)motion.sample(11+i*.1);
 assert.equal(motion.currentClip,asset.idleData.name);assert.equal(motion.disabled,false);assert.equal(motion.mixer._actions.length,4);h.library.dispose();
});

test('impossible floor, missing contact and placement changes disable once and restore exact idle without moving the root',async()=>{
 for(const failure of ['floor','probe','tilt','scale']){
  const h=harness(),asset=await h.library.load(patron()),root=clone(asset.template),calls=[];let floor=0;
  const motion=asset.createMotion(root,0,{floorY:()=>floor,onUnsafe:detail=>calls.push(detail)});motion.sample(0);motion.play(asset.walkData.name);
  if(failure==='floor')floor=9;if(failure==='probe')root.traverse(n=>{if(n.isSkinnedMesh)n.geometry.setAttribute('position',new THREE.BufferAttribute(new Float32Array(3),3));});if(failure==='tilt')root.rotation.x=.1;if(failure==='scale')root.scale.setScalar(2);
  const position=root.position.clone();assert.equal(motion.sample(.1),false);assert.equal(motion.disabled,true);assert.equal(motion.currentClip,asset.idleData.name);assert.equal(motion.play(asset.walkData.name),false);assert.deepEqual(root.position,position);
  motion.sample(.2);motion.sample(.3);assert.equal(calls.length,1);assert.equal(motion.contactState.disabled,true);assert.ok(motion.contactState.reason);h.library.dispose();
 }
});

test('only verified template clones can bind; cleanup releases listeners, corrections and shared GPU resources exactly once',async()=>{
 const h=harness(),asset=await h.library.load(patron()),root=clone(asset.template);
 assert.throws(()=>asset.createMotion(new THREE.Group(),0,{floorY:0}),/verified owned model/);
 assert.throws(()=>asset.createMotion(root,0,{}),/floorY/);
 const tilted=clone(asset.template);tilted.scale.setScalar(2);assert.throws(()=>asset.createMotion(tilted,0,{floorY:0}),/unit scale/);
 const geometry=new Set(),materials=new Set();asset.template.traverse(n=>{if(n.geometry)geometry.add(n.geometry);if(n.material)materials.add(n.material);});
 const texture=new THREE.Texture();for(const material of materials)material.map=texture;
 let gpuDisposals=0;[...geometry,...materials,texture].forEach(resource=>resource.addEventListener('dispose',()=>gpuDisposals++));
 const motion=asset.createMotion(root,0,{floorY:0});motion.sample(0);motion.play(asset.walkData.name);motion.sample(.1);motion.dispose();motion.dispose();
 assert.equal(motion.mixer._actions.length,0);assert.equal(motion.mixer._bindings.length,0);assert.equal(motion.mixer._listeners.finished.length,0);assert.equal(motion.play(asset.walkData.name),false);assert.equal(motion.sample(.2),false);assert.equal(gpuDisposals,0);
 const replacement=asset.createMotion(root,0,{floorY:0});assert.notEqual(replacement,motion);
 const otherAccount=await h.library.load(patron('han','different'));assert.throws(()=>otherAccount.createMotion(root,0,{floorY:0}),/another motion mixer\/account/);
 replacement.sample(0);h.library.dispose();h.library.dispose();assert.equal(gpuDisposals,geometry.size+materials.size+1);assert.equal(replacement.mixer._actions.length,0);
});

test('ownership revoked during a pending load cannot produce a motion and disposal during prepare frees the pending template once',async()=>{
 let finishPrepare,entered;const preparing=new Promise(resolve=>entered=resolve),gate=new Promise(resolve=>finishPrepare=resolve);
 const h=harness({prepareAvatarRender:async()=>{entered();await gate;}}),p=patron(),loading=h.library.load(p);
 await preparing;p.account.rosterConfirmed=false;finishPrepare();await assert.rejects(loading,/ownership changed/);h.library.dispose();
 let release,started;const ready=new Promise(resolve=>started=resolve),pause=new Promise(resolve=>release=resolve);let disposed=0;
 const second=harness({prepareAvatarRender:async gltf=>{gltf.scene.traverse(n=>n.geometry?.addEventListener('dispose',()=>disposed++));started();await pause;}}),pending=second.library.load(patron());await ready;second.library.dispose();const before=disposed;release();await assert.rejects(pending,/disposed/);assert.ok(before>0);assert.equal(disposed,before);
});
