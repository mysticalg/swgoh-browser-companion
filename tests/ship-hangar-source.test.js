import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import crypto from 'node:crypto';
import {readGlb} from '../ship-hangar/view.mjs';
import {execute} from '../work/cantina-modern-hologram-shaders/reference.mjs';
const root='assets/ship-hangar/',json=p=>JSON.parse(fs.readFileSync(root+p)),catalogue=json('catalogue.json'),digest=b=>crypto.createHash('sha256').update(b).digest('hex');
test('all 83 cached native prefabs: content, source identity, finite geometry, materials, texture bytes',()=>{
 assert.equal(Object.keys(catalogue.models).length,83);assert.deepEqual(catalogue.unavailableNativeBundles,{});const seen=new Set();
 for(const [prefab,r] of Object.entries(catalogue.models)){const b=fs.readFileSync(root+r.file);assert.equal(digest(b),r.sha256);const {doc,bin}=readGlb(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));assert.equal(doc.asset.extras.nativePrefab,prefab);assert.equal(doc.asset.extras.normalization,null);const receipt=json('models/'+r.key+'.json');assert.equal(receipt.recipe,2);assert.ok(receipt.sourceMeshes.every(s=>s.meshSha256.length===64&&s.bindPoseSha256.length===64));
  for(const a of doc.accessors){const v=doc.bufferViews[a.bufferView];assert.ok(v.byteOffset+v.byteLength<=b.length-bin);if(a.componentType===5126){const floats=new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),bin+(v.byteOffset||0)+(a.byteOffset||0),a.count*({SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16})[a.type]);assert.ok([...floats].every(Number.isFinite));}}
  for(const texture of doc.textures||[]){const m=texture.extras;if(!seen.has(m.file)){assert.equal(digest(fs.readFileSync(root+m.file)),m.pngSha256);seen.add(m.file);}assert.ok(m.width>0&&m.height>0);}
 }
 assert.ok(seen.size>150);assert.ok(catalogue.models['unit.ship_executor_pre'].bounds.max[2]-catalogue.models['unit.ship_executor_pre'].bounds.min[2]>100);assert.ok(catalogue.models['unit.ship_tiefighter_pre'].bounds.max[1]-catalogue.models['unit.ship_tiefighter_pre'].bounds.min[1]<2);
});

test('8 original authored-off ship fragment variants replay against compiled D3D instructions',()=>{
 let maxError=0;
 for(let variant=0;variant<8;variant++)for(let sample=1;sample<=24;sample++){
  const green=!!(variant&2),blueTint=!!(variant&1),dual=!!(variant&4),main=[.12,.43,.76,.61].map((x,i)=>(x+sample*.017*(i+1))%1),mask=[.27,.41,.66,.52],cap=[.71,.34,.27,.48],capB=[.29,.64,.44,.7],tint=[.6,.3,.8,1],tintB=[.8,.4,.2,1],light=[.5,.8,1.1,1],brightness=.82,brightnessB=1.27,illum=1.4,trans=.72;
  const cb={'cb0[1]':tint,'cb0[2]':tintB,'cb0[5]':[brightness,2,1,illum],'cb0[6]':[trans,brightnessB,0,0]},asm=fs.readFileSync(root+`shader-source/897986183306319113-${62+variant*4}.asm`,'utf8');
  const out=execute(asm,{inputs:{v1:[.2,.3,.4,.5],v2:light},cb,sample:texture=>[main,mask,cap,capB][texture]}).o0;
  const expected=main.map((v,i)=>{let x=v;if(i<3){if(green)x*=1-mask[1]+2*tint[i]*mask[1];if(blueTint)x*=1-mask[2]+2*tintB[i]*mask[2];x*=light[i];}x*=1-mask[0]+2*brightness*cap[i]*mask[0];if(dual)x*=mask[0]+2*brightnessB*capB[i]*(1-mask[0]);if(i<3&&!blueTint)x*=1+mask[2]*illum;if(i===3)x*=trans;return x;});
  out.forEach((v,i)=>{maxError=Math.max(maxError,Math.abs(v-expected[i]));assert.ok(Math.abs(v-expected[i])<.000002);});
 }
 fs.mkdirSync('work/ship-hangar',{recursive:true});
 fs.writeFileSync('work/ship-hangar/shader-numerical.json',JSON.stringify({source:'Original compiled D3D 8 no-hologram/no-stealth PS variants',samples:192,maxAbsError:maxError,domain:'raw/Gamma RGBA; inputs include APP vertex light',notClaimed:'original backbuffer/captured light globals/driver FMA parity'},null,2)+'\n');
});
