import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as THREE from 'three';
import {execute} from '../work/cantina-modern-matcap/reference.mjs';
import {CHARACTER_MATCAP_PROGRAMS,nativeCharacterFragment,nativeCharacterParameters,prepareNativeCharacterMaterials,applyNativeCharacterPass} from '../cantina-native-character-materials.js';

function native(flags=[0,0,0,0]){return {shader:'Custom/MatCap/Master Lit',floats:{_MatCapMode:flags[0],_GreenChannel:flags[1],_GreenChannel2:flags[2],_BlueChannel:flags[3],_Brightness:1.3,_BrightnessB:.7,_IllumAmt:.6},colors:{_Tint:[.2,.6,.8,0],_Tint2:[.7,.1,.4,0],_TintB:[.9,.3,.25,0]},textures:{_Mask:{index:0},_MatCap:{index:1},_MatCapB:{index:2}}};}
const images=Array.from({length:4},()=>new THREE.Texture({width:256,height:256}));images.forEach(t=>t.colorSpace=THREE.SRGBColorSpace);
function fixture(materials){const scene=new THREE.Group(),nodes=materials.map(m=>{const n=new THREE.Mesh(new THREE.BoxGeometry(),m);scene.add(n);return n;});return {scene,nodes,parser:{getDependency:async(_,index)=>images[index]}};}
function source(n){const m=new THREE.MeshStandardMaterial({map:images[3],side:THREE.DoubleSide,roughness:.88});m.userData.nativeMaterial=n;return m;}

test('single/dual, green/green2 tint, blue emission/tint equations agree with independent original D3D assembly',async()=>{
 let cases=0;for(const [flags,program] of Object.entries(CHARACTER_MATCAP_PROGRAMS)){
  const n=native(flags.split(':').map(Number)),p=nativeCharacterParameters(n),asm=await fs.readFile('assets/cantina-modern-matcap/programs/'+program+'.asm','utf8');
  const cb={};for(let i=0;i<16;i++)cb[`cb0[${i}]`]=[0,0,0,0];cb['cb0[1]']=[...p.tint,0];cb['cb0[2]']=[...p.tint2,0];cb['cb0[3]']=[...p.tintB,0];cb['cb0[6]']=[p.brightness,0,0,p.illumination];cb['cb0[7]']=[p.brightnessB,0,0,0];
  for(const red of [0,.17,.5,1])for(const green of [0,.2,.5,.8,1]){
   const base=[.3,.8,.2,.73],mask=[red,green,.37,.8],capA=[.45,.21,.7,.67],capB=[.3,.6,.1,.51],vertexLight=[.8,1.1,.7],samples=[base,mask,capA,capB];
   const actual=nativeCharacterFragment(n,{base,mask,capA,capB,vertexLight}),expected=execute(asm,{cb,inputs:{v1:[.1,.2,.3,.4],v2:[...vertexLight,1]},sample:(slot)=>samples[slot]}).o0;
   for(let c=0;c<4;c++)assert(Math.abs(actual[c]-expected[c])<2e-6,`${program} r${red} g${green} channel${c}: ${actual[c]} vs ${expected[c]}`);cases++;
  }
 }assert.equal(cases,160);
});
test('unsupported native combinations and dynamic cloth retain fallback instead of inventing a dual/tint blend',()=>{
 assert.equal(nativeCharacterParameters(native([0,1,0,1])).reason,'native-fragment-variant-not-recovered');const n=native();n.floats._Cloth=1;assert.equal(nativeCharacterParameters(n).reason,'native-dynamic-variant-not-admitted');
});
test('both modes preserve source geometry/skin and use original raw texture owners without mutating originals',async()=>{
 const originals=[source(native()),source(native([1,1,0,1]))],g=fixture(originals),geometry=g.nodes.map(n=>n.geometry),settings=images.map(t=>({color:t.colorSpace,flip:t.flipY,matrix:t.matrix.toArray()}));const p=await prepareNativeCharacterMaterials(g);
 assert.equal(p.diagnostics().single,1);assert.equal(p.diagnostics().dual,1);for(let i=0;i<2;i++){const m=g.nodes[i].material;assert(m.isMeshMatcapMaterial);assert.equal(g.nodes[i].geometry,geometry[i]);assert.equal(m.side,THREE.FrontSide);assert.equal(m.map.colorSpace,THREE.NoColorSpace);assert.notEqual(m.map,images[3]);assert.equal(m.map.source,images[3].source);assert.equal(m.matcap.source,images[1].source);assert.equal(m.nativeCharacterMask.source,images[0].source);assert.equal(m.blendSrc,THREE.SrcAlphaFactor);assert.equal(m.blendDst,THREE.OneMinusSrcAlphaFactor);assert.equal(m.blendDstAlpha,THREE.OneMinusSrcAlphaFactor);assert(m.depthWrite);assert(m.forceSinglePass);assert.equal(m.toneMapped,false);const shader={uniforms:{},vertexShader:THREE.ShaderLib.matcap.vertexShader,fragmentShader:THREE.ShaderLib.matcap.fragmentShader};m.onBeforeCompile(shader);assert.match(shader.vertexShader,/normalMatrix\*objectNormal/);assert.match(shader.fragmentShader,/originalCharacterResponse/);assert(!shader.fragmentShader.includes('#include <colorspace_fragment>'));assert.deepEqual(shader.uniforms.nativeCharacterVertexLight.value.toArray(),[1,1,1]);}
 images.forEach((t,i)=>{assert.equal(t.colorSpace,settings[i].color);assert.equal(t.flipY,settings[i].flip);assert.deepEqual(t.matrix.toArray(),settings[i].matrix);});p.dispose();p.dispose();assert.equal(g.nodes[0].material,originals[0]);assert.equal(g.nodes[1].material,originals[1]);
});
test('source pass is corrected on retained unsupported mode and explicit recorded pass is honored for each mode',async()=>{
 const unsupported=native([1,1,1,1]),m=source(unsupported),g=fixture([m]),p=await prepareNativeCharacterMaterials(g);assert.equal(p.diagnostics().passFallback,1);assert(g.nodes[0].material.isMeshStandardMaterial);assert.equal(g.nodes[0].material.side,THREE.FrontSide);assert.equal(m.side,THREE.DoubleSide);p.dispose();assert.equal(g.nodes[0].material,m);
 for(const mode of [0,1]){const n=native([mode,0,0,0]);n.pass={culling:0,depthWrite:false,srcBlend:1,dstBlend:0};const copy=new THREE.MeshBasicMaterial();applyNativeCharacterPass(copy,n);assert.equal(copy.side,THREE.DoubleSide);assert.equal(copy.depthWrite,false);assert(copy.forceSinglePass);assert.equal(copy.transparent,false);}
 const inverseColor=native();inverseColor.pass={culling:2,depthWrite:true,srcBlend:6,dstBlend:10};const inverseMaterial=new THREE.MeshBasicMaterial();applyNativeCharacterPass(inverseMaterial,inverseColor);assert.equal(inverseMaterial.blendSrc,THREE.OneMinusSrcColorFactor);
});
test('ownership, missing texture fallback, restoration and texture disposal preserve original material/images',async()=>{
 const original=source(native()),g=fixture([original]);let originalDisposals=0;original.addEventListener('dispose',()=>originalDisposals++);images.forEach(t=>t.addEventListener('dispose',()=>originalDisposals++));const p=await prepareNativeCharacterMaterials(g);await assert.rejects(prepareNativeCharacterMaterials(g),/already prepared/);const replacement=new THREE.MeshBasicMaterial();g.nodes[0].material=replacement;p.dispose();assert.equal(g.nodes[0].material,replacement);assert.equal(originalDisposals,0);const bad=fixture([source(native())]);bad.parser.getDependency=async()=>{throw Error('Missing source texture');};const fallback=await prepareNativeCharacterMaterials(bad);assert.equal(fallback.diagnostics().fallbackReasons['native-texture-unavailable'],1);assert.equal(bad.nodes[0].material.side,THREE.FrontSide);fallback.dispose();
});
test('a failed texture slot settles late sibling decoding before the owner can be disposed',async()=>{
 const g=fixture([source(native())]);let release;const wait=new Promise(resolve=>release=resolve);g.parser.getDependency=async(_,index)=>{if(index===0)throw Error('Missing mask');await wait;return images[index];};let complete=false;const pending=prepareNativeCharacterMaterials(g).then(value=>{complete=true;return value;});await Promise.resolve();await Promise.resolve();assert.equal(complete,false);release();const owner=await pending;assert.equal(owner.diagnostics().passFallback,1);const before=owner.diagnostics().rawTextures;owner.dispose();await Promise.resolve();assert.equal(owner.diagnostics().rawTextures,before);assert(owner.diagnostics().disposed);
});
test('provider adoption transfers retired originals, lazy source textures and new resources exactly once without restoration',async()=>{
 const original=source(native([1,0,0,0])),g=fixture([original]),owner=await prepareNativeCharacterMaterials(g),installed=g.nodes[0].material,resources=owner.adoptForProvider();assert.equal(owner.adoptForProvider(),resources);assert(resources.materials.includes(original));assert(resources.materials.includes(installed));for(const texture of images)assert(resources.textures.includes(texture));assert(resources.textures.includes(installed.map));assert(resources.textures.includes(installed.nativeCharacterMask));let count=0;for(const resource of [...resources.materials,...resources.textures])resource.addEventListener('dispose',()=>count++);owner.dispose();assert.equal(g.nodes[0].material,installed);assert.equal(count,0);for(const resource of new Set([...resources.materials,...resources.textures]))resource.dispose();assert.equal(count,resources.materials.length+resources.textures.length);assert(owner.diagnostics().transferred);
});
