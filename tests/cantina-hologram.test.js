import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {installNativeHologram,nativeHologramOutput} from '../cantina-hologram.js';

test('native pixel program mixes both scan samples before the effect blend',()=>{
 const input={base:[.2,.4,.6],holo:[.25,.5,1],fast:[.4,.8,1],slow:[.2,.4,.6],blend:.5,opacity:.8,pixelY:.5};
 const result=nativeHologramOutput(input);
 // Native ps_4_0: lerp(base, 1.5*(base*holo + fast/4 + slow*holo), blend).
 for(const [i,value] of [.25,.65,1.3875].entries())assert.ok(Math.abs(result.rgb[i]-value)<1e-7);
 assert.equal(result.alpha,.4);assert.ok(Math.abs(nativeHologramOutput({...input,pixelY:2.5}).alpha-1.2)<1e-7);
});

test('zero effect blend preserves base RGB and native stripe mask repeats every four pixels',()=>{
 const input={base:[.2,.3,.4],holo:[1,0,0],fast:[1,1,1],slow:[0,0,0],blend:0,opacity:1};
 const alpha=[];for(let y=.5;y<8;y++)alpha.push(nativeHologramOutput({...input,pixelY:y}).alpha);
 assert.deepEqual(alpha,[1,1,2,2,1,1,2,2]);assert.deepEqual(nativeHologramOutput({...input,pixelY:.5}).rgb,input.base);
});

test('shader uses projected screen coordinates and native clock rates',()=>{
 const material=new THREE.MeshBasicMaterial(),time={value:4};installNativeHologram(material,{floats:{_MorphAmt:.2,_MorphFPS:14},colors:{_Tint:[.2,.3,.4,1],_HoloColor:[.25,.5,1,1]}},new THREE.Texture(),time);
 const shader={uniforms:{},vertexShader:'#include <project_vertex>',fragmentShader:'#include <map_fragment>'};material.onBeforeCompile(shader);
 assert.deepEqual(material.color.toArray(),[.4,.6,.8]);assert.equal(shader.uniforms.nativeHoloTime,time);
 assert.match(shader.fragmentShader,/nativeHoloScreen.xy\/nativeHoloScreen.w/);assert.match(shader.fragmentShader,/nativeHoloTime\*5.0/);assert.match(shader.fragmentShader,/nativeHoloTime\*\.15/);assert.match(shader.fragmentShader,/gl_FragCoord.y\*\.25/);
 assert.match(shader.vertexShader,/nativeHoloRimPower\+1.0/);assert.match(shader.vertexShader,/0.03125/);
});
