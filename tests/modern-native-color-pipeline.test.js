import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {applyModernNativeColorPipeline, MODERN_COLOR_POLICY, LEGACY_MODERN_COLOR_POLICY} from '../modern-native-color-pipeline.js';
const makeRoom = () => {const root = new THREE.Group();root.userData = {nativeRoomVariant:'modern',sourceRoot:'env_home_pre'};return {root};};
function material(shader = true) {
  const texture = new THREE.Texture();texture.colorSpace = THREE.NoColorSpace;
  const m = shader ? new THREE.ShaderMaterial({uniforms:{uMain:{value:texture},uLMDecode:{value:5}},vertexShader:'original vertex',fragmentShader:'gl_FragColor=original();\n#include <colorspace_fragment>'}) : new THREE.MeshBasicMaterial({map:texture});
  m.userData={nativeMaterialId:'native-material',coverage:shader?'native-equations-engine-globals-unverified':'source-texture-fallback-not-native-program'};return m;
}

test('only original Gamma room materials lose extra encoding; equations, maps, vertex path and source states stay unchanged',()=>{
  const room=makeRoom(),m=material(),mesh=new THREE.Mesh(new THREE.BoxGeometry(),m);room.root.add(mesh);
  const vertex=m.vertexShader,texture=m.uniforms.uMain.value,rootMatrix=room.root.matrix.toArray(),state={side:m.side,depthWrite:m.depthWrite,blending:m.blending,transparent:m.transparent};
  const policy=applyModernNativeColorPipeline(room,{THREE});assert.equal(policy.mode,MODERN_COLOR_POLICY);
  assert.equal(m.fragmentShader.includes('#include <colorspace_fragment>'),false);assert(m.fragmentShader.startsWith('gl_FragColor=original();'));
  assert.equal(m.vertexShader,vertex);assert.equal(m.uniforms.uMain.value,texture);assert.equal(texture.colorSpace,THREE.NoColorSpace);assert.equal(m.uniforms.uLMDecode.value,5);
  assert.deepEqual(room.root.matrix.toArray(),rootMatrix);assert.deepEqual({side:m.side,depthWrite:m.depthWrite,blending:m.blending,transparent:m.transparent},state);
  assert.equal(policy.describe().translatedMaterials,1);assert.equal(policy.describe().nativeFinalTargetVerified,false);assert.equal(policy.describe().rendererColorSpaceChanged,false);
  policy.restore();policy.restore();assert(m.fragmentShader.includes('#include <colorspace_fragment>'));assert.equal(room.root.userData.nativeColorPipeline,undefined);
});

test('fallback keeps original UV hook and shared texture, correcting only raw RGB presentation',()=>{
  const room=makeRoom(),m=material(false);let originalCalled=0;
  const old=function(program){originalCalled++;program.vertexShader+='\noriginal UV ST';};m.onBeforeCompile=old;room.root.add(new THREE.Mesh(new THREE.BoxGeometry(),[m,m]));
  const p=applyModernNativeColorPipeline(room,{THREE}),program={vertexShader:'vertex',fragmentShader:'fragment\n#include <colorspace_fragment>'};m.onBeforeCompile(program,{});
  assert.equal(originalCalled,1);assert(program.vertexShader.endsWith('original UV ST'));assert(!program.fragmentShader.includes('#include <colorspace_fragment>'));
  assert.equal(p.describe().fallbackMaterials,1);assert(m.customProgramCacheKey().includes('modern-native-gamma-identity'));
  p.restore();assert.equal(m.onBeforeCompile,old);assert.equal(m.map.colorSpace,THREE.NoColorSpace);
});

test('standard characters, other domains and non-native meshes are not changed',()=>{
  const room=makeRoom(),actor=new THREE.MeshStandardMaterial(),linear=material(false),anonymous=material();
  linear.map.colorSpace=THREE.SRGBColorSpace;anonymous.userData={};
  const refs=[actor.onBeforeCompile,linear.onBeforeCompile,anonymous.fragmentShader];
  for(const m of [actor,linear,anonymous])room.root.add(new THREE.Mesh(new THREE.BoxGeometry(),m));
  const p=applyModernNativeColorPipeline(room,{THREE});assert.equal(actor.onBeforeCompile,refs[0]);assert.equal(linear.onBeforeCompile,refs[1]);assert.equal(anonymous.fragmentShader,refs[2]);
  assert.equal(p.describe().translatedMaterials,0);assert.equal(p.describe().fallbackMaterials,0);assert.equal(p.describe().skipped[0].reason,'different-texture-color-domain');p.restore();
});

test('idempotent policies and explicit legacy review restore original material without disposal or a new renderer',()=>{
  const room=makeRoom(),m=material();room.root.add(new THREE.Mesh(new THREE.BoxGeometry(),m));let disposed=0;m.addEventListener('dispose',()=>disposed++);
  const first=applyModernNativeColorPipeline(room,{THREE});assert.equal(applyModernNativeColorPipeline(room,{THREE}),first);
  const review=applyModernNativeColorPipeline(room,{THREE,mode:LEGACY_MODERN_COLOR_POLICY});assert(m.fragmentShader.includes('#include <colorspace_fragment>'));assert(first.describe().restored);
  review.restore();assert.equal(disposed,0);assert.throws(()=>applyModernNativeColorPipeline({root:new THREE.Group()},{THREE}),TypeError);
  assert.throws(()=>applyModernNativeColorPipeline(room,{THREE,mode:'fit-exposure'}),TypeError);
});
