import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {decodeNativeLightmap,enableNativeGammaOutput,applyNativeRoomLightmaps,applyNativePassState,installNativeEmissiveMask} from '../native-room-materials.js';

test('RGBM atlas decoding retains its alpha multiplier',()=>{
 assert.deepEqual(decodeNativeLightmap([.2,.4,.8,.25]),[.25,.5,1]);
 assert.deepEqual(decodeNativeLightmap([1,1,1,0]),[0,0,0]);
});

test('atlas arithmetic occurs before output without a redundant gamma round trip',async()=>{
 const root=new THREE.Group(),atlas=new THREE.Texture(),base=new THREE.MeshBasicMaterial({map:new THREE.Texture()});
 base.userData.nativeMaterial={shader:'Custom/Unlit/Texture (Lightmap, Tile, Tint, Emissive)'};
 installNativeEmissiveMask(base,new THREE.Texture(),.7);enableNativeGammaOutput(base);
 const geometry=new THREE.PlaneGeometry();geometry.setAttribute('uv1',geometry.attributes.uv.clone());
 const mapped=new THREE.Mesh(geometry,base);mapped.userData.nativeLightmap={index:0,decodeMultiplier:5};root.add(mapped);
 const plain=new THREE.Mesh(new THREE.PlaneGeometry(),base);root.add(plain);
 assert.equal(await applyNativeRoomLightmaps({scene:root,parser:{getDependency:async()=>atlas}}),1);
 assert.notEqual(mapped.material,base);assert.equal(plain.material,base);
 const shader={uniforms:{},vertexShader:'#include <uv_vertex>',fragmentShader:'#include <opaque_fragment>\n#include <colorspace_fragment>'};mapped.material.onBeforeCompile(shader);
 assert.equal(shader.uniforms.nativeRoomLightmap.value,atlas);assert.equal(shader.uniforms.nativeRoomLightmapDecode.value,5);
 assert.ok(shader.fragmentShader.indexOf('outgoingLight*=nativeRoomBaked')<shader.fragmentShader.indexOf('#include <opaque_fragment>'));
 assert.doesNotMatch(shader.fragmentShader,/#include <colorspace_fragment>|nativeRoomLinear/);assert.equal(mapped.material.toneMapped,false);
 assert.match(shader.fragmentShader,/vMapUv\).b\*nativeRoomIllum/);assert.match(shader.vertexShader,/nativeRoomLightUv=uv1/);
 assert.equal(atlas.colorSpace,THREE.NoColorSpace);assert.equal(base.map.colorSpace,THREE.NoColorSpace);
});

test('native opaque, alpha and additive pass states retain source culling and depth',()=>{
 const material=new THREE.MeshBasicMaterial();
 applyNativePassState(material,{pass:{culling:2,depthWrite:true,srcBlend:1,dstBlend:0}});
 assert.equal(material.side,THREE.FrontSide);assert.equal(material.transparent,false);assert.equal(material.depthWrite,true);
 applyNativePassState(material,{pass:{culling:0,depthWrite:false,srcBlend:1,dstBlend:1}});
 assert.equal(material.side,THREE.DoubleSide);assert.equal(material.transparent,true);assert.equal(material.blendDst,THREE.OneFactor);assert.equal(material.depthWrite,false);
});
